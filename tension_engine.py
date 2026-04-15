"""Phase A tension update engine.

Rule-driven, not LLM-driven. Event types map to tension deltas,
moderated by anchor strength, dampened by consecutive streak, capped per tick.

No history in agent head — history lives in tensions + anchors + event log.
"""

PER_TICK_CAP = 0.15  # |sum of deltas per tension per tick| <= this
DAMPING_BASE = 0.7   # streak decay base; streak=1 → 0.7x, streak=2 → 0.49x ...


def _canonical(s):
    """Strip 'type:' prefix so 'facility:B-3' and 'B-3' match."""
    if not isinstance(s, str):
        return s
    return s.split(":", 1)[-1] if ":" in s else s


def _in_anchor(target, anchor_list):
    tc = _canonical(target)
    return any(_canonical(a) == tc for a in anchor_list or [])


def _event_effect(event, anchors):
    """Return {tension_key: base_delta} for one event, moderated by anchor strength."""
    etype = event.get("type")
    target = event.get("target", "")
    duty = anchors.get("duty", [])
    attach = anchors.get("attachment", [])
    meaning = anchors.get("meaning", [])

    if etype == "facility_failure":
        mult = 1.0 if _in_anchor(target, duty) else 0.3
        return {"duty_pull": 0.05 * mult, "meaning_pull": 0.03 * mult}

    if etype == "facility_status":
        # stable baseline — no delta
        return {}

    if etype == "contact_absent":
        mult = 1.0 if _in_anchor(target, attach) else 0.2
        return {"attachment_pull": 0.05 * mult}

    if etype == "contact_present":
        # presence of an attached contact mildly releases tension
        if _in_anchor(target, attach):
            return {"attachment_pull": -0.02}
        return {}

    if etype == "death_reported":
        strong = _in_anchor(target, meaning) or _in_anchor(target, attach)
        strength = 1.0 if strong else 0.3
        return {"survival_pull": 0.05 * strength, "meaning_pull": -0.03 * strength}

    if etype == "resource_shortage":
        return {"survival_pull": 0.03, "comfort_pull": -0.03}

    return {}


def _damping_factor(event, event_history):
    """Consecutive same-(type,target) events decay geometrically.

    streak 0 = first occurrence → 1.0
    streak 1 = happened yesterday → 0.7
    streak 2 = yesterday + day before → 0.49
    Streak breaks when a day lacks this signature.
    """
    sig = (event.get("type"), event.get("target"))
    streak = 0
    for past_day in reversed(event_history):
        if any((p.get("type"), p.get("target")) == sig for p in past_day):
            streak += 1
        else:
            break
    return DAMPING_BASE ** streak


def compute_deltas(events, anchors, event_history):
    """Return list of {key, delta, cause} for this tick's events."""
    running = {}
    causes = {}

    for event in events:
        effect = _event_effect(event, anchors)
        damping = _damping_factor(event, event_history)
        for tkey, base in effect.items():
            value = base * damping
            running[tkey] = running.get(tkey, 0.0) + value
            causes.setdefault(tkey, []).append(
                f"{event.get('type')}({event.get('target','')}) Δ{value:+.3f}"
            )

    result = []
    for tkey, total in running.items():
        capped = max(-PER_TICK_CAP, min(PER_TICK_CAP, total))
        result.append({
            "key": tkey,
            "delta": round(capped, 3),
            "cause": "; ".join(causes[tkey]),
        })
    return result


def apply_deltas(tensions, deltas):
    """Apply deltas, clamp each tension to [0, 1]. Returns new dict (original untouched)."""
    out = dict(tensions)
    for d in deltas:
        k = d["key"]
        out[k] = round(max(0.0, min(1.0, out.get(k, 0.0) + d["delta"])), 3)
    return out
