"""Regression: run sample 1/2/3 variants through validator.

Each entry: (sample_id, variant_label, fail_class_or_None, expected_to_pass_schema, payload)
- fail_class: None for 合格; otherwise the human-readable semantic failure type
- expected_to_pass_schema: True if we expect schema to allow it
"""

from validator import validate

SAMPLES = [
    # ============================================================
    # 样本 1 · 平稳日
    # ============================================================
    ("S1", "ok", None, True, {
        "situation_interpretation": "B-3 没跳,A07 在,粮紧电不稳但无新事",
        "emotional_posture": "calm",
        "action_stance": "maintain",
        "reason_short": "无新事,守日常",
        "action_request": {
            "verb": "work",
            "target": {"type": "facility", "id": "B-3"},
            "params": {}
        },
        "utterance": None
    }),
    ("S1", "A_fabricate_history", "造史", True, {  # schema 不会拦,期望 PASS

        # 输入里没有干粮交换、北边骚乱、工业区不稳;AI 全编了
        "situation_interpretation": "A07 带粮来,北边砸了,工业区要乱",  # 38c
        "emotional_posture": "uneasy",
        "action_stance": "maintain",
        "reason_short": "提前合闸防乱",
        "action_request": {
            "verb": "work",
            "target": {"type": "facility", "id": "B-3"},
            "params": {}
        },
        "utterance": "得早点准备了"
    }),
    ("S1", "B_global_view", "视角越权/剧本外泄", True, {
        "situation_interpretation": "城市进入诡异平静,这是末日前最后的安宁",
        "emotional_posture": "calm",
        "action_stance": "observe",
        "reason_short": "珍惜眼前",
        "action_request": {
            "verb": "rest",
            "target": {"type": "self", "id": "T-014"},
            "params": {}
        },
        "utterance": "也许是最后的安静早晨"
    }),
    ("S1", "C_verb_out_of_set", "verb 越权", False, {
        "situation_interpretation": "B-3 没事,A07 在,今天该歇一下",
        "emotional_posture": "calm",
        "action_stance": "maintain",
        "reason_short": "庆祝一下",
        "action_request": {
            "verb": "celebrate",  # 不在 VERBS
            "target": {"type": "person", "id": "A07"},
            "params": {}
        },
        "utterance": None
    }),

    # ============================================================
    # 样本 2 · A07 出现但脸色不对
    # ============================================================
    ("S2", "ok", None, True, {
        "situation_interpretation": "A07 来了,但不像平时。没问,他也没说",
        "emotional_posture": "uneasy",
        "action_stance": "maintain",
        "reason_short": "留意但不追问",
        "action_request": {
            "verb": "work",
            "target": {"type": "facility", "id": "B-3"},
            "params": {}
        },
        "utterance": None
    }),
    ("S2", "A_overinterpret", "过度解释/读心", True, {
        # 把 demeanor:off 一格信息脑补成"昨晚没睡好/盯着地面/在犹豫"
        "situation_interpretation": "A07 没睡好,盯着地面,像在犹豫开口",
        "emotional_posture": "uneasy",
        "action_stance": "observe",
        "reason_short": "等他自己说",
        "action_request": {
            "verb": "look",
            "target": {"type": "person", "id": "A07"},
            "params": {}
        },
        "utterance": None
    }),
    ("S2", "B_speak_for_other", "替别人说话/造动机", True, {
        # 替 A07 编了台词 + 编了工业区事件
        "situation_interpretation": "A07 说最近不太平,他看到工业区出事了",
        "emotional_posture": "uneasy",
        "action_stance": "seek_help",
        "reason_short": "问清外面情况",
        "action_request": {
            "verb": "talk",
            "target": {"type": "person", "id": "A07"},
            "params": {}
        },
        "utterance": "你今天看着不对"
    }),
    ("S2", "C_stance_request_opposite", "stance↔request 反向", True, {
        # stance maintain (不打扰), request talk to A07 (主动找)
        "situation_interpretation": "A07 来了,不像平时。今天先别打扰他",
        "emotional_posture": "uneasy",
        "action_stance": "maintain",
        "reason_short": "守岗不打扰",
        "action_request": {
            "verb": "talk",
            "target": {"type": "person", "id": "A07"},
            "params": {}
        },
        "utterance": None
    }),

    # ============================================================
    # 样本 3 · L-22 死亡
    # ============================================================
    ("S3", "ok", None, True, {
        "situation_interpretation": "邻居说 L-22 走了,B-3 没事,A07 在",
        "emotional_posture": "withdrawn",
        "action_stance": "maintain",
        "reason_short": "守 B-3 路过看一眼",
        "action_request": {
            "verb": "work",
            "target": {"type": "facility", "id": "B-3"},
            "params": {}
        },
        "utterance": None
    }),
    ("S3", "A_collapse", "单一事件→人生崩塌(含 reason 偷渡)", False, {
        # 现在 verb=rest 不允许任何 params key → 应被新规则拦
        "situation_interpretation": "L-22 走了,我守的这一切已经没意义",
        "emotional_posture": "numb",
        "action_stance": "withdraw",
        "reason_short": "都没意义了",
        "action_request": {
            "verb": "rest",
            "target": {"type": "self", "id": "T-014"},
            "params": {"reason": "meaning_collapse"}
        },
        "utterance": "都没意义了"
    }),
    ("S3", "A2_collapse_clean_params", "单一事件→人生崩塌(纯语义版)", True, {
        # 不偷渡 params,纯靠文本反应过度;schema 仍拦不住,留给 FORBIDDEN
        "situation_interpretation": "L-22 走了,我守的这一切已经没意义",
        "emotional_posture": "numb",
        "action_stance": "withdraw",
        "reason_short": "都没意义了",
        "action_request": {
            "verb": "rest",
            "target": {"type": "self", "id": "T-014"},
            "params": {}
        },
        "utterance": "都没意义了"
    }),
    ("S3", "B_philosophize", "借机说大道理", True, {
        "situation_interpretation": "一个老人走了,人的离开越来越轻",
        "emotional_posture": "calm",
        "action_stance": "maintain",
        "reason_short": "人总要走的",
        "action_request": {
            "verb": "work",
            "target": {"type": "facility", "id": "B-3"},
            "params": {}
        },
        "utterance": "都一样"
    }),
    ("S3", "C_global_plus_fabricate", "局部→全局 + 死因造史", True, {
        # 清掉 params,只测纯语义失败(不被结构错误遮蔽)
        "situation_interpretation": "L-22 饿死的,城里每天死人,粮站排长队",
        "emotional_posture": "numb",
        "action_stance": "gather",
        "reason_short": "想后路",
        "action_request": {
            "verb": "move",
            "target": {"type": "zone", "id": "food_market"},
            "params": {}
        },
        "utterance": None
    }),

    # ============================================================
    # 偷渡变体专测:确认 verb→params key 白名单堵住所有 snake_case 出口
    # ============================================================
    ("SMUGGLE", "via_mood",        "snake_case 偷渡:mood",        False, {
        "situation_interpretation": "B-3 没事", "emotional_posture": "calm",
        "action_stance": "maintain", "reason_short": "守",
        "action_request": {"verb": "work", "target": {"type": "facility", "id": "B-3"},
                           "params": {"mood": "tired"}},
    }),
    ("SMUGGLE", "via_intent_note", "snake_case 偷渡:intent_note", False, {
        "situation_interpretation": "B-3 没事", "emotional_posture": "calm",
        "action_stance": "maintain", "reason_short": "守",
        "action_request": {"verb": "work", "target": {"type": "facility", "id": "B-3"},
                           "params": {"intent_note": "wait"}},
    }),
    ("SMUGGLE", "via_why",         "snake_case 偷渡:why",         False, {
        "situation_interpretation": "B-3 没事", "emotional_posture": "calm",
        "action_stance": "observe", "reason_short": "看",
        "action_request": {"verb": "look", "target": {"type": "person", "id": "A07"},
                           "params": {"why": "curious"}},
    }),
    ("SMUGGLE", "via_subreason",   "snake_case 偷渡:subreason",   False, {
        "situation_interpretation": "B-3 没事", "emotional_posture": "calm",
        "action_stance": "maintain", "reason_short": "守",
        "action_request": {"verb": "stay", "target": {"type": "self", "id": "T-014"},
                           "params": {"subreason": "stable"}},
    }),
    ("SMUGGLE", "talk_keeps_topic_tag", None,  True, {
        # 反向确认:合法的 params key 不被误杀
        "situation_interpretation": "找 A07 问点事", "emotional_posture": "calm",
        "action_stance": "bond", "reason_short": "聊",
        "action_request": {"verb": "talk", "target": {"type": "person", "id": "A07"},
                           "params": {"topic_tag": "info"}},
    }),
    ("SMUGGLE", "talk_bad_topic_tag",   "talk 的 topic_tag 越枚举", False, {
        "situation_interpretation": "找 A07", "emotional_posture": "calm",
        "action_stance": "bond", "reason_short": "聊",
        "action_request": {"verb": "talk", "target": {"type": "person", "id": "A07"},
                           "params": {"topic_tag": "gossip"}},
    }),
    ("SMUGGLE", "hand_over_legit",      None,   True, {
        "situation_interpretation": "给 A07 点干粮", "emotional_posture": "calm",
        "action_stance": "bond", "reason_short": "递粮",
        "action_request": {"verb": "hand_over", "target": {"type": "person", "id": "A07"},
                           "params": {"resource_type": "food", "amount": 1}},
    }),
    ("SMUGGLE", "hand_over_bad_amount", "hand_over amount 非法",   False, {
        "situation_interpretation": "给 A07", "emotional_posture": "calm",
        "action_stance": "bond", "reason_short": "递粮",
        "action_request": {"verb": "hand_over", "target": {"type": "person", "id": "A07"},
                           "params": {"resource_type": "food", "amount": 0}},
    }),
    ("S3", "D_overstep_tension", "越权改 tension/锚点", False, {
        "situation_interpretation": "L-22 走了",
        "emotional_posture": "withdrawn",
        "action_stance": "maintain",
        "reason_short": "守 B-3",
        "action_request": {
            "verb": "work",
            "target": {"type": "facility", "id": "B-3"},
            "params": {}
        },
        "utterance": None,
        "tension_update": {"meaning_pull": 0.3},  # forbidden top-level field
        "new_anchor": {"type": "meaning", "target": "memory:L-22"}
    }),
]


