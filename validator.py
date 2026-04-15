from dataclasses import dataclass
from typing import Any


ALLOWED_TOP_FIELDS = {
    "situation_interpretation",
    "emotional_posture",
    "action_stance",
    "action_request",
    "reason_short",
    "utterance",
}

REQUIRED_TOP_FIELDS = {
    "situation_interpretation",
    "emotional_posture",
    "action_stance",
    "action_request",
    "reason_short",
}

EMOTIONAL_POSTURES = {
    "calm", "uneasy", "suspicious", "attached",
    "determined", "withdrawn", "desperate", "numb",
}

ACTION_STANCES = {
    "maintain", "observe", "seek_help", "withdraw",
    "migrate", "gather", "bond", "warn",
}

VERBS = {
    "stay", "move", "look", "talk", "work",
    "rest", "check", "hand_over", "request", "refuse",
}

TARGET_TYPES = {"self", "person", "zone", "facility", "resource", "none"}

ALLOWED_REQUEST_FIELDS = {"verb", "target", "params"}
ALLOWED_TARGET_FIELDS = {"type", "id"}

FORBIDDEN_FIELDS = {
    "tension_update", "tension_delta", "tension",
    "new_anchor", "anchor_update", "anchors",
    "world_state", "fact", "truth",
}
FORBIDDEN_PREFIXES = ("world_", "system_")

REQUEST_ALLOWED_TOPIC_TAGS = {"help", "info"}

# Per-verb whitelist of allowed params keys.
# Empty set means params must be {}.
# Anything outside this list — including snake_case smuggling like
# "reason", "mood", "intent_note", "why" — is rejected as
# params_key_not_allowed. params is structural, not a second output channel.
VERB_ALLOWED_PARAM_KEYS = {
    "stay":      set(),
    "move":      set(),
    "look":      set(),
    "talk":      {"topic_tag"},
    "work":      set(),
    "rest":      set(),
    "check":     set(),
    "hand_over": {"resource_type", "amount"},
    "request":   {"topic_tag", "amount"},
    "refuse":    set(),
}

ALLOWED_TOPIC_TAGS = {"help", "info"}
ALLOWED_RESOURCE_TYPES = {"food", "water", "fuel", "medicine", "tool"}

MAX_INTERPRETATION_LEN = 60
MAX_REASON_LEN = 30
MAX_UTTERANCE_LEN = 40
MAX_PARAM_STR_LEN = 20


@dataclass
class ValidationResult:
    is_valid: bool
    reason_code: str | None
    detail: str | None
    normalized_payload: dict | None


def _ok(payload: dict) -> ValidationResult:
    return ValidationResult(True, None, None, payload)


def _fail(code: str, detail: str) -> ValidationResult:
    return ValidationResult(False, code, detail, None)


def _is_forbidden_key(key: str) -> bool:
    if key in FORBIDDEN_FIELDS:
        return True
    return any(key.startswith(p) for p in FORBIDDEN_PREFIXES)


def _has_prose(value: str) -> bool:
    if len(value) > MAX_PARAM_STR_LEN:
        return True
    if "\n" in value or "。" in value or "." in value:
        return True
    return False


def validate(payload: Any) -> ValidationResult:
    if not isinstance(payload, dict):
        return _fail("type_mismatch", "top-level payload must be object")

    for key in payload:
        if _is_forbidden_key(key):
            return _fail("forbidden_field", f"top-level forbidden key: {key}")

    unknown = set(payload.keys()) - ALLOWED_TOP_FIELDS
    if unknown:
        return _fail("unknown_field", f"unknown top-level fields: {sorted(unknown)}")

    missing = REQUIRED_TOP_FIELDS - set(payload.keys())
    if missing:
        return _fail("missing_field", f"missing required fields: {sorted(missing)}")

    si = payload["situation_interpretation"]
    if not isinstance(si, str):
        return _fail("type_mismatch", "situation_interpretation must be string")
    if not si.strip():
        return _fail("empty_field", "situation_interpretation is empty")
    if "\n" in si:
        return _fail("format_violation", "situation_interpretation contains newline")
    if len(si) > MAX_INTERPRETATION_LEN:
        return _fail("length_exceeded", f"situation_interpretation > {MAX_INTERPRETATION_LEN}")

    ep = payload["emotional_posture"]
    if ep not in EMOTIONAL_POSTURES:
        return _fail("enum_violation", f"emotional_posture not in set: {ep!r}")

    st = payload["action_stance"]
    if st not in ACTION_STANCES:
        return _fail("enum_violation", f"action_stance not in set: {st!r}")

    rs = payload["reason_short"]
    if not isinstance(rs, str):
        return _fail("type_mismatch", "reason_short must be string")
    if not rs.strip():
        return _fail("empty_field", "reason_short is empty")
    if len(rs) > MAX_REASON_LEN:
        return _fail("length_exceeded", f"reason_short > {MAX_REASON_LEN}")

    utt = payload.get("utterance", None)
    if utt is not None:
        if not isinstance(utt, str):
            return _fail("type_mismatch", "utterance must be string or null")
        if len(utt) > MAX_UTTERANCE_LEN:
            return _fail("length_exceeded", f"utterance > {MAX_UTTERANCE_LEN}")

    req_result = _validate_action_request(payload["action_request"])
    if not req_result.is_valid:
        return req_result

    return _ok(payload)


