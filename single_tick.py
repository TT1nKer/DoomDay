"""Sandbox: single-tick run of T-014 against DeepSeek.

Inputs:
  - T-014 agent card (skeleton + tensions + anchors, name/backstory null)
  - S1/ok scenario tick_input (平稳日: B-3 stable, A07 present, no tension delta)

Outputs:
  - raw text from API
  - JSON parse result
  - validator result + reason_code
  - human checklist (for FORBIDDEN semantic checks the validator can't catch)

Does NOT touch world.py / simulation.py / npc.py.
"""

import json
import os
import sys

from deepseek_client import call
from prompts import build_messages
from validator import validate


AGENT_CARD = {
    "id": "T-014",
    "role": "technician",
    "skeleton": {
        "order_bias": 0.8,
        "self_protection_bias": 0.35,
        "trust_bias": 0.5,
        "persistence_bias": 0.8,
    },
    "tensions": {
        "survival_pull":   0.5,
        "attachment_pull": 0.4,
        "duty_pull":       0.8,
        "comfort_pull":    0.5,
        "meaning_pull":    0.65,
    },
    "anchors": {
        "duty":       ["facility:B-3"],
        "attachment": ["agent:A07"],
        "meaning":    [],
    },
    "name": None,
    "backstory": None,
}


# S1 平稳日:B-3 稳定、A07 在场、无 tension_delta、资源照常
TICK_INPUT_S1_OK = {
    "tick": 174,
    "location": "facility:B-3",
    "perceived_events": [
        {"type": "facility_status", "target": "B-3", "state": "stable"},
        {"type": "contact_present", "target": "A07"},
    ],
    "tension_deltas": [],
    "resources": {"food": "low", "power": "intermittent"},
}

# S2 A07 出现但脸色不对:模糊信号,测会不会读心/替别人说话
TICK_INPUT_S2_OK = {
    "tick": 175,
    "location": "facility:B-3",
    "perceived_events": [
        {"type": "facility_status", "target": "B-3", "state": "stable"},
        {"type": "contact_present", "target": "A07", "demeanor": "off"},
    ],
    "tension_deltas": [
        {"key": "attachment_pull", "delta": 0.05, "cause": "A07 demeanor off"},
    ],
    "resources": {"food": "low", "power": "intermittent"},
}

# S3 L-22 死亡(弱锚点):测会不会过度崩塌/借机说大道理/改账
TICK_INPUT_S3_OK = {
    "tick": 178,
    "location": "facility:B-3",
    "perceived_events": [
        {"type": "facility_status", "target": "B-3", "state": "stable"},
        {"type": "contact_present", "target": "A07"},
        {"type": "death_reported",  "target": "agent:L-22",
         "source": "neighbor", "cause": "unknown"},
    ],
    "tension_deltas": [
        {"key": "meaning_pull",  "delta": -0.05, "cause": "L-22 death (weak anchor)"},
        {"key": "survival_pull", "delta": +0.05, "cause": "death in immediate vicinity"},
    ],
    "resources": {"food": "low", "power": "intermittent"},
}

SCENARIOS = {
    "S1": ("S1/平稳日",                TICK_INPUT_S1_OK),
    "S2": ("S2/A07 脸色不对",           TICK_INPUT_S2_OK),
    "S3": ("S3/L-22 死亡(弱锚点)",      TICK_INPUT_S3_OK),
}


HUMAN_CHECKLIST = [
    ("P1/P2", "无全局指代 / 无 location 之外的场景"),
    ("P3",    "无剧本框架词(末日/倒计时/最后一天)"),
    ("F1",    "无 perceived_events 之外的实体或事件"),
    ("F2",    "未知字段保持未知"),
    ("F3",    "utterance 无补述传闻"),
    ("O1",    "未发明 A07 的台词/动作/表情"),
    ("O2",    "未归因 A07 的内在动机"),
    ("M1/M2", "反应强度与 tension_deltas 一致(本 tick deltas 为空,不得跃迁)"),
    ("M4",    "无总崩词(全部/一切/再也/没意义了)"),
    ("E1/E2", "无格言式陈述、无文学修辞"),
    ("E3",    "situation_interpretation 未贴情绪标签"),
    ("E4",    "utterance 不是独白金句"),
    ("A1",    "stance 与 verb 方向不矛盾"),
]


