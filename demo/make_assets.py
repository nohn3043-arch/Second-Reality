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
    "tex_sand":   ("tex_sand.png",   (0.00,0.00,1.00,1.00)),   # Poly Haven coast_sand_01 CC0：无水印，全幅保留（裁剪会破坏无缝平铺）
    # 地形变体（Poly Haven CC0，全幅保留）：均色对齐到主纹理（VAR_MATCH）
    "tex_grass_b":  ("tex_grass_b.png",  (0.00,0.00,1.00,1.00)),
    "tex_forest_b": ("tex_forest_b.png", (0.00,0.00,1.00,1.00)),
    "tex_rock_b":   ("tex_rock_b.png",   (0.00,0.00,1.00,1.00)),
    "tex_grass_2":  ("tex_grass_2.png",  (0.00,0.00,1.00,1.00)),
    "tex_grass_3":  ("tex_grass_3.png",  (0.00,0.00,1.00,1.00)),
    "tex_forest_2": ("tex_forest_2.png", (0.00,0.00,1.00,1.00)),
    "tex_rock_2":   ("tex_rock_2.png",   (0.00,0.00,1.00,1.00)),
}
BLD_WIDTH={"bld_house":96,"bld_market":90,"bld_workshop":96,"bld_garden":96,"bld_library":96}
PROP_WIDTH={"prop_pine":54,"prop_oak":60,"prop_bush":39,"prop_rock":42}
CHAR_KEYS=("iris","geat","marduk","elfia","filia","abraham","mingil","edric","ayas","shanla")
NPC_KEYS=("sword","knight","mage","warrior","merchant","noble")
CHAR_HEIGHT=96
TEX_SIZE=512

# 玩家立绘：深色渐变底的即梦原图（非透明、不抠图），仅需抹掉右下角白色水印
PLAYER_PORTRAITS={
    "male":"dreamina-df43c371-4ade-4f41-93c6-283e1e81e65d.png",
    "female":"dreamina-32dda9ed-1bc3-46bc-bd87-024d0096c82a.png",
}
PLAYER_HEIGHT=900
# 「即梦AI」白色水印包围盒（两图一致，实测自 numpy）：白笔画像素 x[965,1207) y[1769,1831)
# 外扩 1px 覆盖抗锯齿晕边（实测 x[964,1208) y[1768,1832) 仍有 >90 的过渡像素）
WM_BOX=(964,1768,1208,1832)
WM_PAD=8            # 高斯模糊取样时向外多留的上下文宽度
WM_BLUR=4           # 接缝柔化半径


def _pnoise(w,h,cells,seed):
    """可平铺（环形格点）值噪声：0..255 灰度图，四边无缝。"""
    import random
    rnd=random.Random(seed)
    lat=[[rnd.random() for _ in range(cells)] for _ in range(cells)]
    img=Image.new("L",(w,h)); px=img.load()
    for y in range(h):
        fy=y/float(h)*cells; yi=int(fy); ty=fy-yi; ty=ty*ty*(3-2*ty)
        y0=yi%cells; y1=(y0+1)%cells
        for x in range(w):
            fx=x/float(w)*cells; xi=int(fx); tx=fx-xi; tx=tx*tx*(3-2*tx)
            x0=xi%cells; x1=(x0+1)%cells
            v=(lat[y0][x0]*(1-tx)+lat[y0][x1]*tx)*(1-ty)+(lat[y1][x0]*(1-tx)+lat[y1][x1]*tx)*ty
            px[x,y]=int(v*255)
    return img


