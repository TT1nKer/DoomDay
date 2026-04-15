"""
《宇宙冷漠》- 玩家系统
玩家是一个由人控制的agent，和NPC共享同一个世界。
5个动作：移动、观察、交谈、搬运、维护。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import config as C
from models import World, Zone, ResourceType
from npc import NPC, ContactRecord


@dataclass
class Player:
    zone: str = "城中区"
    resources_held: float = 5.0
    known_info: list[str] = field(default_factory=lambda: ["official_hermes_87pct"])
    fatigue: float = 0.0       # 0~100
    contacts: dict[str, ContactRecord] = field(default_factory=dict)
    _observed_today: set[str] = field(default_factory=set)  # 防止 look 刷 attention

    @property
    def action_points(self) -> int:
        """每天可用行动点：疲劳高了少一个"""
        if self.fatigue > 70:
            return 1
        if self.fatigue > 40:
            return 2
        return 3

    def rest_overnight(self):
        """过夜恢复疲劳"""
        self.fatigue = max(0, self.fatigue - 30)
        self._observed_today = set()  # 重置每日观察记录

    # --------------------------------------------------------
    # 动作
    # --------------------------------------------------------

    def do_move(self, target_zone: str, world: World, npcs: list[NPC] = None) -> str:
        """移动到相邻区域"""
        zone = world.zones[self.zone]
        if target_zone not in zone.neighbors:
            return f"无法到达{target_zone}，不相邻"
        old = self.zone
        self.zone = target_zone
        self.fatigue += 15

        # 主动 move 到某个高 attention contact 所在 zone → +2
        # 只对 attention >= 10 的 contact 生效，避免泛滥
        if npcs:
            for n in npcs:
                if (n.zone == target_zone and n.name in self.contacts
                        and self.contacts[n.name].attention_score >= 10):
                    self.contacts[n.name].attention_score += 2.0
                    break  # 一次 move 最多触发一个

        return f"从{old}移动到{target_zone}"

    def do_observe(self, world: World, npcs: list[NPC]) -> str:
        """观察当前区域"""
        zone = world.zones[self.zone]
        here = [n for n in npcs if n.zone == self.zone]

        # 资源状况 — 现象而非数值
        food_days = zone.resources.food / max(zone.population * C.FOOD_CONSUME_PER_CAPITA, 1)
        if food_days < 3:
            food = "几乎见底"
        elif food_days < 7:
            food = "明显不够"
        elif food_days < 14:
            food = "勉强够用"
        else:
            food = "暂时充足"

        # 氛围
        if zone.panic < 25:
            mood = "还算平静"
        elif zone.panic < 50:
            mood = "有些不安"
        elif zone.panic < 75:
            mood = "明显焦虑"
        else:
            mood = "接近失控"

        # 设施
        infra = zone.infra
        infra_lines = []
        for name, val in [("电站", infra.power_station), ("通信塔", infra.comm_tower),
                          ("配给站", infra.supply_depot), ("交通", infra.transit_node)]:
            if val < 30:
                infra_lines.append(f"{name}:快停了")
            elif val < 60:
                infra_lines.append(f"{name}:在恶化")
            else:
                infra_lines.append(f"{name}:还行")

        # agent一览 — LOD 分级显示
        here_names = {n.name for n in here}
        agent_lines = []
        for n in here:
            lod = self.get_lod(n.name)
            grp = n.group_id or "独自"
            fear_desc = "镇定" if n.fear < 30 else "紧张" if n.fear < 60 else "恐惧"
            rel = ""
            if n.name in self.contacts:
                c = self.contacts[n.name]
                if c.trust > 0.3:
                    rel = " [熟]"
                elif c.trust < -0.2:
                    rel = " [疏]"
                # 被动 attention：每天每人最多 +0.5，防刷
                if n.name not in self._observed_today:
                    c.attention_score += 0.5
                    self._observed_today.add(n.name)

            # LOD-1+：显示资源状况
            extra = ""
            if lod >= 1:
                if n.resources_held < 3:
                    extra += " 看起来缺东西"
                elif n.resources_held > 15:
                    extra += " 手里有不少东西"

            agent_lines.append(f"  {n.name} ({n.role}) {fear_desc} {grp}{rel}{extra}")

        # 缺席感：LOD-1+ 的 contact 不在当前 zone 时提示
        absence_lines = []
        for name, contact in self.contacts.items():
            if self.get_lod(name) >= 1 and name not in here_names:
                contact.update_absence(world.day)
                if contact.absence_salience > 0.3:
                    days_gone = world.day - contact.last_seen_day
                    absence_lines.append(f"  {name} 已经 {days_gone} 天没见到了")
                    # 缺席后关注 +2
                    if name not in self._observed_today:
                        contact.attention_score += 2.0
                        self._observed_today.add(name)

        self.fatigue += 5
        lines = [
            f"--- {self.zone} ---",
            f"食物: {food}  氛围: {mood}",
            f"设施: {' | '.join(infra_lines)}",
            f"背景人口: ~{zone.population:.0f}",
            f"可见的人 ({len(here)}):",
        ] + agent_lines

        if absence_lines:
            lines.append("不在这里的人:")
            lines.extend(absence_lines)

        return "\n".join(lines)

    def do_talk(self, target_name: str, npcs: list[NPC], world: World) -> str:
        """和某个agent交谈"""
        target = None
        for n in npcs:
            if n.name == target_name and n.zone == self.zone:
                target = n
                break
        if not target:
            return f"{target_name}不在这里"

        lod = self.get_lod(target_name)
        lines = []

        # LOD-1+：重复接触感知
        if lod >= 1 and target_name in self.contacts:
            c = self.contacts[target_name]
            if c.interaction_count >= 2:
                days_since = world.day - c.last_seen_day
                if days_since == 0:
                    lines.append(f"你今天已经和{target_name}说过话了")
                elif days_since <= 2:
                    lines.append(f"你前不久才见过{target_name}")
                else:
                    lines.append(f"你已经{days_since}天没见过{target_name}了")

        # 交换信息
        new_for_me = [i for i in target.known_info if i not in self.known_info]
        new_for_them = [i for i in self.known_info if i not in target.known_info]

        if new_for_me:
            info = new_for_me[0]  # 一次只交换一条
            self.known_info.append(info)
            lines.append(f"你从{target_name}那里听说了: {info}")

        if new_for_them:
            info = new_for_them[0]
            target.known_info.append(info)
            lines.append(f"你告诉了{target_name}: {info}")

        if not new_for_me and not new_for_them:
            lines.append(f"你和{target_name}没有新的消息可交换")

        # 了解对方状态（主观描述）
        if target.fear > 60:
            lines.append(f"{target_name}看起来很紧张，声音有些发抖")
        elif target.fear > 30:
            lines.append(f"{target_name}表面平静但眼神有些躲闪")
        else:
            lines.append(f"{target_name}看起来还算镇定")

        if target.resources_held < 3:
            lines.append(f"{target_name}似乎很缺物资")
        elif target.resources_held > 20:
            lines.append(f"{target_name}手里有不少东西")

        if target.group_id:
            group_members = sum(1 for n in npcs if n.group_id == target.group_id)
            lines.append(f"{target_name}属于一个{group_members}人的群体")

        # LOD-1+：对方最近在做什么
        if lod >= 1 and target.last_action:
            _ACTION_DESC = {
                "REPAIR": "一直在修东西",
                "MIGRATE": "刚从别的地方过来",
                "HOARD": "在忙着囤东西",
                "SHARE": "刚把东西分给了别人",
                "SEEK_HELP": "看起来在找人帮忙",
                "SPREAD_INFO": "在跟人说些什么",
                "JOIN_GROUP": "刚加入了一伙人",
                "LEAVE_GROUP": "刚离开了自己的群体",
            }
            action_name = target.last_action.name if target.last_action else None
            desc = _ACTION_DESC.get(action_name)
            if desc:
                lines.append(f"{target_name}最近{desc}")

        # 更新关系
        self._update_contact(target_name, world.day, "talked")
        target._update_contact("player", world.day, "talked_by_player")

        self.fatigue += 5
        return "\n".join(lines)

    def do_carry(self, amount: float, world: World) -> str:
        """从当前区域拿资源带在身上（或放下）"""
        zone = world.zones[self.zone]

        if amount > 0:
            # 拿
            actual = min(amount, zone.resources.food * 0.05, 5.0)
            if actual < 0.1:
                return "这里几乎没有可拿的食物了"
            zone.resources.consume(ResourceType.FOOD, actual)
            self.resources_held += actual
            self.fatigue += 10
            return f"拿了{actual:.1f}单位食物 (身上现有{self.resources_held:.1f})"
        elif amount < 0:
            # 放下
            drop = min(-amount, self.resources_held)
            if drop < 0.1:
                return "你身上没什么可放下的"
            self.resources_held -= drop
            zone.resources.food += drop
            return f"放下了{drop:.1f}单位食物给{self.zone}"
        return "什么都没做"

    def do_repair(self, world: World) -> str:
        """维护当前区域最差的设施"""
        zone = world.zones[self.zone]
        infra = zone.infra

        worst_name, worst_val = min(
            [("power_station", infra.power_station),
             ("comm_tower", infra.comm_tower),
             ("supply_depot", infra.supply_depot),
             ("transit_node", infra.transit_node)],
            key=lambda x: x[1]
        )

        repair_amount = 5.0
        new_val = min(100, getattr(infra, worst_name) + repair_amount)
        setattr(infra, worst_name, new_val)

        display_names = {
            "power_station": "电站",
            "comm_tower": "通信塔",
            "supply_depot": "配给站",
            "transit_node": "交通设施",
        }
        self.fatigue += 20
        return f"修了{display_names[worst_name]}（{worst_val:.0f}→{new_val:.0f}）"

    def do_give(self, target_name: str, amount: float, npcs: list[NPC], world: World) -> str:
        """给某个agent资源"""
        target = None
        for n in npcs:
            if n.name == target_name and n.zone == self.zone:
                target = n
                break
        if not target:
            return f"{target_name}不在这里"

        actual = min(amount, self.resources_held)
        if actual < 0.1:
            return "你身上没什么可给的"

        self.resources_held -= actual
        target.resources_held += actual
        self._update_contact(target_name, world.day, "gave")
        target._update_contact("player", world.day, "received_from_player")

        return f"给了{target_name} {actual:.1f}单位物资"

    def _update_contact(self, name: str, day: int, action: str):
        # attention_score 增量：不同行为权重不同
        _ATTENTION_DELTAS = {
            "talked": 2.0,
            "gave": 3.0,
        }
        attn_delta = _ATTENTION_DELTAS.get(action, 0.0)

        if name in self.contacts:
            c = self.contacts[name]
            c.interaction_count += 1
            c.last_seen_day = day
            c.last_action = action
            c.attention_score += attn_delta
            if action in ("talked", "gave"):
                c.trust = min(1.0, c.trust + 0.1)
        else:
            if len(self.contacts) >= 10:
                weakest = min(self.contacts.values(), key=lambda c: c.interaction_count)
                del self.contacts[weakest.name]
            self.contacts[name] = ContactRecord(
                name=name, interaction_count=1,
                trust=0.05, last_seen_day=day, last_action=action,
                attention_score=attn_delta,
            )

    def get_lod(self, npc_name: str) -> int:
        """根据 attention_score 返回该 NPC 的细节层级"""
        if npc_name not in self.contacts:
            return 0
        score = self.contacts[npc_name].attention_score
        if score >= 30:
            return 3
        if score >= 15:
            return 2
        if score >= 5:
            return 1
        return 0

    def status_line(self) -> str:
        return (f"[你] {self.zone} | 物资:{self.resources_held:.1f} | "
                f"疲劳:{self.fatigue:.0f} | 行动点:{self.action_points} | "
                f"已知消息:{len(self.known_info)}")