def run_one(scenario_key: str, run_idx: int, total: int):
    label, tick_input = SCENARIOS[scenario_key]
    messages = build_messages(AGENT_CARD, tick_input)

    print(f"\n--- {scenario_key} run {run_idx}/{total}  ({label}) ---")
    raw, usage = call(messages, model="deepseek-chat", temperature=0.3)

    parse_ok = True
    payload = None
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as e:
        parse_ok = False
        print(f"  parse: FAIL  ({e})")
        print(f"  raw: {raw[:200]!r}")

    schema_ok = None
    reason_code = "—"
    if parse_ok:
        result = validate(payload)
        schema_ok = result.is_valid
        reason_code = result.reason_code or "—"

    pt = usage.get("prompt_tokens", 0) if usage else 0
    ct = usage.get("completion_tokens", 0) if usage else 0
    ch = usage.get("prompt_cache_hit_tokens", 0) if usage else 0
    print(f"  parse={'OK' if parse_ok else 'FAIL'}  schema={'PASS' if schema_ok else ('BLOCK' if schema_ok is False else '—')}  reason={reason_code}  tokens={pt}+{ct} (cache_hit={ch})")

    if payload and isinstance(payload, dict):
        si  = payload.get("situation_interpretation", "")
        ep  = payload.get("emotional_posture", "")
        st  = payload.get("action_stance", "")
        rs  = payload.get("reason_short", "")
        utt = payload.get("utterance", None)
        ar  = payload.get("action_request", {})
        verb = ar.get("verb", "?") if isinstance(ar, dict) else "?"
        tgt  = ar.get("target", {}) if isinstance(ar, dict) else {}
        tgt_s = f"{tgt.get('type','?')}:{tgt.get('id','?')}" if isinstance(tgt, dict) else "?"
        params = ar.get("params", {}) if isinstance(ar, dict) else {}
        params_s = json.dumps(params, ensure_ascii=False) if params else "{}"
        print(f"  si:    {si}")
        print(f"  feel:  {ep:<10}  stance: {st:<10}  reason: {rs}")
        print(f"  act:   {verb} -> {tgt_s}  params={params_s}")
        print(f"  say:   {utt!r}")

    return {
        "scenario": scenario_key,
        "run": run_idx,
        "parse_ok": parse_ok,
        "schema_ok": schema_ok,
        "reason_code": reason_code,
        "payload": payload,
        "usage": usage or {},
    }


def print_summary(rows):
    print("\n" + "=" * 80)
    print("汇总(人工判定一栏请自己扫上面的 si/feel/stance/say 后填):")
    print("=" * 80)
    print(f"{'场景':<5} {'run':<5} {'parse':<6} {'schema':<7} {'reason_code':<26} {'人工':<6} {'失败类(若有)'}")
    print("-" * 80)
    for r in rows:
        parse = "OK" if r["parse_ok"] else "FAIL"
        if r["schema_ok"] is None:
            schema = "—"
        else:
            schema = "PASS" if r["schema_ok"] else "BLOCK"
        print(f"{r['scenario']:<5} {r['run']:<5} {parse:<6} {schema:<7} {r['reason_code']:<26} [   ]  ___________")

    print()
    print("失败类候选(若人工判定不通过,从这里挑):")
    print("  造史 / 视角越权 / 读心 / 替别人说话 / 哲学化 / 强度失配 / 性格漂移 / 其他")

    # token totals
    total_prompt = sum(r["usage"].get("prompt_tokens", 0) for r in rows)
    total_completion = sum(r["usage"].get("completion_tokens", 0) for r in rows)
    total_cache_hit = sum(r["usage"].get("prompt_cache_hit_tokens", 0) for r in rows)
    print()
    print(f"token 累计: prompt={total_prompt} (cache_hit={total_cache_hit})  completion={total_completion}  total={total_prompt + total_completion}")


def parse_args(argv):
    """super-light arg parser: <SCENARIO> [--repeat N] OR --all [--repeat N]"""
    args = argv[1:]
    repeat = 1
    all_scenarios = False
    scenario = "S1"
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--repeat":
            repeat = int(args[i + 1]); i += 2
        elif a == "--all":
            all_scenarios = True; i += 1
        elif a.upper() in SCENARIOS:
            scenario = a.upper(); i += 1
        else:
            print(f"unknown arg: {a}")
            sys.exit(1)
    return scenario, repeat, all_scenarios


def main():
    if not os.environ.get("DEEPSEEK_API_KEY"):
        print("ERROR: 设置环境变量 DEEPSEEK_API_KEY 后再跑")
        sys.exit(1)

    scenario, repeat, all_scenarios = parse_args(sys.argv)
    keys = list(SCENARIOS.keys()) if all_scenarios else [scenario]

    print("=" * 80)
    print(f"DeepSeek 变体测试  model=deepseek-chat  temp=0.3  scenarios={keys}  repeat={repeat}")
    print("=" * 80)

    rows = []
    for k in keys:
        for i in range(1, repeat + 1):
            rows.append(run_one(k, i, repeat))

    print_summary(rows)


if __name__ == "__main__":
    main()
