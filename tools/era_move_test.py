# -*- coding: utf-8 -*-
"""每纪元移动自检：逐个纪元快进 -> 建玩家 -> 方向输入 -> 断言位移。"""
import os, sys, time

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(_HERE)
for _p in (_REPO, os.path.join(_REPO, "demo")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from demo.virtual_world import (NohnWorld, WorldConfig, EraCalendar,
                                apply_move_input, _replenish_era_population)

fails = []
for e in EraCalendar.ERAS:
    t0 = time.time()
    w = NohnWorld(WorldConfig(world_size=60, initial_agents=30, initial_resources=80,
                               initial_buildings=8, seed=0))
    w.demo_ff = True
    _lr = 0
    for _ in range(e["start_tick"]):
        w.tick()
        if w._tick - _lr >= w.config.ticks_per_year * 5:
            _replenish_era_population(w)
            _lr = w._tick
    w.demo_ff = False
    p = w.add_player(route="magic")
    _x0 = p.fx
    moved = apply_move_input(p, 1, 0, w.size)
    _dx = p.fx - _x0
    ok = bool(moved) and abs(_dx) >= 1.0
    print("[%s] %-8s tick=%5d movable=%-5s step=%.1f %.1fs"
          % (e["key"], e["name"], e["start_tick"], ok, _dx, time.time() - t0))
    if not ok:
        fails.append(e["key"])

print("failed eras: %s" % (fails or "none"))
sys.exit(1 if fails else 0)
