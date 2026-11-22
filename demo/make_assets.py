# -*- coding: utf-8 -*-
"""即梦生成资产的后处理：assets_src/（原始下载） -> assets/（渲染用）。

1) 地面纹理：裁掉水印角与透视/渐晕边缘，LANCZOS 重采样到 448×448。
2) 建筑/道具/角色立绘：白底 floodfill 抠透明（阈值只吃纯白背景，保留画好的落地软阴影），
   按 alpha bbox 裁紧，缩到目标宽度。
3) 玩家立绘：深色渐变底（不抠透明），先抹掉右下角「即梦AI」白色水印再缩放。

运行：python demo/make_assets.py
"""
import os
from PIL import Image, ImageDraw, ImageChops, ImageFilter

HERE=os.path.dirname(os.path.abspath(__file__))
SRC=os.path.join(HERE,"assets_src")
DST=os.path.join(HERE,"assets")
ART_DIR=os.path.join(HERE,"..","character-art","output")

# (x0,y0,x1,y1) 保留区比例：避开右下水印与上缘透视渐晕；土路只取下半平坦区
TEX_CROPS={
    "tex_grass":  ("tex_grass_v2.png",(0.00,0.06,0.90,0.86)),
    "tex_forest": ("tex_forest.png",  (0.00,0.04,0.90,0.88)),
    "tex_rock":   ("tex_rock.png",    (0.00,0.04,0.90,0.88)),
    "tex_road":   ("tex_road.png",    (0.00,0.52,0.88,0.86)),
    "tex_plaza":  ("tex_plaza.png",   (0.00,0.07,0.90,0.88)),
    "tex_sea":    ("tex_sea.png",     (0.00,0.06,0.92,0.86)),
}
BLD_WIDTH={"bld_house":64,"bld_market":60,"bld_workshop":64,"bld_garden":64,"bld_library":64}
PROP_WIDTH={"prop_pine":36,"prop_oak":40,"prop_bush":26,"prop_rock":28}
CHAR_KEYS=("iris","geat","marduk","elfia","filia","abraham","mingil","edric","ayas")
NPC_KEYS=("sword","knight","mage","warrior","merchant","noble")
CHAR_HEIGHT=52
TEX_SIZE=448

# 玩家立绘：深色渐变底的即梦原图（非透明、不抠图），仅需抹掉右下角白色水印
PLAYER_PORTRAITS={
    "male":"dreamina-df43c371-4ade-4f41-93c6-283e1e81e65d.png",
    "female":"dreamina-32dda9ed-1bc3-46bc-bd87-024d0096c82a.png",
}
PLAYER_HEIGHT=600
# 「即梦AI」白色水印包围盒（两图一致，实测自 numpy）：白笔画像素 x[965,1207) y[1769,1831)
# 外扩 1px 覆盖抗锯齿晕边（实测 x[964,1208) y[1768,1832) 仍有 >90 的过渡像素）
WM_BOX=(964,1768,1208,1832)
WM_PAD=8            # 高斯模糊取样时向外多留的上下文宽度
WM_BLUR=4           # 接缝柔化半径


def make_textures():
    os.makedirs(DST,exist_ok=True)
    for out,(src,(x0,y0,x1,y1)) in TEX_CROPS.items():
        path=os.path.join(SRC,src)
        if not os.path.exists(path):
            print("tex %-10s SKIP（缺 %s，等待生成）"%(out,src)); continue
        im=Image.open(path).convert("RGB")
        W,H=im.size
        im=im.crop((int(W*x0),int(H*y0),int(W*x1),int(H*y1)))
        im=im.resize((TEX_SIZE,TEX_SIZE),Image.LANCZOS)
        im.save(os.path.join(DST,out+".png"))
        print("tex %-10s <- %s %s"%(out,src,im.size))


