# -*- coding: utf-8 -*-
"""Blender headless：把 Hyper3D 绑骨 glb 的每段动画渲染成 2D 精灵帧（透明底 PNG）。

用法（由父进程调用）：
  blender.exe -b -P tools/render_player_frames.py -- <glb路径> <输出目录> [帧数=8]

相机：正交前视（与 demo 精灵观感一致），角色全身入画；
引擎：Cycles CPU（后台模式不依赖 GPU 的稳妥路径）；
输出：<动画名>_<序号>.png，RGBA 透明底，512 高（后续 PIL 再裁剪缩放）。
"""
import bpy
import os
import sys
import math

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
GLB = argv[0]
OUT = argv[1]
NFRAMES = int(argv[2]) if len(argv) > 2 else 8

RES_W, RES_H = 384, 512

# 动作名 -> 输出短名（Hyper3D 预设 id 或友好名，子串匹配）
ANIM_MAP = [
    ("000090", "idle"), ("idle", "idle"),
    ("000069", "walk"), ("walking", "walk"),
    ("000049", "run"), ("running", "run"),
    ("000025", "happy"), ("happy_idle", "happy"),
]

os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 48
scene.render.resolution_x = RES_W
scene.render.resolution_y = RES_H
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.world = bpy.data.worlds.new("w")
scene.world.use_nodes = False
scene.world.color = (0.25, 0.27, 0.32)

# 找带动画的物体（armature）
anim_obj = None
for ob in bpy.context.scene.objects:
    if ob.animation_data and ob.animation_data.action:
        anim_obj = ob
        break
if anim_obj is None:
    for ob in bpy.context.scene.objects:
        if ob.type == "ARMATURE":
            anim_obj = ob
            break
print("[frames] anim object:", anim_obj.name if anim_obj else None)

# 相机：正交前视
cam_data = bpy.data.cameras.new("cam")
cam_data.type = "ORTHO"
cam_data.ortho_scale = 2.0
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
cam.location = (0.0, -6.0, 0.95)
cam.rotation_euler = (math.radians(90), 0.0, 0.0)  # 水平朝 +Y 看
scene.camera = cam

# 灯：主光（前上方）+ 补光
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 4.0
sun.data.angle = math.radians(20)
sun.location = (2.0, -4.0, 4.0)
sun.rotation_euler = (math.radians(35), math.radians(15), 0.0)
scene.collection.objects.link(sun)
fill = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "SUN"))
fill.data.energy = 1.6
fill.location = (-3.0, -3.0, 2.0)
fill.rotation_euler = (math.radians(50), 0.0, math.radians(200))
scene.collection.objects.link(fill)

# 把角色移到相机视野（原点附近、脚踩 z=0：gltf 常已归一，这里再保险一次）
if anim_obj:
    for ob in scene.objects:
        if ob.type in ("MESH", "ARMATURE"):
            ob.select_set(True)
    # 统计包围盒
    import mathutils
    bb_min = mathutils.Vector((1e9, 1e9, 1e9))
    bb_max = mathutils.Vector((-1e9, -1e9, -1e9))
    for ob in scene.objects:
        if ob.type in ("MESH", "ARMATURE"):
            for c in ob.bound_box:
                w = ob.matrix_world @ mathutils.Vector(c)
                bb_min.x = min(bb_min.x, w.x); bb_max.x = max(bb_max.x, w.x)
                bb_min.y = min(bb_min.y, w.y); bb_max.y = max(bb_max.y, w.y)
                bb_min.z = min(bb_min.z, w.z); bb_max.z = max(bb_max.z, w.z)
    cx = (bb_min.x + bb_max.x) / 2
    cz = (bb_min.z + bb_max.z) / 2
    cam_data.ortho_scale = max(2.0, (bb_max.z - bb_min.z) * 1.25)
    cam.location = (cx, -6.0, cz)
    print("[frames] bbox z=%.2f..%.2f ortho=%.2f" % (bb_min.z, bb_max.z, cam_data.ortho_scale))

actions = list(bpy.data.actions)
print("[frames] actions:", [a.name for a in actions])

rendered = 0
for act in actions:
    short = None
    for key, name in ANIM_MAP:
        if key in act.name.lower():
            short = name
            break
    if short is None:
        continue
    if anim_obj.animation_data is None:
        anim_obj.animation_data_create()
    anim_obj.animation_data.action = act
    end = int(act.frame_range[1])
    start = int(act.frame_range[0])
    span = max(1, end - start)
    for i in range(NFRAMES):
        f = start + int(round(i * span / NFRAMES)) % span
        scene.frame_set(f)
        scene.render.filepath = os.path.join(OUT, "%s_%02d.png" % (short, i))
        bpy.ops.render.render(write_still=True)
        rendered += 1
    print("[frames] done %s (%d..%d)" % (short, start, end))

print("[frames] total rendered:", rendered)