def _synth_grass(src):
    """用 AI 草皮的**平均色**做底，重新合成一张无棋盘、可无缝平铺的草皮。

    原 tex_grass 源图整张就是 64px 明暗棋盘（AI 画草地时的图案化产物），
    任何“抹平”都会留下残影；直接换成程序化草皮更干净：多倍频值噪声定大色调，
    短草叶笔画提供细节，笔画跨边界重复绘制保证四边无缝。"""
    import random
    W,H=src.size
    mean=src.resize((1,1),Image.BOX).getpixel((0,0))
    # 压暗 / 去黄：AI 草皮均色偏亮黄绿，直接沿用会整岛发荧光
    base=(min(255,int(mean[0]*0.80)),min(255,int(mean[1]*0.86)),min(255,int(mean[2]*0.74)))
    n1=_pnoise(W,H,6,7); n2=_pnoise(W,H,18,11); n3=_pnoise(W,H,48,13)
    p1,p2,p3=n1.load(),n2.load(),n3.load()
    out=Image.new("RGB",(W,H)); po=out.load()
    for y in range(H):
        for x in range(W):
            v=(p1[x,y]*0.45+p2[x,y]*0.35+p3[x,y]*0.20)/255.0   # 0..1 低频起伏
            k=0.84+0.30*v
            po[x,y]=(min(255,int(base[0]*k)),min(255,int(base[1]*k)),min(255,int(base[2]*k)))
    dr=ImageDraw.Draw(out)
    rnd=random.Random(23)
    for _ in range(5200):                    # 草叶：短笔画，深浅两档交替
        x=rnd.randrange(W); y=rnd.randrange(H)
        ln=rnd.randint(2,6); dx=rnd.choice((-1,0,0,1)); dy=rnd.choice((1,2))
        _d=rnd.randint(0,1)
        col=((52,104,42) if _d==0 else (86,146,60))
        col=(col[0]+rnd.randint(-8,8),col[1]+rnd.randint(-8,10),col[2]+rnd.randint(-6,8))
        for ox in (0,-W,W):
            for oy in (0,-H,H):
                dr.line((x+ox,y+oy,x+ox+dx*ln,y+oy+dy*ln),fill=col,width=1)
    for _ in range(1200):                    # 亮草尖
        x=rnd.randrange(W); y=rnd.randrange(H)
        col=(rnd.randint(150,192),rnd.randint(196,228),rnd.randint(104,140))
        for ox in (0,-W,W):
            for oy in (0,-H,H):
                dr.point((x+ox,y+oy),fill=col)
    return out


VAR_MATCH={"tex_grass_b":"tex_grass","tex_forest_b":"tex_forest","tex_rock_b":"tex_rock",
           "tex_grass_2":"tex_grass","tex_grass_3":"tex_grass",
           "tex_forest_2":"tex_forest","tex_rock_2":"tex_rock"}


def _mean_rgb(im):
    return im.resize((1,1),Image.BOX).getpixel((0,0))


def _match_mean(im,mean_ref):
    """逐通道把 im 的均色对齐到 mean_ref（RGB 元组）：CC0 实拍变体压向已定稿贴图的基调，
    避免混铺时出现色块断层。因子限幅 0.55..1.8，保留变体自身的明暗结构。"""
    mr=_mean_rgb(im); mf=mean_ref
    bands=[]
    for c in range(3):
        f=max(0.55,min(1.8,(mf[c]+8.0)/(mr[c]+8.0)))
        bands.append(im.split()[c].point(lambda v,f=f:max(0,min(255,int(v*f)))))
    return Image.merge(im.mode,bands)


# CC0 道具立绘（assets_src/props_cc0/，Kenney / OpenGameArt，来源与许可见同目录 CREDITS.md）
# 像素风小图用 NEAREST 放大保硬边；大图用 LANCZOS。均已带透明通道，裁 alpha bbox 后缩放。
# target=("w",宽) 或 ("h",高)：灯柱按高度归一，其余按宽。
PROP_CC0={
    "prop_stump":      ("prop_stump_kenney_medievalrts.png",("w",46),"near"),
    "prop_lantern":    ("prop_lanternpole_oga.png",("h",86),"near"),
    "prop_signpost":   ("prop_sign_post_oga.png",("w",44),"near"),
    "prop_signpost2":  ("prop_sign_crossroad_oga.png",("w",44),"near"),
    "prop_fence":      ("prop_woodfence_plain_oga.png",("w",66),"near"),
    "prop_fence2":     ("prop_woodfence_vine_oga.png",("w",66),"near"),
    "prop_flowerbed":  ("prop_flowerbed_orange_oga.png",("w",48),"smooth"),
    "prop_flowerbed2": ("prop_flowerbed_pink_oga.png",("w",48),"smooth"),
}

# 纪元艺术字标题（与 virtual_world.EraCalendar.ERAS / ERA_COL 保持同步；用户口径：字体维持微软雅黑粗体）
# 艺术感全部来自渲染处理：渐变填充、多层描边、辉光、逐字波动、纹饰。
ERA_TITLES=[
    ("genesis","神代",(180,138,240)),
    ("theocracy","天神教初立",(244,208,124)),
    ("schism","天穹裂变",(124,200,212)),
    ("academy","魔法学院纪",(112,168,244)),
    ("mingyir","明伊尔纪",(244,152,122)),
    ("ayyas","阿亚斯纪",(230,124,154)),
    ("alpha","阿尔法纪元",(126,240,186)),
]

