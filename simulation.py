"""
《宇宙冷漠》- 无玩家干预的纯模拟运行入口
观察一个由seed生成的个体网络如何在30天内自行演化。
"""

import random
from world import create_default_world, world_tick
from npc import generate_agents, tick_npcs, NPC
from history import History
from models import World


def run_simulation(seed: int = 0, days: int = 30, verbose: bool = True):
    if seed:
        random.seed(seed)

    world = create_default_world()
    npcs = generate_agents(seed or random.randint(0, 99999))
    history = History()

    if verbose:
        print(f"seed={seed}  agents={len(npcs)}  zones={len(world.zones)}  days={days}")
        print()
        _print_initial_network(npcs)

    for d in range(days):
        npc_events = tick_npcs(world, npcs)
        world_tick(world)
        history.process_npc_events(world.day - 1, npc_events)
        history.process_world_events(world.day - 1, world.log)

        if verbose:
            _print_day(world, npcs, history, world.day - 1)

    if verbose:
        print()
        _print_final_snapshot(npcs, world)

    return world, npcs, history


# ============================================================
# 输出：局部事件流视角，不是统计报告
# ============================================================

def _print_initial_network(npcs: list[NPC]):
    """初始个体网络一览"""
    zones = {}
    for n in npcs:
        zones.setdefault(n.zone, []).append(n)

    for zone_name, agents in zones.items():
        ids = " ".join(f"{a.name}({a.role[0:4]})" for a in agents)
        print(f"  {zone_name}: {ids}")

    # 初始关系边
    edges = set()
    for n in npcs:
        for c in n.contacts:
            edge = tuple(sorted([n.name, c]))
            edges.add(edge)
    print(f"  初始关系边: {len(edges)}")
    print()


def _print_day(world: World, npcs: list[NPC], history: History, day: int):
    """每天输出：只显示值得注意的事"""
    summary = history.get_day_summary(day)
    top = summary["top_narratives"]

    # 过滤掉不重要的
    notable = [n for n in top if n.importance >= 0.4]
    if not notable and day % 5 != 0:
        return  # 平淡的一天，跳过

    remaining = world.days_remaining + 1  # +1因为已经tick过了

    # 区域状态速览
    zone_lines = []
    for z in world.zones.values():
        agents_here = sum(1 for n in npcs if n.zone == z.name)
        food_pct = z.resources.food / 2800 * 100 if z.resources.food > 0 else 0
        zone_lines.append(f"{z.name}[{agents_here}人 食{food_pct:.0f}% {z.stability.value}]")

    print(f"Day {day:2d} ({remaining}天剩) {' | '.join(zone_lines)}")

    # 群体状态
    groups = {}
    for n in npcs:
        if n.group_id:
            groups.setdefault(n.group_id, []).append(n.name)
    lone = sum(1 for n in npcs if not n.group_id)
    if groups:
        g_str = " ".join(f"{gid}({len(m)}人)" for gid, m in groups.items())
        print(f"       群体: {g_str}  孤立: {lone}")

    # 值得注意的事件
    for nc in notable[:4]:
        actors = ",".join(nc.actors[:3]) if nc.actors else ""
        desc = nc.description_token.split(":")
        # 简化显示
        if nc.category == "group_formed":
            members = desc[3] if len(desc) > 3 else ""
            print(f"       * 群体形成 {desc[1] if len(desc)>1 else ''} "
                  f"@ {nc.zone}: {members}")
        elif nc.category == "group_dissolved":
            print(f"       * 群体解散 {actors}")
        elif nc.category == "kindness":
            print(f"       * {actors}")
        elif nc.category == "breakdown":
            print(f"       * {nc.description_token}")
        elif nc.category == "crisis":
            print(f"       * {nc.description_token}")
        elif nc.category == "absence":
            print(f"       * {nc.description_token}")
        elif nc.category == "arrival":
            if "migration" in nc.description_token:
                parts = nc.description_token.split(":")
                if len(parts) > 1:
                    detail = parts[1].split(">") if ">" in parts[1] else parts[1:]
                    print(f"       * {actors} 迁移")
        elif nc.category == "betrayal":
            print(f"       * {actors} 求助被拒")
        else:
            print(f"       * [{nc.category}] {actors}")


def _print_final_snapshot(npcs: list[NPC], world: World):
    """最终快照：谁在哪里，谁和谁在一起，谁还在撑"""
    print("=" * 55)
    print(f"  Day {world.day} — 最终快照")
    print("=" * 55)

    zones = {}
    for n in npcs:
        zones.setdefault(n.zone, []).append(n)

    for zone_name in world.zones:
        z = world.zones[zone_name]
        agents = zones.get(zone_name, [])
        print(f"\n  {zone_name} ({z.stability.value})")
        print(f"  背景人口:{z.population:.0f} 食物:{z.resources.food:.0f} "
              f"能源:{z.resources.energy:.0f}")

        for n in sorted(agents, key=lambda x: x.fear):
            dom = n.memory.dominant_emotion()
            emotion_str = dom.value if dom else "-"
            grp = n.group_id or "lone"

            # 最重要的关系
            rel = ""
            if n.contacts:
                top_c = max(n.contacts.values(), key=lambda c: c.interaction_count)
                rel = f" ←→{top_c.name}"

            print(f"    {n.name} {n.role:<11s} "
                  f"fear:{n.fear:4.0f} res:{n.resources_held:5.1f} "
                  f"{emotion_str:<10s} {grp}{rel}")


if __name__ == "__main__":
    import sys
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 42
    run_simulation(seed=seed)
