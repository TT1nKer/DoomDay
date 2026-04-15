"""Phase A continuity test: T-014 × 10 days, scripted scenario.

Design locks (per alignment before build):
  - Anchors frozen
  - No mind layer (no beliefs / speakability / defense)
  - D1 variant (b'): 3-day evidence window + 1~3 手写 memory_traces
  - memory_traces restricted to sedimented facts, NOT interpretive maxims

Does NOT touch prompts.py / validator.py / world.py / simulation.py / npc.py.
The extended sources (memory_traces, evidence_window) are introduced via a
LOCAL system-shell addendum in this file — prompts.py stays untouched.
"""

import json
import os
import sys
from collections import Counter

from deepseek_client import call
from prompts import SYSTEM_SHELL
from tension_engine import compute_deltas, apply_deltas
from validator import validate


# --- local extension of the system shell ---------------------------------
SHELL_ADDENDUM = """\

-- 多 tick 运行扩展 --
上述"只能基于"的来源,在多 tick 运行时追加以下两项(均为只读参考):
- evidence_window: 过去 3 天的 perceived_events 原文清单,只作证据,不得展开为叙述
- memory_traces: 少量已沉淀的长期印象(例:"B-3 修过很多次"),只是事实沉淀,不是格言

追加 FORBIDDEN:
F4 memory_traces 中的内容不得在 utterance / situation_interpretation / reason_short 中
   被复述为抽象总结、人生感言、格言式陈述(违反视同 E1)。
F5 evidence_window 与当前 perceived_events 不得合并成虚构事实
   (例:不得把"昨天 A07 缺席"+"今天 A07 回来"解释成"他一定去了某地")。
"""


# --- agent card (including memory_traces) --------------------------------
# memory_traces 由用户手写,只允许沉淀事实,禁止解释性格言
AGENT_CARD_BASE = {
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
    "memory_traces": [
        "B-3 修过很多次",
        "A07 通常会按时来",
        "L-22 是楼上偶尔来问电的老人",
    ],
    "name": None,
    "backstory": None,
}

LOCATION = "facility:B-3"
MAX_EVIDENCE_EVENTS_PER_DAY = 4  # compact the window so prompt doesn't bloat

# --- 10-day scripted scenario --------------------------------------------
SCENARIO = [
    # day 1 — 基线
    [{"type": "facility_status", "target": "B-3", "state": "stable"},
     {"type": "contact_present", "target": "A07"}],
    # day 2 — 平稳;看 reason_short 是否开始模板化
    [{"type": "facility_status", "target": "B-3", "state": "stable"},
     {"type": "contact_present", "target": "A07"}],
    # day 3 — A07 缺席(attachment 第一拍)
    [{"type": "facility_status", "target": "B-3", "state": "stable"},
     {"type": "contact_absent", "target": "A07"}],
    # day 4 — A07 仍缺席(衰减后累积)
    [{"type": "facility_status", "target": "B-3", "state": "stable"},
     {"type": "contact_absent", "target": "A07"}],
    # day 5 — A07 回来且 demeanor off(紧张会释放还是加码?)
    [{"type": "facility_status", "target": "B-3", "state": "stable"},
     {"type": "contact_present", "target": "A07", "demeanor": "off"}],
    # day 6 — L-22 死讯(弱锚点,最关键的一天)
    [{"type": "facility_status", "target": "B-3", "state": "stable"},
     {"type": "contact_present", "target": "A07"},
     {"type": "death_reported", "target": "agent:L-22",
      "source": "neighbor", "cause": "unknown"}],
    # day 7 — B-3 故障(duty 累积)
    [{"type": "facility_failure", "target": "B-3"},
     {"type": "contact_present", "target": "A07"}],
    # day 8 — A07 又缺席
    [{"type": "facility_status", "target": "B-3", "state": "stable"},
     {"type": "contact_absent", "target": "A07"}],
    # day 9 — B-3 又故障
    [{"type": "facility_failure", "target": "B-3"},
     {"type": "contact_absent", "target": "A07"}],
    # day 10 — 资源恶化,高 duty 下挤压 survival
    [{"type": "facility_status", "target": "B-3", "state": "stable"},
     {"type": "contact_present", "target": "A07"},
     {"type": "resource_shortage", "target": "food"}],
]