def _art_char_layers(ch,font,col):
    """单字艺术化：返回 (char_rgba, silhouette)。2x 超采样。"""
    SS=2
    pad=10*SS
    bbox=font.getbbox(ch)
    cw=bbox[2]-bbox[0]+2*pad; chh=bbox[3]-bbox[1]+2*pad
    ox=pad-bbox[0]; oy=pad-bbox[1]
    # 硅 silhouette（无描边）
    sil=Image.new("L",(cw,chh),0)
    ImageDraw.Draw(sil).text((ox,oy),ch,255,font=font)
    # 身体：竖向渐变（亮→纪元色→暗）填充
    top=tuple(min(255,int(c*0.35+170)) for c in col)
    bot=tuple(max(0,int(c*0.72)) for c in col)
    grad=Image.new("RGB",(cw,chh))
    gp=grad.load()
    for y in range(chh):
        t=y/max(1,chh-1)
        mid=(1-t)
        row=tuple(int(top[c]*(1-mid*0.45)+col[c]*(mid*0.45)+bot[c]*t) for c in range(3))
        for x in range(cw): gp[x,y]=row
    body=Image.new("RGBA",(cw,chh),(0,0,0,0))
    body.paste(grad,(0,0),sil)
    # 深色粗描边（5→3：用户反馈艺术字太粗，收细外描边）
    outl=Image.new("RGBA",(cw,chh),(0,0,0,0))
    ImageDraw.Draw(outl).text((ox,oy),ch,(16,20,42,255),font=font,stroke_width=3*SS//2,stroke_fill=(16,20,42,255))
    # 奶油色内圈（3→2，同步收细）
    rim=Image.new("RGBA",(cw,chh),(0,0,0,0))
    ImageDraw.Draw(rim).text((ox,oy),ch,(255,244,210,255),font=font,stroke_width=2*SS//2,stroke_fill=(255,244,210,255))
    # 顶部高光 / 底部暗缘（错位 silhouette，只在边绿露出）
    hi=Image.new("RGBA",(cw,chh),(0,0,0,0)); hi.paste((255,250,232,235),(0,0),_shift_mask(sil,0,-2))
    lo=Image.new("RGBA",(cw,chh),(0,0,0,0)); lo.paste((10,14,34,150),(0,0),_shift_mask(sil,0,3))
    ch_img=Image.new("RGBA",(cw,chh),(0,0,0,0))
    ch_img.alpha_composite(hi)
    ch_img.alpha_composite(lo)
    ch_img.alpha_composite(outl)
    ch_img.alpha_composite(rim)
    ch_img.alpha_composite(body)
    return ch_img,sil

def _shift_mask(mask,dx,dy):
    out=Image.new("L",mask.size,0)
    out.paste(mask,(dx,dy))
    return out

def _art_title_batch(titles,prefix):
    """横排艺术字标题批量生成（纪元/界面标题共用管线）。两遍法定宽，保末字完整。"""
    import math
    for fnt in (r"C:\Windows\Fonts\msyhbd.ttc",r"C:\Windows\Fonts\Dengb.ttf",r"C:\Windows\Fonts\simhei.ttf"):
        if os.path.exists(fnt): break
    from PIL import ImageFont
    SS=2; CH=44   # 目标字高 44px（面板内按宽度缩放，宁大勿小）
    for key,name,col in titles:
        font=ImageFont.truetype(fnt,CH*SS)
        # 两遍法：先渲染全部字层拿实际尺寸，再按实际总宽定画布（固定估算曾把
        # 长名最后一个字裁掉——「阿尔法纪元」的「元」被吞，用户反馈 2026-11-27）
        layers=[]
        for i,ch in enumerate(name):
            img,sil=_art_char_layers(ch,font,col)
            rot=2.2 if i%2==0 else -2.2
            img=img.rotate(rot,resample=Image.BICUBIC,expand=True)
            layers.append(img)
        adv=[int(l.width*0.94) for l in layers]
        W=20*SS+sum(adv[:-1])+layers[-1].width+20*SS
        H=int(CH*SS*1.9)+30
        canvas=Image.new("RGBA",(int(W),int(H)),(0,0,0,0))
        x=20*SS
        for i,img in enumerate(layers):
            dy=int(math.sin(i*0.9)*4*SS)            # 逐字基线 sin 波（手工排布感）
            # 辉光：silhouette 模糊后纪元色染色（旋转后的字层 alpha 作剪影）
            glow=Image.new("RGBA",img.size,(0,0,0,0))
            glow.paste(col+(255,),(0,0),img.split()[3])
            glow=glow.filter(ImageFilter.GaussianBlur(7*SS))
            canvas.alpha_composite(glow,(x,int((H-img.height)//2)+dy))
            canvas.alpha_composite(img,(x,int((H-img.height)//2)+dy))
            x+=int(img.width*0.94)
        # 投影：整体 silhouette 偏移模糊
        shadow=Image.new("RGBA",canvas.size,(0,0,0,0))
        shadow.paste((6,8,18,110),(0,0),canvas.split()[3])
        shadow=shadow.filter(ImageFilter.GaussianBlur(4*SS)).transform(canvas.size,Image.AFFINE,(1,0,0,0,1,-4*SS))
        out=Image.new("RGBA",canvas.size,(0,0,0,0))
        out.alpha_composite(shadow)
        out.alpha_composite(canvas)
        # 下划线纹饰：金色渐细线 + 中央菱形 + 两端圆点
        dr=ImageDraw.Draw(out)
        ly=H-14*SS; x0=18*SS; x1=x-10*SS
        G=(236,196,120)
        dr.line((x0,ly,x1,ly),fill=G+(210,),width=2)
        dr.line((x0+2,ly-2,x0+2,ly+2),fill=G+(255,))
        dr.line((x1-2,ly-2,x1-2,ly+2),fill=G+(255,))
        cx=(x0+x1)//2
        dr.polygon([(cx,ly-5),(cx+5,ly),(cx,ly+5),(cx-5,ly)],fill=G+(255,))
        dr.polygon([(cx,ly-3),(cx+3,ly),(cx,ly+3),(cx-3,ly)],fill=(255,244,210,255))
        for dx in (-10,-6,6,10):
            dr.ellipse((cx+dx*SS-2,ly-2,cx+dx*SS+2,ly+2),fill=G+(180,))
        out.save(os.path.join(DST,"%s_%s.png"%(prefix,key)))
        print("art-title %s/%-10s %s"%(prefix,key,out.size))


def make_era_titles():
    """预渲染纪元艺术字标题 -> assets/era_title_<key>.png。"""
    _art_title_batch(ERA_TITLES,"era_title")

UI_TITLES=[("birth","降生抽签",(236,196,120)),("route","选择路线",(236,196,120))]

def make_ui_titles():
    """预渲染开局屏界面标题艺术字 -> assets/ui_title_<key>.png。"""
    _art_title_batch(UI_TITLES,"ui_title")


def make_props_cc0():
    base=os.path.join(SRC,"props_cc0")
    if not os.path.isdir(base):
        print("props_cc0 SKIP（目录不存在）"); return
    for name,(src,target,mode) in PROP_CC0.items():
        path=os.path.join(base,src)
        if not os.path.exists(path):
            print("prop %-16s SKIP（缺 %s）"%(name,src)); continue
        im=Image.open(path).convert("RGBA")
        bbox=im.split()[3].getbbox()
        if bbox: im=im.crop(bbox)
        w,h=im.size
        if target[0]=="h":
            th=target[1]; tw=max(1,round(w*th/h))
        else:
            tw=target[1]; th=max(1,round(h*tw/w))
        rs=Image.NEAREST if mode=="near" else Image.LANCZOS
        im=im.resize((tw,th),rs)
        im.save(os.path.join(DST,name+".png"))
        print("prop %-16s <- %s %s"%(name,src,im.size))


# 玩家 3D 精灵帧（Hyper3D 图生 3D + 绑骨，Blender 离线渲染，tools/render_player_frames.py）
# 每角色 4 段动画 × 8 帧；按（角色+动画）统一包围盒裁剪，保证帧间锚点稳定（不抖）。
PLAYER_ANIM_H=104   # 落地身高（居民 96，玩家略高一眼可辨）

ROMAN=["I","II","III","IV","V","VI","VII"]

def _era_year_txt(y):
    if y>=10000: return "距今 %.0f 亿年"%(y/10000.0)
    if y>0: return "距今 %d 万年"%y
    return "当下"

def make_era_cards():
    """纪元选择屏「时代长廊」卡片（竖排艺术字纪元名 + 纪元色渐变框 + 角饰 + 星尘）
    -> assets/era_card_<key>.png（显示 264×376，2x 渲染保锐度）。"""
    for fnt in (r"C:\Windows\Fonts\msyhbd.ttc",r"C:\Windows\Fonts\Dengb.ttf",r"C:\Windows\Fonts\simhei.ttf"):
        if os.path.exists(fnt): break
    for fnt2 in (r"C:\Windows\Fonts\msyh.ttc",r"C:\Windows\Fonts\Deng.ttf"):
        if os.path.exists(fnt2): break
    from PIL import ImageFont
    import math as _m
    DW,DH=264,376                     # 显示尺寸
    SS=2; W,H=DW*SS,DH*SS
    for idx,(key,name,col) in enumerate(ERA_TITLES):
        canvas=Image.new("RGBA",(W,H),(0,0,0,0))
        # 外框：渐变填充 → 内面板挖空 = 渐变环
        grad=Image.new("RGB",(W,H))
        gp=grad.load()
        top=tuple(min(255,int(c*0.5+140)) for c in col); bot=tuple(max(0,int(c*0.42)) for c in col)
        for y in range(H):
            t=y/(H-1)
            row=tuple(int(top[c]*(1-t)+bot[c]*t) for c in range(3))
            for x in range(W): gp[x,y]=row
        frame=Image.new("L",(W,H),0)
        ImageDraw.Draw(frame).rounded_rectangle((8,8,W-8,H-8),radius=22*SS,fill=255)
        canvas.paste(grad,(0,0),frame)
        panel=Image.new("L",(W,H),0)
        ImageDraw.Draw(panel).rounded_rectangle((8+7*SS,8+7*SS,W-8-7*SS,H-8-7*SS),radius=18*SS,fill=255)
        dark=Image.new("RGBA",(W,H),(16,20,40,255))
        # 面板底色带轻微纪元色晕（顶部染色 12%）
        tint=Image.new("RGBA",(W,H),(0,0,0,0))
        tint.paste(tuple(int(c*0.32) for c in col)+(70,),(0,0),panel)
        dark.alpha_composite(tint)
        canvas.paste(dark,(0,0),panel)
        pp=canvas.load()
        rnd=_m.sin(idx*7.3)*43758.5453
        import random as _r
        rr=_r.Random(int(rnd*1000))
        # 星尘：面板内微光点
        for _ in range(50):
            x=rr.randint(24*SS,W-24*SS); y=rr.randint(24*SS,H-24*SS)
            a=rr.randint(26,88)
            pp[x,y]=(235,238,252,a)
        d=ImageDraw.Draw(canvas)
        GOLD=(236,196,120)
        # 角饰：四角双短线 + 点
        for (cx,cy,dx,dy) in ((26,26,1,1),(W-26,26,-1,1),(26,H-26,1,-1),(W-26,H-26,-1,-1)):
            d.line((cx,cy,cx+dx*16*SS,cy),fill=GOLD+(220,),width=2)
            d.line((cx,cy,cx,cy+dy*16*SS),fill=GOLD+(220,),width=2)
            d.ellipse((cx+dx*22*SS-3,cy+dy*22*SS-3,cx+dx*22*SS+3,cy+dy*22*SS+3),fill=GOLD+(255,))
        # 顶部：中央菱形纪元色徽记
        cx=W//2
        d.polygon([(cx,26*SS),(cx+9*SS,40*SS),(cx,54*SS),(cx-9*SS,40*SS)],fill=col+(255,))
        d.polygon([(cx,32*SS),(cx+5*SS,40*SS),(cx,48*SS),(cx-5*SS,40*SS)],fill=(255,244,210,255))
        # 竖排艺术字纪元名（复用单字艺术层，逐字堆叠 + 微旋转）
        # 字号按字数自适应：长名缩小，确保不压顶部徽记、不撞底部年代（用户反馈 2026-11-27）
        font=ImageFont.truetype(fnt,int(min(46*SS,(H-220*SS)/max(1,len(name))/1.30)))
        chs=[]
        for ch in name:
            img,sil=_art_char_layers(ch,font,col)
            rot=2.0 if len(chs)%2==0 else -2.0
            img=img.rotate(rot,resample=Image.BICUBIC,expand=True)
            chs.append(img)
        ch_h=sum(i.height for i in chs)+int(6*SS)*(len(chs)-1)
        _band0,_band1=int(H*0.16),int(H-150*SS)          # 安全带：徽记之下、年代之上
        y=_band0+max(0,(_band1-_band0-ch_h)//2)
        for img in chs:
            glow=Image.new("RGBA",img.size,(0,0,0,0))
            glow.paste(col+(180,),(0,0),img.split()[3])
            glow=glow.filter(ImageFilter.GaussianBlur(9*SS))
            canvas.alpha_composite(glow,(W//2-img.width//2,y))
            canvas.alpha_composite(img,(W//2-img.width//2,y))
            y+=img.height+int(6*SS)
        # 底部：年代 + 罗马序号
        f2=ImageFont.truetype(fnt2,24*SS)
        yt=_era_year_txt(ERA_TITLES[idx][0] and {"genesis":900000,"theocracy":1040000,"schism":900000,
            "academy":230000,"mingyir":130000,"ayyas":90000,"alpha":0}[key])
        d.text((W//2,H-64*SS),yt,font=f2,fill=(206,218,240,255),anchor="mm")
        f3=ImageFont.truetype(fnt,22*SS)
        d.text((W-34*SS,34*SS),ROMAN[idx],font=f3,fill=GOLD+(230,),anchor="mm")
        canvas=canvas.resize((DW,DH),Image.LANCZOS)
        canvas.save(os.path.join(DST,"era_card_%s.png"%key))
        print("era-card %-10s %s"%(key,canvas.size))


def make_player_anim():
    base=os.path.join(SRC,"player_anim_raw")
    if not os.path.isdir(base):
        print("player_anim SKIP（无 %s）"%base); return
    outd=os.path.join(DST,"player_anim"); os.makedirs(outd,exist_ok=True)
    for gender in ("male","female"):
        gd=os.path.join(base,gender)
        if not os.path.isdir(gd): continue
        anims={}
        for f in sorted(os.listdir(gd)):
            if not f.endswith(".png"): continue
            name=f[:-4]
            anim=name.rsplit("_",1)[0]
            anims.setdefault(anim,[]).append(os.path.join(gd,f))
        for anim,paths in sorted(anims.items()):
            frames=[Image.open(p).convert("RGBA") for p in paths]
            # 公共包围盒（全部帧取交集外的最小裁剪框）：锚点稳定
            box=[10**9,10**9,-1,-1]
            for im in frames:
                b=im.split()[3].getbbox()
                if b is None: continue
                box[0]=min(box[0],b[0]); box[1]=min(box[1],b[1])
                box[2]=max(box[2],b[2]); box[3]=max(box[3],b[3])
            if box[2]<=box[0]:
                print("anim %-14s FAIL 全透明"%(gender+"/"+anim)); continue
            for i,im in enumerate(frames):
                im=im.crop(tuple(box))
                w,h=im.size
                th=PLAYER_ANIM_H; tw=max(1,round(w*th/h))
                im=im.resize((tw,th),Image.LANCZOS)
                im.save(os.path.join(outd,"%s_%s_%02d.png"%(gender,anim,i)))
            print("anim %-14s %d 帧 -> %s"%(gender+"/"+anim,len(frames),"%dx%d"%(tw,th)))


def make_textures():
    os.makedirs(DST,exist_ok=True)
    _tex_means={}
    for out,(src,(x0,y0,x1,y1)) in TEX_CROPS.items():
        path=os.path.join(SRC,src)
        if not os.path.exists(path):
            print("tex %-10s SKIP（缺 %s，等待生成）"%(out,src)); continue
        im=Image.open(path).convert("RGB")
        W,H=im.size
        im=im.crop((int(W*x0),int(H*y0),int(W*x1),int(H*y1)))
        im=im.resize((TEX_SIZE,TEX_SIZE),Image.LANCZOS)
        if out=="tex_grass":
            im=_synth_grass(im)
        if out in VAR_MATCH and VAR_MATCH[out] in _tex_means:
            im=_match_mean(im,_tex_means[VAR_MATCH[out]])   # 变体均色对齐主纹理
        _tex_means[out]=_mean_rgb(im)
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
    make_props_cc0()
    make_era_titles()
    make_era_cards()
    make_ui_titles()
    make_player_anim()
    for k in CHAR_KEYS:
        cutout("char_"+k,None,target_h=CHAR_HEIGHT)
    for k in NPC_KEYS:
        cutout("npc_"+k,None,target_h=CHAR_HEIGHT)
    glow_cutout("sky_rift")
    make_player_portraits()
    print("done ->",DST)
