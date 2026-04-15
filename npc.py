"""
《宇宙冷漠》- NPC个体系统
每个NPC是一个有边界的agent：本地记忆 + 受限感知 + 受限行动。
Agent不拥有世界真相，只拥有自己的经历。
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

import config as C
from models import World, Zone, Stability, ResourceType


# ============================================================
# 记忆系统
# ============================================================

class MemoryKind(Enum):
    EVENT = "event"                     # 事件痕迹：接触过什么
    INTERPRETATION = "interpretation"   # 主观解释：怎么理解
    EMOTION = "emotion"                 # 情绪染色
    NARRATIVE = "narrative"             # 叙事固化：串成世界观


class EmotionTag(Enum):
    FEAR = "fear"
    GRATITUDE = "gratitude"
    SUSPICION = "suspicion"
    SHAME = "shame"
    ANGER = "anger"
    ATTACHMENT = "attachment"
    NUMBNESS = "numbness"
    AWE = "awe"


class MemorySource(Enum):
    OBSERVED = "observed"       # 自己看到的
    HEARD = "heard"             # 别人告诉的
    INFERRED = "inferred"       # 自己推断的


@dataclass
class MemoryEntry:
    kind: MemoryKind
    subject: str                    # 关于谁/什么（NPC名、地点、设施、信息ID）
    content_token: str              # 结构化内容标签
    confidence: float = 1.0         # 对这条记忆的确信度 0~1
    emotional_weight: float = 0.0   # 情绪强度 -1~1（负=负面，正=正面）
    emotion: Optional[EmotionTag] = None
    day: int = 0                    # 记忆产生的天
    source: MemorySource = MemorySource.OBSERVED
    distorted: bool = False         # 是否已被扭曲过


@dataclass
class Memory:
    """NPC的完整记忆体"""
    events: list[MemoryEntry] = field(default_factory=list)
    interpretations: list[MemoryEntry] = field(default_factory=list)
    narratives: list[MemoryEntry] = field(default_factory=list)

    def add_event(self, entry: MemoryEntry):
        self.events.append(entry)
        if len(self.events) > C.NPC_MEMORY_MAX_EVENTS:
            # 遗忘最旧且情绪权重最低的
            self.events.sort(key=lambda e: (e.emotional_weight != 0, e.day))
            self.events.pop(0)

    def add_interpretation(self, entry: MemoryEntry):
        self.interpretations.append(entry)
        if len(self.interpretations) > C.NPC_MEMORY_MAX_INTERPRETATIONS:
            self.interpretations.sort(key=lambda e: (abs(e.emotional_weight), e.day))
            self.interpretations.pop(0)

    def add_narrative(self, entry: MemoryEntry):
        self.narratives.append(entry)
        if len(self.narratives) > C.NPC_MEMORY_MAX_NARRATIVES:
            # 叙事固化最多3条，替换confidence最低的
            self.narratives.sort(key=lambda e: e.confidence)
            self.narratives.pop(0)

    def recall_about(self, subject: str) -> list[MemoryEntry]:
        """回忆关于某个主题的所有记忆"""
        all_mem = self.events + self.interpretations + self.narratives
        return [m for m in all_mem if m.subject == subject]

    def recent_events(self, n: int = 5) -> list[MemoryEntry]:
        """最近的事件"""
        return sorted(self.events, key=lambda e: e.day, reverse=True)[:n]

    def dominant_emotion(self) -> Optional[EmotionTag]:
        """当前最强烈的情绪（从近期记忆中提取）"""
        recent = self.recent_events(10)
        emotion_weights: dict[EmotionTag, float] = {}
        for m in recent:
            if m.emotion:
                emotion_weights[m.emotion] = emotion_weights.get(m.emotion, 0) + abs(m.emotional_weight)
        if not emotion_weights:
            return None
        return max(emotion_weights, key=emotion_weights.get)


# ============================================================
# 关系
# ============================================================

@dataclass
class ContactRecord:
    name: str
    interaction_count: int = 0
    trust: float = 0.0          # -1~1
    last_seen_day: int = 0
    absence_salience: float = 0.0   # 缺席感：越高越不安
    last_action: str = ""           # 最近一次互动的性质
    attention_score: float = 0.0    # 玩家注意力累积（仅玩家侧使用）

    def update_absence(self, current_day: int):
        """更新缺席感"""
        days_absent = current_day - self.last_seen_day
        if days_absent > 2:
            # 互动越多的人，缺席越扎眼
            self.absence_salience = min(1.0, days_absent * 0.1 * (self.interaction_count / 5))
        else:
            self.absence_salience = 0.0


# ============================================================
# NPC行为枚举
# ============================================================

class Action(Enum):
    IDLE = "idle"                   # 什么都不做
    MIGRATE = "migrate"             # 迁移到邻近区域
    HOARD = "hoard"                 # 囤积资源
    SHARE = "share"                 # 分享资源
    SPREAD_INFO = "spread_info"     # 传播信息
    REPAIR = "repair"               # 维护设施
    SEEK_HELP = "seek_help"         # 寻求帮助
    JOIN_GROUP = "join_group"       # 加入群体
    LEAVE_GROUP = "leave_group"     # 离开群体


# ============================================================
# NPC
# ============================================================

# 社会角色影响行为权重
ROLE_WEIGHTS: dict[str, dict[Action, float]] = {
    "technician":  {Action.REPAIR: 2.0, Action.HOARD: 0.8},
    "nurse":       {Action.SHARE: 1.8, Action.SEEK_HELP: 1.3},
    "courier":     {Action.MIGRATE: 1.5, Action.SPREAD_INFO: 1.5},
    "shopkeeper":  {Action.HOARD: 1.5, Action.SHARE: 1.2},
    "drifter":     {Action.MIGRATE: 1.8, Action.IDLE: 1.3},
    "teacher":     {Action.SPREAD_INFO: 1.5, Action.SHARE: 1.3},
    "clerk":       {Action.IDLE: 1.2, Action.REPAIR: 1.0},
    "scavenger":   {Action.HOARD: 1.8, Action.MIGRATE: 1.3},
}


@dataclass
class NPC:
    name: str
    zone: str
    role: str

    # 性格（创建时固定，0~1）
    courage: float = 0.5
    selfishness: float = 0.5
    trust_in_authority: float = 0.5
    sociability: float = 0.5

    # 动态状态
    fear: float = 20.0
    resources_held: float = 10.0
    known_info: list[str] = field(default_factory=list)
    group_id: Optional[str] = None

    # 记忆
    memory: Memory = field(default_factory=Memory)

    # 关系（稀疏）
    contacts: dict[str, ContactRecord] = field(default_factory=dict)
    player_impression: Optional[ContactRecord] = None

    # 上一次执行的行动
    last_action: Optional[Action] = None
    days_in_zone: int = 0   # 连续在当前区域的天数

    # --------------------------------------------------------
    # 受限感知接口 — agent只能通过这些看世界
    # --------------------------------------------------------

    def observe_zone(self, world: World) -> dict:
        """观察当前区域——返回现象，不返回精确数值"""
        zone = world.zones[self.zone]

        # 资源状况转为现象
        food_days = zone.resources.food / max(zone.population * C.FOOD_CONSUME_PER_CAPITA, 1)
        if food_days < 3:
            food_status = "almost_empty"
        elif food_days < 7:
            food_status = "scarce"
        elif food_days < 14:
            food_status = "limited"
        else:
            food_status = "adequate"

        # 恐慌转为氛围
        if zone.panic < 25:
            mood = "calm"
        elif zone.panic < 50:
            mood = "uneasy"
        elif zone.panic < 75:
            mood = "anxious"
        else:
            mood = "panicked"

        # 设施转为表观
        infra_health = zone.infra.avg_health()
        if infra_health < 30:
            infra_status = "crumbling"
        elif infra_health < 60:
            infra_status = "deteriorating"
        else:
            infra_status = "functioning"

        return {
            "zone_name": self.zone,
            "food_status": food_status,
            "mood": mood,
            "infra_status": infra_status,
            "population_feel": "crowded" if zone.population > 100 else "normal" if zone.population > 30 else "sparse",
            "has_comms": zone.resources.comms > 10,
            "neighbors": zone.neighbors,
        }

    def list_visible_people(self, all_npcs: list[NPC]) -> list[str]:
        """看到同区域的人"""
        return [n.name for n in all_npcs if n.zone == self.zone and n.name != self.name]

    def check_inventory(self) -> dict:
        """检查自己有什么"""
        return {
            "resources": self.resources_held,
            "known_info_count": len(self.known_info),
            "group": self.group_id,
            "fear_level": "high" if self.fear > 60 else "moderate" if self.fear > 30 else "low",
        }

    def recall_recent(self) -> list[MemoryEntry]:
        """回忆近期事件"""
        return self.memory.recent_events(5)

    # --------------------------------------------------------
    # 行为决策 — 加权评分
    # --------------------------------------------------------

    def decide_action(self, world: World, all_npcs: list[NPC]) -> Action:
        """根据性格×环境×role，选择今天做什么"""
        obs = self.observe_zone(world)
        zone = world.zones[self.zone]
        visible_people = self.list_visible_people(all_npcs)

        scores: dict[Action, float] = {}

        # --- IDLE ---
        scores[Action.IDLE] = 1.0

        # --- MIGRATE ---
        migrate_score = 0.0
        if obs["food_status"] in ("almost_empty", "scarce"):
            migrate_score += 3.0
        if obs["mood"] in ("anxious", "panicked"):
            migrate_score += 2.0
        migrate_score *= (1.0 - self.courage * 0.3)  # 勇敢的人不太跑
        if self.group_id and any(
            n.group_id == self.group_id for n in all_npcs
            if n.zone == self.zone and n.name != self.name
        ):
            migrate_score *= 0.5  # 有同伴在，不太想走
        if self.days_in_zone < 3:
            migrate_score *= 0.15  # 刚到不想马上走，惯性更强
        scores[Action.MIGRATE] = migrate_score

        # --- HOARD ---
        hoard_score = 0.0
        if obs["food_status"] in ("scarce", "limited"):
            hoard_score += 2.0
        hoard_score *= (0.5 + self.selfishness)  # 自利的人更囤
        hoard_score *= (1.2 - self.sociability * 0.4)  # 社交型的人不太囤
        scores[Action.HOARD] = hoard_score

        # --- SHARE ---
        share_score = 0.0
        if self.resources_held > 8 and visible_people:
            share_score += 1.0
            # 看到有人明显需要帮助时才更想分享
            needy_nearby = any(
                n.resources_held < 3 for n in all_npcs
                if n.zone == self.zone and n.name != self.name
            )
            if needy_nearby:
                share_score += 1.0
        share_score *= (1.3 - self.selfishness)
        share_score *= (0.3 + self.sociability * 0.5)
        if obs["food_status"] in ("almost_empty", "scarce"):
            share_score *= 0.2  # 短缺时分享意愿大幅下降
        scores[Action.SHARE] = share_score

        # --- SPREAD_INFO ---
        spread_score = 0.0
        if self.known_info and visible_people:
            spread_score += 1.5
        spread_score *= (0.5 + self.sociability)
        if not obs["has_comms"]:
            spread_score *= 1.5  # 没通信时口头传播更重要
        scores[Action.SPREAD_INFO] = spread_score

        # --- REPAIR ---
        repair_score = 0.0
        if obs["infra_status"] in ("deteriorating", "crumbling"):
            repair_score += 2.5
        repair_score *= (0.5 + self.courage * 0.5)
        repair_score *= (1.0 - self.selfishness * 0.3)  # 自利的人不太修
        scores[Action.REPAIR] = repair_score

        # --- SEEK_HELP ---
        seek_score = 0.0
        if self.fear > 50 and self.resources_held < 3:
            seek_score += 2.0
        seek_score *= (1.0 - self.courage * 0.5)  # 勇敢的人不太求助
        seek_score *= (0.5 + self.sociability * 0.5)
        if not visible_people:
            seek_score = 0.0  # 没人可求
        scores[Action.SEEK_HELP] = seek_score

        # --- JOIN_GROUP ---
        join_score = 0.0
        if not self.group_id:
            # 只加入认识里面至少一个人的群体
            nearby_groups = {}
            for n in all_npcs:
                if n.zone == self.zone and n.group_id and n.name != self.name:
                    nearby_groups.setdefault(n.group_id, []).append(n)
            joinable = {
                gid: members for gid, members in nearby_groups.items()
                if any(m.name in self.contacts for m in members)
                and len(members) < 8  # 群体太大不容易再加入
            }
            if joinable:
                join_score += 1.5
            join_score *= (0.5 + self.sociability)
            if self.fear > 40:
                join_score *= 1.3  # 恐惧促进抱团，但不要太强
        scores[Action.JOIN_GROUP] = join_score

        # --- LEAVE_GROUP ---
        leave_score = 0.0
        if self.group_id:
            group_members_here = [
                n for n in all_npcs
                if n.group_id == self.group_id and n.zone == self.zone and n.name != self.name
            ]
            if not group_members_here:
                leave_score += 2.0  # 同伴都不在了
            leave_score *= (1.0 - self.sociability * 0.5)
        scores[Action.LEAVE_GROUP] = leave_score

        # 应用role权重
        role_weights = ROLE_WEIGHTS.get(self.role, {})
        for action, weight in role_weights.items():
            if action in scores:
                scores[action] *= weight

        # 加随机性（±20%）
        for action in scores:
            scores[action] *= random.uniform(0.8, 1.2)

        return max(scores, key=scores.get)

    # --------------------------------------------------------
    # 行动执行 — 发起意图，世界裁决结果
    # --------------------------------------------------------

    def execute_action(self, action: Action, world: World, all_npcs: list[NPC]) -> str:
        """执行动作，返回事件描述token"""
        self.last_action = action
        zone = world.zones[self.zone]

        if action == Action.IDLE:
            return f"{self.name}:idle:{self.zone}"

        elif action == Action.MIGRATE:
            neighbors = zone.neighbors
            if not neighbors:
                return f"{self.name}:migrate_failed:no_neighbors"
            # 选择最好的邻居（基于已知信息和印象）
            target = self._pick_migration_target(world, neighbors)
            old_zone = self.zone
            self.zone = target
            self.days_in_zone = 0
            return f"{self.name}:migrated:{old_zone}>{target}"

        elif action == Action.HOARD:
            # 从区域公共资源中拿一点
            amount = min(2.0, zone.resources.food * 0.02)
            if amount > 0.1:
                zone.resources.consume(ResourceType.FOOD, amount)
                self.resources_held += amount
                return f"{self.name}:hoarded:{amount:.1f}:{self.zone}"
            return f"{self.name}:hoard_failed:nothing_left:{self.zone}"

        elif action == Action.SHARE:
            visible = [n for n in all_npcs if n.zone == self.zone and n.name != self.name]
            if visible and self.resources_held > 2:
                recipient = random.choice(visible)
                amount = min(2.0, self.resources_held * 0.3)
                self.resources_held -= amount
                recipient.resources_held += amount
                self._update_contact(recipient.name, world.day, "shared")
                recipient._update_contact(self.name, world.day, "received_share")
                return f"{self.name}:shared:{amount:.1f}:{recipient.name}"
            return f"{self.name}:share_failed:{self.zone}"

        elif action == Action.SPREAD_INFO:
            visible = [n for n in all_npcs if n.zone == self.zone and n.name != self.name]
            if visible and self.known_info:
                info_id = random.choice(self.known_info)
                recipient = random.choice(visible)
                if info_id not in recipient.known_info:
                    recipient.known_info.append(info_id)
                    self._update_contact(recipient.name, world.day, "told_info")
                    recipient._update_contact(self.name, world.day, "heard_info")
                    return f"{self.name}:spread:{info_id}:{recipient.name}"
            return f"{self.name}:spread_failed:{self.zone}"

        elif action == Action.REPAIR:
            # 修最差的设施
            infra = zone.infra
            worst = min(
                [("power_station", infra.power_station),
                 ("comm_tower", infra.comm_tower),
                 ("supply_depot", infra.supply_depot),
                 ("transit_node", infra.transit_node)],
                key=lambda x: x[1]
            )
            repair_amount = 3.0 + self.courage * 2.0
            if self.role == "technician":
                repair_amount *= 1.5
            setattr(infra, worst[0], min(100, getattr(infra, worst[0]) + repair_amount))
            return f"{self.name}:repaired:{worst[0]}:{self.zone}"

        elif action == Action.SEEK_HELP:
            visible = [n for n in all_npcs if n.zone == self.zone and n.name != self.name]
            if visible:
                helper = random.choice(visible)
                # 帮不帮取决于对方性格
                if random.random() > helper.selfishness and helper.resources_held > 3:
                    amount = min(1.5, helper.resources_held * 0.2)
                    helper.resources_held -= amount
                    self.resources_held += amount
                    self._update_contact(helper.name, world.day, "helped_by")
                    helper._update_contact(self.name, world.day, "helped")
                    return f"{self.name}:got_help:{helper.name}:{amount:.1f}"
                self._update_contact(helper.name, world.day, "refused_by")
                return f"{self.name}:help_refused:{helper.name}"
            return f"{self.name}:seek_help_failed:nobody"

        elif action == Action.JOIN_GROUP:
            nearby_groups = {}
            for n in all_npcs:
                if n.zone == self.zone and n.group_id and n.name != self.name:
                    nearby_groups.setdefault(n.group_id, []).append(n)
            # 只加入认识人的、未满的群体
            joinable = {
                gid: members for gid, members in nearby_groups.items()
                if any(m.name in self.contacts for m in members)
                and len(members) < 8
            }
            if joinable:
                # 选认识人最多的群体
                group_id = max(joinable, key=lambda g: sum(
                    1 for m in joinable[g] if m.name in self.contacts
                ))
                self.group_id = group_id
                return f"{self.name}:joined_group:{group_id}"
            return f"{self.name}:join_failed:no_groups"

        elif action == Action.LEAVE_GROUP:
            old_group = self.group_id
            self.group_id = None
            return f"{self.name}:left_group:{old_group}"

        return f"{self.name}:unknown_action"

    def _pick_migration_target(self, world: World, neighbors: list[str]) -> str:
        """根据已知信息和印象选目的地（主观判断，不是全局最优）"""
        scores = {}
        for nb in neighbors:
            score = 0.0
            # 基于记忆中对该区域的印象
            memories = self.memory.recall_about(nb)
            for m in memories:
                score += m.emotional_weight * m.confidence
            # 没有记忆的地方有一点未知吸引力
            if not memories:
                score += 0.5 * self.courage
            # 有认识的人在的地方加分
            if any(c in [n.name for n in []] for c in self.contacts):
                pass  # contacts check需要all_npcs，简化处理
            scores[nb] = score + random.uniform(-0.3, 0.3)
        return max(scores, key=scores.get) if scores else random.choice(neighbors)

    def _update_contact(self, name: str, day: int, action_type: str):
        """更新关系槽"""
        if name in self.contacts:
            contact = self.contacts[name]
            contact.interaction_count += 1
            contact.last_seen_day = day
            contact.last_action = action_type
            contact.absence_salience = 0.0
            # 正面互动增加信任，负面减少
            if action_type in ("shared", "helped_by", "received_share", "helped", "heard_info"):
                contact.trust = min(1.0, contact.trust + 0.1)
            elif action_type in ("refused_by",):
                contact.trust = max(-1.0, contact.trust - 0.15)
        else:
            # 新关系
            if len(self.contacts) >= C.NPC_MAX_CONTACTS:
                # 替换互动最少的
                weakest = min(self.contacts.values(), key=lambda c: c.interaction_count)
                del self.contacts[weakest.name]
            trust = 0.1 if action_type in ("shared", "helped_by", "received_share") else 0.0
            self.contacts[name] = ContactRecord(
                name=name,
                interaction_count=1,
                trust=trust,
                last_seen_day=day,
                last_action=action_type,
            )

    # --------------------------------------------------------
    # 每日更新 — 恐惧、记忆衰减、缺席感
    # --------------------------------------------------------

    def daily_update(self, world: World, all_npcs: list[NPC]):
        """每天结算：更新恐惧、记忆、关系缺席"""
        obs = self.observe_zone(world)

        # === 恐惧更新 ===
        fear_delta = 0.0

        # 环境压力加恐惧
        if obs["food_status"] == "almost_empty":
            fear_delta += 10
        elif obs["food_status"] == "scarce":
            fear_delta += 5
        elif obs["food_status"] == "adequate":
            fear_delta -= 2  # 充足时恐惧回落

        if obs["mood"] == "panicked":
            fear_delta += 5
        elif obs["mood"] == "anxious":
            fear_delta += 2
        elif obs["mood"] == "calm":
            fear_delta -= 1  # 平静氛围缓解恐惧

        if obs["infra_status"] == "crumbling":
            fear_delta += 3
        elif obs["infra_status"] == "functioning":
            fear_delta -= 0.5

        # 倒计时恐惧
        days_left = world.days_remaining
        if days_left < 5:
            fear_delta += 8
        elif days_left < 10:
            fear_delta += 3
        elif days_left > 20:
            fear_delta -= 0.5  # 还早，不太急

        # 性格调节
        fear_delta *= (1.0 - self.courage * 0.4)

        # 群体安慰
        if self.group_id:
            group_here = sum(
                1 for n in all_npcs
                if n.group_id == self.group_id and n.zone == self.zone and n.name != self.name
            )
            if group_here > 0:
                fear_delta -= group_here * 1.0

        # 通信安慰
        if obs["has_comms"]:
            fear_delta -= 1.0

        # 自然回落：恐惧趋向基线，越偏离回弹越强
        baseline_fear = 15 + (30 - max(0, days_left)) * 1.0
        if self.fear > baseline_fear:
            fear_delta -= (self.fear - baseline_fear) * 0.15  # 较强回弹
        elif self.fear < baseline_fear:
            fear_delta += (baseline_fear - self.fear) * 0.05  # 缓慢上升到基线

        # 有资源在手会安心一点
        if self.resources_held > 10:
            fear_delta -= 0.5

        self.fear = max(0, min(100, self.fear + fear_delta))
        self.days_in_zone += 1

        # === 情绪记忆 ===
        # 根据今天的行动产生非恐惧情绪
        if self.last_action == Action.SHARE:
            self.record_event(
                f"shared_today:{self.zone}", self.zone, world.day,
                emotion=EmotionTag.GRATITUDE  # 分享也给自己带来温暖
            )
        elif self.last_action == Action.REPAIR:
            self.record_event(
                f"repaired_today:{self.zone}", self.zone, world.day,
                emotion=EmotionTag.AWE  # 维护设施带来一种微弱的尊严感
            )

        # 稳定环境+有同伴→依恋感
        if obs["mood"] in ("calm", "uneasy") and len(self.contacts) > 2:
            familiar_here = sum(
                1 for c in self.contacts.values()
                if any(n.name == c.name and n.zone == self.zone for n in all_npcs)
            )
            if familiar_here >= 2:
                self.record_event(
                    f"companionship:{self.zone}", self.zone, world.day,
                    emotion=EmotionTag.ATTACHMENT
                )

        # 更新缺席感，但只有最突出的一个产生情绪记忆（不是每个都记）
        most_missed = None
        highest_absence = 0.0
        for contact in self.contacts.values():
            contact.update_absence(world.day)
            if contact.absence_salience > highest_absence:
                highest_absence = contact.absence_salience
                most_missed = contact

        if most_missed and highest_absence > 0.6:
            self.record_event(
                f"missing:{most_missed.name}", most_missed.name, world.day,
                emotion=EmotionTag.SUSPICION
            )

    # --------------------------------------------------------
    # 记忆写入 — 只通过事件
    # --------------------------------------------------------

    def record_event(self, content_token: str, subject: str, day: int,
                     source: MemorySource = MemorySource.OBSERVED,
                     emotion: Optional[EmotionTag] = None):
        """记录一个事件到记忆"""
        emotional_weight = 0.0
        if emotion == EmotionTag.FEAR:
            emotional_weight = -0.5 - self.fear / 200  # 越恐惧，负面记忆越重
        elif emotion == EmotionTag.GRATITUDE:
            emotional_weight = 0.5
        elif emotion == EmotionTag.SUSPICION:
            emotional_weight = -0.3
        elif emotion == EmotionTag.ATTACHMENT:
            emotional_weight = 0.6

        entry = MemoryEntry(
            kind=MemoryKind.EVENT,
            subject=subject,
            content_token=content_token,
            confidence=0.9 if source == MemorySource.OBSERVED else 0.6,
            emotional_weight=emotional_weight,
            emotion=emotion,
            day=day,
            source=source,
        )
        self.memory.add_event(entry)

    def form_interpretation(self, content_token: str, subject: str, day: int):
        """基于近期事件形成主观解释"""
        # 从近期事件中取情绪倾向
        recent = self.memory.recent_events(5)
        avg_weight = sum(m.emotional_weight for m in recent) / max(len(recent), 1)

        entry = MemoryEntry(
            kind=MemoryKind.INTERPRETATION,
            subject=subject,
            content_token=content_token,
            confidence=0.7,
            emotional_weight=avg_weight,
            day=day,
            source=MemorySource.INFERRED,
        )
        self.memory.add_interpretation(entry)


# ============================================================
# Agent生成器 — 由seed驱动的procedural个体网络
# ============================================================

# zone前缀用于生成agent id
_ZONE_PREFIX = {
    "城中区": "A",
    "工业区": "B",
    "边缘区": "C",
}

# 可分配的role及其在人口中的大致权重
_ROLE_WEIGHTS = {
    "technician": 3,
    "nurse": 3,
    "courier": 2,
    "shopkeeper": 3,
    "teacher": 2,
    "clerk": 3,
    "scavenger": 2,
    "drifter": 2,
}


def generate_agents(seed: int, zone_names: list[str] = None,
                    agent_count: int = None) -> list[NPC]:
    """
    由seed生成一批procedural agents。
    不预设名字、不预设剧情。个体先作为系统节点存在。
    """
    rng = random.Random(seed)
    if zone_names is None:
        zone_names = ["城中区", "工业区", "边缘区"]
    if agent_count is None:
        agent_count = C.NPC_COUNT

    # --- 1. 决定每个区域分配多少agent ---
    # 大致按 5:3:2 的比例分配（中心区多，边缘少）
    weights = [5, 3, 2]
    if len(zone_names) != 3:
        weights = [1] * len(zone_names)
    total_w = sum(weights[:len(zone_names)])
    zone_counts = []
    remaining = agent_count
    for i, zn in enumerate(zone_names):
        if i == len(zone_names) - 1:
            zone_counts.append(remaining)
        else:
            n = round(agent_count * weights[i] / total_w)
            zone_counts.append(n)
            remaining -= n

    # --- 2. 生成role池 ---
    role_pool = []
    for role, weight in _ROLE_WEIGHTS.items():
        role_pool.extend([role] * weight)

    # --- 3. 生成agents ---
    npcs = []
    for zone_idx, (zone_name, count) in enumerate(zip(zone_names, zone_counts)):
        prefix = _ZONE_PREFIX.get(zone_name, chr(65 + zone_idx))
        for local_idx in range(count):
            agent_id = f"{prefix}{local_idx + 1:02d}"
            role = rng.choice(role_pool)

            npc = NPC(
                name=agent_id,
                zone=zone_name,
                role=role,
                courage=rng.uniform(0.1, 0.9),
                selfishness=rng.uniform(0.1, 0.9),
                trust_in_authority=rng.uniform(0.1, 0.9),
                sociability=rng.uniform(0.1, 0.9),
                fear=rng.uniform(10, 35),
                resources_held=rng.uniform(3, 15),
            )
            npcs.append(npc)

    # --- 4. 生成初始熟人网络 ---
    # 同区域的人有一定概率互相认识（共存邻里关系）
    for npc in npcs:
        neighbors = [n for n in npcs if n.zone == npc.zone and n is not npc]
        if not neighbors:
            continue
        # sociability高的人认识更多人
        max_contacts = 1 + int(npc.sociability * 2)  # 1~3人
        num_contacts = min(len(neighbors), rng.randint(1, max_contacts))
        for other in rng.sample(neighbors, num_contacts):
            if other.name not in npc.contacts and len(npc.contacts) < C.NPC_MAX_CONTACTS:
                npc.contacts[other.name] = ContactRecord(
                    name=other.name,
                    interaction_count=rng.randint(2, 8),
                    trust=rng.uniform(-0.1, 0.3),
                    last_seen_day=0,
                    last_action="neighbor",
                )

    # --- 5. 注入初始信息 ---
    # 每个agent知道一些关于自己所在区域的基本信息
    _ZONE_INFO = {
        "城中区": ["center_has_food", "center_infra_good", "official_broadcast_active"],
        "工业区": ["industrial_has_energy", "industrial_low_food"],
        "边缘区": ["outskirts_sparse", "outskirts_infra_weak"],
    }
    for npc in npcs:
        zone_info = _ZONE_INFO.get(npc.zone, [])
        for info in zone_info:
            npc.known_info.append(info)
        # 高trust_in_authority的人额外知道官方信息
        if npc.trust_in_authority > 0.6:
            npc.known_info.append("official_hermes_87pct")
        # scavenger/courier类型额外知道跨区域信息
        if npc.role in ("scavenger", "courier") and rng.random() < 0.5:
            other_zones = [z for z in zone_names if z != npc.zone]
            if other_zones:
                other = rng.choice(other_zones)
                other_info = _ZONE_INFO.get(other, [])
                if other_info:
                    npc.known_info.append(rng.choice(other_info))

    return npcs


# ============================================================
# NPC层tick — 所有NPC执行一轮行为
# ============================================================

def tick_npcs(world: World, npcs: list[NPC]) -> list[str]:
    """
    让所有NPC感知→决策→行动→更新→群体检测。
    返回本轮所有事件token列表。
    """
    event_tokens = []

    # 打乱顺序，避免固定先后手优势
    shuffled = npcs[:]
    random.shuffle(shuffled)

    for npc in shuffled:
        # 感知→决策→行动
        action = npc.decide_action(world, npcs)
        token = npc.execute_action(action, world, npcs)
        event_tokens.append(token)

        # 基于行动结果写入记忆
        parts = token.split(":")
        action_type = parts[1] if len(parts) > 1 else "unknown"

        emotion = None
        if action_type == "migrated":
            emotion = EmotionTag.FEAR if npc.fear > 50 else None
        elif action_type in ("shared", "got_help"):
            emotion = EmotionTag.GRATITUDE
        elif action_type == "help_refused":
            emotion = EmotionTag.SUSPICION
        elif action_type == "hoarded":
            emotion = EmotionTag.FEAR if npc.fear > 40 else None

        npc.record_event(
            content_token=token,
            subject=npc.zone,
            day=world.day,
            source=MemorySource.OBSERVED,
            emotion=emotion,
        )

    # 所有人行动完后，更新每日状态
    for npc in npcs:
        npc.daily_update(world, npcs)

    # 群体涌现检测
    group_events = tick_groups(world, npcs)
    event_tokens.extend(group_events)

    return event_tokens


# ============================================================
# 群体涌现 — 从个体行为中自然长出组织
# ============================================================

_next_group_id = 1


def tick_groups(world: World, npcs: list[NPC]) -> list[str]:
    """
    朴素群体检测：
    - 多个NPC连续3天以上同区
    - 彼此有互动记录（在对方contacts里）
    - 至少有一个高sociability的粘合者
    满足条件→分配临时group_id
    也检测群体解散条件。
    """
    global _next_group_id
    events = []

    # --- 1. 检测新群体形成 ---
    # 按区域分组无群体的NPC
    zone_ungrouped: dict[str, list[NPC]] = {}
    for npc in npcs:
        if not npc.group_id and npc.days_in_zone >= 3:
            zone_ungrouped.setdefault(npc.zone, []).append(npc)

    for zone_name, candidates in zone_ungrouped.items():
        if len(candidates) < 3:
            continue

        # 找互相认识的子集
        # 从每个高sociability的人开始尝试组建
        binders = [n for n in candidates if n.sociability > 0.5]
        for binder in binders:
            if binder.group_id:
                continue  # 已经被编入群体了

            # 找binder认识的、也在这个区域的无群体NPC
            cluster = [binder]
            for other in candidates:
                if other is binder or other.group_id:
                    continue
                # 双向认识：binder认识other 或 other认识binder
                mutual = (other.name in binder.contacts or
                          binder.name in other.contacts)
                if mutual and other.days_in_zone >= 3:
                    cluster.append(other)

            if len(cluster) >= 3:
                group_id = f"group_{_next_group_id}"
                _next_group_id += 1
                for member in cluster:
                    member.group_id = group_id
                    member.record_event(
                        f"joined_new_group:{group_id}:{zone_name}",
                        zone_name, world.day,
                        emotion=EmotionTag.ATTACHMENT,
                    )
                events.append(f"GROUP_FORMED:{group_id}:{zone_name}:"
                              f"{','.join(m.name for m in cluster)}")
                break  # 一个区域一天最多形成一个新群体

    # --- 2. 检测群体解散 ---
    active_groups: dict[str, list[NPC]] = {}
    for npc in npcs:
        if npc.group_id:
            active_groups.setdefault(npc.group_id, []).append(npc)

    for group_id, members in active_groups.items():
        # 群体成员分布在多个区域→检查是否还有核心
        zones = {}
        for m in members:
            zones.setdefault(m.zone, []).append(m)

        # 如果没有任何区域有2个以上成员，群体解散
        has_core = any(len(z_members) >= 2 for z_members in zones.values())
        if not has_core:
            for m in members:
                m.record_event(
                    f"group_dissolved:{group_id}",
                    group_id, world.day,
                    emotion=EmotionTag.NUMBNESS,
                )
                m.group_id = None
            events.append(f"GROUP_DISSOLVED:{group_id}:"
                          f"{','.join(m.name for m in members)}")

    # --- 3. 群体从众效应 ---
    for group_id, members in active_groups.items():
        if group_id not in [npc.group_id for npc in npcs]:
            continue  # 已解散
        # 群体成员恐惧趋向群体均值（从众）
        fears = [m.fear for m in members]
        avg_fear = sum(fears) / len(fears)
        for m in members:
            m.fear += (avg_fear - m.fear) * 0.15  # 缓慢趋同

    return events
