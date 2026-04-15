"""
《宇宙冷漠》- 数据结构
区域、资源、基础设施、世界状态的纯数据定义。
"""

from dataclasses import dataclass, field
from enum import Enum

import config as C


# ============================================================
# 资源
# ============================================================

class ResourceType(Enum):
    FOOD = "food"
    MEDICINE = "medicine"
    ENERGY = "energy"
    COMMS = "comms"


@dataclass
class Resources:
    food: float = 100.0
    medicine: float = 100.0
    energy: float = 100.0
    comms: float = 100.0

    def get(self, rt: ResourceType) -> float:
        return getattr(self, rt.value)

    def set(self, rt: ResourceType, value: float):
        setattr(self, rt.value, max(0.0, value))

    def consume(self, rt: ResourceType, amount: float):
        self.set(rt, self.get(rt) - amount)

    def total(self) -> float:
        return self.food + self.medicine + self.energy + self.comms

    def summary(self) -> str:
        return (f"食:{self.food:.0f} 药:{self.medicine:.0f} "
                f"电:{self.energy:.0f} 通:{self.comms:.0f}")


# ============================================================
# 基础设施
# ============================================================

@dataclass
class Infrastructure:
    power_station: float = 100.0
    comm_tower: float = 100.0
    supply_depot: float = 100.0
    transit_node: float = 100.0

    def daily_decay(self, maintenance_workforce: float):
        decay = C.INFRA_BASE_DECAY - min(
            maintenance_workforce * C.INFRA_MAINTENANCE_FACTOR,
            C.INFRA_BASE_DECAY * C.INFRA_MAX_MAINTENANCE
        )
        self.power_station = max(0, self.power_station - decay)
        self.comm_tower = max(0, self.comm_tower - decay)
        self.supply_depot = max(0, self.supply_depot - decay)
        self.transit_node = max(0, self.transit_node - decay)

    def avg_health(self) -> float:
        return (self.power_station + self.comm_tower +
                self.supply_depot + self.transit_node) / 4

    def summary(self) -> str:
        return (f"电站:{self.power_station:.0f} 通信塔:{self.comm_tower:.0f} "
                f"配给站:{self.supply_depot:.0f} 交通:{self.transit_node:.0f}")


# ============================================================
# 区域稳定度
# ============================================================

class Stability(Enum):
    STABLE = "stable"
    TENSE = "tense"
    UNSTABLE = "unstable"
    CHAOTIC = "chaotic"
    SILENT = "silent"


# ============================================================
# 区域
# ============================================================

@dataclass
class Zone:
    name: str
    population: float               # 背景人口（抽象数值）
    resources: Resources = field(default_factory=Resources)
    infra: Infrastructure = field(default_factory=Infrastructure)
    panic: float = 10.0
    neighbors: list[str] = field(default_factory=list)

    @property
    def stability(self) -> Stability:
        if self.population < 10:
            return Stability.SILENT
        if self.panic < 25:
            return Stability.STABLE
        if self.panic < 50:
            return Stability.TENSE
        if self.panic < 75:
            return Stability.UNSTABLE
        return Stability.CHAOTIC

    @property
    def resource_pressure(self) -> float:
        if self.population < 1:
            return 0
        avg_resource = (self.resources.food + self.resources.medicine) / 2
        return self.population / max(avg_resource, 1)

    def summary(self) -> str:
        return (f"[{self.name}] 人口:{self.population:.0f} "
                f"恐慌:{self.panic:.0f} 状态:{self.stability.value}\n"
                f"  资源: {self.resources.summary()}\n"
                f"  设施: {self.infra.summary()}")


# ============================================================
# 世界
# ============================================================

@dataclass
class World:
    day: int = 1
    total_days: int = C.TOTAL_DAYS
    zones: dict[str, Zone] = field(default_factory=dict)
    log: list[str] = field(default_factory=list)

    @property
    def days_remaining(self) -> int:
        return self.total_days - self.day

    def add_log(self, msg: str):
        self.log.append(f"[Day {self.day}] {msg}")

    def summary(self) -> str:
        header = (f"\n{'='*50}\n"
                  f"  第 {self.day} 天 / 共 {self.total_days} 天  "
                  f"（剩余 {self.days_remaining} 天）\n"
                  f"{'='*50}")
        zone_reports = "\n".join(z.summary() for z in self.zones.values())
        return f"{header}\n{zone_reports}"