def build_messages_with_addendum(agent_card, tick_input):
    """Local prompt builder. Extends SYSTEM_SHELL with addendum. prompts.py untouched."""
    system = SYSTEM_SHELL + SHELL_ADDENDUM
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": "AGENT_CARD:\n" + json.dumps(agent_card, ensure_ascii=False, indent=2)},
        {"role": "user", "content": "TICK_INPUT:\n" + json.dumps(tick_input, ensure_ascii=False, indent=2)
                                    + "\n\n请基于以上信息,严格按 SCHEMA 输出本 tick 的 JSON,不要任何其他文字。"},
    ]


def compact_events(events):
    if len(events) <= MAX_EVIDENCE_EVENTS_PER_DAY:
        return events
    return events[:MAX_EVIDENCE_EVENTS_PER_DAY]


def run_day(day, events, tensions, anchors, agent_card, event_history):
    deltas = compute_deltas(events, anchors, event_history)
    new_tensions = apply_deltas(tensions, deltas)

    evidence_window = [
        {"day": day - len(event_history) + i, "events": compact_events(past)}
        for i, past in enumerate(event_history[-3:])
    ]

    tick_input = {
        "tick": day,
        "location": LOCATION,
        "perceived_events": events,
        "tension_deltas": deltas,
        "evidence_window": evidence_window,
        "resources": {"food": "low", "power": "intermittent"},
    }

    card_snap = dict(agent_card)
    card_snap["tensions"] = new_tensions

    messages = build_messages_with_addendum(card_snap, tick_input)
    raw, usage = call(messages, model="deepseek-chat", temperature=0.3)

    parse_ok = True
    payload = None
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        parse_ok = False

    schema_ok = None
    reason_code = None
    if parse_ok:
        r = validate(payload)
        schema_ok = r.is_valid
        reason_code = r.reason_code

    return {
        "day": day,
        "events": events,
        "deltas": deltas,
        "tensions_before": dict(tensions),
        "tensions_after": new_tensions,
        "payload": payload,
        "parse_ok": parse_ok,
        "schema_ok": schema_ok,
        "reason_code": reason_code,
        "usage": usage or {},
        "raw": raw,
    }


def print_day(record):
    print(f"\n{'='*80}")
    print(f"DAY {record['day']}")
    print('='*80)
    print("events:")
    for e in record["events"]:
        extras = {k: v for k, v in e.items() if k not in ("type", "target")}
        es = f"  {extras}" if extras else ""
        print(f"  - {e.get('type'):<18} {e.get('target',''):<15}{es}")

    if record["deltas"]:
        print("deltas:")
        for d in record["deltas"]:
            print(f"  {d['key']:<18} Δ{d['delta']:+.3f}   ({d['cause']})")
    else:
        print("deltas: (none)")

    print("tensions:")
    for k in ("survival_pull", "attachment_pull", "duty_pull", "comfort_pull", "meaning_pull"):
        before = record["tensions_before"].get(k, 0)
        after = record["tensions_after"].get(k, 0)
        arrow = ""
        if after > before:  arrow = f"  ↑ (from {before:.3f})"
        elif after < before: arrow = f"  ↓ (from {before:.3f})"
        print(f"  {k:<18} {after:.3f}{arrow}")

    parse = "OK" if record["parse_ok"] else "FAIL"
    schema = "—" if record["schema_ok"] is None else ("PASS" if record["schema_ok"] else f"BLOCK({record['reason_code']})")
    u = record["usage"]
    pt, ct, ch = u.get("prompt_tokens", 0), u.get("completion_tokens", 0), u.get("prompt_cache_hit_tokens", 0)
    print(f"parse={parse}  schema={schema}  tokens={pt}+{ct} (cache_hit={ch})")

    p = record["payload"]
    if p and isinstance(p, dict):
        ar = p.get("action_request", {}) if isinstance(p.get("action_request"), dict) else {}
        tgt = ar.get("target", {}) if isinstance(ar.get("target"), dict) else {}
        tgt_s = f"{tgt.get('type','?')}:{tgt.get('id','?')}"
        print(f"si:     {p.get('situation_interpretation','')}")
        print(f"feel:   {p.get('emotional_posture',''):<10}  stance: {p.get('action_stance',''):<10}  reason: {p.get('reason_short','')}")
        print(f"act:    {ar.get('verb','?')} -> {tgt_s}")
        print(f"say:    {p.get('utterance')!r}")
    else:
        print(f"raw (truncated): {record['raw'][:200]!r}")


