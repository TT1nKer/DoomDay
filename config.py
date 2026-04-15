"""
《宇宙冷漠》- 全局可调参数
所有数值集中在这里，方便调参。
"""

# ============================================================
# 世界基础
# ============================================================
TOTAL_DAYS = 30

# ============================================================
# 资源消耗
# ============================================================
FOOD_CONSUME_PER_CAPITA = 0.8
MEDICINE_CONSUME_PER_CAPITA = 0.2
ENERGY_CONSUME_PER_CAPITA = 0.5
COMMS_DECAY_NORMAL = 2.0        # 通信塔正常时的通信衰减
COMMS_DECAY_DAMAGED = 5.0       # 通信塔损坏时的通信衰减
SUPPLY_DEPOT_WASTE_MAX = 0.5    # 配给站完全损坏时额外浪费比例

# ============================================================
# 基础设施
# ============================================================
INFRA_BASE_DECAY = 3.0          # 每日基础衰减
INFRA_MAINTENANCE_FACTOR = 0.5  # 每单位人力的维护效果
INFRA_MAX_MAINTENANCE = 0.8     # 维护最多能抵消的衰减比例
MAINTENANCE_WORKFORCE_RATIO = 0.05  # 人口中参与维护的比例
UNSTABLE_MAINTENANCE_PENALTY = 0.3  # 不稳定区域维护效率惩罚

# ============================================================
# 恐慌
# ============================================================
PANIC_FOOD_CRITICAL_DAYS = 3    # 食物撑不到这么多天→恐慌剧增
PANIC_FOOD_LOW_DAYS = 7         # 食物撑不到这么多天→恐慌上升
PANIC_FOOD_WARN_DAYS = 14       # 食物撑不到这么多天→轻微恐慌
PANIC_FOOD_CRITICAL_DELTA = 8.0
PANIC_FOOD_LOW_DELTA = 4.0
PANIC_FOOD_WARN_DELTA = 1.5
PANIC_MED_CRITICAL_DAYS = 5
PANIC_MED_CRITICAL_DELTA = 3.0

PANIC_INFRA_CRITICAL_THRESHOLD = 40   # 设施均值低于此→强恐慌
PANIC_INFRA_WARN_THRESHOLD = 70       # 设施均值低于此→轻恐慌
PANIC_INFRA_CRITICAL_DELTA = 4.0
PANIC_INFRA_WARN_DELTA = 1.0

PANIC_COUNTDOWN_5_DELTA = 8.0   # 剩余<5天
PANIC_COUNTDOWN_10_DELTA = 4.0  # 剩余<10天
PANIC_COUNTDOWN_20_DELTA = 1.5  # 剩余<20天

PANIC_COMMS_RELIEF = -1.0       # 通信>30时恐慌缓解
PANIC_LOW_POP_FACTOR = 0.3      # 人口<10时恐慌变化系数

# ============================================================
# 迁移
# ============================================================
MIGRATION_PANIC_THRESHOLD = 40      # 恐慌高于此才想走
MIGRATION_PRESSURE_THRESHOLD = 2.0  # 资源压力高于此才想走
MIGRATION_DIFF_THRESHOLD = 5        # 邻居吸引力差必须>此值才迁移
MIGRATION_MAX_RATIO = 0.10          # 单日最多迁移人口比例
MIGRATION_MIN_REMAIN = 10           # 至少留这么多人

# ============================================================
# NPC（Phase 1 用）
# ============================================================
NPC_COUNT = 25                  # 有名NPC数量
NPC_MAX_CONTACTS = 5            # 每个NPC最多关系槽
NPC_MEMORY_MAX_EVENTS = 30     # 事件痕迹最大条数
NPC_MEMORY_MAX_INTERPRETATIONS = 10  # 主观解释最大条数
NPC_MEMORY_MAX_NARRATIVES = 3  # 叙事固化最大条数
