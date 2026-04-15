"""
《宇宙冷漠》- 世界初始化 + tick调度
"""

from models import (
    World, Zone, Resources, Infrastructure,
    ResourceType, Stability,
)
import config as C


# ============================================================
# 世界初始化
# ============================================================

def create_default_world() -> World:
    world = World()

    world.zones = {
        "城中区": Zone(
            name="城中区",
            population=120,
            resources=Resources(food=2800, medicine=600, energy=1500, comms=200),
            infra=Infrastructure(
                power_station=95, comm_tower=90,
                supply_depot=85, transit_node=90
            ),
            panic=15,
            neighbors=["工业区", "边缘区"],
        ),
        "工业区": Zone(
            name="工业区",
            population=80,
            resources=Resources(food=1200, medicine=300, energy=3000, comms=100),
            infra=Infrastructure(
                power_station=90, comm_tower=60,
                supply_depot=70, transit_node=75
            ),
            panic=20,
            neighbors=["城中区", "边缘区"],
        ),
        "边缘区": Zone(
            name="边缘区",
            population=50,
            resources=Resources(food=800, medicine=200, energy=400, comms=80),
            infra=Infrastructure(
                power_station=60, comm_tower=45,
                supply_depot=50, transit_node=55
            ),
            panic=10,
            neighbors=["城中区", "工业区"],
        ),
    }

    return world


# ============================================================
# tick函数 - 背景人口层（NPC层在npc.py中）
# ============================================================

def tick_resource_consumption(world: World):
    for zone in world.zones.values():
        if zone.population < 1:
            continue

        waste_factor = 1.0 + (100 - zone.infra.supply_depot) / 100 * C.SUPPLY_DEPOT_WASTE_MAX
        food_consume = zone.population * C.FOOD_CONSUME_PER_CAPITA * waste_factor
        med_consume = zone.population * C.MEDICINE_CONSUME_PER_CAPITA * waste_factor
        energy_consume = zone.population * C.ENERGY_CONSUME_PER_CAPITA
        comms_decay = C.COMMS_DECAY_NORMAL if zone.infra.comm_tower > 30 else C.COMMS_DECAY_DAMAGED

        zone.resources.consume(ResourceType.FOOD, food_consume)
        zone.resources.consume(ResourceType.MEDICINE, med_consume)
        zone.resources.consume(ResourceType.ENERGY, energy_consume)
        zone.resources.consume(ResourceType.COMMS, comms_decay)


def tick_infrastructure(world: World):
    for zone in world.zones.values():
        maintenance = zone.population * C.MAINTENANCE_WORKFORCE_RATIO
        if zone.stability in (Stability.UNSTABLE, Stability.CHAOTIC):
            maintenance *= C.UNSTABLE_MAINTENANCE_PENALTY
        zone.infra.daily_decay(maintenance)

        if zone.infra.power_station <= 0:
            zone.resources.set(ResourceType.ENERGY, 0)
            world.add_log(f"{zone.name}电站停摆，能源供给中断")

        if zone.infra.comm_tower <= 0:
            zone.resources.set(ResourceType.COMMS, 0)
            world.add_log(f"{zone.name}通信塔停摆，信息隔绝")


def tick_panic(world: World):
    for zone in world.zones.values():
        if zone.population < 1:
            continue

        delta = 0.0

        food_days = zone.resources.food / max(zone.population * C.FOOD_CONSUME_PER_CAPITA, 1)
        med_days = zone.resources.medicine / max(zone.population * C.MEDICINE_CONSUME_PER_CAPITA, 1)

        if food_days < C.PANIC_FOOD_CRITICAL_DAYS:
            delta += C.PANIC_FOOD_CRITICAL_DELTA
            world.add_log(f"{zone.name}食物即将耗尽，恐慌剧增")
        elif food_days < C.PANIC_FOOD_LOW_DAYS:
            delta += C.PANIC_FOOD_LOW_DELTA
            world.add_log(f"{zone.name}食物短缺，恐慌上升")
        elif food_days < C.PANIC_FOOD_WARN_DAYS:
            delta += C.PANIC_FOOD_WARN_DELTA

        if med_days < C.PANIC_MED_CRITICAL_DAYS:
            delta += C.PANIC_MED_CRITICAL_DELTA

        if zone.infra.avg_health() < C.PANIC_INFRA_CRITICAL_THRESHOLD:
            delta += C.PANIC_INFRA_CRITICAL_DELTA
        elif zone.infra.avg_health() < C.PANIC_INFRA_WARN_THRESHOLD:
            delta += C.PANIC_INFRA_WARN_DELTA

        days_left = world.days_remaining
        if days_left < 5:
            delta += C.PANIC_COUNTDOWN_5_DELTA
        elif days_left < 10:
            delta += C.PANIC_COUNTDOWN_10_DELTA
        elif days_left < 20:
            delta += C.PANIC_COUNTDOWN_20_DELTA

        if zone.resources.comms > 30:
            delta += C.PANIC_COMMS_RELIEF

        if zone.population < 10:
            delta *= C.PANIC_LOW_POP_FACTOR

        zone.panic = max(0, min(100, zone.panic + delta))


def tick_migration(world: World):
    attractiveness: dict[str, float] = {}
    for name, zone in world.zones.items():
        score = (100 - zone.panic) * 0.3
        if zone.population > 0:
            score += (zone.resources.food / zone.population) * 2
        score += zone.infra.avg_health() * 0.1
        if zone.infra.transit_node < 20:
            score *= 0.2
        attractiveness[name] = score

    migrations: dict[str, float] = {name: 0.0 for name in world.zones}

    for name, zone in world.zones.items():
        if zone.population < C.MIGRATION_MIN_REMAIN:
            continue

        push = 0.0
        if zone.panic > C.MIGRATION_PANIC_THRESHOLD:
            push += (zone.panic - C.MIGRATION_PANIC_THRESHOLD) * 0.05
        if zone.resource_pressure > C.MIGRATION_PRESSURE_THRESHOLD:
            push += (zone.resource_pressure - 1.5) * 2
        if push <= 0:
            continue

        my_score = attractiveness[name]
        best_neighbor = None
        best_diff = 0.0
        for nb_name in zone.neighbors:
            diff = attractiveness[nb_name] - my_score
            if diff > best_diff:
                best_diff = diff
                best_neighbor = nb_name

        if best_neighbor is None or best_diff < C.MIGRATION_DIFF_THRESHOLD:
            continue

        max_migrants = zone.population * C.MIGRATION_MAX_RATIO
        transit_factor = zone.infra.transit_node / 100
        migrants = min(max_migrants, push * transit_factor * 1.5)
        migrants = max(0, min(migrants, zone.population - C.MIGRATION_MIN_REMAIN))

        if migrants > 2:
            migrations[name] -= migrants
            migrations[best_neighbor] += migrants
            world.add_log(f"{name} → {best_neighbor}：{migrants:.0f}人迁移")

    for name, delta in migrations.items():
        world.zones[name].population = max(0, world.zones[name].population + delta)


def tick_silent_check(world: World):
    for zone in world.zones.values():
        if zone.population < 10 and zone.stability != Stability.SILENT:
            world.add_log(f"{zone.name}已近乎无人，陷入寂静")


# ============================================================
# 世界tick主调度
# ============================================================

def world_tick(world: World):
    """执行一天的世界结算（背景人口层）"""
    world.log.clear()

    tick_resource_consumption(world)
    tick_infrastructure(world)
    tick_panic(world)
    tick_migration(world)
    tick_silent_check(world)

    world.day += 1