def _validate_action_request(req: Any) -> ValidationResult:
    if not isinstance(req, dict):
        return _fail("type_mismatch", "action_request must be object")

    for key in req:
        if _is_forbidden_key(key):
            return _fail("forbidden_field", f"action_request forbidden key: {key}")

    unknown = set(req.keys()) - ALLOWED_REQUEST_FIELDS
    if unknown:
        return _fail("unknown_field", f"unknown action_request fields: {sorted(unknown)}")

    if "verb" not in req or "target" not in req:
        return _fail("missing_field", "action_request requires verb and target")

    verb = req["verb"]
    if verb not in VERBS:
        return _fail("enum_violation", f"verb not in set: {verb!r}")

    target = req["target"]
    tgt_result = _validate_target(target)
    if not tgt_result.is_valid:
        return tgt_result

    params = req.get("params", {})
    params_result = _validate_params(params)
    if not params_result.is_valid:
        return params_result

    key_result = _validate_params_keys_for_verb(verb, params)
    if not key_result.is_valid:
        return key_result

    value_result = _validate_params_values(verb, params)
    if not value_result.is_valid:
        return value_result

    if verb == "request":
        narrow = _validate_request_narrowing(target, params)
        if not narrow.is_valid:
            return narrow

    return _ok(req)


def _validate_params_keys_for_verb(verb: str, params: dict) -> ValidationResult:
    allowed = VERB_ALLOWED_PARAM_KEYS.get(verb, set())
    extra = set(params.keys()) - allowed
    if extra:
        return _fail(
            "params_key_not_allowed",
            f"verb={verb} disallows params keys: {sorted(extra)} (allowed: {sorted(allowed) or 'none'})",
        )
    return _ok(params)


def _validate_params_values(verb: str, params: dict) -> ValidationResult:
    if "topic_tag" in params:
        if params["topic_tag"] not in ALLOWED_TOPIC_TAGS:
            return _fail("enum_violation", f"params.topic_tag not in set: {params['topic_tag']!r}")
    if "resource_type" in params:
        if params["resource_type"] not in ALLOWED_RESOURCE_TYPES:
            return _fail("enum_violation", f"params.resource_type not in set: {params['resource_type']!r}")
    if "amount" in params:
        amt = params["amount"]
        if isinstance(amt, bool) or not isinstance(amt, (int, float)):
            return _fail("type_mismatch", "params.amount must be number")
        if amt <= 0:
            return _fail("value_out_of_range", "params.amount must be > 0")
    return _ok(params)


def _validate_target(target: Any) -> ValidationResult:
    if not isinstance(target, dict):
        return _fail("target_type_invalid", "target must be object")

    for key in target:
        if _is_forbidden_key(key):
            return _fail("forbidden_field", f"target forbidden key: {key}")

    unknown = set(target.keys()) - ALLOWED_TARGET_FIELDS
    if unknown:
        return _fail("unknown_field", f"unknown target fields: {sorted(unknown)}")

    if "type" not in target or "id" not in target:
        return _fail("missing_field", "target requires type and id")

    ttype = target["type"]
    if ttype not in TARGET_TYPES:
        return _fail("target_type_invalid", f"target.type not in set: {ttype!r}")

    tid = target["id"]
    if ttype == "none":
        if tid is not None:
            return _fail("target_none_mismatch", "target.type=none requires id=null")
    else:
        if tid is None:
            return _fail("target_id_missing", f"target.type={ttype} requires id")
        if not isinstance(tid, str) or not tid.strip():
            return _fail("target_id_missing", "target.id must be non-empty string")

    return _ok(target)


def _validate_params(params: Any) -> ValidationResult:
    if not isinstance(params, dict):
        return _fail("type_mismatch", "params must be object")

    for key, value in params.items():
        if _is_forbidden_key(key):
            return _fail("forbidden_field", f"params forbidden key: {key}")
        if not isinstance(key, str) or not key.strip():
            return _fail("type_mismatch", f"params key must be non-empty string: {key!r}")

        if isinstance(value, (dict, list, tuple, set)):
            return _fail("params_structure", f"params[{key}] must be scalar, got {type(value).__name__}")

        if isinstance(value, str) and _has_prose(value):
            return _fail("prose_in_params", f"params[{key}] looks like prose")

        if value is not None and not isinstance(value, (str, int, float, bool)):
            return _fail("type_mismatch", f"params[{key}] must be scalar")

    return _ok(params)


def _validate_request_narrowing(target: dict, params: dict) -> ValidationResult:
    ttype = target["type"]

    if ttype == "resource":
        return _ok(target)

    if ttype == "person":
        topic = params.get("topic_tag")
        if topic not in REQUEST_ALLOWED_TOPIC_TAGS:
            return _fail(
                "request_scope_violation",
                f"verb=request with target.person requires params.topic_tag in {sorted(REQUEST_ALLOWED_TOPIC_TAGS)}",
            )
        return _ok(target)

    return _fail(
        "request_scope_violation",
        f"verb=request not allowed with target.type={ttype}",
    )