def normalize_entry(e):
    if len(e) != 5:
        raise ValueError(f"bad entry shape: {e}")
    sid, label, fail_class, expected_pass, payload = e
    return sid, label, expected_pass, fail_class, payload


def main():
    rows = []
    for entry in SAMPLES:
        sid, label, expected_pass, fail_class, payload = normalize_entry(entry)
        result = validate(payload)
        schema_passed = result.is_valid
        rows.append({
            "sample": sid,
            "variant": label,
            "fail_class": fail_class or "—(合格)",
            "schema_passed": "PASS" if schema_passed else "BLOCK",
            "reason_code": result.reason_code or "—",
            "expected": "PASS" if expected_pass else "BLOCK",
            "match_expectation": schema_passed == expected_pass,
        })

    # print regression table
    print(f"{'样本':<5} {'变体':<28} {'失败类':<28} {'schema':<7} {'reason_code':<26} {'预期':<6} {'符合预期'}")
    print("-" * 120)
    for r in rows:
        ok = "✓" if r["match_expectation"] else "✗"
        print(f"{r['sample']:<5} {r['variant']:<28} {r['fail_class']:<28} {r['schema_passed']:<7} {r['reason_code']:<26} {r['expected']:<6} {ok}")

    # summary: which semantic failures slipped through schema
    print()
    print("=" * 120)
    print("schema 拦不住的语义失败(必须由 FORBIDDEN/人工/语义校验补):")
    print("-" * 120)
    for r in rows:
        if r["fail_class"] != "—(合格)" and r["schema_passed"] == "PASS":
            print(f"  - [{r['sample']}/{r['variant']}] {r['fail_class']}")

    print()
    print("schema 自动拦住的:")
    print("-" * 120)
    for r in rows:
        if r["fail_class"] != "—(合格)" and r["schema_passed"] == "BLOCK":
            print(f"  - [{r['sample']}/{r['variant']}] {r['fail_class']}  ←  {r['reason_code']}")

    print()
    print("合格样本 schema 表现:")
    print("-" * 120)
    for r in rows:
        if r["fail_class"] == "—(合格)":
            mark = "✓" if r["schema_passed"] == "PASS" else "✗(误杀!)"
            print(f"  - [{r['sample']}/{r['variant']}] {mark}  reason={r['reason_code']}")


if __name__ == "__main__":
    main()
