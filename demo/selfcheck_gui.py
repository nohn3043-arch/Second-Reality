# -*- coding: utf-8 -*-
"""GUI 主循环回归自检（无头，事件注入驱动）。

背景（2026-11-29 审查 A3）：此前自检只走 screenshot/ui-preview 分支，
绕过 while 主循环——clock.get_ticks 误用（进图即崩）类回归全部漏检。
本脚本把主循环纳入自动化：无头启动 run_gui，按帧序注入真实 KEYDOWN
事件流（帮助/角色屏/技能/拾取/切磋/死亡重开），断言不崩 + 核心不变量。

用法：python demo/selfcheck_gui.py   （退出码 0=全部通过）
"""
import os, sys, time
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pygame
import virtual_world as vw

PASS = []
def ok(name, cond):
    PASS.append((name, bool(cond)))
    print("[%-6s] %s" % ("PASS" if cond else "FAIL", name))

# ---- 事件注入器：按 flip 序号投放预排 KEYDOWN 序列 ----
_QUEUE = []          # [(flip_no, pygame KEYDOWN Event)]
_flipn = [0]
_orig_get = pygame.event.get
def _fake_get():
    evs = list(_orig_get())
    while _QUEUE and _QUEUE[0][0] <= _flipn[0]:
        _, ev = _QUEUE.pop(0)
        evs.append(ev)
    return evs
pygame.event.get = _fake_get

_orig_flip = pygame.display.flip
def _fake_flip():
    _flipn[0] += 1
    return _orig_flip()
pygame.display.flip = _fake_flip

def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0)

# ---- 用例 1：热键风暴（帮助开合 / 角色屏 / 技能 / 拾取 / 切磋 / 交互 / Esc）----
cfg = vw.WorldConfig(world_size=vw.WORLD_SIZE, initial_agents=30, initial_resources=350,
                     initial_buildings=8, seed=42, ticks_per_year=vw.GUI_TPY)
q = []
for i, k in enumerate((pygame.K_h, pygame.K_h,            # 帮助开→关
                       pygame.K_k, pygame.K_ESCAPE,       # 角色屏开→关
                       pygame.K_f,                        # F 拾取/对话二合一
                       pygame.K_j, pygame.K_j,            # 任务列表弹窗开→关
                       pygame.K_TAB, pygame.K_TAB,        # TAB 别名开→关
                       pygame.K_1, pygame.K_2,            # 技能栏施放（默认木剑式/魔力弹）
                       pygame.K_e,                        # 曲线图开关（E 已让位给 F）
                       pygame.K_r,                        # 切磋（无目标分支）
                       pygame.K_i, pygame.K_v, pygame.K_n)):  # 显示开关群
    q.append((10 + i * 12, key(k)))
_QUEUE.extend(q)
vw.run_gui(seed=42, max_ticks=12, config=cfg, auto_birth=True)
ok("热键风暴 12 tick 不崩（帮助/角色屏/技能/拾取/切磋/交互/显示开关）", _flipn[0] > 100)

# ---- 用例 2：死亡结算与 F5 重开（寿命路径强制触发）----
w = vw.NohnWorld(vw.WorldConfig(world_size=24, initial_agents=4, initial_resources=30,
                                initial_buildings=1, seed=42))
p = w.add_player(route="magic")
p.age = 999
w.tick()
ok("寿命透支扣血生效（age≥寿限 → HP 下降）", p.hp < 100.0)
p.hp = 2.0
evs = w.tick()
ok("寿命死亡触发 hp_overdraw 且 alive=False",
   any(e.etype.value == "death" and e.data.get("cause") == "hp_overdraw" for e in evs)
   and not p.alive)

# ---- 用例 3：统一时钟（1 游戏小时 = 2 现实小时 → 1 现实秒 = 0.5 游戏秒）----
ok("时钟换算：10 现实秒 = 5 游戏秒", (10*365*24*3600)//vw.GUI_TPY == 5)
ok("时钟换算：2 现实小时 = 1 游戏小时", (7200*365*24*3600)//vw.GUI_TPY == 3600)
w_t = vw.NohnWorld(vw.WorldConfig(world_size=24, initial_agents=4, initial_resources=30,
                                  initial_buildings=1, seed=42, ticks_per_year=vw.GUI_TPY))
p2 = w_t.add_player(route="magic")
a0, hp0 = p2.age, p2.hp
for _ in range(120):
    w_t.tick()
ok("120 tick（1 游戏分钟）年龄不变、HP 不变", p2.age == a0 and p2.hp == hp0)

# ---- 用例 4：资源密度与拾取语义 ----
cfg2 = vw.build_demo_config(agents=30, world_size=vw.WORLD_SIZE, seed=0)
ok("GUI 配置初始资源 350 / 上限 16%", cfg2.initial_resources == 350
   and int(cfg2.world_size ** 2 * 0.16) == 2304)
w3 = vw.NohnWorld(vw.WorldConfig(world_size=24, initial_agents=4, initial_resources=30,
                                 initial_buildings=1, seed=42))
p3 = w3.add_player(route="magic")
r = w3.resources[0]
p3.fx, p3.fy = float(r["pos"][0]), float(r["pos"][1])
rt, g = p3.gather(w3)
ok("站上资源格拾取成功（类型+数量>0）", rt is not None and g > 0)

# ---- 用例 5：战斗结算（不限位阶）与键位唯一性 ----
w4 = vw.NohnWorld(vw.WorldConfig(world_size=24, initial_agents=4, initial_resources=30,
                                 initial_buildings=1, seed=42))
p4 = w4.add_player(route="magic")
t4 = [x for x in w4.agents if x.alive and x.aid != p4.pid][0]
t4.pos.x = p4.fx + 1; t4.pos.y = p4.fy
sk = {"name": "剑域", "track": "sword", "rank": 9, "power": 60.0, "cost": 30, "cost_type": "energy"}
r4 = w4.resolve_duel(p4, t4, sk=sk)
ok("1 阶玩家可施放 9 阶技能（不设位阶限制）", r4 is not None and r4["dmg"] > 0)
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "virtual_world.py"),
           encoding="utf-8").read()
keys = __import__("re").findall(r"pygame\.K_[a-z0-9]+",
                                src[src.find("KEYBINDS=["):src.find("KEY_ALIAS=")])
from collections import Counter
ok("KEYBINDS 无重复键位", [k for k, c in Counter(keys).items() if c > 1] == [])

# ---- 汇总 ----
fails = [n for n, c in PASS if not c]
print("\n==== GUI 自检：%d/%d 通过 ====" % (len(PASS) - len(fails), len(PASS)))
if fails:
    print("失败项：", fails)
    sys.exit(1)
print("ALL GUI SELF-CHECKS PASSED")