def cutout(name,target_w,target_h=None):
    path=os.path.join(SRC,name+".png")
    if not os.path.exists(path):
        print("bld %-12s SKIP（缺 %s，等待生成）"%(name,name+".png")); return
    im=Image.open(path).convert("RGBA")
    im=im.resize((1024,1024),Image.LANCZOS)          # 抠图在 1024 上做，足够 64px 落地
    W,H=im.size
    seeds=[(3,3),(W-4,3),(3,H-4),(W-4,H-4),(W//2,3),(3,H//2),(W-4,H//2)]
    for sx,sy in seeds:
        if im.getpixel((sx,sy))[3]>0 and min(im.getpixel((sx,sy))[:3])>=200:
            ImageDraw.floodfill(im,(sx,sy),(255,255,255,0),thresh=60)
    bbox=im.split()[3].getbbox()
    if bbox is None:
        print("bld %-12s FAIL: 全透明"%(name,)); return
    pad=8
    box=(max(0,bbox[0]-pad),max(0,bbox[1]-pad),min(W,bbox[2]+pad),min(H,bbox[3]+pad))
    im=im.crop(box)
    w,h=im.size
    if target_h:                                  # 角色按身高归一，避免高矮不齐
        th=target_h; tw=max(1,round(w*th/h))
    else:
        tw=target_w; th=max(1,round(h*tw/w))
    im=im.resize((tw,th),Image.LANCZOS)
    im.save(os.path.join(DST,name+".png"))
    print("bld %-12s %s  (from bbox %s)"%(name,im.size,bbox))


def glow_cutout(name):
    """黑底辉光资产（天穹裂痕）：max(r,g,b) 作 alpha——黑底全透、亮芯不透明。"""
    path=os.path.join(SRC,name+".png")
    if not os.path.exists(path):
        print("sky %-10s SKIP（缺 %s，等待生成）"%(name,name)); return
    im=Image.open(path).convert("RGB")
    r,g,b=im.split()
    im.putalpha(ImageChops.lighter(ImageChops.lighter(r,g),b))
    os.makedirs(DST,exist_ok=True)
    im.save(os.path.join(DST,name+".png"))
    print("sky %-10s %s"%(name,im.size))


def _near_white_count(im):
    """统计「近白且低色度」像素数——即水印笔画（皮革/布料高光有色相，不计入）。"""
    r,g,b=im.split()
    mx=ImageChops.lighter(ImageChops.lighter(r,g),b)
    mn=ImageChops.darker(ImageChops.darker(r,g),b)
    sat=ImageChops.subtract(mx,mn)
    bright=mn.point(lambda v:255 if v>170 else 0)
    flat=sat.point(lambda v:255 if v<40 else 0)
    mask=ImageChops.multiply(bright,flat)
    return mask.histogram()[255]     # 掩码非 0 即 255，histogram[255] 即像素个数


def _repair_watermark(im):
    """抹掉右下角「即梦AI」白色水印。

    深色渐变底上做水平镜像填充：取同高、底部对侧的纯背景（x' = W-1-x），
    再用左右邻列做行内线性渐变对齐 + 局部高斯模糊，消除接缝。
    镜像源若本身含白笔画，则退化为「左邻列像素向右线性衰减填充」。
    """
    W,H=im.size
    x0,y0,x1,y1=WM_BOX
    if x1>W or y1>H:                       # 图太小/版本不符：不动
        return im
    w=x1-x0; h=y1-y0
    px=im.load()
    src=im.crop((W-x1,y0,W-x0,y1)).transpose(Image.FLIP_LEFT_RIGHT)   # 镜像源 = 底部对侧
    src_clean=_near_white_count(src)==0 and max(src.getextrema()[c][1] for c in range(3))<90
    left=[px[x0-1,y] for y in range(y0,y1)]
    right=[px[x1,y] for y in range(y0,y1)]
    fill=src.load()
    out=Image.new("RGB",(w,h))
    opx=out.load()
    for y in range(h):
        L=left[y]; R=right[y]
        if src_clean:
            row0=fill[0,y]; rowN=fill[w-1,y]
            base=[fill[i,y] for i in range(w)]
        else:                             # 兜底：左邻列像素向右线性衰减填充
            row0=L; rowN=L
            base=[L]*w
        a=[L[c]-row0[c] for c in range(3)]
        b=[R[c]-rowN[c] for c in range(3)]
        for i in range(w):
            t=i/float(w-1)
            opx[i,y]=tuple(max(0,min(255,int(round(base[i][c]+a[c]+(b[c]-a[c])*t)))) for c in range(3))
    work=im.copy()
    work.paste(out,(x0,y0))
    # 只对 ROI 做轻微高斯模糊以消除接缝（取样时向外借上下文，避免边界变暗）
    reg=work.crop((x0-WM_PAD,y0-WM_PAD,x1+WM_PAD,y1+WM_PAD)).filter(ImageFilter.GaussianBlur(WM_BLUR))
    work.paste(reg.crop((WM_PAD,WM_PAD,WM_PAD+w,WM_PAD+h)),(x0,y0))
    return work


def make_player_portraits():
    """玩家立绘：深色渐变底原图 -> 抹掉右下角白色水印 -> 缩放到 2:3 立绘。

    与 cutout() 不同：这两张是深色底，不能走白底 floodfill（会把人物抠空），
    因此保留不透明背景，只做水印修复 + 等比缩放。
    """
    os.makedirs(DST,exist_ok=True)
    for key,src in PLAYER_PORTRAITS.items():
        path=os.path.join(ART_DIR,src)
        if not os.path.exists(path):
            print("ply %-7s SKIP（缺 %s，等待生成）"%(key,src)); continue
        im=Image.open(path).convert("RGB")
        im=_repair_watermark(im)
        W,H=im.size
        th=PLAYER_HEIGHT
        tw=max(1,round(W*th/H))
        im=im.resize((tw,th),Image.LANCZOS)
        im.save(os.path.join(DST,"player_%s.png"%key))
        print("ply %-7s <- %s %s"%(key,src,im.size))


if __name__=="__main__":
    make_textures()
    for name,tw in BLD_WIDTH.items():
        cutout(name,tw)
    for name,tw in PROP_WIDTH.items():
        cutout(name,tw)
    for k in CHAR_KEYS:
        cutout("char_"+k,None,target_h=CHAR_HEIGHT)
    for k in NPC_KEYS:
        cutout("npc_"+k,None,target_h=CHAR_HEIGHT)
    glow_cutout("sky_rift")
    make_player_portraits()
    print("done ->",DST)
