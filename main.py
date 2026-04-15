"""
《宇宙冷漠》- 交互模式
玩家可以介入，也可以摆烂。世界不等你。
"""

import random
import sys

from world import create_default_world, world_tick
from npc import generate_agents, tick_npcs
from history import History
from player import Player


def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else random.randint(0, 99999)
    random.seed(seed)

    world = create_default_world()
    npcs = generate_agents(seed)
    history = History()
    player = Player()

    print(f"《宇宙冷漠》")
    print(f"seed: {seed}")
    print(f"天体赫尔墨斯将在30天后最接近地球。官方撞击概率：87%。")
    print(f"你是{player.zone}的一个普通人。你可以做点什么，也可以什么都不做。")
    print(f"输入 help 查看可用命令。")
    print()

    while world.days_remaining >= 0:
        # === 新的一天 ===
        day = world.day
        remaining = world.days_remaining

        print(f"\n{'='*50}")
        print(f"  第 {day} 天  （剩余 {remaining} 天）")
        print(f"{'='*50}")
        print(player.status_line())

        # 简要显示你所在区域
        zone = world.zones[player.zone]
        here = [n for n in npcs if n.zone == player.zone]
        print(f"{player.zone}: {len(here)}个人在这 | {zone.stability.value}")

        # === 玩家行动阶段 ===
        ap = player.action_points
        actions_taken = 0

        while actions_taken < ap:
            remaining_ap = ap - actions_taken
            prompt = f"\n[{remaining_ap}行动点] > "
            try:
                raw = input(prompt).strip()
            except (EOFError, KeyboardInterrupt):
                print("\n你转身离开了。")
                return

            if not raw:
                continue

            parts = raw.split()
            cmd = parts[0].lower()

            if cmd == "help":
                print_help()
                continue  # help不消耗行动点

            elif cmd == "skip":
                print("你决定什么都不做，等待一天过去。")
                break

            elif cmd == "status":
                print(player.status_line())
                continue

            elif cmd == "look" or cmd == "observe":
                result = player.do_observe(world, npcs)
                print(result)
                actions_taken += 1

            elif cmd == "move":
                if len(parts) < 2:
                    neighbors = world.zones[player.zone].neighbors
                    print(f"可以去: {', '.join(neighbors)}")
                    continue
                target = _match_zone(parts[1], world)
                if target:
                    result = player.do_move(target, world, npcs)
                    print(result)
                    actions_taken += 1
                else:
                    print(f"不认识的地方: {parts[1]}")

            elif cmd == "talk":
                if len(parts) < 2:
                    here = [n for n in npcs if n.zone == player.zone]
                    if here:
                        print("可以交谈: " + " ".join(n.name for n in here))
                    else:
                        print("这里没人")
                    continue
                target = parts[1].upper()
                result = player.do_talk(target, npcs, world)
                print(result)
                actions_taken += 1

            elif cmd == "carry" or cmd == "take":
                amount = float(parts[1]) if len(parts) > 1 else 3.0
                result = player.do_carry(amount, world)
                print(result)
                actions_taken += 1

            elif cmd == "drop":
                amount = float(parts[1]) if len(parts) > 1 else 3.0
                result = player.do_carry(-amount, world)
                print(result)
                actions_taken += 1

            elif cmd == "give":
                if len(parts) < 2:
                    print("give <ID> [数量]")
                    continue
                target = parts[1].upper()
                amount = float(parts[2]) if len(parts) > 2 else 2.0
                result = player.do_give(target, amount, npcs, world)
                print(result)
                actions_taken += 1

            elif cmd == "repair" or cmd == "fix":
                result = player.do_repair(world)
                print(result)
                actions_taken += 1

            elif cmd == "info":
                if player.known_info:
                    print("你知道的消息:")
                    for info in player.known_info:
                        print(f"  - {info}")
                else:
                    print("你什么消息都不知道")
                continue

            elif cmd == "quit" or cmd == "exit":
                print("你离开了。")
                return

            else:
                print(f"不认识的命令: {cmd}  输入 help 查看帮助")

        # === 夜晚结算 ===
        print(f"\n--- 夜晚 ---")

        # NPC行动
        npc_events = tick_npcs(world, npcs)

        # 世界tick
        world_tick(world)

        # 记录历史
        history.process_npc_events(day, npc_events)
        history.process_world_events(day, world.log)

        # 玩家过夜
        player.rest_overnight()

        # 显示夜间发生的重要事
        summary = history.get_day_summary(day)
        notable = [n for n in summary["top_narratives"] if n.importance >= 0.5]
        if notable:
            print("这一天发生了:")
            for nc in notable[:3]:
                _print_narrative(nc)

        # 显示世界层事件
        if world.log:
            for entry in world.log:
                if "停摆" in entry or "寂静" in entry:
                    print(f"  ! {entry}")

    # === 末日 ===
    print(f"\n{'='*50}")
    print(f"  第 {world.day} 天")
    print(f"  赫尔墨斯到达最近点。")
    print(f"{'='*50}")
    print()
    print(f"你在{player.zone}。")
    here = [n for n in npcs if n.zone == player.zone]
    if here:
        print(f"你身边还有{len(here)}个人。")
    else:
        print("你身边没有人。")
    print()


def print_help():
    print("""
命令:
  look / observe  — 观察当前区域
  move <区域>     — 移动（城中/工业/边缘）
  talk <ID>       — 和某人交谈
  carry [数量]    — 从区域拿食物带上
  drop [数量]     — 把身上的食物放到区域
  give <ID> [量]  — 给某人物资
  repair / fix    — 修最差的设施
  skip            — 跳过剩余行动，直接过夜
  info            — 查看已知消息
  status          — 查看自己状态
  help            — 显示本帮助
  quit            — 退出
""")


def _match_zone(s: str, world) -> str | None:
    """模糊匹配区域名"""
    s = s.lower()
    for name in world.zones:
        if s in name.lower() or name.lower().startswith(s):
            return name
    # 简写匹配
    shortcuts = {"城中": "城中区", "工业": "工业区", "边缘": "边缘区",
                 "center": "城中区", "industrial": "工业区", "outskirts": "边缘区",
                 "a": "城中区", "b": "工业区", "c": "边缘区"}
    return shortcuts.get(s)


def _print_narrative(nc):
    if nc.category == "group_formed":
        parts = nc.description_token.split(":")
        members = parts[3] if len(parts) > 3 else ""
        print(f"  一些人聚在了一起 ({members})")
    elif nc.category == "group_dissolved":
        print(f"  一个群体散了 ({','.join(nc.actors)})")
    elif nc.category == "kindness":
        print(f"  有人互相帮助 ({','.join(nc.actors[:2])})")
    elif nc.category == "crisis":
        print(f"  ! {nc.description_token}")
    elif nc.category == "breakdown":
        print(f"  !! {nc.description_token}")
    elif nc.category == "absence":
        print(f"  {nc.description_token}")
    elif nc.category == "betrayal":
        print(f"  有人求助被拒 ({','.join(nc.actors[:2])})")
    elif nc.category == "arrival":
        print(f"  有人迁移了 ({','.join(nc.actors[:2])})")


if __name__ == "__main__":
    main()
