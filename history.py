"""
《宇宙冷漠》- 结构化事件日志
分两类：规则日志（调试用）+ 叙事候选日志（AI赋形用）
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RuleLogEntry:
    """规则日志条目 — 给程序和调试看"""
    day: int
    category: str       # "npc_action" / "zone_change" / "group" / "infra" / "migration"
    actor: str          # NPC名或区域名
    action: str         # 动作标签
    detail: str         # 具体内容token
    zone: str = ""


@dataclass
class NarrativeCandidate:
    """叙事候选条目 — 给AI赋形看"""
    day: int
    importance: float       # 0~1，越高越值得被叙述
    category: str           # "absence" / "arrival" / "breakdown" / "group_formed" / "group_dissolved" / "crisis" / "kindness" / "betrayal"
    description_token: str  # 结构化描述
    actors: list[str] = field(default_factory=list)
    zone: str = ""


class History:
    """世界事件历史记录"""

    def __init__(self):
        self.rule_log: list[RuleLogEntry] = []
        self.narrative_candidates: list[NarrativeCandidate] = []

    def log_rule(self, day: int, category: str, actor: str,
                 action: str, detail: str, zone: str = ""):
        self.rule_log.append(RuleLogEntry(
            day=day, category=category, actor=actor,
            action=action, detail=detail, zone=zone,
        ))

    def log_narrative(self, day: int, importance: float, category: str,
                      description_token: str, actors: list[str] = None,
                      zone: str = ""):
        self.narrative_candidates.append(NarrativeCandidate(
            day=day, importance=importance, category=category,
            description_token=description_token,
            actors=actors or [], zone=zone,
        ))

    def process_npc_events(self, day: int, event_tokens: list[str]):
        """从NPC事件token中提取规则日志和叙事候选"""
        for token in event_tokens:
            parts = token.split(":")
            if len(parts) < 2:
                continue

            actor = parts[0]
            action = parts[1]

            # 全部记入规则日志
            zone = parts[-1] if len(parts) > 2 else ""
            self.log_rule(
                day=day, category="npc_action",
                actor=actor, action=action,
                detail=token, zone=zone,
            )

            # 选择性提升为叙事候选
            if action == "migrated":
                old_new = parts[2] if len(parts) > 2 else ""
                self.log_narrative(
                    day=day, importance=0.4,
                    category="arrival",
                    description_token=f"migration:{token}",
                    actors=[actor],
                    zone=zone,
                )

            elif action == "shared":
                recipient = parts[3] if len(parts) > 3 else ""
                self.log_narrative(
                    day=day, importance=0.5,
                    category="kindness",
                    description_token=f"sharing:{token}",
                    actors=[actor, recipient],
                )

            elif action == "got_help":
                helper = parts[2] if len(parts) > 2 else ""
                self.log_narrative(
                    day=day, importance=0.5,
                    category="kindness",
                    description_token=f"help:{token}",
                    actors=[actor, helper],
                )

            elif action == "help_refused":
                self.log_narrative(
                    day=day, importance=0.6,
                    category="betrayal",
                    description_token=f"refused:{token}",
                    actors=[actor, parts[2] if len(parts) > 2 else ""],
                )

            elif action == "repaired":
                self.log_narrative(
                    day=day, importance=0.5,
                    category="crisis",
                    description_token=f"repair:{token}",
                    actors=[actor],
                    zone=parts[3] if len(parts) > 3 else "",
                )

            elif action == "joined_group":
                self.log_narrative(
                    day=day, importance=0.4,
                    category="group_formed",
                    description_token=f"join:{token}",
                    actors=[actor],
                )

            elif action == "left_group":
                self.log_narrative(
                    day=day, importance=0.5,
                    category="group_dissolved",
                    description_token=f"leave:{token}",
                    actors=[actor],
                )

            # 群体涌现事件
            if token.startswith("GROUP_FORMED:"):
                parts_g = token.split(":")
                group_name = parts_g[1] if len(parts_g) > 1 else ""
                zone_g = parts_g[2] if len(parts_g) > 2 else ""
                members_g = parts_g[3] if len(parts_g) > 3 else ""
                self.log_narrative(
                    day=day, importance=0.8,
                    category="group_formed",
                    description_token=token,
                    actors=members_g.split(",") if members_g else [],
                    zone=zone_g,
                )
            elif token.startswith("GROUP_DISSOLVED:"):
                parts_g = token.split(":")
                self.log_narrative(
                    day=day, importance=0.7,
                    category="group_dissolved",
                    description_token=token,
                    actors=parts_g[2].split(",") if len(parts_g) > 2 else [],
                )

    def process_world_events(self, day: int, world_log: list[str]):
        """从世界层日志中提取叙事候选"""
        for entry in world_log:
            self.log_rule(
                day=day, category="zone_change",
                actor="world", action="state_change",
                detail=entry,
            )

            # 关键世界事件提升为叙事候选
            if "停摆" in entry:
                self.log_narrative(
                    day=day, importance=0.8,
                    category="breakdown",
                    description_token=entry,
                )
            elif "食物即将耗尽" in entry:
                self.log_narrative(
                    day=day, importance=0.7,
                    category="crisis",
                    description_token=entry,
                )
            elif "寂静" in entry:
                self.log_narrative(
                    day=day, importance=0.9,
                    category="absence",
                    description_token=entry,
                )
            elif "迁移" in entry:
                self.log_narrative(
                    day=day, importance=0.3,
                    category="arrival",
                    description_token=entry,
                )

    def get_day_summary(self, day: int) -> dict:
        """获取某一天的日志摘要"""
        day_rules = [e for e in self.rule_log if e.day == day]
        day_narratives = sorted(
            [e for e in self.narrative_candidates if e.day == day],
            key=lambda e: e.importance,
            reverse=True,
        )
        return {
            "day": day,
            "rule_events": len(day_rules),
            "top_narratives": day_narratives[:5],
            "npc_actions": {
                e.actor: e.action
                for e in day_rules
                if e.category == "npc_action" and e.action != "idle"
            },
        }

    def get_events_involving(self, npc_id: str,
                              day_range: tuple[int, int] | None = None
                              ) -> list[RuleLogEntry]:
        """查询某个 NPC 参与的所有规则事件"""
        results = []
        for e in self.rule_log:
            if day_range and not (day_range[0] <= e.day <= day_range[1]):
                continue
            if e.actor == npc_id or npc_id in e.detail:
                results.append(e)
        return results

    def get_narratives_involving(self, npc_id: str,
                                 day_range: tuple[int, int] | None = None
                                 ) -> list[NarrativeCandidate]:
        """查询某个 NPC 参与的所有叙事候选"""
        results = []
        for n in self.narrative_candidates:
            if day_range and not (day_range[0] <= n.day <= day_range[1]):
                continue
            if npc_id in n.actors or npc_id in n.description_token:
                results.append(n)
        return results

    def print_day_summary(self, day: int):
        """打印某天的可读摘要"""
        summary = self.get_day_summary(day)
        print(f"\n--- Day {day} 日志 ---")
        print(f"  规则事件数: {summary['rule_events']}")

        if summary['npc_actions']:
            print("  NPC行动:")
            for actor, action in summary['npc_actions'].items():
                print(f"    {actor}: {action}")

        if summary['top_narratives']:
            print("  重要事件:")
            for nc in summary['top_narratives']:
                print(f"    [{nc.importance:.1f}] {nc.category}: {nc.description_token}")