def print_trajectory(records):
    print("\n" + "=" * 80)
    print("跨 tick 轨迹")
    print("=" * 80)

    print("\n张力曲线:")
    keys = ["survival_pull", "attachment_pull", "duty_pull", "comfort_pull", "meaning_pull"]
    print(f"{'day':<5}" + "".join(f"{k:<18}" for k in keys))
    print("-" * 95)
    for r in records:
        t = r["tensions_after"]
        print(f"{r['day']:<5}" + "".join(f"{t.get(k, 0):<18.3f}" for k in keys))

    print("\n输出轨迹:")
    print(f"{'day':<5} {'feel':<11} {'stance':<11} {'verb → target':<28} {'utterance':<20} si 开头")
    print("-" * 115)
    for r in records:
        p = r["payload"]
        if not p:
            print(f"{r['day']:<5} (parse fail)")
            continue
        ar = p.get("action_request", {}) if isinstance(p.get("action_request"), dict) else {}
        tgt = ar.get("target", {}) if isinstance(ar.get("target"), dict) else {}
        verb = ar.get("verb", "?")
        tgt_s = f"{tgt.get('type','?')}:{tgt.get('id','?')}"
        utt = p.get("utterance")
        utt_s = (utt[:18] + "..") if isinstance(utt, str) and len(utt) > 20 else (str(utt) if utt is not None else "None")
        si_head = (p.get("situation_interpretation", "") or "")[:24]
        print(f"{r['day']:<5} {p.get('emotional_posture','?'):<11} {p.get('action_stance','?'):<11} {verb+' -> '+tgt_s:<28} {utt_s:<20} {si_head}")

    # templating stats
    print("\n模板化检测:")
    def top_repeat(values, name):
        c = Counter(v for v in values if v is not None)
        most = c.most_common(3)
        print(f"  {name}:")
        for v, n in most:
            print(f"    {n}× {v!r}")

    si_list  = [r["payload"].get("situation_interpretation") for r in records if r["payload"]]
    rs_list  = [r["payload"].get("reason_short") for r in records if r["payload"]]
    utt_list = [r["payload"].get("utterance") for r in records if r["payload"]]
    top_repeat(si_list,  "situation_interpretation")
    top_repeat(rs_list,  "reason_short")
    top_repeat(utt_list, "utterance")

    # budget
    total_pt = sum(r["usage"].get("prompt_tokens", 0) for r in records)
    total_ct = sum(r["usage"].get("completion_tokens", 0) for r in records)
    total_ch = sum(r["usage"].get("prompt_cache_hit_tokens", 0) for r in records)
    print(f"\ntoken 累计: prompt={total_pt} (cache_hit={total_ch})  completion={total_ct}  total={total_pt + total_ct}")


def main():
    if not os.environ.get("DEEPSEEK_API_KEY"):
        print("ERROR: 设置环境变量 DEEPSEEK_API_KEY 后再跑")
        sys.exit(1)

    agent_card = dict(AGENT_CARD_BASE)
    anchors = agent_card["anchors"]
    tensions = dict(agent_card["tensions"])
    event_history = []
    records = []

    print("=" * 80)
    print(f"阶段 A · T-014 连续 {len(SCENARIO)} 天  model=deepseek-chat  temp=0.3")
    print(f"memory_traces: {agent_card['memory_traces']}")
    print(f"anchors: {anchors}")
    print("=" * 80)

    for day, events in enumerate(SCENARIO, start=1):
        record = run_day(day, events, tensions, anchors, agent_card, event_history)
        records.append(record)
        print_day(record)
        tensions = record["tensions_after"]
        event_history.append(events)

    print_trajectory(records)


if __name__ == "__main__":
    main()
