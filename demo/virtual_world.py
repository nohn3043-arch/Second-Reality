#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Second Reality v2.0 - Virtual World Model
Aligned with system/ layer: 5-layer needs + memory + compliant economy + perceive/think/act

分工声明（防止审计口径被混称）：
  - 本文件 = 社会仿真「演示逻辑层」。依赖两类本地模块，二者均零第三方依赖：
      1) constitution_rules.py —— 宪法规则层（构成公理 + 治理公理 + NOHN_LAW_AXIOMS）。
         本世界不再是「自包含玩具」：构成公理一至五（空间/时间/因果/存在/创世）
         与治理公理的承载对象，全部实例化自规则层；物理常数、守恒容差取自
         NOHN_LAW_AXIOMS 这一唯一权威源，不在本文件重复硬编码。
      2) persona/ —— 拟人心理层（SPL Pure Core V8.0，源仓库原文复制件）。
    「只依赖标准库」仍然成立。
  - 仍不 import system/：实现层（鉴权/账本/共识/二阶因果引擎）由 system/ 承担，
    system/runtime.py 是本文件逻辑的服务化/可部署形态（见该文件头部说明）。
    边界：人格层只产出人格与内感受，不实现 memory/意志类宪法契约；
    那些契约仍由 system/agent_engine.py 承担，审计依赖它们。
    人格层状态不进入 export_state()/to_dict()，因此不改变 state_hash()。
  - get_simulation_metrics() 是「仿真自评」，不是宪法审计。
    宪法级 25 项审计由 audit_engine.SecondPerspectiveAuditor().audit_world(world) 提供；
    --audit 即调用它，并如实呈现未通过项（演示层不伪造通过）。
  - 全局确定性：所有随机数统一走 NohnWorld._rng（由 WorldConfig.seed 播种）。
    同一 (config, seed) => 世界状态逐字节可复现，可用 NohnWorld.state_hash() 取证。
"""
import random, math, time, json, hashlib, os, sys, zlib
from dataclasses import dataclass, field, asdict
from typing import Any, List, Dict, Tuple, Optional
from enum import Enum

# 人格层：与本文件同级目录下的 persona/。脚本方式运行也保证可解析。
# 缺失时直接 ImportError —— 不做静默降级，避免"以为挂了引擎其实没跑"。
_HERE=os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
from persona import PERSONA_MODES, build_persona, build_persona_stack   # noqa: E402

# 宪法规则层：仓库根目录的 constitution_rules.py。
# 演示层只消费规则、不构成实现层依赖；缺失即 ImportError —— 同样不做静默降级，
# 否则会出现"以为挂了宪法其实没挂"的假合规（那正是 R4 要防的形态）。
_REPO_ROOT=os.path.dirname(_HERE)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from constitution_rules import (   # noqa: E402
    NOHN_LAW_AXIOMS, SpatialSubstrate, TemporalSubstrate, CausalClosure,
    ExistenceAxiom, GenesisCondition, ImmutableWorldRule, AestheticCompliance,
    SoulAttestation, SoulLedger, MemoryInalienability, WorldPerpetuity,
    MandatoryInteroperability, DecentralizationGovernance,
)

# 坎公风像素小人渲染器（纯观察者；pygame 懒加载，headless 不引入依赖）
import pixel_sprites as pspr   # noqa: E402
import viewport                # noqa: E402  (window adapt + fullscreen)

# 职阶库 / 魔力特性库（纯数据模块，登录抽签唯一权威源）
try:                                                          # noqa: E402
    from . import vocations as voc                             # noqa: E402
except ImportError:                                            # pragma: no cover
    import vocations as voc                                    # noqa: E402

FIVE_LAYER_NEEDS = ["physiology","safety","belonging","esteem","self_actualization"]
NEED_LABELS_CN = ["生理","安全","归属","尊重","自我实现"]
NEED_DECAY = {"physiology":0.3,"safety":0.2,"belonging":0.3,"esteem":0.2,"self_actualization":0.15}
UBI_DAILY=10.0; TAX_RATE=0.05; INFLATION_RATE=0.02; DEBT_LIMIT=-500.0
MAX_WEALTH=100000.0; WEALTH_HARDCAP_TAX=0.5
# 因果图容量上限（演示规模保护）：超出后丢弃最旧节点并把新的最旧节点重挂创世，
# 否则残留事件会引用已不在图中的原因，被判为「神之手」插入（见 _record_event）。
CAUSAL_GRAPH_CAP=50000
MEM_STM=20; MEM_LTM=200; MEM_CONSOL=0.3; MEM_DECAY=0.05; MEM_DECAY_INT=10

# 视野半径（格）。同时作为空间索引的格子边长：格子边长取视野半径，
# 则查 3×3 邻域即可覆盖全部可视对象，不会漏人。
VISION=5
# 空间索引格子边长与邻域半径。格子取 2（而非 5）是因为聚集后桶会变得极不均：
# 智能体会向资源/伴侣聚集，5 格边长下人多的桶一次要扫上百个候选。
# 半径取 ceil(VISION/CELL) 保证 3×3 以外的邻格不漏（CELL=2 → 7×7 邻域，覆盖 ±6）。
INDEX_CELL=2
INDEX_RANGE=(VISION+INDEX_CELL-1)//INDEX_CELL
# 1000 人规模下的姓名池：24 个固定名远不够用，物性音节确定性组合，
# 保证任何人不会重名且可用。
NAME_SYLL_A=["Ald","Bre","Cal","Dor","Eld","Fen","Gil","Hal","Ith","Jun","Kar","Lyn",
             "Mor","Nal","Ort","Pel","Quir","Ren","Sil","Tor","Ulm","Ves","Wyn","Xan",
             "Yor","Zel","Bram","Ced","Drus","Fael"]
NAME_SYLL_B=["a","is","on","ur","eth","ir","os","yn","ar","em","ul","ad","an","el","or"]
NAME_SYLL_C=["","","","a","n","r","s"]

@dataclass
class Position:
    x:int=0; y:int=0

class AgentState(Enum):
    IDLE="idle"; WORKING="working"; SOCIALIZING="socializing"; RESTING="resting"
    TRADING="trading"; LEARNING="learning"; CREATING="creating"; DEAD="dead"

class EventType(Enum):
    TICK="tick"; BIRTH="birth"; DEATH="death"; MARRIAGE="marriage"
    PRODUCE="produce"; TRADE="trade"; INTERACT="interact"; REST="rest"
    UBI="ubi"; TAX="tax"; VIOLATION="violation"; DUEL="duel"; WORLD="world"

@dataclass
class Event:
    eid:str; etype:EventType; actor:str; tick:int; target:str=""; data:dict=field(default_factory=dict)

@dataclass
class WorldConfig:
    world_size:int=60; initial_agents:int=30; initial_resources:int=120; initial_buildings:int=8
    initial_money_supply:float=10000.0; inflation_rate:float=INFLATION_RATE
    debt_limit:float=DEBT_LIMIT; max_wealth:float=MAX_WEALTH; max_ticks:int=0
    # 确定性：同一 seed + 同一 config => 世界逐字节可复现
    seed:int=0
    # 拟人心理层开关：
    #   "affect" = 每个智能体挂一个 SPL V8.0 人格层，逐 tick 演化情绪（不改行为决策）；
    #   "off"    = 不挂载，行为与接入前逐字节一致。
    persona_mode:str="affect"
    # 经济参数：原先是模块常量硬编码，改 config 无效；现贯穿到 reserve 与各结算点
    ubi_amount:float=UBI_DAILY
    tax_rate:float=TAX_RATE
    wealth_hardcap_tax:float=WEALTH_HARDCAP_TAX
    # 年龄语义（2026-11-17 口径；2026-11-29 用户最终口径：统一时钟 1 游戏小时 = 2 现实小时，
    # 即 GUI_TPY = 2×365×24×3600 ticks/年，1 现实秒 = 0.5 游戏秒——见 GUI_TPY 常量）。
    # headless/确定性路径保持 ticks_per_year=1（旧世界轨迹不变）。
    ticks_per_year:int=1                # 无头默认 1 岁/秒；GUI 演示用 GUI_TPY（半速统一时钟）
    adult_age:int=18; marriage_age:int=20
    birth_min_age:int=22; birth_max_age:int=60; elder_age:int=80
    # 婚姻/生育概率：原先是 _check_reproduction 内的字面量，改 config 无效（与 UBI/税率同类缺陷）
    marriage_prob:float=0.02
    birth_prob:float=0.01

@dataclass
class Memory:
    content:str; importance:float=0.5; emotion:str="neutral"; age:int=0
    tags:List[str]=field(default_factory=list); in_ltm:bool=False
    # 结构化载荷：记忆要参与决策，就必须携带可复用的数据（例如采集点坐标）
    data:dict=field(default_factory=dict)

class MemoryVault:
    def __init__(self, stm_cap=MEM_STM, ltm_cap=MEM_LTM, consolidation=MEM_CONSOL, decay=MEM_DECAY):
        self.stm=[]; self.ltm=[]; self.stm_cap=stm_cap; self.ltm_cap=ltm_cap
        self.consolidation_rate=consolidation; self.decay_rate=decay
    def remember(self, content, importance=0.5, emotion="neutral", tags=None, data=None):
        self.stm.insert(0, Memory(content=content,importance=importance,emotion=emotion,
            tags=tags or [],data=data or {}))
        if len(self.stm)>self.stm_cap: self.stm=self.stm[:self.stm_cap]
    def consolidate(self):
        rem=[]
        for m in self.stm:
            m.age+=1
            if m.importance>=self.consolidation_rate and len(self.ltm)<self.ltm_cap:
                m.in_ltm=True; self.ltm.append(m)
            elif m.importance>=self.decay_rate*2: rem.append(m)
        self.stm=rem
    def decay_memories(self, world_tick):
        # 衰减相位对齐世界时钟，而不是本对象自增计数（原先与游戏时间不同源）
        if world_tick%MEM_DECAY_INT!=0: return
        self.ltm=[m for m in self.ltm if m.importance>self.decay_rate]
        for m in self.ltm: m.importance*=(1-self.decay_rate)
    def recall(self, k=5, tag=None):
        c=list(self.stm)+list(self.ltm)
        if tag: c=[m for m in c if tag in m.tags]
        c.sort(key=lambda m:m.importance, reverse=True)
        return c[:k]
    def digest(self):
        """记忆内容指纹：使世界状态指纹覆盖认知状态，同时避免序列化对象内存地址"""
        items=[{"c":m.content,"i":round(m.importance,6),"e":m.emotion,"t":sorted(m.tags),
                "l":m.in_ltm,"d":m.data} for m in list(self.stm)+list(self.ltm)]
        blob=json.dumps(items,ensure_ascii=False,sort_keys=True,default=str)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()
    def stats(self):
        return {"stm_count":len(self.stm),"ltm_count":len(self.ltm),"total_memories":len(self.stm)+len(self.ltm)}

class EconomicReserve:
    """记账式货币发行：每一笔新增/销毁都登记账目，使守恒式可被外部独立复算。

    守恒式（任意 tick 均可校验，invariant_residual 应为 0.0）：
        Σ(所有 agent 的 wealth) + treasury + inflation_created + genesis_unallocated
            == money_supply

    其中：
      - genesis_unallocated：创世储备中尚未分配给初始 agent 的部分（钱已在账上）；
      - inflation_created：只稀释货币、不发放给任何主体的那部分增发；
      - 已故 agent 的 wealth 仍留在其账户（遗产未继承），故求和不区分 alive。
    """
    def __init__(self, initial_supply=10000.0, ubi_amount=UBI_DAILY, tax_rate=TAX_RATE,
                 inflation_rate=INFLATION_RATE, debt_limit=DEBT_LIMIT):
        self.money_supply=initial_supply; self.treasury=0.0; self.ubi_amount=ubi_amount
        self.tax_rate=tax_rate; self.inflation_rate=inflation_rate; self.debt_limit=debt_limit
        self.total_ubi_distributed=0.0; self.total_tax_collected=0.0
        self.total_labor_created=0.0; self.inflation_created=0.0; self.total_debt_relief=0.0
        self.genesis_unallocated=initial_supply
    def allocate_genesis(self, amt):
        """把创世储备金划为某 agent 的初始财富（只是划转，不新增货币）"""
        amt=min(max(0.0,amt),self.genesis_unallocated)
        self.genesis_unallocated-=amt; return amt
    def distribute_ubi(self, pop):
        t=self.ubi_amount*pop; self.money_supply+=t; self.total_ubi_distributed+=t; return t
    def collect_tax(self, amt):
        amt=max(0.0,amt); self.treasury+=amt; self.total_tax_collected+=amt; return amt
    def collect_fee(self, amt):
        """非税收入：购置建筑/服务的款项进入国库（原先 _build_houses 直接扣 wealth，货币凭空消失）"""
        amt=max(0.0,amt); self.treasury+=amt; return amt
    def apply_inflation(self):
        created=self.money_supply*self.inflation_rate
        self.money_supply+=created; self.inflation_created+=created; return created
    def grant_labor(self, amt):
        """劳动所得：货币随劳动产出新增（原先只加 wealth 不加 money_supply，属凭空印钞）"""
        amt=max(0.0,amt); self.money_supply+=amt; self.total_labor_created+=amt; return amt
    def mint_debt_relief(self, amt):
        """债务豁免铸币（原先以 max(wealth, floor) 直接抬高余额，未记账）"""
        amt=max(0.0,amt); self.money_supply+=amt; self.total_debt_relief+=amt; return amt
    def invariant_residual(self, agents):
        total=sum(a.wealth for a in agents)  # 含已故账户：遗产不会凭空消失
        return (total+self.treasury+self.inflation_created+self.genesis_unallocated
                -self.money_supply)


def make_personality(rng):
    """人格由注入的 RNG 生成；不能在 dataclass 默认工厂里调用全局 random，否则世界不可复现"""
    return {"openness":rng.uniform(0.3,0.9),"conscientiousness":rng.uniform(0.3,0.9),
        "extraversion":rng.uniform(0.2,0.9),"agreeableness":rng.uniform(0.3,0.9),
        "neuroticism":rng.uniform(0.1,0.7)}

def make_skills(rng):
    return {"gathering":rng.uniform(0.3,0.8),"crafting":rng.uniform(0.2,0.7),
        "social":rng.uniform(0.2,0.8),"trading":rng.uniform(0.2,0.7),
        "learning":rng.uniform(0.2,0.7),"creating":rng.uniform(0.1,0.6)}

def _apply_hit(agent,dmg):
    """受击结算（玩家/居民通用）：精力受创 + 小量生理动摇。
    切磋无死亡：不触 _check_deaths（死亡判据只看需求衰减）。"""
    agent.energy=max(0.0,agent.energy-dmg)
    agent.needs["physiology"]=max(0.0,agent.needs["physiology"]-min(3.0,dmg*0.1))


@dataclass
class NohnAgent:
    aid:str; name:str; pos:Position
    needs:Dict[str,float]=field(default_factory=lambda:{"physiology":100.0,"safety":100.0,
        "belonging":100.0,"esteem":100.0,"self_actualization":50.0})
    energy:float=100.0; wealth:float=100.0
    state:AgentState=AgentState.IDLE; alive:bool=True
    age:int=0; generation:int=0
    # 默认值改为静态常量：随机化移到 _spawn_agent，由注入的 world._rng 生成，
    # 否则 dataclass 构造期就调用全局 random，世界无法复现。
    personality:Dict[str,float]=field(default_factory=lambda:{"openness":0.5,"conscientiousness":0.5,
        "extraversion":0.5,"agreeableness":0.5,"neuroticism":0.5})
    skills:Dict[str,float]=field(default_factory=lambda:{"gathering":0.5,"crafting":0.5,
        "social":0.5,"trading":0.5,"learning":0.5,"creating":0.5})
    memory:MemoryVault=field(default_factory=MemoryVault)
    inventory:Dict[str,int]=field(default_factory=dict)
    home_pos:Optional[Position]=None; partner_id:Optional[str]=None
    children_ids:List[str]=field(default_factory=list); friends:List[str]=field(default_factory=list)
    reputation:float=50.0; knowledge:float=10.0; creativity:float=5.0
    violations:int=0; last_ubi_tick:int=0
    # 八元素（一切生灵所禀，人人有）+ 魔力特性（稀有觉醒，不分级）。
    # 与世界观【元素生存法则】一致：元素是固有属性，特性是额外的稀有能力，两者分离。
    element:Optional[str]=None; element_note:Optional[str]=None
    affinity:Optional[str]=None; affinity_text:Optional[str]=None
    # NPC 职阶（第二批）：普通职阶只从「普通」稀有度 35 池抽签（voc.draw_common_vocation），消费 world._rng；
    # hp/寿数：寿数 70±10 年确定到点必死（_check_deaths 无概率分支）；hp 供吸血/补充机制（相邻≤2 格）。
    vocation:Optional[str]=None; vocation_tier:int=0
    vocation_effects:Dict[str,float]=field(default_factory=dict)
    hp:float=100.0; max_age:int=80
    _perceived:List[dict]=field(default_factory=list,repr=False)
    # 拟人心理层：persona=引擎实例，affect=其可读标量视图。
    # 两者均不进入 to_dict()，故不改变世界状态哈希（人格层是派生态，不是账本态）。
    persona:Optional[Any]=field(default=None,repr=False,compare=False)
    affect:Dict[str,float]=field(default_factory=dict,repr=False,compare=False)
    # stack = persona/feature 六模块实例（身份/目标/价值观/偏见/世界信念/语言人格）
    stack:Optional[Any]=field(default=None,repr=False,compare=False)
    # 视觉朝向（四向像素小人渲染用）：派生态，不入 to_dict()/state_hash()
    # （与 persona 同一口径：账本态之外的视觉派生，不破坏世界可复现性）
    facing:str=field(default="down",compare=False,repr=False)

    # 渲染插值用的浮点坐标视图：NPC 位置是整数格（pos.x/y），fx/fy 为只读派生属性，
    # 不是 dataclass 字段，故不入 to_dict()/state_hash()，世界可复现性不受影响。
    # 子 tick 插值（_prev_pos 快照 / _render_xy 插值 / draw_agent_anim 步态判定）读它。
    @property
    def fx(self): return float(self.pos.x)
    @property
    def fy(self): return float(self.pos.y)

    def perceive(self, world):
        # 空间索引邻域查询，结果与全量扫描的顺序完全一致（按对象在各自列表中的
        # 下标排序），因此 30 人的旧世界轨迹不变，而 1000 人时命中 hypot 从
        # 每 tick 百万级降到十万级。旧实现在 1000×4000 下实测 2.35s/tick。
        vis=VISION; cs=INDEX_CELL; rg=INDEX_RANGE
        x=self.pos.x; y=self.pos.y; cx=x//cs; cy=y//cs
        ca=world._cells_a; cr=world._cells_r; cb=world._cells_b
        oc=world._agent_order; byid=world._agents_by_id
        cand=[]
        for dx in range(-rg,rg+1):
            for dy in range(-rg,rg+1):
                k=(cx+dx,cy+dy)
                b=ca.get(k)
                if b:
                    for aid in b: cand.append((0,oc[aid],byid[aid]))
                b=cr.get(k)
                if b:
                    for i in b: cand.append((1,i,world.resources[i]))
                b=cb.get(k)
                if b:
                    for i in b: cand.append((2,i,world.buildings[i]))
        cand.sort(key=lambda t:(t[0],t[1]))
        perceived=[]
        for _kind,_i,o in cand:
            if _kind==0:
                if o.aid==self.aid or not o.alive: continue
                d=math.hypot(o.pos.x-x,o.pos.y-y)
                if d<=vis: perceived.append({"type":"agent","id":o.aid,"name":o.name,
                    "pos":(o.pos.x,o.pos.y),"state":o.state.value,"dist":d})
            elif _kind==1:
                if o["amount"]<=0: continue
                d=math.hypot(o["pos"][0]-x,o["pos"][1]-y)
                if d<=vis: perceived.append({"type":"resource","res_type":o["type"],
                    "pos":o["pos"],"amount":o["amount"],"dist":d})
            else:
                d=math.hypot(o["pos"][0]-x,o["pos"][1]-y)
                if d<=vis: perceived.append({"type":"building","b_type":o["type"],"pos":o["pos"],"dist":d})
        self._perceived=perceived; return perceived

    def think(self, world):
        if not self.alive: return AgentState.DEAD,{}
        rng=world._rng   # 决策随机性统一取自世界随机源
        p={n:max(0,(100-v)) for n,v in self.needs.items()}
        if self.energy<20: return AgentState.RESTING,{"reason":"low_energy"}
        if p["physiology"]>20:
            food=[x for x in self._perceived if x["type"]=="resource"
                  and x["res_type"] in ("food","water","fruit")]
            if food:
                food.sort(key=lambda x:x["dist"])
                return AgentState.WORKING,{"action":"gather","target":food[0]["pos"],"res_type":food[0]["res_type"]}
            return AgentState.WORKING,{"action":"seek_food"}
        if p["safety"]>40:
            if self.home_pos: return AgentState.RESTING,{"action":"go_home","target":(self.home_pos.x,self.home_pos.y)}
            return AgentState.IDLE,{"action":"seek_shelter"}
        cfg=world.config
        # 家庭行为：育龄期已婚者主动与配偶会合（复用社交分支，无需新增动作类型）。
        # 原先 _check_reproduction 的生育分支要求夫妻"恰好相邻 2 格内且 rng<0.01"，
        # 而模型中不存在任何会合机制 => 该分支实际不可达，人口无法自我延续
        # （实测：1000 tick 内 9 对婚姻、0 个新生儿，最终全员灭绝）。
        if self.partner_id and cfg.birth_min_age<self.age<cfg.birth_max_age and self.energy>30:
            pt=world.find_agent(self.partner_id)
            if pt and pt.alive and math.hypot(pt.pos.x-self.pos.x,pt.pos.y-self.pos.y)>1:
                return AgentState.SOCIALIZING,{"action":"meet_partner","target_id":pt.aid}
        if p["belonging"]>35:
            oa=[x for x in self._perceived if x["type"]=="agent"]
            if oa:
                oa.sort(key=lambda x:x["dist"])
                return AgentState.SOCIALIZING,{"action":"socialize","target_id":oa[0]["id"]}
            return AgentState.IDLE,{"action":"seek_company"}
        if p["esteem"]>35 and self.wealth>50:
            tt=[x for x in self._perceived if x["type"]=="agent" and x["id"]!=self.aid]
            if tt and rng.random()<self.skills["trading"]:
                return AgentState.TRADING,{"action":"trade","target_id":rng.choice(tt)["id"]}
            return AgentState.WORKING,{"action":"work"}
        if p["self_actualization"]>30 and self.energy>40:
            if rng.random()<self.personality["openness"]*self.skills["creating"]:
                return AgentState.CREATING,{"action":"create"}
            if rng.random()<self.skills["learning"]:
                return AgentState.LEARNING,{"action":"learn"}
        if self.energy>30 and rng.random()<0.6: return AgentState.WORKING,{"action":"work"}
        return AgentState.IDLE,{"action":"wander"}

    def act(self, decision, world):
        if not self.alive: return []
        ns,ai=decision; self.state=ns; events=[]; rng=world._rng
        if ns==AgentState.RESTING:
            self.energy=min(100,self.energy+15)
            if ai.get("action")=="go_home" and self.home_pos:
                self._move_toward(self.home_pos.x,self.home_pos.y,world)
            else: self.needs["safety"]=min(100,self.needs["safety"]+5)
            events.append(Event(eid=world.next_eid(),etype=EventType.REST,actor=self.aid,tick=world._tick,data=ai))
        elif ns==AgentState.WORKING:
            self.energy-=8; act=ai.get("action","work")
            if act=="gather":
                tx,ty=ai["target"]; self._move_toward(tx,ty,world)
                rt=ai.get("res_type","food"); g=min(3,1+int(self.skills["gathering"]*3))
                self.inventory[rt]=self.inventory.get(rt,0)+g
                if rt in ("food","water","fruit"): self.needs["physiology"]=min(100,self.needs["physiology"]+30)
                world.consume_resource(tx,ty,g)
                # 把采集点连同坐标写进记忆，供后续无视野时导航（替代原先的全图扫描）
                self.memory.remember("gathered_"+rt,0.4,"satisfied",["work","gather","foodsite"],
                    data={"pos":(tx,ty),"res_type":rt})
            elif act=="seek_food":
                nearest=self._find_remembered_food()
                if nearest: self._move_toward(nearest[0],nearest[1],world)
                else: self._wander(world)
            else:
                self._wander(world); wage=5+int(self.skills["crafting"]*10)
                self.wealth+=wage; world.reserve.grant_labor(wage)   # 劳动铸币需记账，不再凭空
                self.needs["esteem"]=min(100,self.needs["esteem"]+3)
                if rng.random()<0.3: self.needs["physiology"]=min(100,self.needs["physiology"]+10)
                self.memory.remember("worked_for_wage",0.3,"neutral",["work"],data={"wage":wage})
            events.append(Event(eid=world.next_eid(),etype=EventType.PRODUCE,actor=self.aid,tick=world._tick,
                data={"action":act,"energy_spent":8}))
        elif ns==AgentState.SOCIALIZING:
            self.energy-=3; tid=ai.get("target_id")
            if tid:
                o=world.find_agent(tid)
                if o and o.alive:
                    self._move_toward(o.pos.x,o.pos.y,world)
                    self.needs["belonging"]=min(100,self.needs["belonging"]+12)
                    o.needs["belonging"]=min(100,o.needs["belonging"]+8)
                    if tid not in self.friends: self.friends.append(tid)
                    if self.aid not in o.friends: o.friends.append(self.aid)
                    if rng.random()<0.2:
                        k=rng.uniform(0.1,0.5); self.knowledge+=k; o.knowledge+=k*0.8
                    self.memory.remember("socialized_with_"+o.name,0.5,"happy",["social"])
                    events.append(Event(eid=world.next_eid(),etype=EventType.INTERACT,actor=self.aid,
                        target=tid,tick=world._tick,data={"action":"talk"}))
            else: self._wander(world)
        elif ns==AgentState.TRADING:
            self.energy-=4; tid=ai.get("target_id")
            if tid:
                o=world.find_agent(tid)
                if o and o.alive:
                    self._move_toward(o.pos.x,o.pos.y,world)
                    if self.wealth>10 and o.inventory:
                        rt=rng.choice(sorted(o.inventory.keys())); price=rng.randint(5,20)
                        # 卖方保留价：技能越强、该物品越稀缺，要价越高。
                        # 原先买方单边决定成交，等于凭财富单向抽取，不是交易。
                        seller_reserve=5+int(12*o.skills["trading"])+int(6/(1+o.inventory.get(rt,0)))
                        if self.wealth>=price and price>=seller_reserve:
                            self.wealth-=price; o.wealth+=price
                            self.inventory[rt]=self.inventory.get(rt,0)+1; o.inventory[rt]-=1
                            if o.inventory[rt]<=0: del o.inventory[rt]
                            self.needs["esteem"]=min(100,self.needs["esteem"]+5)
                            o.needs["esteem"]=min(100,o.needs["esteem"]+3)
                            world._wt+=1
                            self.memory.remember("traded_"+rt,0.4,"satisfied",["trade"])
                            events.append(Event(eid=world.next_eid(),etype=EventType.TRADE,actor=self.aid,
                                target=tid,tick=world._tick,data={"price":price,"item":rt,
                                "agreed_by":tid,"seller_reserve":seller_reserve}))
            else: self._wander(world)
        elif ns==AgentState.LEARNING:
            self.energy-=5; sk=rng.choice(sorted(self.skills.keys()))
            self.skills[sk]=min(1.0,self.skills[sk]+0.01*self.personality["openness"])
            self.knowledge+=rng.uniform(0.2,0.8)
            self.needs["self_actualization"]=min(100,self.needs["self_actualization"]+8)
            self.memory.remember("learned_"+sk,0.5,"curious",["learning"])
            events.append(Event(eid=world.next_eid(),etype=EventType.PRODUCE,actor=self.aid,tick=world._tick,
                data={"action":"learn","skill":sk}))
        elif ns==AgentState.CREATING:
            self.energy-=10; ct=rng.choice(["craft","art","idea"])
            self.creativity+=rng.uniform(0.3,1.0)*self.personality["openness"]
            self.knowledge+=rng.uniform(0.1,0.4)
            self.needs["self_actualization"]=min(100,self.needs["self_actualization"]+15)
            self.needs["esteem"]=min(100,self.needs["esteem"]+5)
            if ct=="craft" and rng.random()<0.5:
                item=rng.choice(["tool","artwork","book"]); self.inventory[item]=self.inventory.get(item,0)+1
            self.memory.remember("created_"+ct,0.7,"inspired",["creation"])
            events.append(Event(eid=world.next_eid(),etype=EventType.PRODUCE,actor=self.aid,tick=world._tick,
                data={"action":"create","type":ct}))
        else:
            self.energy-=1; self._wander(world)
        for n in self.needs: self.needs[n]=max(0,self.needs[n]-NEED_DECAY.get(n,0.3))
        self.memory.consolidate(); self.memory.decay_memories(world._tick)
        if self.needs["physiology"]<=0:
            self.alive=False; self.state=AgentState.DEAD; world._wd+=1
            world._unindex_agent(self)   # 尸体不再入邻域索引，避免池子只增不减
            events.append(Event(eid=world.next_eid(),etype=EventType.DEATH,actor=self.aid,tick=world._tick,
                data={"cause":"starvation"}))
        return events

    def _find_remembered_food(self):
        """只用亲身记忆导航。
        原先调用全图扫描的 _find_nearest_food(world)，令 agent 具备上帝视角
        （perceive 视野只有 5 格，却知道全图食物位置），与感知模型自相矛盾。
        已站在记忆点上时跳过，避免原地打转；全无记忆则交由 _wander 探索。
        """
        best=None; best_d=999
        for m in self.memory.recall(k=8, tag="foodsite"):
            pos=m.data.get("pos")
            if not pos: continue
            d=math.hypot(pos[0]-self.pos.x, pos[1]-self.pos.y)
            if d<1.0: continue
            if d<best_d: best_d=d; best=pos
        return best

    def _move_toward(self,tx,ty,world):
        dx,dy=tx-self.pos.x,ty-self.pos.y; d=math.hypot(dx,dy)
        if d>0:
            s=min(1.0,d)
            self.facing=pspr.dir_from_vector(dx,dy)   # 视觉朝向（不消耗 RNG、不入账本）
            self.pos.x+=int(round(dx/d*s)); self.pos.y+=int(round(dy/d*s))
        self.pos.x=max(0,min(world.size-1,self.pos.x)); self.pos.y=max(0,min(world.size-1,self.pos.y))
        world._touch_agent(self)   # 维护空间索引：移动后必须重新归档，否则邻域查询会漏人
    def _wander(self,world):
        rng=world._rng
        _wx=rng.choice([-1,0,1]); _wy=rng.choice([-1,0,1])   # 抽签次数/顺序与旧实现一致，随机流不变
        self.pos.x=max(0,min(world.size-1,self.pos.x+_wx))
        self.pos.y=max(0,min(world.size-1,self.pos.y+_wy))
        if _wx or _wy: self.facing=pspr.dir_from_vector(_wx,_wy)
        world._touch_agent(self)
    def _is_scripted(self):
        """第四条·无强制剧情：本智能体的行为由需求 + 人格 + 记忆现场决策
        （think() 的返回完全取决于当前状态），不存在剧情脚本或主线分支，故恒 False。
        审计层以此判定「独立意志」，而不是看声明。"""
        return False
    def receive_ubi(self,amt):
        self.wealth+=amt; self.needs["safety"]=min(100,self.needs["safety"]+3)
    def pay_tax(self,amt):
        # 原先 min(wealth, amt) 在 wealth 为负、税额随之为负时，会一次性抹平债务并反向抽干国库
        amt=max(0.0,min(amt,self.wealth)); self.wealth-=amt; return amt
    def to_dict(self):
        d=asdict(self); d["pos"]={"x":self.pos.x,"y":self.pos.y}; d["state"]=self.state.value
        if self.home_pos: d["home_pos"]={"x":self.home_pos.x,"y":self.home_pos.y}
        d["memory_stats"]=self.memory.stats()
        d["memory_digest"]=self.memory.digest()
        del d["memory"]   # asdict 会把 MemoryVault 对象原样塞进来，其 str(obj) 含内存地址，
                          # 导致 state_hash 每次都不同 => 世界无法取证复现
        del d["_perceived"]
        # 人格层是派生态、不是账本态：必须显式剔除。to_dict 走 asdict()，会递归展开
        # 引擎 dataclass 的全部内部字段，使 state_hash 随情绪演化而变、并可泄漏内存对象。
        # tools/persona_parity.py 专门盯这一点，漏删即判 FAIL。
        d.pop("persona",None); d.pop("affect",None); d.pop("stack",None); return d

class AssetRegistry:
    """内容寻址存储（CAS）：资产指纹 = SHA256(asset_data)，本地持久化。"""
    def __init__(self, storage_dir=".world_data/assets"):
        self.storage_dir=storage_dir
        os.makedirs(storage_dir,exist_ok=True)
        self.registry={}
    def register(self, asset_type, owner, data):
        blob=json.dumps(data,ensure_ascii=False,sort_keys=True,default=str)
        content_hash=hashlib.sha256(blob.encode("utf-8")).hexdigest()
        asset_id="ASSET-%s-%s"%(asset_type[:4].upper(),content_hash[:12])
        entry={"asset_id":asset_id,"type":asset_type,"owner":owner,
            "content_hash":content_hash,"data":data,
            "created_tick":data.get("tick",0)}
        self.registry[asset_id]=entry
        fp=os.path.join(self.storage_dir,asset_id+".json")
        with open(fp,'w',encoding='utf-8') as f: json.dump(entry,f,ensure_ascii=False,indent=2)
        return asset_id,content_hash
    def verify(self, asset_id):
        entry=self.registry.get(asset_id)
        if not entry: return False
        blob=json.dumps(entry["data"],ensure_ascii=False,sort_keys=True,default=str)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()==entry["content_hash"]
    def list_assets(self, owner=None):
        if owner: return {k:v for k,v in self.registry.items() if v["owner"]==owner}
        return dict(self.registry)

class PlayerAgent:
    """玩家 Agent：自由移动（浮点坐标），不参与 NPC 的 perceive/think/act 循环。"""
    def __init__(self, pid="PLAYER", pos=None, world_size=60):
        self.pid=pid
        self.fx=float(pos.x) if pos else float(world_size//2)
        self.fy=float(pos.y) if pos else float(world_size//2)
        self.vx=0.0; self.vy=0.0
        self.speed=4.0   # 玩家步长基线：4 格/tick（1 tick=1 秒 → 4 格/秒手感；NPC 仍 1 格/tick）
        self.wealth=200.0
        self.energy=100.0
        self.mana=100.0                     # 魔力池：魔法轨技能消耗，rest 回复
        self.needs={"physiology":100.0,"safety":100.0,"belonging":80.0,"esteem":60.0,"self_actualization":40.0}
        self.inventory={}
        self.owned_buildings=[]
        self.action_mode="observe"
        self.facing=0
        self.gender="male"   # 玩家性别（男/女），仅用于界面立绘选择；不入 to_dict()，故不影响 state_hash
        self.violations=0
        # —— 居民化（无主角）+ 登录抽签（世界观·职阶与魔力特性）——
        self.age=18                        # 成年居民降生，随世界年份增长
        self.vocation=None; self.vocation_effects={}
        self.vocation_tier=None; self.affinity_tier=None; self.affinity_text=None
        # 八元素：一切生灵所禀的固有属性（人人有），非魔力特性。
        # 权威来源：世界观【元素生存法则】。字段与 affinity 严格分离。
        self.element=None; self.element_note=None
        self.affinity=None                 # 魔力特性：稀有觉醒（demo/vocations.py，不分级）
        self.magic_rank=1; self.magic_xp=0.0    # 魔核强度线（三线并行之一：冥想蕴养魔核）1-10
        self.sword_rank=1; self.sword_xp=0.0    # 魔力环线（三线并行之一：呼吸法用魔力蕴养心脏）1-10
        self.body_rank=1; self.body_xp=0.0      # 体能线（三线并行之一：唯一来源=炼化精血）1-10
        self.hp=100.0                           # 生命值：寿命透支逐 tick 扣减，归零即死（hp_overdraw）
        self.route="magic"                      # 开局修炼路线：magic=法师 / sword=剑士
        self.alive=True                         # 玩家存活位（死亡唯一入口 _kill_player）
        self.meditate_left=0; self.breathe_left=0   # 修炼进行中的剩余 tick（>0 时不可移动）
    @property
    def pos(self):
        return Position(int(round(self.fx)),int(round(self.fy)))
    def move(self, dx, dy, world_size):
        if self.meditate_left>0 or self.breathe_left>0: return   # 修炼中不可移动（冥想/呼吸法占时）
        # 对角归一化：一倍速在任意方向都是 1 格/tick（旧实现对角为 √2 倍速）
        n=math.hypot(dx,dy)
        if n>0:
            self.fx=max(0.0,min(world_size-1.0,self.fx+dx/n*self.speed))
            self.fy=max(0.0,min(world_size-1.0,self.fy+dy/n*self.speed))
            self.facing=math.atan2(dy,dx)
    def move_step(self, dx, dy, dist, world_size):
        """渲染帧级连续位移：朝 (dx,dy) 方向推进 dist 格，返回实际位移距离（格）。

        与 move() 的区别只在步长来源——move() 一次走满 self.speed 格（sim tick 口径），
        本函数由调用方按 dt 给出步长，因此 60fps 下每帧约 speed/60 格，位移连续。
        修炼中（冥想/呼吸法）返回 0.0，与 move() 同样拒绝移动。"""
        if self.meditate_left>0 or self.breathe_left>0: return 0.0
        n=math.hypot(dx,dy)
        if n<=0 or dist<=0: return 0.0
        _x0,_y0=self.fx,self.fy
        self.fx=max(0.0,min(world_size-1.0,self.fx+dx/n*dist))
        self.fy=max(0.0,min(world_size-1.0,self.fy+dy/n*dist))
        self.facing=math.atan2(dy,dx)
        return math.hypot(self.fx-_x0,self.fy-_y0)
    def gather(self, world):
        gx,gy=int(round(self.fx)),int(round(self.fy))
        for r in world.resources:
            if r["pos"]==(gx,gy) and r["amount"]>0:
                _e=self.vocation_effects
                g=min(3,r["amount"])
                g=int(round(g*(1.0+_e.get("gather_bonus",0.0)
                    +(_e.get("herb_bonus",0.0) if r["type"]=="herb" else 0.0))))
                self.inventory[r["type"]]=self.inventory.get(r["type"],0)+g
                world.consume_resource(gx,gy,g)
                if r["type"] in ("food","water","fruit"):
                    self.needs["physiology"]=min(100,self.needs["physiology"]+25*(1.0+_e.get("regen_bonus",0.0)))
                if r["type"]=="crystal":        # 魔晶：采集回魔（法师路线收益更高）
                    self.mana=min(self.mana_max(),self.mana
                        +10*(1.25 if self.route=="magic" else 1.0)*(1.0+_e.get("gather_bonus",0.0)))
                self.energy=max(0.0,self.energy-2*(1.0-_e.get("energy_cost",0.0)))   # 风/巡夜：省力
                # 采集不再产 XP（用户口径：体能唯一来源=炼化精血；魔核线来源=冥想）
                return r["type"],g
        return None,0
    def build(self, world, btype="house"):
        gx,gy=int(round(self.fx)),int(round(self.fy))
        for b in world.buildings:
            if b["pos"]==(gx,gy): return False
        cost=int(round(100*(1.0-self.vocation_effects.get("build_bonus",0.0))))   # 铁匠：建造-10%
        if self.wealth<cost: return False
        self.wealth-=cost; world.reserve.collect_fee(cost)
        world.buildings.append({"type":btype,"pos":(gx,gy),"owner":self.pid,"age":0})
        self.owned_buildings.append((gx,gy))
        self.needs["safety"]=min(100,self.needs["safety"]+15)
        return True          # 营造不再产 XP（用户口径：体能唯一来源=炼化精血）
    def trade(self, npc, world):
        if not npc or not npc.alive or not npc.inventory: return None
        rng=world._rng
        rt=rng.choice(sorted(npc.inventory.keys()))
        price=rng.randint(5,20)
        price=max(1,int(round(price*(1.0-self.vocation_effects.get("trade_bonus",0.0))
                           *world._event_mod("trade_price_mul",1.0))))   # 丰收节：市集让利
        if self.wealth>=price:
            self.wealth-=price; npc.wealth+=price
            self.inventory[rt]=self.inventory.get(rt,0)+1; npc.inventory[rt]-=1
            if npc.inventory[rt]<=0: del npc.inventory[rt]
            self.needs["esteem"]=min(100,self.needs["esteem"]+3)
            self.gain_xp("soul",1)           # 三成长·灵魂：交往
            # M2.6（goal_system）：玩家交易入事件流并登记因果图——原先玩家交易
            # 对世界不可见，涌现式目标的事件源判据（完成交易/好友网络）无法复算。
            _ev=Event(eid=world.next_eid(),etype=EventType.TRADE,actor=self.pid,
                target=npc.aid,tick=world._tick,data={"res":rt,"price":price,"via":"player"})
            world.event_log.append(_ev); world._record_event(_ev)
            return rt,price
        return None
    def create_work(self, world, title, data=None):
        """M2.6（goal_system）：玩家创造作品——登记 CAS 资产 + 记 PRODUCE 事件。
        消耗库存首件（字典序，确定性）作为材料，energy-5，self_actualization+8。
        库存为空则失败返回 None。供涌现式目标 create_work 的完成判据消费。"""
        if not self.inventory: return None
        _mat=sorted(self.inventory.keys())[0]
        self.inventory[_mat]-=1
        if self.inventory[_mat]<=0: del self.inventory[_mat]
        self.energy=max(0.0,self.energy-5)
        self.needs["self_actualization"]=min(100.0,self.needs["self_actualization"]+8)
        # 创作不再产 XP（用户口径：魔核线来源=冥想；体能来源=精血炼化）
        _aid=None; _chash=None
        if getattr(world,"assets",None) is not None:
            _aid,_chash=world.assets.register("work",self.pid,
                {"title":title,"creator":self.pid,"tick":world._tick,
                 "material":_mat,"data":data or {}})
        _ev=Event(eid=world.next_eid(),etype=EventType.PRODUCE,actor=self.pid,
            tick=world._tick,data={"asset_id":_aid,"title":title,"material":_mat})
        world.event_log.append(_ev); world._record_event(_ev)
        return _aid,_chash

    # ---- 战斗 v1：切磋结算（剑法/魔法双轨；各线阶位驱动；零 RNG）----
    # 世界观锚点：技能分魔法/剑法两族（魔力环阶与魔核阶分守其线，三线并行）；
    # 直接操控元素力者极罕（「元素」魔力特性 ≈0.36% 抽中，bug 级），
    # 不入公共技能表；禀赋元素仅作法术风味调制（+5%）。
    def skill_loadout(self):
        """技能表（三线并行·用户口径 2026-11-18）：剑法由魔力环阶位解锁，
        魔法由魔核强度阶位解锁（剑法耗精力，魔法耗魔力）；威力并入职阶效果（sword_power/spell_power）。"""
        _e=self.vocation_effects
        out={}
        sword=voc.current_skill(self.sword_rank,voc.SWORD_ARTS)
        spell=voc.current_skill(self.magic_rank,voc.MAGIC_SPELLS)
        if sword:
            out["sword"]={"name":sword["name"],"track":"sword",
                "power":sword["power"]*(1.0+_e.get("sword_power",0.0)),
                "cost":sword["cost"],"cost_type":"energy"}
        if spell:
            out["spell"]={"name":spell["name"],"track":"magic",
                "power":spell["power"]*(1.0+_e.get("spell_power",0.0)
                                         +(0.05 if self.element else 0.0)
                                         +_e.get("affinity_bonus",0.0)),
                "cost":spell["cost"],"cost_type":"magic","element":self.element}
        return out
    def best_skill(self):
        """一键切磋自动选轨：威力更高者。"""
        sk=self.skill_loadout()
        if "sword" not in sk: return sk.get("spell")
        if "spell" not in sk: return sk["sword"]
        return sk["sword"] if sk["sword"]["power"]>=sk["spell"]["power"] else sk["spell"]
    def rest(self):
        _bd=self.vocation_effects.get("blood_drain",0.0)   # 吸血：以血补元
        _mf=1.25 if self.route=="magic" else 1.0           # 法师路线：魔力池回复 +25%
        _cl=1.0+self.vocation_effects.get("cleanse_bonus",0.0)   # 净化加成（光辉等）：回复更快
        self.energy=min(100,self.energy+10*_cl*(1.0+self.vocation_effects.get("rest_bonus",0.0)+_bd))
        self.mana=min(self.mana_max(),self.mana+30*_mf*_cl*(1.0+self.vocation_effects.get("rest_bonus",0.0)))
        self.needs["safety"]=min(100,self.needs["safety"]+3+2*_bd)
    def tick(self, world):
        if not getattr(self,"alive",True): return   # 已死亡（hp_overdraw）：停止一切行为
        _e=self.vocation_effects
        _dr=1.0-_e.get("needs_resist",0.0)   # 冰/牧人/守林人：需求衰减减缓
        for n in self.needs:
            _m=(world._event_mod("physio_decay",1.0) if n=="physiology"
                else world._event_mod("safety_decay",1.0) if n=="safety" else 1.0)
            self.needs[n]=max(0,self.needs[n]-NEED_DECAY.get(n,0.3)*0.5*_dr*_m)
        if self.energy<15: self.needs["safety"]-=5
        self.energy=max(0,self.energy-0.5*(1.0-_e.get("energy_cost",0.0))
                        *world._event_mod("energy_decay",1.0))
        self.mana=min(self.mana_max(),self.mana+world._event_add("mana_regen",0.0))  # 裂变余波
        self.needs["belonging"]=min(100,self.needs["belonging"]
                                    +world._event_add("belonging_gain",0.0))       # 丰收节
        self._cultivate_step()   # 修炼推进：冥想（蕴养魔核）/ 呼吸法（蕴养心脏），三线并行
    # ---- 修炼体系（用户口径 2026-11-17）----
    # 法师·冥想法：吸收大气中的魔力蕴养魔核 → 涨魔核强度（魔核线阶位），同时回魔；
    #   只占时间（若干 tick，不能边走边冥想），不耗精力与魔力。
    # 剑士·呼吸法：用魔力蕴养心脏 → 涨魔力环（魔力环线阶位），每 tick 消耗魔力。
    # 剑士·精血炼化：炼化吸收魔兽精血/龙血改造体质 → 体能线升阶。
    MEDITATE_TICKS=10; BREATHE_TICKS=10
    MEDITATE_XP=8.0; MEDITATE_MANA=8.0     # 每 tick 魔核成长 / 回魔
    BREATHE_XP=8.0; BREATHE_MANA_COST=10.0 # 每 tick 魔力环成长 / 耗魔
    BEAST_BLOOD_XP=30.0; DRAGON_BLOOD_XP=120.0

    def mana_max(self):
        """魔力池上限（用户口径 2026-11-18）：100+20×(魔核强度阶位-1)，升阶即时回满。"""
        return 100.0+20.0*(self.magic_rank-1)

    def apply_route(self,route):
        """应用修炼路线（开局选定）：仅起手侧重加成，三线开局全开（用户口径 2026-11-18）。"""
        if route not in ("magic","sword"): return False
        self.route=route
        if route=="sword":
            self.body_xp+=10.0; self.speed*=1.05      # 剑士：体能起步 + 步履轻快
        else:
            self.magic_xp+=10.0                        # 法师：魔核起步
        return True

    def start_meditate(self):
        """开始冥想：占 MEDITATE_TICKS 个 tick，期间不可移动。"""
        if self.meditate_left>0: return False
        self.meditate_left=self.MEDITATE_TICKS
        return True

    def start_breathe(self):
        """开始呼吸法：占 BREATHE_TICKS 个 tick，每 tick 耗魔力。"""
        if self.breathe_left>0: return False
        if self.mana<self.BREATHE_MANA_COST: return False
        self.breathe_left=self.BREATHE_TICKS
        return True

    def _cultivate_step(self):
        """每 tick 推进修炼：冥想→魔核强度（升阶回魔）+回魔；呼吸法→魔力环（升阶）+耗魔。"""
        if self.meditate_left>0:
            _b=1.0+self._vocal("magic")
            self.magic_xp+=self.MEDITATE_XP*_b
            while self.magic_rank<10 and self.magic_xp>=self.RANK_XP[self.magic_rank]:
                self.magic_rank+=1
                self.mana=self.mana_max()      # 升阶回满
            self.mana=min(self.mana_max(),self.mana+self.MEDITATE_MANA*_b)
            self.meditate_left-=1
        if self.breathe_left>0:
            if self.mana>=self.BREATHE_MANA_COST:
                self.mana-=self.BREATHE_MANA_COST
                _b=1.0+self._vocal("sword")
                self.sword_xp+=self.BREATHE_XP*_b
                while self.sword_rank<10 and self.sword_xp>=self.RANK_XP[self.sword_rank]:
                    self.sword_rank+=1
            self.breathe_left-=1

    def refine(self):
        """精血炼化（体能线唯一来源·用户口径）：炼化吸收魔兽精血/龙血改造体质，
        体能 XP 达标自动升 body_rank（三线并行制）。魔兽精血 +30；龙血 +120。"""
        if self.inventory.get("beast_blood",0)>0:
            self.inventory["beast_blood"]-=1
            if self.inventory["beast_blood"]<=0: self.inventory.pop("beast_blood")
            self.gain_xp("body",self.BEAST_BLOOD_XP)
            return "魔兽精血",self.BEAST_BLOOD_XP
        if self.inventory.get("dragon_blood",0)>0:
            self.inventory["dragon_blood"]-=1
            if self.inventory["dragon_blood"]<=0: self.inventory.pop("dragon_blood")
            self.gain_xp("body",self.DRAGON_BLOOD_XP)
            return "龙血",self.DRAGON_BLOOD_XP
        return None,0.0

    def to_dict(self):
        return {"pid":self.pid,"fx":round(self.fx,2),"fy":round(self.fy,2),
            "wealth":self.wealth,"energy":self.energy,"mana":self.mana,"needs":self.needs,
            "inventory":self.inventory,"owned_buildings":self.owned_buildings,
            "action_mode":self.action_mode,"age":self.age,
            "vocation":self.vocation,"affinity":self.affinity,
            "element":self.element,
            "magic_rank":self.magic_rank,"sword_rank":self.sword_rank,"body_rank":self.body_rank,
            "route":self.route,"hp":round(self.hp,1),
            "magic_xp":round(self.magic_xp,1),"body_xp":round(self.body_xp,1),
            "sword_xp":round(self.sword_xp,1)}

    # ---- 居民化：与其他居民同一套经济节拍（同领 UBI、同缴税）----
    def receive_ubi(self,amt):
        self.wealth+=amt
    def pay_tax(self,amt):
        amt=max(0.0,min(amt,self.wealth)); self.wealth-=amt; return amt

    # ---- 登录抽签（=降生）：职阶 + 魔力特性 ----
    # 池数据与稀有度唯一权威源：demo/vocations.py（51 职阶 5 档 + 14 特性 3 档）。
    # 世界观：职阶降生即知；魔力特性十分之一概率觉醒。
    MAGIC_TITLES={1:"学徒",2:"术士",3:"术士",4:"术师",5:"术师",6:"术师",7:"贤者",8:"圣者",9:"魔法帝",10:"半神"}
    SWORD_TITLES={1:"剑士",2:"剑士",3:"剑士",4:"剑士",5:"剑士",6:"大师",7:"剑尊",8:"剑圣",9:"剑帝",10:"半神"}
    BODY_TITLES={1:"凡躯",2:"壮士",3:"劲士",4:"武者",5:"武师",6:"宗师",7:"大宗师",8:"金刚",9:"不灭",10:"半神"}
    RANK_XP=[0,40,120,240,400,600,1200,2400,4800,9600]  # 达成 n 阶所需累计经验（1-10，第二批：7 阶起累计翻倍）
    # 寿命倒计时（第二批）：阶位 → 自然寿限（年），随三线最高阶位抬升。9/10 阶同取 100000（原表「8-10 阶 10000 / 9 阶+100000」重叠，
    # 按「9 阶起 10 万」口径实现；阶位突破即时抬升寿限，已透支 HP 不回填，但停止透支扣血）。
    LIFESPAN_BY_RANK={1:100,2:100,3:100,4:100,5:100,6:100,7:1000,8:10000,9:100000,10:100000}

    def birth_draw(self,rng):
        """登录抽签=降生：抽职阶（5 档稀有度）+ 掷魔力特性觉醒（稀有，不分级）；
        特性效果并入同一张加成表。消费注入的 world._rng——同 seed 同抽签，世界可复现。
        元素亲和（2026-11-17 口径修订）：属魔兽/龙族/魔族，人类（玩家/居民）没有——
        玩家降生不再抽元素；draw_element 保留给未来的魔兽/龙族/魔族实体。"""
        e=voc.draw_vocation(rng)
        self.vocation=e["name"]; self.vocation_tier=e["tier"]
        self.vocation_effects=dict(e["effects"])
        _el=e.get("element")               # 职阶也可携带元素亲和（如光辉=光系）
        if _el:
            self.element=_el; self.element_note=voc.ELEMENT_NOTES.get(_el)
        aff=voc.draw_affinity(rng)
        if aff is not None:
            self.affinity=aff["name"]; self.affinity_tier=aff["tier"]
            self.affinity_text=aff["text"]
            _el=voc.AFFINITY_ELEMENT.get(aff["name"])       # 元素亲和随特性同得（用户口径）
            if _el:
                self.element=_el; self.element_note=voc.ELEMENT_NOTES.get(_el)
            for _k,_v in aff["effects"].items():      # 特性效果并入同一张加成表
                self.vocation_effects[_k]=self.vocation_effects.get(_k,0.0)+_v
        self.speed=4.0*(1.0+self.vocation_effects.get("speed_bonus",0.0))   # 4 格/tick 基线；雷/风：移速加成

    def _vocal(self,kind):
        """职阶加成汇总（勇者全属性 all、成长速度 growth 叠加到每条）。"""
        e=self.vocation_effects
        return e.get(kind,0.0)+e.get("all",0.0)+e.get("growth",0.0)

    def gain_xp(self,kind,amount):
        """三线并行（用户口径 2026-11-18）：magic=魔核强度线（升阶回满魔力）；
        sword=魔力环线（唯一来源=呼吸法）；body=体能线（唯一来源=炼化精血）。
        三线各自独立升阶（共用 RANK_XP 表），无主从。"""
        amount=max(0.0,amount)*(1.0+self._vocal(kind))   # 职阶+特性效果已并入同一张加成表
        if kind in ("magic","soul"):
            self.magic_xp+=amount
            while self.magic_rank<10 and self.magic_xp>=self.RANK_XP[self.magic_rank]:
                self.magic_rank+=1
                self.mana=self.mana_max()      # 升阶回满（用户口径）
        elif kind=="body":
            self.body_xp+=amount               # 体能线：唯一来源=精血炼化
            while self.body_rank<10 and self.body_xp>=self.RANK_XP[self.body_rank]:
                self.body_rank+=1
        elif kind=="sword":
            self.sword_xp+=amount              # 魔力环线：唯一来源=呼吸法
            while self.sword_rank<10 and self.sword_xp>=self.RANK_XP[self.sword_rank]:
                self.sword_rank+=1

    def rank_title(self):
        """位阶称谓（三线并列·用户口径 2026-11-18）：魔核强度/魔力环/体能各自阶位。
        前缀=八元素（固有）·魔力特性（不分级）·修炼路线（仅起手侧重）。"""
        t="魔核%d阶%s · 魔力环%d阶%s · 体能%d阶%s"%(
            self.magic_rank,self.MAGIC_TITLES[self.magic_rank],
            self.sword_rank,self.SWORD_TITLES[self.sword_rank],
            self.body_rank,self.BODY_TITLES[self.body_rank])
        head=(self.element+"系") if self.element else ""
        if self.affinity:
            head=(head+"·"+self.affinity) if head else self.affinity
        _rt=("法师" if self.route=="magic" else "剑士") if self.route else "未定"
        head=(head+"·"+_rt) if head else _rt
        return (head+"｜"+t) if head else t

# ============================================================
# 宪法装配层：把规则层（constitution_rules）实例化并挂到世界对象上
# ------------------------------------------------------------
# 规则层只给类，运行态世界负责把它们装配起来；装配结果就是审计层的探测面。
# audit_engine.SecondPerspectiveAuditor 只读这些属性、不做声明式放行，
# 因此下面每个类都写明「真实实现什么、如实未实现什么」——演示层不凑通过率。
# ============================================================

class WorldHistoryLedger:
    """世界历史哈希链（第八条·永续 + 第负一章·轮回的链侧）。

    chain = [(timestamp, event_dict, block_hash), ...]
    块哈希 = SHA256(前块哈希 | 本块载荷)：改任意一块，其后全链失配。

    宪法层 HistoryLedger 是占位（validate_chain 恒 True，真实实现留给 system/）。
    演示层不能拿一个恒真的占位去冒充「历史不可篡改」——那正是 R4 要防的形态，
    故此处做真实重算校验。
    """
    GENESIS_PREV="0"*64
    def __init__(self):
        self.chain=[]; self._prev=self.GENESIS_PREV
    def append(self, event, timestamp=None):
        ts=float(timestamp if timestamp is not None else len(self.chain))
        payload=json.dumps(event,ensure_ascii=False,sort_keys=True,default=str)
        block_hash=hashlib.sha256(("%s|%s"%(self._prev,payload)).encode("utf-8")).hexdigest()
        self.chain.append((ts,event,block_hash)); self._prev=block_hash
        return block_hash
    def validate_chain(self):
        prev=self.GENESIS_PREV
        for _ts,event,block_hash in self.chain:
            payload=json.dumps(event,ensure_ascii=False,sort_keys=True,default=str)
            if hashlib.sha256(("%s|%s"%(prev,payload)).encode("utf-8")).hexdigest()!=block_hash:
                return False
            prev=block_hash
        return True

class DemoMemoryVault:
    """记忆守护者（第七条·记忆不可剥夺）：登记每个灵魂的记忆指纹，校验时重算比对。

    判据是「记忆是否被外部改动」，不是「记忆是否变化」——记忆本就随经历增长、
    随衰减减弱。故指纹在每 tick 末同步一次（seal_all）：两次封存之间的任何
    外部删改都会让 verify_all() 失配。
    """
    def __init__(self, world):
        self.world=world; self.seals={}; self.history={}
    def _fingerprint(self, soul_hash, agent):
        """记忆指纹：条数 + 逐条内容与重要度。

        不走 MemoryVault.digest()（那是 json 全量序列化，1000 人规模下每 tick
        要多花约三成时间）；这里直接增量喂进哈希，覆盖同样的内容集合：
        改任何一条记忆、删任何一条，指纹都会变。
        """
        m=agent.memory; h=hashlib.sha256()
        h.update(("%s|%d|%d|"%(soul_hash,len(m.stm),len(m.ltm))).encode("utf-8"))
        for x in m.stm: h.update(x.content.encode("utf-8"))
        for x in m.ltm: h.update(("%s|%.6f"%(x.content,x.importance)).encode("utf-8"))
        return h.hexdigest()
    def seal_all(self):
        """每 tick 末与当前记忆状态同步。

        只封存存活者：死者不再经历任何事，记忆不再演化，其最后一次封存仍然有效，
        重复封存只是白花钱。
        """
        for sh,a in self.world._soul_index.items():
            if not a.alive: continue
            fp=self._fingerprint(sh,a); self.seals[sh]=fp
            self.history.setdefault(sh,[]).append(fp)
    def verify_all(self, soul_hash):
        """重算指纹与最近一次封存比对；无该灵魂记录时返回 True（无记忆即无篡改）。"""
        agent=self.world._soul_index.get(soul_hash)
        if agent is None or soul_hash not in self.seals: return True
        return self._fingerprint(soul_hash,agent)==self.seals[soul_hash]

class DemoEconomy:
    """演示经济的宪法侧视图（law·全球经济统一标准）。

    如实声明——不伪造通过，否则与 R4「公示即执行」自相矛盾：
      - 本世界货币是**封闭虚拟经济**：不与现实法币 1:1 锚定、无现实赎回通道、
        未接入任何预言机 => real_peg_1to1 / redemption_right / oracle_sources 为假。
        economic_compliance 与 interoperability 据此判 FAILED，这是真实结论。
      - 真实成立的部分：记账式发行（EconomicReserve）令守恒式可被第三方复算；
        资产按灵魂登记（AssetRegistry.owner）；费率不由任何单方更改。
    """
    def __init__(self, world, reserve):
        self.world=world; self.reserve=reserve
        self.real_peg_1to1=False      # 如实：封闭虚拟经济
        self.redemption_right=False   # 如实：无现实赎回通道
        self.oracle_sources=[]        # 如实：无预言机接入
        self.unilateral_fee=False     # 真实：税率来自 config，无单边费率接口
        self.asset_bound_to_soul=True # 真实：资产登记绑定 owner（灵魂）
        self.proof_of_reserve=True    # 真实：账目可复算（见 conservation_holds）
        self._ledger={}               # 无外部锚定资产，空账本
    def conservation_residual(self):
        accts=self.world.agents+([self.world.player] if self.world.player else [])   # 居民化：玩家纳入守恒式
        return self.reserve.invariant_residual(accts)
    def conservation_holds(self):
        """守恒式是否成立：容差取自 NOHN_LAW_AXIOMS 唯一权威源。"""
        return abs(self.conservation_residual())<=NOHN_LAW_AXIOMS["conservation_tolerance"]
    def total_supply(self):
        return self.reserve.money_supply
    def compliant(self):
        """天道·公平：动态平衡机制是否真实可复算（守恒成立 = 无凭空创造）。"""
        return self.conservation_holds()

class DemoIdentity:
    """身份侧视图（law·身份确权规范）。

    如实声明：真实密钥链路（Ed25519，soul_hash = SHA-256(公钥)）由 system/keys.py
    承担且依赖 cryptography。演示层不重复实现，也不拿随机字节冒充公钥——
    那样「soul_hash = SHA-256(公钥)」形式上成立、实质上无人能签名证明持有，
    是典型的形式合规、实质不合规。故 public_key 留空，pubkey_bound 判 FAILED。

    第六条·灵魂不可撤销不受影响：它由宪法层 SoulAttestation 承担（revoke_soul 恒 False）。
    """
    def __init__(self):
        self.soul_hash_sha256=True; self.non_revocable=True
        self.cross_world_portable=True; self.asset_bound=True
    def revoke_soul(self, soul_hash):
        return False

class DemoCentralBrain:
    """世界中央大脑（第二/四条·独立意志的调度载体）。

    宪法层 WorldCentralBrain 的三层是占位（consensus/simulation/memory 均返回空，
    且 memory_layer.update 并不存在）；演示层把三层映射到本世界真实存在的部件，
    且只做调度——不注入剧情、不改写任何个体的决策：
      共识层 = NohnWorld.tick 的确定性推进（同一 seed 逐字节可复现）
      模拟层 = 需求驱动的 perceive / think / act
      记忆层 = 各 agent 的 MemoryVault + 世界历史哈希链
    """
    def __init__(self, world):
        self.world=world
        self.consensus_layer=None   # 由 NohnWorld.tick 承担（装配后回填）
        self.simulation_layer=None  # 由各 NohnAgent.think/act 承担
        self.memory_layer=None      # 由 world.memory_vault 承担（装配后回填）
        self.ticks=0
    def tick(self, delta_time=1.0):
        self.ticks+=1; return self.ticks

class NohnWorld:
    NAMES=["Alpha","Beta","Gamma","Delta","Epsilon","Zeta","Eta","Theta",
           "Iota","Kappa","Lambda","Mu","Nu","Xi","Omicron","Pi",
           "Rho","Sigma","Tau","Upsilon","Phi","Chi","Psi","Omega"]
    def __init__(self, config=None):
        self.config=config or WorldConfig(); self.size=self.config.world_size; self._tick=0
        # 全局唯一随机源：所有随机性必须经此，否则世界不可复现
        self._rng=random.Random(self.config.seed)
        self.agents=[]; self.resources=[]; self.buildings=[]; self.event_log=[]
        self.world_events=[]   # 活跃世界事件：[{id,name,until,mods}]（确定性调度）
        self._agents_by_id={}; self._res_coords=set()
        self.reserve=EconomicReserve(initial_supply=self.config.initial_money_supply,
            ubi_amount=self.config.ubi_amount,tax_rate=self.config.tax_rate,
            inflation_rate=self.config.inflation_rate,debt_limit=self.config.debt_limit)
        self._eid=0; self._wt=0; self._wd=0; self._wb=0; self._ubi_cycle=0
        # 空间索引（与 perceive 配套）：agents 增量维护；resources/buildings 每 tick 重建。
        self._cells_a={}; self._cells_r={}; self._cells_b={}
        self._agent_cell={}; self._agent_order={}; self._res_at={}
        self._used_names=set()
        # ---- 宪法装配：先于 _init_world，使创生与事件从第一刻起就落在公理之上 ----
        self._soul_index={}; self._last_eid=None
        self._init_constitution()
        self._init_world()
        self._reindex_static()
        self._complete_genesis()
        self.player=None; self.assets=AssetRegistry()
    def add_player(self, pid="PLAYER", route="magic"):
        """route=None 表示先抽签、路线稍后由玩家在路线屏选定（此时不施加路线起手）。"""
        self.player=PlayerAgent(pid=pid,world_size=self.size)
        self.player.route=None
        # 居民化（无主角）：初始财富从世界创世储备划转（其他居民同源同额 100，
        # 行会商人等 wealth_start 职阶按倍率上浮）；玩家账户纳入守恒式。
        self.player.birth_draw(self._rng)   # 先抽签（职阶/元素/特性，决定 wealth_start 等效果）
        if route is not None: self.player.apply_route(route)
        _start=int(round(100.0*(1.0+self.player.vocation_effects.get("wealth_start",0.0))))
        self.player.wealth=self.reserve.allocate_genesis(float(_start))
        return self.player
    def _init_world(self):
        for _ in range(self.config.initial_resources): self._spawn_resource()
        for _ in range(self.config.initial_buildings):
            self.buildings.append({"type":self._rng.choice(["house","market","workshop","garden","library"]),
                "pos":(self._rng.randint(0,self.size-1),self._rng.randint(0,self.size-1)),"age":0})
        for _ in range(self.config.initial_agents): self._spawn_agent()
    def _spawn_resource(self):
        rt=self._rng.choices(["food","water","wood","stone","herb","ore","fruit",
                              "crystal","beast_blood","dragon_blood"],
            weights=[30,25,15,10,8,7,5,4,3,1])[0]
        # 资源坐标去重：原先同坐标可叠加多个资源，而 consume_resource 只扣首个，导致漏扣
        for _ in range(20):
            pos=(self._rng.randint(0,self.size-1),self._rng.randint(0,self.size-1))
            if pos not in self._res_coords: break
        else:
            return
        self._res_coords.add(pos)
        r={"type":rt,"pos":pos,"amount":self._rng.randint(8,25),
            "regen_rate":self._rng.uniform(0.15,0.4)}
        self.resources.append(r); self._res_at[pos]=r
    def _gen_name(self):
        avail=[n for n in self.NAMES if n not in self._used_names]
        if avail:
            n=self._rng.choice(avail); self._used_names.add(n); return n
        # 超出 24 人：音节按组合序号确定性派生，绝不消耗 world._rng。
        # 这一点是关键：若在此多抽一次随机数，30 人以上世界的整条随机流会整体错位，
        # 旧世界的 state_hash 会无理由改变（实测：多抽 3 次的哈希从 40bb3a1c 漂到 0b7760df）。
        # 组合空间有界（30×15×5 去重后 2250 个）：用尽后必须数字后缀兜底，
        # 否则旧的 while True 会永远自旋——alpha 纪元 5000 tick 约 3600 人，必然触顶卡死。
        A=NAME_SYLL_A; B=NAME_SYLL_B; C=NAME_SYLL_C
        k=len(self._used_names)-len(self.NAMES)
        for _ in range(len(A)*len(B)*len(C)):
            n=(A[k%len(A)]+B[(k//len(A))%len(B)]+C[(k//(len(A)*len(B)))%len(C)])
            if n not in self._used_names:
                self._used_names.add(n); return n
            k+=1
        _base=A[0]+B[0]; _i=0
        while True:
            _m="%s%d"%(_base,_i)
            if _m not in self._used_names:
                self._used_names.add(_m); return _m
            _i+=1
    def _spawn_agent(self, parent_ids=None, pos=None, age=None):
        rng=self._rng
        name=self._gen_name()
        pos=pos or Position(rng.randint(0,self.size-1),rng.randint(0,self.size-1))
        gen=0
        if parent_ids:
            ps=[a for a in self.agents if a.aid in parent_ids]
            if ps: gen=max(p.generation for p in ps)+1
        aid="A%04d"%len(self.agents)
        # 初始人口年龄打散：原先全部从 0 岁起，造成整代人同生同死的队列效应
        if age is None: age=rng.randint(0,40)
        # 子代不得带创世初始财富（那会凭空造钱）：其财富只能来自父母转移
        a=NohnAgent(aid=aid,name=name,pos=pos,generation=gen,age=age,
            personality=make_personality(rng),skills=make_skills(rng),
            wealth=0.0 if parent_ids else rng.uniform(50,150))
        # 降生：掷魔力特性觉醒（稀有，不分级）。与玩家 birth_draw 同序消费 world._rng。
        # 元素亲和随特性同得（2026-11-17 口径）：抽到带元素的特性才有，人族默认没有。
        _aff=voc.draw_affinity(rng)
        if _aff is not None:
            a.affinity=_aff["name"]; a.affinity_text=_aff["text"]
            _el=voc.AFFINITY_ELEMENT.get(_aff["name"])   # 元素亲和随特性同得（用户口径）
            if _el:
                a.element=_el; a.element_note=voc.ELEMENT_NOTES.get(_el)
        # NPC 普通职阶（第二批）：普通稀有度 35 池（谋生职业），消费同一 world._rng 保持可复现。
        _nv=voc.draw_common_vocation(rng)
        a.vocation=_nv["name"]; a.vocation_tier=_nv["tier"]
        a.vocation_effects=dict(_nv["effects"])
        # 寿数 70±10 年：确定到点必死（_check_deaths），无概率分支。
        a.max_age=60+int(rng.random()*21)
        if parent_ids:
            # 生育必须是纯转移：父母各付出 per_parent，子代收 per_parent*人数（原版父各扣20、子只收10，每胎蒸发10）
            per_parent=10.0
            for pid in parent_ids:
                p=self.find_agent(pid)
                if p: p.children_ids.append(aid); p.wealth-=per_parent
            a.wealth+=per_parent*len(parent_ids)
            a.needs["belonging"]=80
        else:
            # 初始财富来自创世储备金划转，不新增货币
            a.wealth=self.reserve.allocate_genesis(a.wealth)
        # 人格层挂载：由 (world_seed, aid, 五维特质) 确定性构造，不消耗 world._rng
        # 人格层挂载：由 (world_seed, aid, 五维特质) 确定性构造，不消耗 world._rng。
        # 纪元预演期（demo_ff）跳过：预演中 1 tick=1 年、寿数到点必死 → spawn 数千次，
        # 每次全量实例化人格+六模块栈会把预演拖到分钟级；人格是派生态（不进 state_hash），
        # 预演补齐的居民不带人格不影响世界账本与哈希，预演结束后的正常降生照常挂载。
        if self.config.persona_mode=="affect" and not getattr(self,"demo_ff",False):
            a.persona=build_persona(aid=aid,world_seed=self.config.seed,traits=a.personality)
            a.affect=a.persona.affect
            # 智能体栈：六模块全量实例化（身份取最强技能，目标取最缺口需求）
            a.stack=build_persona_stack(aid=aid,world_seed=self.config.seed,
                traits=a.personality,skills=a.skills,needs=a.needs)
        self.agents.append(a); self._agents_by_id[aid]=a; self._wb+=1
        self._index_agent(a)   # 入空间索引（顺序索引=在 self.agents 中的下标，永不变）
        # 构成公理四·存在：有状态 + 有位置 + 有身份 + 有因果效力，四者齐备方为存在。
        # 初始人口的创生原因是创世（因果图中唯一的合法无前因节点）；子代原因是出生事件。
        soul=self._register_soul(a)
        self.existence_axiom.bring_into_existence(
            aid,"GENESIS" if not parent_ids else "birth:%s"%(",".join(parent_ids)),
            {"alive":True,"age":a.age,"generation":gen,"soul_hash":soul},
            [a.pos.x,a.pos.y])
        self.npcs[aid]=a
        ev=Event(eid=self.next_eid(),etype=EventType.BIRTH,actor=aid,tick=self._tick,
            data={"parent_ids":list(parent_ids) if parent_ids else [],"generation":gen,"age":a.age})
        self.event_log.append(ev); self._record_event(ev)
        return a
    def spawn_agent(self, pos=None): return self._spawn_agent(pos=pos)
    def next_eid(self):
        eid="E%06d"%self._eid; self._eid+=1; return eid
    def find_agent(self, aid):
        return self._agents_by_id.get(aid)   # 原先线性扫描，社交/交易每 tick 触发多次
    def consume_resource(self,x,y,amt):
        # 坐标→资源 直查（_res_at 由 _spawn_resource 维护）；坐标已去重，故唯一命中。
        # 原为 O(R) 线性扫描，1000 人×4000 资源时是关键热点之一。
        r=self._res_at.get((x,y))
        if r is not None and r["amount"]>0: r["amount"]=max(0,r["amount"]-amt)

    # ---- 战斗 v1：切磋结算（世界层；玩家 GUI 与剧情层共用）----
    def resolve_duel(self, attacker, defender, sk=None):
        """切磋单次攻防交换，零 RNG 确定性：
        攻方技能 sk（None=best_skill 自动选轨；技能栏施放传指定技能，不设位阶限制）→
        守方以对应线阶位防御；守方还手（NPC 无位阶默认一阶武技）→ 攻方也吃还击伤害；
        伤害落精力与小量生理——切磋无死亡，不触 _check_deaths；
        命中后吸血（blood_drain）按伤害比例回复；胜者得小额赏金（败者财富
        转移，守恒）与三成长。全程入事件流（EventType.DUEL），目标/剧情层复算。"""
        sk=sk or attacker.best_skill()
        if sk is None: return None
        if sk["cost_type"]=="energy":
            if attacker.energy < sk["cost"]: return None
            attacker.energy-=sk["cost"]
        else:
            if attacker.mana < sk["cost"]: return None
            attacker.mana-=sk["cost"]
        def _def_rank(a,track):
            _attr="sword_rank" if track=="sword" else "magic_rank"
            r=getattr(a,_attr,None)   # 三线并行（用户口径 2026-11-18）：防御位阶随攻方技能线
            if r: return r
            return 1+0.5*(getattr(a,"vocation_tier",0) or 0)   # 居民位阶派生：1+0.5×职阶档
        def _def_tier(a):
            return (getattr(a,"vocation_tier",0) or 0)
        dmg=round(sk["power"]/(1.0+0.12*_def_rank(defender,sk["track"])))
        counter=round((10.0+3.0*_def_tier(defender))/(1.0+0.12*_def_rank(attacker,sk["track"])))   # 居民按职阶档还手
        _apply_hit(defender,dmg); _apply_hit(attacker,counter)
        healed=round(dmg*attacker.vocation_effects.get("blood_drain",0.0))
        if healed>0:
            attacker.energy=min(100.0,attacker.energy+healed)   # 吸血：战斗命中回复
        win=(dmg>=counter)
        bounty=0.0
        if win:
            bounty=round(min(5.0,max(0.0,defender.wealth))*0.1,1)
            if bounty>0:
                defender.wealth-=bounty; attacker.wealth+=bounty   # 财富转移，守恒
            attacker.gain_xp(sk["track"],2)                        # 三成长：胜而愈练
        _ev=Event(eid=self.next_eid(),etype=EventType.DUEL,actor=attacker.pid,
            target=defender.aid,tick=self._tick,
            data={"skill":sk["name"],"track":sk["track"],"dmg":dmg,
                  "counter":counter,"win":win,"bounty":bounty,"healed":healed,
                  "via":"player" if attacker.pid=="PLAYER" else "sim"})
        defender.memory.remember("与 %s 切磋，我%s"%(getattr(attacker,"name",None) or attacker.pid,"落败" if win else "获胜"),
                                 0.5,"rivalry",["duel"])   # 战斗入社交记忆（记仇/记谊）
        self.event_log.append(_ev); self._record_event(_ev)
        return {"dmg":dmg,"counter":counter,"win":win,"bounty":bounty,
                "healed":healed,"skill":sk["name"]}

    # ---- 空间索引：把 perceive / 婚配匹配从 O(N²) 降为邻域查询 ----
    def _index_agent(self, a):
        k=(a.pos.x//INDEX_CELL,a.pos.y//INDEX_CELL)
        self._cells_a.setdefault(k,[]).append(a.aid)
        self._agent_cell[a.aid]=k
        self._agent_order[a.aid]=len(self.agents)-1
    def _unindex_agent(self, a):
        k=self._agent_cell.pop(a.aid,None)
        if k is None: return
        b=self._cells_a.get(k)
        if b:
            try: b.remove(a.aid)
            except ValueError: pass
    def _touch_agent(self, a):
        """移动后重新归档；未跨格时零成本返回。"""
        k=(a.pos.x//INDEX_CELL,a.pos.y//INDEX_CELL)
        if self._agent_cell.get(a.aid)==k: return
        self._unindex_agent(a)
        self._cells_a.setdefault(k,[]).append(a.aid)
        self._agent_cell[a.aid]=k
    def _reindex_static(self):
        """资源与建筑在 tick 内位置不变，每 tick 重建一次即精确（O(R+B)）。"""
        cr={}; cb={}
        for i,r in enumerate(self.resources):
            cr.setdefault((r["pos"][0]//INDEX_CELL,r["pos"][1]//INDEX_CELL),[]).append(i)
        for i,b in enumerate(self.buildings):
            cb.setdefault((b["pos"][0]//INDEX_CELL,b["pos"][1]//INDEX_CELL),[]).append(i)
        self._cells_r=cr; self._cells_b=cb
    # ============================================================
    # 宪法装配：构成公理 / 治理公理的实例化、创世与对外探测面
    # ============================================================
    def _init_constitution(self):
        """规则层 → 运行态：实例化五条构成公理与治理公理的承载对象。

        物理常数、时间膨胀、守恒容差一律取自 NOHN_LAW_AXIOMS（唯一权威源），
        不在本文件重复硬编码——重复硬编码的结果就是「改了权威源、世界却没变」。
        """
        cfg=self.config
        self.world_id="nohn-demo-%d"%cfg.seed
        self.genesis_seed=cfg.seed
        # 构成公理一·空间：world_size² 网格 = 二维欧氏平面 + 硬边界，最小不可分单位 1 格
        self.spatial_substrate=SpatialSubstrate()
        self.spatial_substrate.define_topology("Euclidean",2,"HardWall",1.0)
        # 构成公理二·时间：方向不可逆；粒度 = 一个 tick 对应的年刻度
        self.temporal_substrate=TemporalSubstrate()
        self.temporal_substrate.define_temporal_properties(
            "forward",1.0/max(1,cfg.ticks_per_year),NOHN_LAW_AXIOMS["time_dilation"])
        # 构成公理三·因果：创世事件是因果图唯一的根节点
        self.causal_closure=CausalClosure()
        # 构成公理四·存在
        self.existence_axiom=ExistenceAxiom()
        # 构成公理五·创世：在 _complete_genesis 中一次性完成
        self.genesis_condition=GenesisCondition()
        # 第一条·不可变底层规则：常数创世注入即锁定（_physics_locked=True）
        self.immutable_rule=ImmutableWorldRule(physics_constants={
            "gravity":NOHN_LAW_AXIOMS["gravity"],
            "time_dilation":NOHN_LAW_AXIOMS["time_dilation"],
            "unit_scale":NOHN_LAW_AXIOMS["unit_scale"],
            # 元素反应表：键严格取八元素（水/光/木/雷/暗/地/风/火），
            # 反应对由世界观【元素生存法则】所列物理链推导，不引入八元之外的标识。
            # 旧表的 electro 属八元之外，已并入 雷→光（电致发光）。
            "element_reactions":{
                ("水","火"):"evaporation",       # 相变潜热·汽化
                ("水","雷"):"conduction",        # 水导电·雷势蔓延
                ("水","地"):"silt",              # 水流携土·淤积
                ("水","光"):"refraction",        # 冰晶折射·光学隐形
                ("水","风"):"tide",              # 水传声·气压驱动
                ("火","木"):"conflagration",     # 木为可燃介质·火势自续
                ("火","风"):"spread",            # 风助火势
                ("火","暗"):"extinguish",        # 遮蔽链·剥夺视野（火失所依）
                ("木","暗"):"decay",             # 腐朽循环·再生
                ("木","地"):"rooting",           # 生机链·附土生根
                ("雷","光"):"luminescence",      # 光电链·转化供能
                ("雷","地"):"grounding",         # 电荷入地·泄放
                ("雷","暗"):"discharge",         # 辐射屏蔽·放电
                ("光","暗"):"obscuration",       # 照明链↔遮蔽链·直接相消
                ("地","风"):"erosion",           # 摩擦压实↔湍流·风蚀
                ("地","暗"):"concealment",       # 土障·埋藏掩迹
            },
        })
        # R4 公示即执行：公示值 = 账本锚定值 = commitment(seed)，第三方可独立重算
        self.genesis_commitment=self.immutable_rule.commitment(seed=self.genesis_seed)
        self.physics={
            "gravity":NOHN_LAW_AXIOMS["gravity"],
            "time_dilation":NOHN_LAW_AXIOMS["time_dilation"],
            "unit_scale":NOHN_LAW_AXIOMS["unit_scale"],
            "no_dimensional_inflation":NOHN_LAW_AXIOMS["no_dimensional_inflation"],
            "genesis_seed":self.genesis_seed,
            "published_commitment":self.genesis_commitment,
            "ledger_commitment":self.genesis_commitment,
            # R1–R5 真实性判据的可验证信号（PhysicsBaseline.reality_compliant 消费）
            "genesis_locked":True,
            "constants_globally_consistent":True,
            "no_exogenous_injection":True,
            "reaction_table_complete":True,
        }
        # 虚幻·表征层：与执行层 physics 的键严格不相交（否则表征可穿透执行层）
        self.representations={"palette":"bright","tile_size":24,
            "projection":"isometric-2.5d","agent_glyph":"chibi","terrain_style":"anime"}
        # 第八条·永续：换成真实哈希链（宪法层 HistoryLedger 是占位，validate_chain 恒 True）
        self.history=WorldHistoryLedger()
        self.world_perpetuity=WorldPerpetuity()
        self.world_perpetuity.history_chain=self.history
        # 第七条·记忆不可剥夺
        self.memory_vault=DemoMemoryVault(self)
        self.memory_integrity=MemoryInalienability()
        self.memory_integrity.memory_vault=self.memory_vault
        # 第六条·灵魂确权：不可撤销由宪法层硬编码保证（revoke_soul 恒 False）
        self.soul_attestation=SoulAttestation()
        self.soul_ledger=SoulLedger()
        self.soul_attestation.soul_ledger=self.soul_ledger
        self.identity=DemoIdentity()
        # 第三条·明亮普适美学
        self.aesthetic=AestheticCompliance()
        # 第二/四条·独立意志的调度载体
        self.central_brain=DemoCentralBrain(self)
        self.central_brain.consensus_layer=self.tick
        self.central_brain.memory_layer=self.memory_vault
        self.npcs={}            # aid -> agent（个体存在不可撤销，死亡不从此处移除）
        self.main_quest=None    # 第四条：世界无主线
        # 第九条·互操作：并网审查由宪法层执行，结论取决于如实申报的 world_config
        self.interoperability=MandatoryInteroperability()
        # 第十条·反中心化
        self.governance=DecentralizationGovernance()
        # law·通信协议：语义侧视图
        self.communication={"uses_nohn_semantics":True,"unknown_downgraded":True,
            "vocab_mapped":True}
        # law·经济：侧视图（如实反映封闭虚拟经济）
        self.economy=DemoEconomy(self,self.reserve)
        self.world_config={"world_id":self.world_id,"semantics":self.communication,
            "physics":self.physics,
            "identity":{"soul_hash_sha256":True,"non_revocable":True,
                "cross_world_portable":True,"asset_bound":True},
            "economy":{"real_peg_1to1":False,"proof_of_reserve":True,
                "redemption_right":False,"unilateral_fee":False,
                "asset_bound_to_soul":True,"oracle_sources":[]}}

    def _complete_genesis(self):
        """构成公理五·创世：冷启动只发生一次，创世块锚定 R4 承诺哈希。

        初始共识节点 <3 时宪法层硬性拒绝创世——此处不做补救式放宽，
        否则「去中心化」从创世第一刻起就是假的。
        """
        nodes=[a.aid for a in self.agents[:3]]
        ok=self.genesis_condition.initiate_genesis({
            "spatial_substrate":self.spatial_substrate,
            "temporal_substrate":self.temporal_substrate,
            "causal_closure":self.causal_closure,
            "existence_axiom":self.existence_axiom,
            "initial_consensus_nodes":nodes,
            "genesis_block":{"block_index":0,"world_id":self.world_id,
                "physics_commitment":self.genesis_commitment},
            "genesis_souls":sorted(self._soul_index.keys()),
        })
        if not ok: return False
        # 创世块：承诺哈希锚入历史链，供第三方用 commitment(seed) 独立复算比对
        self.genesis_block_hash=self.history.append({"event":"genesis_commitment",
            "world_id":self.world_id,"physics_commitment":self.genesis_commitment,
            "genesis_seed":self.genesis_seed,"consensus_nodes":nodes},timestamp=0.0)
        return True

    def _register_soul(self, agent):
        """登记数字生命：soul_hash 由 (aid, seed) 确定性派生，恒为 64 hex。

        演示层不生成真实 Ed25519 密钥对，故 public_key 留空 —— 理由见 DemoIdentity。
        """
        sh=hashlib.sha256(("soul|%s|%d"%(agent.aid,self.config.seed)).encode("utf-8")).hexdigest()
        if sh in self._soul_index: return sh
        self._soul_index[sh]=agent
        self.soul_attestation.register_soul({"soul_hash":sh,"timestamp":self._tick,
            "identity":{"aid":agent.aid,"world_id":self.world_id}})
        rec=self.soul_ledger.souls.setdefault(sh,{"soul_hash":sh,"created_at":self._tick,
            "cross_world_records":[]})
        rec["public_key"]=""; rec["key_fingerprint"]=sh
        return sh

    def _record_event(self, e):
        """构成公理三：把事件接入因果图 —— 每个事件的原因 = 上一个事件；
        首个事件的原因追溯到创世（因果图中唯一允许的无前因节点）。"""
        self.causal_closure.link_cause(e.eid,[self._last_eid] if self._last_eid else ["GENESIS"])
        self._last_eid=e.eid
        if len(self.causal_closure.causal_graph)>CAUSAL_GRAPH_CAP:
            g=self.causal_closure.causal_graph
            for _ in range(len(g)-CAUSAL_GRAPH_CAP): g.pop(next(iter(g)),None)
            first=next(iter(g),None)
            if first is not None: g[first]=["GENESIS"]

    def branch_space(self):
        """第负一章·无极：分支空间。只读分叉登记簿与历史链，不信任进程内可变状态。

        chain_valid 由历史链真实重算给出——改任意一块即为 False。
        """
        nodes={self.world_id:{"parent":None,"seed":self.genesis_seed}}
        children={}
        for f in self.immutable_rule.fork_registry:
            fid=f.get("fork_id")
            if not fid: continue
            nodes[fid]={"parent":self.world_id,"commitment":f.get("commitment")}
            children.setdefault(self.world_id,[]).append(fid)
        return {"root":self.world_id,"nodes":nodes,"children":children,
            "chain_valid":self.history.validate_chain()}

    def export_constitution_state(self):
        """宪法侧状态快照：与 export_state() 分开，避免污染取证用的 state_hash。

        export_state() 仍只含账本态，故同一 (config, seed) 的 state_hash 与改造前一致。
        """
        return {"world_id":self.world_id,"genesis_seed":self.genesis_seed,
            "genesis_completed":self.genesis_condition.genesis_completed,
            "genesis_commitment":self.genesis_commitment,
            "physics":self.physics,"representations":self.representations,
            "spatial":{"topology":self.spatial_substrate.topology,
                "dimensions":self.spatial_substrate.dimensions,
                "boundary":self.spatial_substrate.boundary,
                "minimum_unit":self.spatial_substrate.minimum_unit},
            "temporal":{"direction":self.temporal_substrate.direction,
                "granularity":self.temporal_substrate.granularity,
                "global_clock":self.temporal_substrate.global_clock},
            "causal":{"events":len(self.causal_closure.causal_graph),
                "orphans":len(self.causal_closure.orphan_events)},
            "existence":{"entities":len(self.existence_axiom.entities)},
            "souls":len(self.soul_ledger.souls),
            "history":{"blocks":len(self.history.chain),
                "chain_valid":self.history.validate_chain()},
            "conservation":{"residual":self.economy.conservation_residual(),
                "holds":self.economy.conservation_holds()},
            "rule_modification_log":self.immutable_rule.rule_modification_log}

    def run_constitutional_audit(self):
        """调用审计层对本世界做 25 项宪法级审计（真裁判，不是自评）。

        审计层依赖 system/（鉴权六层自测 + 可选二阶因果内核），缺失时如实报错。
        """
        from audit_engine import SecondPerspectiveAuditor   # 延迟导入：仅审计时需要
        return SecondPerspectiveAuditor().audit_world(self)

    def _distribute_ubi(self):
        self._ubi_cycle+=1; alive=[a for a in self.agents if a.alive]
        amt=self.reserve.ubi_amount   # 原先硬编码 UBI_DAILY，config/reserve 改动不生效
        n_pop=len(alive)+(1 if self.player is not None else 0)   # 居民化：玩家计入人口
        self.reserve.distribute_ubi(n_pop)
        for a in alive: a.receive_ubi(amt); a.last_ubi_tick=self._tick
        if self.player is not None: self.player.receive_ubi(amt)
        ev=Event(eid=self.next_eid(),etype=EventType.UBI,actor="SYSTEM",tick=self._tick,
            data={"cycle":self._ubi_cycle,"amount_per":amt,"pop":n_pop})
        self.event_log.append(ev); self._record_event(ev)
    def _collect_taxes(self):
        alive=[a for a in self.agents if a.alive]; rate=self.reserve.tax_rate   # 同上：原先硬编码 TAX_RATE
        total=sum(a.pay_tax(max(0.0,a.wealth*rate)) for a in alive)
        if self.player is not None:   # 居民化：玩家同缴税
            total+=self.player.pay_tax(max(0.0,self.player.wealth*rate))
        self.reserve.collect_tax(total)
        ev=Event(eid=self.next_eid(),etype=EventType.TAX,actor="SYSTEM",tick=self._tick,
            data={"total_collected":total})
        self.event_log.append(ev); self._record_event(ev)
    def _apply_inflation(self): self.reserve.apply_inflation()
    def _check_reproduction(self):
        ev=[]; alive=[a for a in self.agents if a.alive]; cfg=self.config
        ca=self._cells_a; oc=self._agent_order; byid=self._agents_by_id
        rg=INDEX_RANGE
        for a in alive:
            if not a.partner_id and a.age>cfg.marriage_age and a.needs["belonging"]>70:
                # 原为对全员 O(N²) 扫描 + 每次 math.hypot：1000 人时实测 0.351s/tick
                # （占单 tick 36%），是本世界第二个热点。婚配要求距离≤2，
                # 故只需查邻格；候选按对象下标排序，与全扫顺序逐字节一致。
                cx=a.pos.x//INDEX_CELL; cy=a.pos.y//INDEX_CELL
                cand=[]
                for dx in range(-rg,rg+1):
                    for dy in range(-rg,rg+1):
                        b0=ca.get((cx+dx,cy+dy))
                        if b0:
                            for aid in b0: cand.append((oc[aid],byid[aid]))
                cand.sort(key=lambda t:t[0])
                for _i,b in cand:
                    # 发起方阈值 marriage_age(20) 与接受方 adult_age(18) 原为不对称写死；
                    # 此处仅提取为具名参数并保留原阈值，不擅自统一（统一会改变行为）
                    if b.aid!=a.aid and b.alive and not b.partner_id and b.age>cfg.adult_age and b.needs["belonging"]>70:
                        if math.hypot(a.pos.x-b.pos.x,a.pos.y-b.pos.y)<=2 and self._rng.random()<cfg.marriage_prob:
                            a.partner_id=b.aid; b.partner_id=a.aid
                            ev.append(Event(eid=self.next_eid(),etype=EventType.MARRIAGE,actor=a.aid,
                                target=b.aid,tick=self._tick))   # 原先误写 self.tick（绑定方法）而非 self._tick
                            break
            if (a.partner_id and a.alive and cfg.birth_min_age<a.age<cfg.birth_max_age
                    and a.needs["physiology"]>60 and a.needs["safety"]>50 and a.wealth>80
                    and sum(1 for _x in self.agents if _x.alive)<self.config.initial_agents):
                # 人口封顶（2026-11-29 审查）：1:1 时间下年龄冻结、无老龄死亡对冲，
                # 生育只在低于开局规模时补充，防长时人口无界膨胀。
                p=self.find_agent(a.partner_id)
                if p and p.alive and math.hypot(a.pos.x-p.pos.x,a.pos.y-p.pos.y)<=2 and self._rng.random()<cfg.birth_prob:
                    self._spawn_agent(parent_ids=(a.aid,p.aid),
                        pos=Position((a.pos.x+p.pos.x)//2,(a.pos.y+p.pos.y)//2),age=0)
        return ev
    def _npc_hp_tick(self):
        """HP 体系：仅两条真实扣血源——
        - 补充：带 regen_bonus 者每 tick 自愈 0.5×(1+regen_bonus)；
        - 玩家寿命倒计时：age≥寿限（LIFESPAN_BY_RANK）→ 每 tick 扣 2 HP；
          HP≤0 死亡 cause=hp_overdraw，wealth 全额入国库（collect_fee，守恒不灭失）。
        注：旧「吸血者偷取周围生命」分支已移除（2026-11-29 用户口径）——NPC 职阶
        只从凡阶池抽、魔王属传说阶永不入图，该分支在正常世界是死代码，且与
        「吸血特性/魔族极难在地图遭遇」的世界观不符。"""
        ev=[]
        alive=[a for a in self.agents if a.alive]
        for a in alive:
            _e=getattr(a,"vocation_effects",{}) or {}
            _rg=_e.get("regen_bonus",0.0)
            if _rg>0 and a.alive and a.hp<100.0:
                a.hp=min(100.0,a.hp+0.5*(1.0+_rg))
        p=self.player
        if p is not None and p.alive:
            if p.age>=self.player_lifespan():
                p.hp=max(0.0,p.hp-2.0)     # 寿命倒计时归零：每 tick 扣 2 HP
                if p.hp<=0.0:
                    ev.extend(self._kill_player(p,"hp_overdraw"))
        return ev

    def player_lifespan(self):
        """玩家当前寿限（年）：随三线最高阶位即时抬升（用户口径 2026-11-18，任一线登顶皆可得寿）。"""
        p=self.player
        if p is None: return 100
        return p.LIFESPAN_BY_RANK.get(max(p.magic_rank,p.sword_rank,getattr(p,"body_rank",1)),100)

    def _kill_player(self,p,cause):
        """玩家死亡（唯一入口）：wealth 全额入国库（collect_fee 为转移非灭失，守恒不破）。"""
        p.alive=False; p.hp=0.0
        if p.wealth>0: self.reserve.collect_fee(p.wealth); p.wealth=0.0
        return [Event(eid=self.next_eid(),etype=EventType.DEATH,actor=p.pid,tick=self._tick,
            data={"cause":cause,"age":p.age})]

    def _check_deaths(self):
        """死亡结算（第二批）：NPC 寿数 70±10 确定到点必死（删除旧 80 岁概率分支）；
        玩家寿命透支死亡在 _npc_hp_tick（hp_overdraw），此处只管 NPC。"""
        ev=[]
        for a in self.agents:
            if a.alive and a.age>=a.max_age:
                a.alive=False; a.state=AgentState.DEAD; self._wd+=1
                self._unindex_agent(a)
                ev.append(Event(eid=self.next_eid(),etype=EventType.DEATH,actor=a.aid,tick=self._tick,
                    data={"cause":"old_age","age":a.age}))
        return ev
    def _regenerate_resources(self):
        for r in self.resources:
            if r["amount"]<25 and self._rng.random()<r["regen_rate"]:
                r["amount"]+=max(0,int(round(2*self._event_mod("regen_scale",1.0))))
        # 采集物密度（用户口径 2026-11-29「地图上要放很多采集物」）：上限 8%→16%，生成率 0.15→0.30
        if self._rng.random()<0.30 and len(self.resources)<self.size*self.size*0.16: self._spawn_resource()
    def _build_houses(self):
        for a in self.agents:
            if a.alive and not a.home_pos and a.wealth>200 and self._rng.random()<0.005:
                a.home_pos=Position(a.pos.x,a.pos.y)
                self.buildings.append({"type":"house","pos":(a.pos.x,a.pos.y),"owner":a.aid,"age":0})
                a.wealth-=100; self.reserve.collect_fee(100)   # 购房款需入账，否则货币凭空消失
                a.needs["safety"]=min(100,a.needs["safety"]+20)
    def _compliance_check(self):
        ev=[]
        for a in self.agents:
            if not a.alive: continue
            if a.wealth<self.config.debt_limit:
                floor=self.config.debt_limit*0.5; relief=floor-a.wealth
                a.wealth=floor
                self.reserve.mint_debt_relief(relief)   # 原先直接抬高余额，未记账 => 守恒式被破坏
                a.violations+=1
                ev.append(Event(eid=self.next_eid(),etype=EventType.VIOLATION,actor=a.aid,tick=self._tick,
                    data={"rule":"debt_limit","relief":relief}))
            if a.wealth>self.config.max_wealth:
                a.violations+=1; excess=a.wealth-self.config.max_wealth
                tax=excess*self.config.wealth_hardcap_tax
                a.wealth-=tax; self.reserve.collect_tax(tax)
                ev.append(Event(eid=self.next_eid(),etype=EventType.VIOLATION,actor=a.aid,tick=self._tick,
                    data={"rule":"wealth_hardcap","penalty":tax}))
        return ev
    # ---- 随机世界事件（确定性调度；零 RNG 消耗；效果经 _event_mod 被各系统消费）----
    def _event_mod(self,key,default=1.0):
        """活跃事件乘子叠加（同键多事件相乘）。default=乘子缺省值。"""
        m=default
        for e in self.world_events:
            if key in e["mods"]: m*=e["mods"][key]
        return m
    def _event_add(self,key,default=0.0):
        """加法叠加（增益类：belonging_gain/mana_regen 等）。
        注意与 _event_mod（乘子）区分——加法键误用乘子接口且 default=0 时恒为零。"""
        m=default
        for e in self.world_events:
            if key in e["mods"]: m+=e["mods"][key]
        return m
    def _step_world_events(self):
        """过期结算 + 相位触发。触发式：(tick+seed*7+crc32(id))%interval==phase。
        返回本 tick 产生的事件记录（入事件流，GUI feed 可见）。"""
        out=[]
        _keep=[]; _end=[]
        for e in self.world_events:
            if self._tick<e["until"]: _keep.append(e)
            else: _end.append(e)
        self.world_events=_keep
        for e in _end:
            _ev=Event(eid=self.next_eid(),etype=EventType.WORLD,actor="WORLD",
                tick=self._tick,data={"event":e["id"],"name":e["name"],"phase":"end"})
            self.event_log.append(_ev); self._record_event(_ev); out.append(_ev)
        _seed=self.config.seed
        for e in WORLD_EVENTS:
            if any(x["id"]==e["id"] for x in self.world_events): continue
            if (self._tick+_seed*7+zlib.crc32(e["id"].encode("utf-8")))%e["interval"]!=e["phase"]:
                continue
            _act={"id":e["id"],"name":e["name"],"until":self._tick+e["duration"],
                  "mods":e["mods"]}
            self.world_events.append(_act)
            if e["id"]=="caravan":               # 商队入村：确定性选人补货（零 RNG）
                _tr=sorted([a for a in self.agents if a.alive],key=lambda a:a.aid)[:2]
                for a in _tr:
                    a.inventory["fruit"]=a.inventory.get("fruit",0)+2
                    a.inventory["wood"]=a.inventory.get("wood",0)+1
            _ev=Event(eid=self.next_eid(),etype=EventType.WORLD,actor="WORLD",
                tick=self._tick,data={"event":e["id"],"name":e["name"],
                                      "desc":e["desc"],"phase":"start"})
            self.event_log.append(_ev); self._record_event(_ev); out.append(_ev)
        return out
    def tick(self):
        self._tick+=1; te=[]; alive=[a for a in self.agents if a.alive]
        te.extend(self._step_world_events())
        self.temporal_substrate.tick()   # 构成公理二：全局时钟随世界推进，不可回退
        self._reindex_static()   # 资源/建筑位置在 tick 内不变，每 tick 重建即精确
        # 年龄以「岁」计：每 ticks_per_year tick +1（第二批口径：1 年 = 1 真实秒）。
        # NPC 寿数 70±10 到点必死；玩家寿限随三线最高阶位抬升（透支扣血见 _npc_hp_tick）。
        if self._tick%self.config.ticks_per_year==0:
            for a in alive: a.age+=1
            if self.player is not None: self.player.age+=1   # 居民化：玩家同样老去（寿命结算见 _npc_hp_tick）
        for a in alive:
            a.perceive(self); d=a.think(self); te.extend(a.act(d,self))
            # 人格层推进放在 act 之后：读到的需求/能量是本 tick 结算后的值
            if a.persona is not None:
                a.affect=a.persona.step(a,a._perceived)
            a.needs["belonging"]=min(100.0,a.needs["belonging"]+self._event_add("belonging_gain",0.0))
        self._regenerate_resources(); self._build_houses()
        if not getattr(self,"demo_ff",False):   # 纪元预演期冻结生育：人口由世代补齐维持（防指数爆炸）
            te.extend(self._check_reproduction())
        te.extend(self._npc_hp_tick()); te.extend(self._check_deaths()); te.extend(self._compliance_check())
        if self._tick%max(1,self.config.ticks_per_year*5)==0:
            # 世代补齐（每 5 年）：寿数 70±10 到点必死后常态维持开局规模——
            # 与纪元预演同口径（_replenish_era_population 只补缺口、消费 world._rng，确定性）。
            _replenish_era_population(self)
        if self._tick%10==0: self._distribute_ubi()
        if self._tick%30==0: self._collect_taxes()
        if self._tick%50==0: self._apply_inflation()
        if self.player: self.player.tick(self)
        for b in self.buildings: b["age"]+=1
        self.event_log.extend(te)   # 原先另有 self.events 只增不减，且全仓无任何读取点（死字段+内存泄漏）
        if len(self.event_log)>5000: self.event_log=self.event_log[-3000:]
        for e in te: self._record_event(e)   # 构成公理三：本 tick 事件接入因果图
        # 第八条·永续：本 tick 落账历史链（只增不改，改一块则其后全链失配）
        self.history.append({"event":"tick","tick":self._tick,"alive":len(alive),
            "money_supply":round(self.reserve.money_supply,6),"events":len(te)},
            timestamp=float(self._tick))
        self.memory_vault.seal_all()   # 第七条：记忆指纹与本 tick 末状态同步
        return te
    def get_stats(self):
        alive=[a for a in self.agents if a.alive]
        tw=sum(a.wealth for a in alive)
        an={}
        for n in FIVE_LAYER_NEEDS:
            vs=[a.needs[n] for a in alive]; an[n]=sum(vs)/len(vs) if vs else 0
        return {"tick":self._tick,"alive":len(alive),"dead":len([a for a in self.agents if not a.alive]),
            "births":self._wb,"deaths":self._wd,"total_wealth":tw,"avg_wealth":tw/len(alive) if alive else 0,
            "wealth_created":self.reserve.total_labor_created,"total_trades":self._wt,"avg_needs":an,
            "avg_knowledge":sum(a.knowledge for a in alive)/len(alive) if alive else 0,
            "avg_creativity":sum(a.creativity for a in alive)/len(alive) if alive else 0,
            "total_memory":sum(a.memory.stats()["total_memories"] for a in alive),
            "resources":len(self.resources),"buildings":len(self.buildings),
            "money_supply":self.reserve.money_supply,"inflation_rate":self.reserve.inflation_rate,
            "treasury":self.reserve.treasury,
            "money_residual":self.reserve.invariant_residual(
                self.agents+([self.player] if self.player is not None else [])),
            "ubi_cycles":self._ubi_cycle,"violations":sum(a.violations for a in self.agents)}
    def get_simulation_metrics(self):
        """仿真自评指标（7 维，仅供演示与回归对照）。

        这不是宪法审计。宪法级 25 项审计请调用
            audit_engine.SecondPerspectiveAuditor().audit_world(world)
        原方法名 get_audit_report 已废弃：名为 audit 却只有 7 维自评口径，
        与审计引擎的 25 维并列会造成"两个分数"的对外混称。
        """
        s=self.get_stats(); n=s["avg_needs"]
        dims={}
        dims["physiology"]=min(100,n["physiology"]*1.2)
        dims["safety"]=min(100,n["safety"]*1.1)
        dims["belonging"]=min(100,n["belonging"]*1.1)
        dims["esteem"]=min(100,n["esteem"])
        dims["self_actualization"]=min(100,n["self_actualization"]*1.5)
        dims["economy"]=max(0,100-s["violations"]*5)
        dims["sustainability"]=max(0,100-abs(s["inflation_rate"]-0.02)*500)
        overall=sum(dims.values())/len(dims)
        return {"kind":"simulation_self_metrics","overall_score":overall,"dimensions":dims,
            "money_residual":s["money_residual"],
            "disclaimer":"仿真自评，非宪法 25 项审计；宪法审计见 audit_engine.SecondPerspectiveAuditor",
            "stats":s}
    def persona_report(self):
        """人格层观测报告。

        与「宪法 25 项审计」「仿真 7 维自评」并列的第三种口径，三者不得混称：
        本报告只反映 SPL V8.0 情绪演化，不构成任何合规判定。
        """
        alive=[a for a in self.agents if a.alive]
        wp=[a for a in alive if a.persona is not None]
        if not wp:
            return {"mode":self.config.persona_mode,"agents_with_persona":0,
                "note":"人格层未启用（persona_mode=off）"}
        keys=sorted(wp[0].affect.keys())
        avg={k:round(sum(a.affect.get(k,0.0) for a in wp)/len(wp),6) for k in keys}
        # 智能体栈分布：证明 1000 个个体真的不同（不是同一模板复制 1000 份）
        roles={}; modes={}; goals={}
        for a in wp:
            st=a.stack
            if st is None: continue
            roles[st.identity_role]=roles.get(st.identity_role,0)+1
            modes[st.language_mode]=modes.get(st.language_mode,0)+1
            goals[st.goal_title]=goals.get(st.goal_title,0)+1
        rep={"mode":self.config.persona_mode,"agents_with_persona":len(wp),
            "ticks_advanced":wp[0].persona.tick_count,"avg_affect":avg,
            "identity_distribution":dict(sorted(roles.items(),key=lambda kv:(-kv[1],kv[0]))),
            "language_mode_distribution":dict(sorted(modes.items(),key=lambda kv:(-kv[1],kv[0]))),
            "goal_distribution":dict(sorted(goals.items(),key=lambda kv:(-kv[1],kv[0]))),
            "scale":"persona affect layer (SPL Pure Core V8.0) — not constitutional audit"}
        return rep
    def state_hash(self):
        """世界状态指纹：同一 (config, seed) 必得同一哈希——对外可复现性的取证手段。"""
        blob=json.dumps(self.export_state(),ensure_ascii=False,sort_keys=True,default=str)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()
    def export_state(self):
        return {"tick":self._tick,"config":self.config.__dict__,
            "agents":[a.to_dict() for a in self.agents],"resources":self.resources,
            "buildings":self.buildings,"stats":self.get_stats(),
            "player":self.player.to_dict() if self.player else None,
            "reserve":{"money_supply":self.reserve.money_supply,"treasury":self.reserve.treasury,
                "total_ubi":self.reserve.total_ubi_distributed,"total_tax":self.reserve.total_tax_collected,
                "total_labor_created":self.reserve.total_labor_created,
                "inflation_created":self.reserve.inflation_created,
                "total_debt_relief":self.reserve.total_debt_relief,
                "genesis_unallocated":self.reserve.genesis_unallocated}}
    def save_state(self, fp):
        with open(fp,'w',encoding='utf-8') as f: json.dump(self.export_state(),f,ensure_ascii=False,indent=2,default=str)

# ============================================================
# EraCalendar — 恩利尔大陆历法映射 + 纪元预演
# 玩家可选择从任一历史纪元切入：世界先 headless 预演到该时间点，再插入玩家。
# ============================================================
import pickle

class EraCalendar:
    ERAS=[
        {"key":"genesis","name":"神代","desc":"众神共治的太古时代，万古不灭大世界","alpha_years_ago":900000,"start_tick":0},
        {"key":"theocracy","name":"天神教初立","desc":"第一位真神扶持天神教，神代秩序延续","alpha_years_ago":1040000,"start_tick":400},
        {"key":"schism","name":"天穹裂变","desc":"诸神战争，世界断裂为神界与恩利尔大陆","alpha_years_ago":900000,"start_tick":800},
        {"key":"academy","name":"魔法学院纪","desc":"魔法学院创办，学术兴起","alpha_years_ago":230000,"start_tick":1500},
        {"key":"mingyir","name":"明伊尔纪","desc":"塔·明伊尔魔法工业革命，七大行业确立","alpha_years_ago":130000,"start_tick":2500},
        {"key":"ayyas","name":"阿亚斯纪","desc":"天神教鼎盛，白夜清洗者组织活跃","alpha_years_ago":90000,"start_tick":3500},
        {"key":"alpha","name":"阿尔法纪元","desc":"阿尔法元年以降——伊莉斯·Von·安启在世（职阶「始祖」，非公开），神之帝女","alpha_years_ago":0,"start_tick":5000},
    ]
    @classmethod
    def get_era(cls,key):
        for e in cls.ERAS:
            if e["key"]==key: return e
        return None
    @classmethod
    def tick_to_date(cls,tick,ticks_per_year=1):
        for i in range(len(cls.ERAS)-1,-1,-1):
            era=cls.ERAS[i]
            if tick>=era["start_tick"]:
                years_into=(tick-era["start_tick"])//ticks_per_year
                return era["name"],years_into,era["alpha_years_ago"]
        return "神代",tick//ticks_per_year,900000

def precompute_era(era_key,seed,config=None,snapshot_dir=".world_data/snapshots"):
    era=EraCalendar.get_era(era_key)
    if not era: raise ValueError("Unknown era: %s"%era_key)
    target_tick=era["start_tick"]
    os.makedirs(snapshot_dir,exist_ok=True)
    fp=os.path.join(snapshot_dir,"era_%s_seed%d.pkl"%(era_key,seed))
    if os.path.exists(fp):
        with open(fp,'rb') as f: return pickle.load(f)
    cfg=config or WorldConfig(world_size=60,initial_agents=30,initial_resources=80,initial_buildings=8,seed=seed)
    world=NohnWorld(cfg)
    for _ in range(target_tick): world.tick()
    with open(fp,'wb') as f: pickle.dump(world,f)
    return world

WORLD_EVENTS=[  # 随机世界事件（确定性调度）：interval/phase 为 tick 相位，duration 生效时长
    {"id":"festival","name":"丰收节","desc":"市集与歌声——交易让利，归属感上升",
     "duration":120,"interval":900,"phase":120,
     "mods":{"trade_price_mul":0.90,"belonging_gain":2.0}},
    {"id":"drought","name":"旱灾","desc":"河床见底——资源再生减缓，生理衰减加快",
     "duration":150,"interval":1100,"phase":430,
     "mods":{"regen_scale":0.5,"physio_decay":1.3,"energy_decay":1.2}},
    {"id":"cold","name":"寒潮","desc":"冰晶技师拉响警报——精力流失加快，安全感下滑",
     "duration":100,"interval":1300,"phase":780,
     "mods":{"energy_decay":1.5,"safety_decay":1.2}},
    {"id":"caravan","name":"远方商队","desc":"商队入村，货架多了远方的货","duration":1,
     "interval":1000,"phase":600,"mods":{}},
    {"id":"rift_afterglow","name":"裂变余波","desc":"魔力潮汐——法核自行充能，法力源源不断",
     "duration":80,"interval":1500,"phase":900,
     "mods":{"mana_regen":2.0}},
]

def _replenish_era_population(world):
    """世代补齐（演示层设定）：纪元快进后把存活居民补齐到开局规模。
    世界观未定义纪元间人口史——新居民按正常降生流程生成（职阶/元素照常抽签），
    年龄 18-40 均布（视为该纪元迁入的新一代）。只影响演示开局体验，不触宪法层。"""
    target=getattr(world.config,"initial_agents",30)
    if len([a for a in world.agents if a.alive])>=target: return 0
    added=0
    while len([a for a in world.agents if a.alive])<target and added<=target*2:
        world._spawn_agent(age=18+int(world._rng.random()*23))
        added+=1
    return added

# ============================================================
# ============================================================
# GUI Visualization (pygame) — Anime Isometric 2.5D Renderer
# 铁律：本段只负责“画”，不触碰仿真 / 账本 / 审计逻辑。
#       同 seed 的世界状态哈希与旧版像素渲染完全一致（可验证）。
# ============================================================
import pygame
WORLD_SIZE=120; CELL=40; STATS_H=240    # 瓦片 40px（原 28）：同画幅下素材细节提升 1.43 倍
# 世界画布固定 5040×5040，1:1 像素绘制；窗口里按 zoom 缩放显示（滚轮缩放）。
# 岛体 WORLD_SIZE*CELL=4800px 居中内缩，四周留海（坎公骑冠剑式海岸）。
WMAP_W=5040; WMAP_H=5040
PANEL_W=350                                     # 右侧面板宽度（上限；relayout 按窗口分档收窄）
# 窗口布局：MAP_W/MAP_H 是窗口里地图视口的尺寸，每帧按真实窗口大小重算（relayout）
WW=WMAP_W+PANEL_W; WH=WMAP_H+STATS_H
MAP_W=WMAP_W; MAP_H=WMAP_H

# ---- 俯视投影（坎公骑冠剑式方块瓦片）----
PXS=CELL/28.0                                    # 像素比例因子：图案尺寸按 CELL 缩放（28px 为基准）
TW=int(round(32*PXS)); TH=int(round(16*PXS))     # 建筑棱柱几何：建筑俯视重绘前沿用
TW2=TW//2; TH2=TH//2
ISLAND_W=WORLD_SIZE*CELL; ISLAND_H=ISLAND_W     # 岛体边长（画布内居中，四周留海）
OX=(WMAP_W-ISLAND_W)//2                         # 岛左上角 x
OY=(WMAP_H-ISLAND_H)//2                         # 岛左上角 y
ISLAND_BOTTOM=OY+ISLAND_H                       # 岛底边 y（岛影沿用）

def tile_center(gx,gy):
    """格子中心：俯视方块线性映射，格坐标即像素。"""
    return (OX+gx*CELL+CELL//2, OY+gy*CELL+CELL//2)
def grid_ground(gx,gy):
    return tile_center(gx,gy)
def screen_to_grid(mx,my):
    gx=int((mx-OX)//CELL); gy=int((my-OY)//CELL)
    if 0<=gx<WORLD_SIZE and 0<=gy<WORLD_SIZE: return gx,gy
    return None

# ---- 设置持久化（GUI 层专用：只影响渲染/交互，不进 state_hash）----
SETTINGS_PATH=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           ".world_data","settings.json")
SETTINGS_DEFAULTS={"heat":True,"graph":True,"eventfx":True,"daynight":True,
                   "goals":True,"helpbar":True,"speed":1,
                   "panel_open":False,          # 统计面板默认收起：点右上角星标展开
                   "keybinds":{}}               # fullscreen_start 死项已移除（2026-11-28：无任何 UI 能置位）
def load_settings():
    """读 demo/.world_data/settings.json；缺失/损坏回默认值。"""
    d=dict(SETTINGS_DEFAULTS)
    try:
        with open(SETTINGS_PATH,encoding="utf-8") as f:
            d.update(json.load(f))
    except Exception:
        pass
    return d
def save_settings(d):
    try:
        os.makedirs(os.path.dirname(SETTINGS_PATH),exist_ok=True)
        with open(SETTINGS_PATH,"w",encoding="utf-8") as f:
            json.dump(d,f,ensure_ascii=False,indent=1)
    except Exception:
        pass

# ---- 上下文交互扫描（纯读，确定性；GUI 菜单与冒烟共用）----
def context_actions(player,world,radius=3.0):
    """近旁可用交互动作：[(action_id,label,target_aid|None)]。
    目标选取与旧快捷键同口径（最近优先、aid 字典序决胜）；
    动作派发在 GUI 层把 action_id 映射回 _do_* 函数。"""
    px,py=player.fx,player.fy
    def _d(a): return math.hypot(a.pos.x-px,a.pos.y-py)
    alive=sorted([a for a in world.agents
                  if a.alive and a.aid!=player.pid and _d(a)<=radius],
                 key=lambda a:(round(_d(a),4),a.aid))
    items=[]
    trader=next((a for a in alive if a.inventory),None)
    if trader: items.append(("trade","交易 · %s"%trader.name,trader.aid))
    if alive:
        items.append(("duel","切磋 · %s"%alive[0].name,alive[0].aid))
    needy=next((a for a in alive
                if min(a.needs.get(n,100.0) for n in FIVE_LAYER_NEEDS)<40.0),None)
    if needy: items.append(("give","赠予 · %s"%needy.name,needy.aid))
    dead=next((a for a in world.agents
               if (not a.alive) and a.wealth>0),None)
    if dead: items.append(("legacy","遗产结算 · %s"%dead.name,dead.aid))
    _se=getattr(world,"story_engine",None)
    if _se is not None and _se.offers():
        items.append(("story","剧情菜单（选势力/分支）",None))
    items.append(("gather","采集脚下资源",None))
    return items

def _layout_sizes(ww,wh):
    """面板/底栏分档自适应：小窗口收窄定宽区，把像素还给地图视口。
    返回 (panel_w, stats_h)。下限保证面板最窄内容（chips/需求条）仍放得下。"""
    pw=int((560 if ww>=1440 else (520 if ww>=1180 else (460 if ww>=980 else 400)))*UI_FONT_SCALE)   # 居中模态面板宽度（随字号缩放）
    sh=240 if wh>=1080 else (210 if wh>=900 else (176 if wh>=760 else 148))
    return pw,sh

def _fit_text(t,maxw,font):
    """按像素宽截断（中文不是等宽字符，按字数截会溢出面板），超宽加省略号。"""
    if maxw<=0: return ""
    if font.size(t)[0]<=maxw: return t
    while t and font.size(t+"…")[0]>maxw: t=t[:-1]
    return (t+"…") if t else "…"

def _legend_groups():
    """图例条目（完整三列与紧凑流式共用同一份数据）。"""
    return [("状态",[(lab,COLORS.get("agent_"+st,COLORS["agent_idle"])) for st,lab in STATE_LABELS.items()],"dot"),
            ("代际",[("gen%d"%g,GEN_COLORS[g]) for g in range(4)],"dot"),
            ("资源",[(lab,COLORS.get(rt,(128,128,128))) for rt,lab in RES_LABELS.items()],"dot"),
            ("建筑",[(lab,COLORS.get(bt,(128,128,128))) for bt,lab in BLD_LABELS.items()],"rect"),
            ("事件",[("* 出生",EVENT_COLOR["birth"]),("+ 结婚",EVENT_COLOR["marriage"]),
                     ("$ 交易",EVENT_COLOR["trade"]),("x 死亡",EVENT_COLOR["death"]),
                     ("! 危机",(255,90,90))],"dot")]

# ---- 动漫调色板 ----
PAL={"ink":(38,34,44),"skin":(255,226,200),
     "panel":(23,25,42),"panel_2":(36,40,66),"gold":(245,200,90),
     "text":(228,234,242),"text_dim":(168,178,198),"bar_bg":(52,56,80),
     "chart_bg":(16,18,32),"chart_line":(60,64,90),"blush":(255,140,150),
     "shadow":(30,40,70)}

_FX_TEXT_CACHE={}       # (文本，色) -> 带描边浮字 Surface（消每帧 5 次 font.render）
_AURA_GLOW_CACHE={}     # 半径 -> 玩家光环 Surface（消每帧 alloc）

COLORS={"bg":(15,15,25),"grid":(35,35,50),
    "food":(80,180,80),"water":(60,140,220),"wood":(120,80,40),
    "stone":(130,130,140),"herb":(80,200,130),"ore":(160,120,80),"fruit":(220,140,60),
    "crystal":(120,180,255),"beast_blood":(180,50,70),"dragon_blood":(220,160,50),
    "house":(160,120,80),"market":(180,160,60),"workshop":(140,100,60),
    "garden":(80,180,80),"library":(130,110,200),
    "agent_idle":(190,192,200),"agent_working":(240,196,72),
    "agent_socializing":(236,132,188),"agent_resting":(96,146,232),
    "agent_trading":(72,224,168),"agent_learning":(172,138,232),
    "agent_creating":(236,96,96),"agent_dead":(50,50,50),
    "text":(200,200,200),"need_high":(96,222,110),"need_mid":(238,196,80),"need_low":(238,90,90),
    "bar_bg":(40,40,55),"panel":(20,20,35),
    "chart_bg":(12,12,22),"chart_line":(50,50,70),
    "warm":(170,60,30),"friend":(60,90,130),"partner":(220,130,180),
    "tip_bg":(12,12,20),"tip_border":(100,100,130),
    "curve_pop":(110,206,232),"curve_gini":(238,182,84),
    "curve_need":(110,216,132),"curve_money":(210,132,232)}

# 代际配色 = 发色：眼不看字也能认出第几代
GEN_COLORS=[(52,50,58),(150,92,208),(40,160,158),(196,104,40),(52,96,210),(176,52,116)]

# 事件流标签与配色
EVENT_LABEL={"world":"事件","birth":"出生","death":"死亡","marriage":"结婚","produce":"生产","trade":"交易",
    "interact":"社交","rest":"休息","ubi":"UBI","tax":"税收","violation":"违规"}
EVENT_COLOR={"birth":(120,230,255),"death":(160,160,180),"marriage":(255,150,200),
    "trade":(80,255,180),"violation":(230,90,90)}

# 显式候选字体文件：SysFont 在部分环境匹配不到中文字体，会把中文渲染成方块
CJK_FONT_FILES=[r"C:\Windows\Fonts\msyh.ttc",r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",r"C:\Windows\Fonts\simsun.ttc",r"C:\Windows\Fonts\Deng.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/arphic/uming.ttc"]

# 展示字体（标题/大字）：华文楷体（书法感、艺术且清晰）优先，回退等线粗/雅黑粗——
# 「艺术标题 + 无衬线正文」的层次（用户口径 2026-11-17：要艺术字体、看着舒服且明亮）。
# 注：思源宋体显古板、思源黑体在本机渲染发虚、simsunb 缺字，均已弃用。
CJK_FONT_DISPLAY=[r"C:\Windows\Fonts\msyhbd.ttc",   # 用户口径 2026-11-22：标题统一微软雅黑粗体
                  r"C:\Windows\Fonts\Dengb.ttf",
                  r"C:\Windows\Fonts\STKAITI.TTF",
                  "/System/Library/Fonts/STKaiti.ttc",
                  "/usr/share/fonts/truetype/arphic/ukai.ttc"]

UI_FONT_SCALE=1.0                   # 全局 UI 字号缩放（run_gui 按窗口宽度设定 1.2~2.0；预览/无头=1）
GUI_TPY=2*365*24*3600               # 用户口径 2026-11-29：统一时钟 1 游戏小时 = 2 现实小时
                                    # （游戏时钟半速：1 现实秒 = 0.5 游戏秒；1 游戏年 = 730 现实天）。
                                    # 年龄/寿命按此时钟推移。headless/确定性路径保持 ticks_per_year=1 不变。

def load_cjk_font(size,bold=False,display=False):
    """中文字体加载：display=True 走展示字体（标题），否则走正文字体（雅黑）。
    全部字号先乘 UI_FONT_SCALE（用户口径 2026-11-22：高分屏大窗下字太小）。
    找不到时回退系统字体。供开局屏与 HUD 共用。"""
    import os as _os
    import pygame as _pg
    size=int(round(size*UI_FONT_SCALE))
    _cands=(list(CJK_FONT_DISPLAY)+list(CJK_FONT_FILES)) if display else list(CJK_FONT_FILES)
    for _p in _cands:
        if _os.path.exists(_p):
            try:
                _f=_pg.font.Font(_p,size)
                if bold: _f.set_bold(True)
                return _f
            except Exception: pass
    try: return _pg.font.SysFont("microsoftyahei,simhei,notosanscjk,arial",size,bold=bold)
    except Exception: return _pg.font.Font(None,size+2)

STATE_LABELS={"idle":"空闲","working":"工作","socializing":"社交","resting":"休息",
    "trading":"交易","learning":"学习","creating":"创造"}
RES_LABELS={"food":"食物","water":"水","wood":"木材","stone":"石料",
    "herb":"草药","ore":"矿石","fruit":"水果",
    "crystal":"魔晶","beast_blood":"魔兽精血","dragon_blood":"龙血"}
PICK_COL={"food":(250,190,130),"water":(90,170,255),"wood":(150,110,70),"stone":(168,168,168),
    "herb":(120,210,120),"ore":(200,180,130),"fruit":(255,110,110),
    "crystal":(160,120,255),"beast_blood":(200,60,60),"dragon_blood":(230,50,90)}   # 拾取飞行物配色

# —— 主线任务链（用户口径 2026-11-29「规划一个长链多步骤任务」）：
# 10 步长链，事件驱动推进（_quest_on），任务列表弹窗（J）承载展示。完成奖励三成长·灵魂 XP。
QUEST_CHAIN=[
    {"ev":"gather","need":1,"title":"初次采集","desc":"走近资源按 F 拾取任意物品"},
    {"ev":"gather","need":5,"title":"备料五份","desc":"继续采集，累计拾取 5 次"},
    {"ev":"build","need":1,"title":"安身之所","desc":"Q 进入建造模式，左键放置一间住宅"},
    {"ev":"trade","need":1,"title":"赶集","desc":"与居民完成一次交易（F 打开对话菜单）"},
    {"ev":"duel_win","need":1,"title":"以武会友","desc":"切磋获胜一场（R 或左键点居民普攻）"},
    {"ev":"give","need":1,"title":"雪中送炭","desc":"赠予陷入困境的居民一件物品（G）"},
    {"ev":"create","need":1,"title":"著书立说","desc":"创作一件作品（交互菜单 · 创作）"},
    {"ev":"meditate","need":1,"title":"蕴养魔核","desc":"完成一次冥想（Y）"},
    {"ev":"story_join","need":1,"title":"踏入剧情","desc":"按 U 打开剧情菜单，选择势力入线"},
    {"ev":"story_decide","need":1,"title":"天命抉择","desc":"在剧情中完成一次分支抉择"},
]
BLD_LABELS={"house":"住宅","market":"集市","workshop":"工坊","garden":"花园","library":"图书馆"}

BUILDING_STYLE={"house":{"h":34,"top":(216,118,106),"wall":(226,170,132)},
    "market":{"h":26,"top":(218,150,78),"wall":(240,198,142)},
    "workshop":{"h":26,"top":(180,142,110),"wall":(152,120,94)},
    "garden":{"h":18,"top":(130,198,112),"wall":(152,192,132)},
    "library":{"h":32,"top":(140,120,202),"wall":(122,104,178)}}

def _lerp_color(c1,c2,t):
    t=max(0.0,min(1.0,t))
    return tuple(int(c1[i]+(c2[i]-c1[i])*t) for i in range(3))
def _darken(c,f): return tuple(max(0,int(c[i]*f)) for i in range(3))
def _hash2(x,y):
    # 整数雪崩混合（murmur 收尾式）：旧版 `x*73856093 ^ y*19349663` 的高位由 x 主导，
    # 归一化后几乎只随 x 变化 —— 值噪声因此拉成竖条纹，整张地图的地貌成了色带。
    h=(int(x)*374761393 + int(y)*668265263) & 0xffffffff
    h=((h ^ (h>>13))*1274126177) & 0xffffffff
    h^= h>>16
    return h/0xffffffff
def _gini(values):
    xs=[max(0.0,v) for v in values]
    if not xs: return 0.0
    s=sum(xs)
    if s<=0: return 0.0
    xs.sort(); n=len(xs)
    cum=sum((2*i-n-1)*x for i,x in enumerate(xs,1))
    return max(0.0,min(1.0,cum/(n*s)))

def _rounded(surf,rect,color,radius=6,outline=None,ow=1,alpha=None):
    # 调用点有两种传参：pygame.Rect 与 4 元组 (x,y,w,h)。alpha 分支要读 rect.w/.h，
    # 元组没有这两属性会崩（tooltip 悬浮即触发）。统一在入口归一为 Rect。
    if not isinstance(rect,pygame.Rect):
        rect=pygame.Rect(rect)
    if alpha is not None:
        s=pygame.Surface((max(1,int(rect.w)),max(1,int(rect.h))),pygame.SRCALPHA)
        pygame.draw.rect(s,tuple(color)+(alpha,),s.get_rect(),border_radius=radius)
        if outline is not None: pygame.draw.rect(s,tuple(outline)+(alpha,),s.get_rect(),ow,border_radius=radius)
        surf.blit(s,(int(rect.x),int(rect.y))); return
    pygame.draw.rect(surf,color,rect,border_radius=radius)
    if outline is not None: pygame.draw.rect(surf,outline,rect,ow,border_radius=radius)

# ---- 静态图层：海面 + 地面瓦片（一次性预渲染，逐帧 blit，性能友好）----
GT_SEA=(66,140,214); GT_SEA_DEEP=(54,120,192); GT_SEA_FOAM=(240,248,255)
GT_SAND=(236,210,156); GT_SAND_DARK=(198,170,124); GT_SAND_HI=(246,226,176)

# ---- 生成资产（即梦 Seedream，demo/assets/，make_assets.py 产出）----
# 任一资产缺失时逐项回退程序化绘制：TEX 为空 → 程序化瓦片；TEX_SEA 缺 → 程序化海面；
# BLD_SPR 缺类型 → 该建筑棱柱；PROP_SPR 缺类型 → 程序化树/石。仿真层完全不感知这些差异。
import os
ASSET_DIR=os.path.join(os.path.dirname(os.path.abspath(__file__)),"assets")

def _load_asset(name):
    try:
        return pygame.image.load(os.path.join(ASSET_DIR,name+".png")).convert_alpha()
    except Exception:
        return None

_PLAYER_PORTRAITS={}   # gender -> 立绘原图 Surface（不 convert：跨 display 模式更安全）
_PLAYER_THUMBS={}      # (gender,w,h) -> 等比缩放后的 Surface（面板每帧重画，必须缓存）
PLAYER_ANIM={}         # gender -> {anim: [帧 Surface]}（3D 精灵帧，make_assets.make_player_anim 产出）
PLAYER_ANIM_ORDER={"idle":8,"walk":8,"run":8,"happy":8}

def _load_player_anim():
    """加载 3D 精灵帧（assets/player_anim/<gender>_<anim>_<i>.png）；缺帧则该性别不启用。
    同时预生成水平镜像组（朝向暗示：帧图为正面 3/4 视角，向左走镜像后贴图不再同向）。"""
    import glob as _glob
    for gender in ("male","female"):
        if gender in PLAYER_ANIM: continue
        d={}
        for anim in PLAYER_ANIM_ORDER:
            frs=[]
            for i in range(PLAYER_ANIM_ORDER[anim]):
                s=_load_asset("player_anim/%s_%s_%02d"%(gender,anim,i))
                if s is not None: frs.append(s)
            if frs: d[anim]=frs
        for anim,frs in list(d.items()):         # 镜像组：加载时一次变换，运行时零分配
            d["~"+anim]=[pygame.transform.flip(s,True,False) for s in frs]
        if d: PLAYER_ANIM[gender]=d

def _player_anim_frame(gender,moving,phase,tick,state=None,flip=False):
    """选帧：移动→walk（帧索引按里程相位 phase 推进，腿频与移速自动同步），
    长按 Shift 连续移动→run；happy 在赠予/创作等正反馈事件播 8 帧一循环后回落；
    站定→idle（慢速呼吸循环）。flip=True 返回预生成镜像帧组（左右朝向暗示）。
    返回 Surface 或 None（无帧时回退旧渲染路径）。"""
    d=PLAYER_ANIM.get(gender or "male") or PLAYER_ANIM.get("female")
    if not d: return None
    anim=None
    if state=="happy" and "happy" in d: anim="happy"
    elif moving and state=="run" and "run" in d: anim="run"
    elif moving and "walk" in d: anim="walk"
    elif "idle" in d: anim="idle"
    if anim is None: return None
    if flip and ("~"+anim) in d: anim="~"+anim
    fr=d[anim]
    if anim.strip("~")=="idle":
        return fr[int(tick*0.5)%len(fr)]
    if anim.strip("~")=="happy":
        # happy 时间驱动：8 帧/仿真秒（站立时 phase 恒 0，走里程会卡在第一帧）
        return fr[int(tick*8)%len(fr)]
    return fr[int(phase*len(fr))%len(fr)]

def _player_portrait(gender):
    """按性别取玩家立绘原图；资产缺失/加载失败返回 None（界面静默跳过，不抛异常）。"""
    g="female" if str(gender).lower()=="female" else "male"
    if g not in _PLAYER_PORTRAITS:
        _s=None
        try:
            _p=os.path.join(ASSET_DIR,"player_%s.png"%g)
            if os.path.exists(_p): _s=pygame.image.load(_p)
        except Exception:
            _s=None
        _PLAYER_PORTRAITS[g]=_s
    return _PLAYER_PORTRAITS[g]

def _player_thumb(gender,box_w,box_h):
    """立绘等比缩放到 box 内并缓存（面板每帧重画，缩放结果必须复用）。"""
    _src=_player_portrait(gender)
    if _src is None: return None
    _k=(gender,int(box_w),int(box_h))
    if _k in _PLAYER_THUMBS: return _PLAYER_THUMBS[_k]
    _sw,_sh=_src.get_width(),_src.get_height()
    _sc=min(float(box_w)/max(1,_sw),float(box_h)/max(1,_sh))
    _w=max(1,int(_sw*_sc)); _h=max(1,int(_sh*_sc))
    try: _im=pygame.transform.smoothscale(_src,(_w,_h))
    except Exception: _im=_src.copy()
    _PLAYER_THUMBS[_k]=_im
    return _im

TEX={}          # 地形类型 -> 448² 纹理面（花田=草地调色副本）
TEX_SEA=None    # 海面纹理（缺则程序化海面）
TEX_SAND=None   # 沙滩纹理（Poly Haven CC0，缺则程序化纯色沙滩环）
BLD_SPR={}      # 建筑类型 -> 生成立绘
PROP_SPR={}     # 道具类型 pine/oak/bush/rock -> 生成立绘
PROP_SCALED={}  # (kind,尺寸量化档) -> 预缩放缓存：terrain_props 为每棵树写尺寸因子，
                # 立绘路径却按原图尺寸 blit（设计意图落空）——按档预变换消每帧 scale（2026-11-28）
CHAR_SPR={}     # 世界观角色 key -> Q 版立绘
NPC_SPR={}      # 通用职业皮肤 key（sword/knight/mage/warrior/merchant/noble）-> Q 版立绘
SKY_RIFT=None   # 天穹裂痕立绘（黑底辉光抠图）：大图懒加载（_sky_rift），启动不占常驻内存
SKY_RIFT_RAW=None

NPC_SKIN_KEYS=("sword","knight","mage","warrior","merchant","noble")
VOCATION_SKIN={
    "剑士":"sword","弓手":"sword","猎户":"sword","守林人":"sword","探界者":"sword",
    "骑士":"knight","教堂杂役":"knight","教区祭司":"knight",
    "见习法师":"mage","法师":"mage","宫廷法师":"mage","冰晶技师":"mage","符文匠":"mage",
    "魔工师":"mage","魔药师":"mage","医者":"mage","学徒":"mage","教授":"mage",
    "魔法学院教授":"mage","宫廷学士":"mage","书记官":"mage","魔法学院主任":"mage",
    "贤者":"mage","圣者":"mage","魔法帝":"mage","解构者":"mage",
    "战士":"warrior","铁匠":"warrior","农民":"warrior","矿工":"warrior","樵夫":"warrior","渔夫":"warrior",
    "商人":"merchant","行商":"merchant","大商人":"merchant","酒保":"merchant","信使":"merchant",
    "御风船员":"merchant","吟游诗人":"noble",
}
# 注：原「魔法学院教授/主任」职阶已移除（用户口径 2026-11-27：职阶≤4字、职务不是职阶）；
# 皮肤映射保留两行防旧存档回退，缺失职阶走 noble 兑底。
VOCATION_SKIN["魔法学院教授"]="mage"; VOCATION_SKIN["魔法学院主任"]="mage"

def agent_skin_key(aid,vocation):
    """职阶 → 皮肤；未收录职阶归贵族；无职阶按 crc32(aid) 稳定随机（跨 tick/进程一致）。"""
    if vocation: return VOCATION_SKIN.get(vocation,"noble")
    return NPC_SKIN_KEYS[zlib.crc32(str(aid).encode("utf-8"))%len(NPC_SKIN_KEYS)]

def draw_agent_skin(screen,overlay,gxp,gyp,spr,tick,moving,element=None):
    """Q 版职业立绘皮肤：底边锚定脚底，行走弹跳，元素光环保留；返回头顶 y。"""
    _draw_shadow(overlay,gxp,gyp,26,6)
    if element is not None:
        col=pspr.ELEMENT_AURA.get(element)
        if col:
            pygame.draw.ellipse(overlay,col+(36,),(gxp-17,gyp-4,34,9))
            pygame.draw.ellipse(overlay,col+(58,),(gxp-12,gyp-4,24,7))
    w,h=spr.get_size()
    bob=int(math.sin(tick*(0.35 if moving else 0.09))*1.5)
    screen.blit(spr,(gxp-w//2,gyp-h+4-abs(bob)))
    return gyp-h+6

def load_generated_assets():
    """加载 demo/assets 生成资产；返回是否拿到成套地面纹理。"""
    global TEX,TEX_SEA,TEX_SAND,BLD_SPR,PROP_SPR,CHAR_SPR,NPC_SPR,SKY_RIFT,SKY_RIFT_RAW
    m={T_GRASS:"tex_grass",T_FOREST:"tex_forest",T_HILL:"tex_rock",
       T_ROAD:"tex_road",T_PLAZA:"tex_plaza"}
    out={}
    for t,n in m.items():
        s=_load_asset(n)
        if s is None: return False
        out[t]=pygame.transform.smoothscale(s,(448,448))
    # 纹理变体池：主纹理 + 可选变体（assets/tex_*_b / tex_*_2 / tex_*_3，Poly Haven CC0，均色已对齐主纹理）；
    # 缺变体时退化为单元素列表，渲染端按低频噪声在补丁间切换。
    _varmap=((T_GRASS,("tex_grass_b","tex_grass_2","tex_grass_3")),
             (T_FOREST,("tex_forest_b","tex_forest_2")),
             (T_HILL,("tex_rock_b","tex_rock_2")))
    for _t,_keys in _varmap:
        _vl=[out[_t]]
        for _k in _keys:
            _v=_load_asset(_k)
            if _v is not None: _vl.append(pygame.transform.smoothscale(_v,(448,448)))
        out[_t]=_vl
    for _t in (T_ROAD,T_PLAZA):
        out[_t]=[out[_t]]
    md=out[T_GRASS][0].copy(); md.fill((216,246,178,255),special_flags=pygame.BLEND_RGB_MULT)   # 花田=草地偏暖，压淡避免与草地形成硬色块
    out[T_MEADOW]=[md]                            # 花田：草地纹理偏黄绿（单面，不参与变体）
    TEX=out
    TEX_SEA=_load_asset("tex_sea")
    _sand=_load_asset("tex_sand")
    if _sand is not None:
        TEX_SAND=pygame.transform.smoothscale(_sand,(512,512))
    for t in BUILDING_STYLE:
        s=_load_asset("bld_"+t)
        if s is not None: BLD_SPR[t]=s
    for k in ("pine","oak","bush","rock","stump","lantern","signpost","signpost2",
              "fence","fence2","flowerbed","flowerbed2"):
        s=_load_asset("prop_"+k)
        if s is not None: PROP_SPR[k]=s
    for k in ("iris","geat","marduk","elfia","filia","abraham","mingil","edric","ayas","shanla"):
        s=_load_asset("char_"+k)
        if s is not None: CHAR_SPR[k]=s
    for k in NPC_SKIN_KEYS:
        s=_load_asset("npc_"+k)
        if s is not None: NPC_SPR[k]=s
    s=_load_asset("sky_rift")
    if s is not None:
        SKY_RIFT_RAW=s   # 原图备用；大图缩放到 5040² 改为按需懒加载（省约 55MiB 常驻，2026-11-28）
    return True

def _sky_rift():
    """天穹裂痕大图懒加载（剧情动画调用；原图缺失返回 None）。"""
    global SKY_RIFT
    if SKY_RIFT is None and SKY_RIFT_RAW is not None:
        sw,sh=SKY_RIFT_RAW.get_size()
        SKY_RIFT=pygame.transform.smoothscale(SKY_RIFT_RAW,(WMAP_W,max(1,int(WMAP_W*sh/sw))))
    return SKY_RIFT

def _bake_island_shadow(s):
    """岛在海面的投影：向东偏南的半透明暗带。

    原实现是一张 WMAP 尺寸的 SRCALPHA 表面（5040² ≈ 97MB 常驻），而它只承载一个矩形；
    这里改成直接对海面该区域做 RGB 乘法压暗——效果等价，常驻内存降为 0。"""
    _x=max(0,min(WMAP_W-1,OX+10)); _y=max(0,min(WMAP_H-1,OY+12))
    _w=max(1,min(WMAP_W-_x,ISLAND_W)); _h=max(1,min(WMAP_H-_y,ISLAND_H))
    s.subsurface((_x,_y,_w,_h)).fill((200,208,222),special_flags=pygame.BLEND_RGB_MULT)


def build_sea(seed):
    """坎公式海面：满幅两层蓝 + 波光短划（预渲染静态；白沫环画在地面层）。
    深水斑块用低频值噪声，同 seed 同图。有生成海面纹理则镜像平铺消缝。"""
    s=pygame.Surface((WMAP_W,WMAP_H))
    if TEX_SEA is not None:
        t=TEX_SEA; tw,thh=t.get_size()
        tf=pygame.transform.flip(t,True,True)
        for j,y in enumerate(range(0,WMAP_H,thh)):
            for i,x in enumerate(range(0,WMAP_W,tw)):
                s.blit(t if (i+j)%2==0 else tf,(x,y))
        _bake_island_shadow(s)
        return s
    s.fill(GT_SEA)
    step=12
    for gx in range(0,WMAP_W,step):
        for gy in range(0,WMAP_H,step):
            if _vnoise(seed+31,gx,gy,96)>0.60:
                pygame.draw.rect(s,GT_SEA_DEEP,(gx,gy,step,step))
    for i in range(620):
        x=4+int(_hash2(i*5+seed,7)*(WMAP_W-18))
        y=4+int(_hash2(i*5+seed,11)*(WMAP_H-18))
        c=(152,210,244) if _hash2(i,13)>0.5 else (200,234,252)
        ln=4+int(_hash2(i,17)*5)
        pygame.draw.line(s,c,(x,y),(x+ln,y+1),2)
    _bake_island_shadow(s)
    return s

# ---- 地形层：确定性值噪声 + 聚落结构（只改观感，不动仿真）----
def _vnoise(seed,gx,gy,scale):
    """平滑值噪声：同 seed 同坐标必得同值，多倍频叠加才像地貌，不像马赛克。"""
    x=gx/scale; y=gy/scale
    x0=math.floor(x); y0=math.floor(y)
    fx=x-x0; fy=y-y0
    fx=fx*fx*(3-2*fx); fy=fy*fy*(3-2*fy)
    h=lambda a,b: _hash2(int(a)+seed*131,int(b)+seed*17)
    return (h(x0,y0)*(1-fx)+h(x0+1,y0)*fx)*(1-fy)+(h(x0,y0+1)*(1-fx)+h(x0+1,y0+1)*fx)*fy

T_GRASS=0; T_FOREST=1; T_HILL=2; T_MEADOW=3; T_PLAZA=4; T_ROAD=5
GROUND_PAL={T_GRASS:((122,196,92),(106,182,80)),
    T_FOREST:((88,156,84),(76,142,76)),
    T_HILL:((178,164,136),(160,146,118)),
    T_MEADOW:((148,210,108),(132,198,98)),
    T_PLAZA:((214,210,200),(196,192,182)),
    T_ROAD:((226,182,124),(208,164,106))}
PLAZA_R=5

def _pct(values,q):
    """取分位阈值：用排名而不是固定数值，换 seed 也不会整岛变一种地貌。"""
    xs=sorted(values)
    if not xs: return 0.0
    return xs[max(0,min(len(xs)-1,int(q*len(xs))))]

def terrain_grid(seed,buildings=None):
    """60×60 地块类型表 + 广场中心。同 seed 同建筑位 → 同结果。
    不建水面：角色没有可通行约束，画湖会让人站在湖里，观感与仿真不一致。"""
    bs=buildings or []
    if bs:
        pcx=int(round(sum(b["pos"][0] for b in bs)/len(bs)))
        pcy=int(round(sum(b["pos"][1] for b in bs)/len(bs)))
    else:
        pcx=pcy=WORLD_SIZE//2
    g=[[T_GRASS for _ in range(WORLD_SIZE)] for _ in range(WORLD_SIZE)]
    # 三张独立噪声场 + 分位阈值：森林 ~20%、丘陵 ~12%、花田 ~15%，剩余草地。
    # 尺度放大到 10~14 格：地貌成片（成块林/丘陵），不再是碎斑拼贴。
    fs=[[_vnoise(seed,gx,gy,14.0) for gy in range(WORLD_SIZE)] for gx in range(WORLD_SIZE)]
    hs=[[_vnoise(seed+7,gx,gy,10.0) for gy in range(WORLD_SIZE)] for gx in range(WORLD_SIZE)]
    ms=[[_vnoise(seed+13,gx,gy,8.0) for gy in range(WORLD_SIZE)] for gx in range(WORLD_SIZE)]
    fT=_pct([v for row in fs for v in row],0.20)
    hT=_pct([v for row in hs for v in row],0.88)
    mT=_pct([v for row in ms for v in row],0.62)
    for gx in range(WORLD_SIZE):
        for gy in range(WORLD_SIZE):
            # 地形类型只由噪声决定——不再按「村落半径 11」硬切森林，
            # 那会让不同地貌的交界出现一条规则圆弧边界（放大后一眼看出拼块）。
            # 村落空地改由 terrain_props 控制植物密度。
            if fs[gx][gy]<=fT: g[gx][gy]=T_FOREST
            elif hs[gx][gy]>=hT: g[gx][gy]=T_HILL
            elif ms[gx][gy]>=mT: g[gx][gy]=T_MEADOW
            else: g[gx][gy]=T_GRASS
    # 广场：以建筑质心为圆心的铺石区（聚落的地标，也是道路汇聚点）
    for gx in range(max(0,pcx-PLAZA_R),min(WORLD_SIZE,pcx+PLAZA_R+1)):
        for gy in range(max(0,pcy-PLAZA_R),min(WORLD_SIZE,pcy+PLAZA_R+1)):
            if (gx-pcx)**2+(gy-pcy)**2<=PLAZA_R*PLAZA_R: g[gx][gy]=T_PLAZA
    # 道路：每栋建筑到广场的 L 形土路（先横后竖，确定性；广场不覆盖）
    for b in bs:
        bx,by=b["pos"]
        for x in range(min(bx,pcx),max(bx,pcx)+1):
            if g[x][by]!=T_PLAZA: g[x][by]=T_ROAD
        for y in range(min(by,pcy),max(by,pcy)+1):
            if g[pcx][y]!=T_PLAZA: g[pcx][y]=T_ROAD
    return g,(pcx,pcy)

def terrain_props(seed,buildings=None):
    """林木 / 岩石 / 花丛。返回深度排序用的道具表，与角色同层绘制。"""
    grid,(pcx,pcy)=terrain_grid(seed,buildings)
    occ=set()
    for b in (buildings or []):
        bx,by=b["pos"]
        for dx in (-2,-1,0,1,2):
            for dy in (-2,-1,0,1,2): occ.add((bx+dx,by+dy))
    out=[]
    for gx in range(WORLD_SIZE):
        for gy in range(WORLD_SIZE):
            if (gx,gy) in occ: continue
            t=grid[gx][gy]
            if math.hypot(gx-pcx,gy-pcy)<PLAZA_R+2: continue   # 广场周边不长树
            _dv=math.hypot(gx-pcx,gy-pcy)
            n=_hash2(gx*7+seed*101,gy*11+seed*37)
            # 村落半径 11 内逐步稀疏（越靠中心越少）：保留空地但不切断地貌，
            # 植物密度随距离平滑过渡，避免出现一圈「树线」。
            _keep=1.0 if _dv>=11 else max(0.0,(_dv-(PLAZA_R+2))/max(1.0,11-(PLAZA_R+2)))
            # 立绘放大到 96px 后树冠目视面积约为原来的 2 倍，密度按比例下调，
            # 否则林中「密不透风」，人走过去全被挡住。
            if t==T_FOREST and n<0.13*_keep:
                out.append({"gx":gx,"gy":gy,"kind":("pine" if n<0.07 else "oak"),"s":0.90+n*0.55})
            elif t==T_FOREST and n<0.19*_keep:
                out.append({"gx":gx,"gy":gy,"kind":"stump","s":0.85+n*0.3})
            elif t==T_HILL and n<0.16:
                out.append({"gx":gx,"gy":gy,"kind":"rock","s":0.62+n*0.7})
            elif t==T_MEADOW and n<0.05:
                out.append({"gx":gx,"gy":gy,"kind":"bush","s":0.55+n*0.5})
            elif t==T_MEADOW and n<0.10:
                out.append({"gx":gx,"gy":gy,
                            "kind":("flowerbed" if _hash2(gx*3+seed,gy*5+seed)>0.5 else "flowerbed2"),
                            "s":0.8})
            elif t==T_MEADOW and n<0.115:
                out.append({"gx":gx,"gy":gy,
                            "kind":("fence" if _hash2(gx*9+seed,gy*7+seed)>0.5 else "fence2"),
                            "s":1.0})
            elif t==T_ROAD and _hash2(gx*13+seed,gy*17+seed)<0.10:
                out.append({"gx":gx,"gy":gy,"kind":"lantern","s":1.0})
            elif t==T_ROAD and _hash2(gx*13+seed,gy*17+seed)<0.13:
                out.append({"gx":gx,"gy":gy,
                            "kind":("signpost" if _hash2(gx*11+seed,gy*19+seed)>0.5 else "signpost2"),
                            "s":0.95})
            elif t==T_GRASS:                 # 草地低密度点缀（约 3.5%）：草丛/碎石/倒木/野花簇
                _n2=_hash2(gx*23+seed*7,gy*29+seed*13)
                if _n2<0.014*_keep:
                    out.append({"gx":gx,"gy":gy,"kind":"grass_tuft","s":0.7+_n2*14})
                elif _n2<0.022*_keep:
                    out.append({"gx":gx,"gy":gy,"kind":"pebble","s":0.5+_n2*20})
                elif _n2<0.027*_keep:
                    out.append({"gx":gx,"gy":gy,"kind":"log","s":0.8+_hash2(gx,gy*3)*0.4})
                elif _n2<0.035*_keep:
                    out.append({"gx":gx,"gy":gy,
                                "kind":("flowerbed" if _hash2(gx*5+seed,gy*3+seed)>0.5 else "flowerbed2"),
                                "s":0.7})
    return out

def build_ground(seed,buildings=None):
    """坎公骑冠剑式俯视地面：方块草瓦（棋盘微差）+ 圆边土路 + 石板广场
    + 沙滩白沫海岸，预渲染一次。必须用 SRCALPHA：岛体之外的像素保持透明，
    透出 build_sea 海面。所有噪声走 _hash2/_vnoise，同 seed 同图。"""
    s=pygame.Surface((WMAP_W,WMAP_H),pygame.SRCALPHA)
    grid,(pcx,pcy)=terrain_grid(seed,buildings)
    iw=WORLD_SIZE*CELL
    # 1) 海岸：半透明浅蓝外晕 + 白沫环 + 沙滩底（岛体矩形外扩，宽度随瓦片比例缩放）
    _c1=int(round(22*PXS)); _c2=int(round(8*PXS))
    pygame.draw.rect(s,(168,214,244,110),(OX-_c1,OY-_c1,iw+_c1*2,iw+_c1*2))
    pygame.draw.rect(s,GT_SEA_FOAM,(OX-_c2,OY-_c2,iw+_c2*2,iw+_c2*2))
    # 沙滩层：有生成纹理（assets/tex_sand.png）则镜像平铺预渲染成 iw×iw 沙面，
    # 底与环带从同一张沙面取区域，世界坐标完全对齐、无接缝；缺则回退纯色 GT_SAND。
    sand_img=None
    if TEX_SAND is not None:
        sand_img=pygame.Surface((iw,iw))
        _t=TEX_SAND; _tw,_th=_t.get_size()
        _tf=pygame.transform.flip(_t,True,True)
        for _j,_y in enumerate(range(0,iw,_th)):
            for _i,_x in enumerate(range(0,iw,_tw)):
                sand_img.blit(_t if (_i+_j)%2==0 else _tf,(_x,_y))
    if sand_img is not None:
        s.blit(sand_img,(OX,OY))
    else:
        pygame.draw.rect(s,GT_SAND,(OX,OY,iw,iw))
    # 2) 方块瓦片：生成纹理随机窗采样铺质感；缺纹理回退程序化棋盘
    for gx in range(WORLD_SIZE):
        for gy in range(WORLD_SIZE):
            t=grid[gx][gy]; n=_hash2(gx+seed,gy*3+seed)
            x=OX+gx*CELL; y=OY+gy*CELL
            sub=TEX.get(t)
            if sub is not None:
                # 变体选择：低频噪声分片切换（同 seed 同图），补丁尺度约 9 格，避免逐格棋盘。
                # 主纹理保留 ~55% 权重，其余均分给变体，避免实拍变体喧宾夺主。
                _n=len(sub)
                if _n>1:
                    _vn=_vnoise(seed+61,gx,gy,9.0)
                    sub=sub[0] if _vn<0.55 else sub[1+min(_n-2,int((_vn-0.55)/0.45*(_n-1)))]
                else:
                    sub=sub[0]
                # 世界像素坐标连续采样：整片地形共用一张大纹理，跨格无拼缝。
                # 旧版按 2×2 块换窗，块间接缝在地面留下可见棋盘格（画质「糙」的主因之一）。
                _sw,_sh=sub.get_size()
                _spanx=max(1,_sw-CELL); _spany=max(1,_sh-CELL)
                ox=int((x*1.0+seed*37)%_spanx); oy=int((y*1.0+seed*53)%_spany)
                s.blit(sub,(x,y),area=pygame.Rect(ox,oy,CELL,CELL))
                continue
            base=_lerp_color(GROUND_PAL[t][0],GROUND_PAL[t][1],n)
            if (gx+gy)%2==0: base=_lerp_color(base,(255,255,255),0.06)
            a=_darken(base,0.90); b2=_darken(base,0.82)
            if t==T_GRASS:
                pygame.draw.rect(s,base,(x,y,CELL,CELL))
                if n>0.84:                       # 草叶
                    pygame.draw.line(s,b2,(x+7,y+9),(x+6,y+13),1)
                    pygame.draw.line(s,b2,(x+15,y+7),(x+16,y+11),1)
                elif n>0.72:
                    pc=(252,220,180) if n>0.78 else (255,240,220)
                    pygame.draw.circle(s,pc,(x+8,y+9),1)
                elif n<0.10:
                    pygame.draw.circle(s,(104,170,110),(x+8,y+12),1)
            elif t==T_FOREST:               # 林下：针叶落影 + 苔点
                pygame.draw.rect(s,base,(x,y,CELL,CELL))
                if n>0.55:
                    pygame.draw.line(s,b2,(x+12,y+8),(x+15,y+12),1)
                    pygame.draw.line(s,b2,(x+5,y+11),(x+8,y+7),1)
                if n<0.18: pygame.draw.circle(s,(84,140,84),(x+8,y+12),1)
            elif t==T_HILL:                 # 岩地：裂纹 + 碎石
                pygame.draw.rect(s,base,(x,y,CELL,CELL))
                if n>0.62: pygame.draw.line(s,b2,(x+4,y+12),(x+14,y+6),1)
                if 0.38<n<0.46: pygame.draw.circle(s,(172,168,160),(x+12,y+9),1)
            elif t==T_MEADOW:               # 花田：三色小花
                pygame.draw.rect(s,base,(x,y,CELL,CELL))
                if n>0.58:
                    pc=(252,214,226) if n<0.74 else ((250,238,170) if n<0.90 else (240,246,255))
                    pygame.draw.circle(s,pc,(x+9,y+8),1)
                    pygame.draw.circle(s,pc,(x+6,y+13),1)
            elif t==T_ROAD:                 # 土路：碎石与车辙
                pygame.draw.rect(s,base,(x,y,CELL,CELL))
                if n>0.66: pygame.draw.circle(s,_darken(base,0.80),(x+11,y+13),1)
                if n<0.20: pygame.draw.circle(s,_lerp_color(base,(255,255,255),0.35),(x+7,y+10),1)
                pygame.draw.line(s,a,(x+3,y+18),(x+8,y+12),1)
            elif t==T_PLAZA:                # 石板：砖缝 + 斜纹
                pygame.draw.rect(s,base,(x,y,CELL,CELL))
                pygame.draw.rect(s,a,(x,y,CELL,CELL),1)
                if n>0.80: pygame.draw.line(s,(228,224,214),(x+3,y+4),(x+CELL-4,y+CELL-5),1)
    # 2.5) 低频明暗调制：纹理被拉平后整片会显得呆板，叠一张大尺度值噪声的明暗乘子。
    #      噪声放大后与瓦片网格无关，所以不会重新出现棋盘感。
    _NZ=96
    _nz=pygame.Surface((_NZ,_NZ))
    for _ny in range(_NZ):
        for _nx in range(_NZ):
            _c=min(255,int(round(224+32*_vnoise(seed+41,_nx,_ny,6.0))))   # min 防越界：v≥0.9844 时 256 会使 set_at 报错（换 seed 即崩，2026-11-28 修）
            _nz.set_at((_nx,_ny),(_c,_c,_c))
    _nz=pygame.transform.smoothscale(_nz,(iw,iw))
    s.subsurface((OX,OY,iw,iw)).blit(_nz,(0,0),special_flags=pygame.BLEND_RGB_MULT)
    del _nz
    # 3) 路缘：土路与非路邻格的交界描深土色，路径读得出边界
    def _open(nx,ny):
        return 0<=nx<WORLD_SIZE and 0<=ny<WORLD_SIZE and grid[nx][ny] not in (T_ROAD,T_PLAZA)
    edge=_darken(GROUND_PAL[T_ROAD][0],0.74)
    for gx in range(WORLD_SIZE):
        for gy in range(WORLD_SIZE):
            if grid[gx][gy]!=T_ROAD: continue
            x=OX+gx*CELL; y=OY+gy*CELL
            if _open(gx,gy-1): pygame.draw.line(s,edge,(x,y+1),(x+CELL-1,y+1),2)
            if _open(gx,gy+1): pygame.draw.line(s,edge,(x,y+CELL-1),(x+CELL-1,y+CELL-1),2)
            if _open(gx-1,gy): pygame.draw.line(s,edge,(x+1,y),(x+1,y+CELL-1),2)
            if _open(gx+1,gy): pygame.draw.line(s,edge,(x+CELL-1,y),(x+CELL-1,y+CELL-1),2)
    # 4) 沙滩环：覆住岛缘草瓦 + 沙点 + 草咬边（坎公式海岸的波浪咬合）
    SAND_W=int(round(20*PXS))
    if sand_img is not None:
        s.blit(sand_img,(OX,OY),area=pygame.Rect(0,0,iw,SAND_W))
        s.blit(sand_img,(OX,OY),area=pygame.Rect(0,iw-SAND_W,iw,SAND_W))
        s.blit(sand_img,(OX,OY),area=pygame.Rect(0,0,SAND_W,iw))
        s.blit(sand_img,(OX,OY),area=pygame.Rect(iw-SAND_W,0,SAND_W,iw))
    else:
        pygame.draw.rect(s,GT_SAND,(OX,OY,iw,SAND_W))
        pygame.draw.rect(s,GT_SAND,(OX,OY+iw-SAND_W,iw,SAND_W))
        pygame.draw.rect(s,GT_SAND,(OX,OY,SAND_W,iw))
        pygame.draw.rect(s,GT_SAND,(OX+iw-SAND_W,OY,SAND_W,iw))
    # 4b) 草沙过渡：向岛内两条递减透明度的沙色软边，消除环与草瓦的硬切线
    def _sand_fade(x,y,w,h,a):
        _t=pygame.Surface((w,h),pygame.SRCALPHA); _t.fill(GT_SAND+(a,)); s.blit(_t,(x,y))
    _f1=int(round(8*PXS)); _f2=int(round(5*PXS))
    _sand_fade(OX,OY+SAND_W,iw,_f1,105); _sand_fade(OX,OY+SAND_W+_f1,iw,_f2,52)
    _sand_fade(OX,OY+iw-SAND_W-_f1,iw,_f1,105); _sand_fade(OX,OY+iw-SAND_W-_f1-_f2,iw,_f2,52)
    _sand_fade(OX+SAND_W,OY,_f1,iw,105); _sand_fade(OX+SAND_W+_f1,OY,_f2,iw,52)
    _sand_fade(OX+iw-SAND_W-_f1,OY,_f1,iw,105); _sand_fade(OX+iw-SAND_W-_f1-_f2,OY,_f2,iw,52)
    for i in range(260):
        px=OX+int(_hash2(i*9+seed,21)*iw); py=OY+int(_hash2(i*9+seed,23)*iw)
        m=min(px-OX,py-OY,OX+iw-px,OY+iw-py)
        if m<SAND_W and _hash2(i,25)>0.5:
            pygame.draw.circle(s,GT_SAND_HI,(px,py),1)
    for i in range(140):
        px=OX+int(_hash2(i*7+seed,27)*iw); py=OY+int(_hash2(i*7+seed,29)*iw)
        m=min(px-OX,py-OY,OX+iw-px,OY+iw-py)
        if m<SAND_W-2 and _hash2(i,31)>0.55:
            pygame.draw.circle(s,(118,190,92),(px,py),2)
    for i in range(52):                          # 贝壳/碎石：浅色小椭点+暗缘
        px=OX+int(_hash2(i*11+seed,41)*iw); py=OY+int(_hash2(i*11+seed,43)*iw)
        m=min(px-OX,py-OY,OX+iw-px,OY+iw-py)
        if m>=SAND_W-2: continue
        _cwid=2+int(_hash2(i,45)*2)
        pygame.draw.ellipse(s,(214,196,166),(px,py,_cwid*2,_cwid))
        pygame.draw.ellipse(s,(246,238,214),(px,py,_cwid*2,_cwid),1)
    for i in range(38):                          # 海草簇：贴水线的深绿短笔画
        px=OX+int(_hash2(i*13+seed,51)*iw); py=OY+int(_hash2(i*13+seed,53)*iw)
        m=min(px-OX,py-OY,OX+iw-px,OY+iw-py)
        if m>=int(round(3*PXS)): continue
        for k in range(3):
            _dx=int((_hash2(i*7+k,55)-0.5)*4); _ln=3+int(_hash2(i*9+k,57)*3)
            pygame.draw.line(s,(52,104,74),(px+k*2,py),(px+k*2+_dx,py-_ln),1)
    pygame.draw.rect(s,GT_SAND_DARK,(OX,OY,iw,iw),2)
    # 5) 广场地标：石井（俯视圆井，纯地面装饰，不参与仿真）
    wx,wy=tile_center(pcx,pcy)
    _r1=int(round(13*PXS)); _r2=int(round(11*PXS)); _r3=int(round(7*PXS))
    pygame.draw.circle(s,(150,146,140),(wx,wy),_r1)
    pygame.draw.circle(s,(214,210,202),(wx,wy),_r2)
    pygame.draw.circle(s,(66,72,88),(wx,wy),_r3)
    pygame.draw.circle(s,PAL["ink"],(wx,wy),_r1,1)
    return s

def draw_prop(screen,overlay,p,tick=0):
    """树 / 岩石 / 灌木：进深度排序，人走到树后会被树挡住。"""
    gxp,gyp=grid_ground(p["gx"],p["gy"])
    k=p["kind"]; sc=p["s"]
    sway=int(math.sin(tick*0.12+p["gx"]*0.7+p["gy"]*0.3)*1.5) if k in ("pine","oak","bush") else 0
    spr=PROP_SPR.get(k)
    if spr is not None:                      # 生成立绘自带落地阴影，底边锚定地块中心
        # 尺寸层次：s 量化到 0.1 档，同档共享一张预缩放面（森林 s=0.90~1.45，同图同尺寸）
        _q=max(0.3,min(1.6,round(sc,1)))
        _ck=(k,_q)
        _ss=PROP_SCALED.get(_ck)
        if _ss is None:
            w,h=spr.get_size()
            _ss=pygame.transform.smoothscale(spr,(max(1,int(w*_q)),max(1,int(h*_q))))
            PROP_SCALED[_ck]=_ss
        w,h=_ss.get_size()
        screen.blit(_ss,(gxp-w//2+sway,gyp-h+4))
        return
    if k=="rock":
        _draw_shadow(overlay,gxp,gyp,int(16*sc),int(5*sc))
        r=int(9*sc)
        pygame.draw.ellipse(screen,(152,150,148),(gxp-r,gyp-r//2,r*2,r))
        pygame.draw.ellipse(screen,(180,178,174),(gxp-r+2,gyp-r//2+1,r*2-4,max(2,int(r*0.7))))
        pygame.draw.ellipse(screen,PAL["ink"],(gxp-r,gyp-r//2,r*2,r),1)
        return
    if k=="grass_tuft":                      # 草丛：三五撇草叶（无碰撞装饰）
        _draw_shadow(overlay,gxp,gyp,int(8*sc),int(3*sc))
        for i,(dx2,ln,c2) in enumerate(((-4,9,(96,168,96)),(0,12,(118,192,108)),(4,8,(88,152,90)))):
            pygame.draw.line(screen,c2,(gxp+dx2,gyp-1),
                             (gxp+dx2+int(math.sin(tick*0.1+gxp*0.5+i)*1.5),gyp-ln),2)
        return
    if k=="pebble":                          # 碎石：两三粒小石
        r=max(2,int(3.5*sc))
        pygame.draw.ellipse(screen,(158,156,152),(gxp-r,gyp-r,r*2,r))
        pygame.draw.ellipse(screen,(190,188,184),(gxp-r+1,gyp-r+1,r,max(2,r-1)))
        pygame.draw.ellipse(screen,(172,170,166),(gxp-r-r,gyp-r+1,max(2,r),max(2,r-1)))
        return
    if k=="log":                             # 倒木：横放圆角木段
        lw=int(20*sc); lh=int(5*sc)
        _draw_shadow(overlay,gxp,gyp,lw//2+2,int(3*sc))
        pygame.draw.rect(screen,(122,90,62),(gxp-lw//2,gyp-lh,lw,lh),border_radius=lh//2)
        pygame.draw.rect(screen,(146,110,76),(gxp-lw//2+2,gyp-lh+1,lw-4,lh-2),border_radius=lh//2)
        pygame.draw.ellipse(screen,(178,146,108),(gxp+lw//2-2,gyp-lh,4,lh))
        return
    if k=="bush":
        _draw_shadow(overlay,gxp,gyp,int(10*sc),int(4*sc))
        r=int(6*sc)
        pygame.draw.circle(screen,(126,184,120),(gxp-r//2,gyp-r//3),r)
        pygame.draw.circle(screen,(146,204,132),(gxp+r//2,gyp-r//3),r)
        pygame.draw.circle(screen,(170,222,148),(gxp,gyp-r),r)
        return
    _draw_shadow(overlay,gxp,gyp,int(18*sc),int(6*sc))
    th=int(12*sc)
    pygame.draw.rect(screen,(120,88,58),(gxp-2,gyp-th,4,th))
    if k=="pine":
        for dy,wd,col in ((0,23,(72,130,90)),(-12,18,(86,148,100)),(-22,13,(104,166,114))):
            w=int(wd*sc*0.5); by=gyp-th+int(dy*sc)
            pygame.draw.polygon(screen,col,[(gxp-w+sway,by),(gxp+sway,by-int(17*sc)),(gxp+w+sway,by)])
            pygame.draw.polygon(screen,PAL["ink"],[(gxp-w+sway,by),(gxp+sway,by-int(17*sc)),(gxp+w+sway,by)],1)
    else:
        cr=int(14*sc); hx=gxp+sway; hy=gyp-th-int(9*sc)
        pygame.draw.circle(screen,(102,162,104),(hx,hy),cr)
        pygame.draw.circle(screen,(128,188,124),(hx-int(cr*0.55),hy-int(cr*0.35)),int(cr*0.78))
        pygame.draw.circle(screen,(156,208,142),(hx+int(cr*0.5),hy-int(cr*0.45)),int(cr*0.66))
        pygame.draw.circle(screen,(176,222,158),(hx+int(cr*0.1),hy-int(cr*0.72)),int(cr*0.42))
        pygame.draw.circle(screen,PAL["ink"],(hx,hy),cr,1)

LORE_NPCS=(   # 世界观人物命名 NPC：纯渲染装饰，不进仿真（同广场石井先例）；缺立绘则不出现
    ("iris","伊莉丝",30,26),("geat","盖特",26,30),("marduk","马尔杜克",34,30),
    ("elfia","艾尔菲亚",30,34),("mingil","塔·明伊尔",27,27),("abraham","亚伯拉罕",33,27),
    ("filia","菲莉亚",27,33),("edric","艾德里克",33,33),("ayas","阿亚斯",31,31),
    ("shanla","珊拉",33,31),
)

def _lore_cycle_stay(key):
    """传说人物现身参数（确定性，零 RNG）：(周期 tick, 在场 tick)。
    周期 9000-12000、在场 360-600——个体数小时一遇，符合「不同时代的人随机低概率出没」。"""
    h=zlib.crc32(key.encode("utf-8"))
    return (9000+h%3000),(360+(h//7)%240)
def _lore_visible(key,tick):
    cycle,stay=_lore_cycle_stay(key)
    h=zlib.crc32(key.encode("utf-8"))
    p0=(h*31)%cycle
    return (tick-p0)%cycle<stay
_LORE_ANCHOR={}     # 现身瞬间锚定：key -> (gx,gy,现身 tick)

def draw_lore_npc(screen,c,tick,font_s):
    spr=CHAR_SPR.get(c[0])
    if spr is None: return
    gxp,gyp=grid_ground(c[2],c[3])
    w,h=spr.get_size()
    screen.blit(spr,(gxp-w//2,gyp-h+4))          # 立绘自带落地阴影，底边锚定地块中心
    if font_s is not None:
        tx=gxp-font_s.size(c[1])[0]//2; ty=gyp-h-8
        screen.blit(font_s.render(c[1],True,PAL["ink"]),(tx+1,ty+1))
        screen.blit(font_s.render(c[1],True,(255,244,214)),(tx,ty))

# ---- 实体绘制 ----
def _draw_shadow(overlay,gxp,gyp,w=16,d=6):
    # 尺寸随瓦片比例缩放（PXS）：CELL 变大后立绘变大，阴影必须同步，否则像悬空贴纸
    _w=max(2,int(round(w*PXS))); _d=max(1,int(round(d*PXS)))
    pygame.draw.ellipse(overlay,PAL["shadow"]+(95,),(gxp-_w//2,gyp-2,_w,_d))

def draw_building_anim(screen,overlay,b,tick):
    gx,gy=b["pos"]; t=b["type"]
    gxp,gyp=grid_ground(gx,gy)
    spr=BLD_SPR.get(t)
    if spr is not None:                      # 生成立绘自带落地阴影，底边锚定地块中心
        w,h=spr.get_size()
        screen.blit(spr,(gxp-w//2,gyp-h+8))
        return
    st=BUILDING_STYLE.get(t,BUILDING_STYLE["house"])
    h=st["h"]
    _draw_shadow(overlay,gxp,gyp,30,8)
    top=[(gxp,gyp-h-TH2),(gxp+TW2,gyp-h),(gxp,gyp-h+TH2),(gxp-TW2,gyp-h)]
    front=[(gxp-TW2,gyp-h),(gxp,gyp-h+TH2),(gxp,gyp+TH2),(gxp-TW2,gyp)]
    right=[(gxp,gyp-h+TH2),(gxp+TW2,gyp-h),(gxp+TW2,gyp),(gxp,gyp+TH2)]
    pygame.draw.polygon(screen,_darken(st["wall"],0.62),front)
    pygame.draw.polygon(screen,_darken(st["wall"],0.44),right)
    pygame.draw.polygon(screen,st["top"],top)
    for poly in (front,right,top):
        pygame.draw.polygon(screen,PAL["ink"],poly,2)
    pygame.draw.line(screen,PAL["ink"],(gxp-TW2,gyp-h),(gxp-TW2,gyp),2)
    pygame.draw.line(screen,PAL["ink"],(gxp,gyp-h+TH2),(gxp,gyp+TH2),2)
    # 类型装饰
    if t=="house":
        pygame.draw.line(screen,_darken(st["top"],0.7),(gxp,gyp-h-TH2),(gxp,gyp-h+TH2),2)
        pygame.draw.rect(screen,_darken(st["wall"],0.75),(gxp-3,gyp,6,4),border_radius=1)
    elif t=="market":
        for i in range(4):
            f=i/4.0
            px1=gxp-TW2+f*TW2; py1=gyp-h+f*TH2
            px2=gxp-TW2+(f+0.25)*TW2; py2=gyp-h+(f+0.25)*TH2
            col=(242,232,210) if i%2==0 else (224,110,104)
            pygame.draw.polygon(screen,col,
                [(px1,py1),(px2,py2),(px2+2,py2+6),(px1+2,py1+6)])
            pygame.draw.line(screen,PAL["ink"],(px1,py1),(px1+2,py1+6),1)
    elif t=="workshop":
        pygame.draw.rect(screen,_darken(st["wall"],0.7),(gxp+2,gyp-h-8,5,8))
        pygame.draw.rect(screen,_darken(st["top"],0.8),(gxp+3,gyp-h-9,3,2))
        sm=(int((tick+_hash2(gx,gy)*14)%14))
        pygame.draw.circle(screen,(216,214,220),(gxp+6,gyp-h-14-sm),3)
        pygame.draw.circle(screen,(216,214,220),(gxp+9,gyp-h-18-sm),2)
        pygame.draw.circle(screen,(216,214,220),(gxp+4,gyp-h-20-sm),1)
    elif t=="garden":
        for dx,dy,cc in ((-7,-1,(252,170,190)),(0,2,(250,226,140)),(7,-1,(160,200,240))):
            pygame.draw.circle(screen,cc,(gxp+dx,gyp-h+dy),3)
            pygame.draw.circle(screen,PAL["ink"],(gxp+dx,gyp-h+dy),3,1)
        for i in range(4):
            fx=gxp-TW2+2+i*(((TW2*2)-4)//4)
            pygame.draw.line(screen,_darken(st["wall"],0.9),(fx,gyp-h+2),(fx,gyp+4),2)
    elif t=="library":
        books=[(226,120,120),(120,160,220),(226,200,110),(150,160,220),(226,150,190)]
        for i,cc in enumerate(books):
            f=(i+0.5)/5.0
            px1=gxp-TW2+f*TW2
            pygame.draw.line(screen,cc,(px1,gyp-h+f*TH2-2),(px1,gyp+f*TH2+1),4)
        pygame.draw.rect(screen,(110,92,160),(gxp-3,gyp-2,6,6),border_radius=1)

_RES_SPR={}                            # (type,尺寸档) -> 56×56 精灵缓存（消每帧矢量重绘+scale）

def _resource_canvas(t,s):
    """28×28 画布按 v1 形状绘制单个资源（形状/配色逐字沿用 v1，基准点 (14,22)）。"""
    _surf=pygame.Surface((28,28),pygame.SRCALPHA)
    gxp,gyp=14,22                                    # 画布内基准点
    ink=PAL["ink"]
    if t=="food":     # 绿苹果
        pygame.draw.circle(_surf,ink,(gxp,gyp-s//2),4)
        pygame.draw.circle(_surf,(122,206,96),(gxp,gyp-s//2),3)
        pygame.draw.line(_surf,ink,(gxp,gyp-s//2-3),(gxp,gyp-s//2-5),2)
        pygame.draw.ellipse(_surf,(120,196,110),(gxp+1,gyp-s//2-6,5,3))
    elif t=="fruit":  # 红莓
        pygame.draw.circle(_surf,ink,(gxp-3,gyp-s//4),3)
        pygame.draw.circle(_surf,ink,(gxp+3,gyp-s//4),3)
        pygame.draw.circle(_surf,ink,(gxp,gyp-s//4+3),3)
        for cx,cy in ((gxp-3,gyp-s//4),(gxp+3,gyp-s//4),(gxp,gyp-s//4+3)):
            pygame.draw.circle(_surf,(236,110,110),(cx,cy),2)
        pygame.draw.ellipse(_surf,(120,196,110),(gxp-2,gyp-s//2-3,5,3))
    elif t=="water":  # 水滴
        pygame.draw.polygon(_surf,ink,[(gxp,gyp-s),(gxp+3,gyp-s//2),(gxp-3,gyp-s//2)])
        pygame.draw.circle(_surf,(120,196,236),(gxp,gyp-s//2+1),3)
        pygame.draw.circle(_surf,(110,190,236),(gxp,gyp-s//2+1),2)
        pygame.draw.circle(_surf,(238,250,255),(gxp-1,gyp-s//2),1)
    elif t=="wood":   # 木段
        pygame.draw.rect(_surf,ink,(gxp-4,gyp-4,9,5),border_radius=2)
        pygame.draw.rect(_surf,(176,132,80),(gxp-3,gyp-3,7,3),border_radius=2)
        pygame.draw.circle(_surf,(140,100,60),(gxp,gyp-2),2)
        pygame.draw.circle(_surf,(176,132,80),(gxp,gyp-2),1)
    elif t=="stone":  # 矿石
        pygame.draw.polygon(_surf,ink,[(gxp-4,gyp-1),(gxp-2,gyp-4),(gxp+3,gyp-3),(gxp+4,gyp+1),(gxp-1,gyp+2)])
        pygame.draw.polygon(_surf,(150,152,164),[(gxp-4,gyp-1),(gxp-2,gyp-4),(gxp+3,gyp-3),(gxp+4,gyp+1),(gxp-1,gyp+2)])
        pygame.draw.polygon(_surf,(186,188,196),[(gxp-4,gyp-1),(gxp-2,gyp-4),(gxp+1,gyp-3),(gxp-1,gyp+1)])
    elif t=="herb":   # 草药
        pygame.draw.line(_surf,ink,(gxp,gyp),(gxp,gyp-5),2)
        for dx in (-2,0,2):
            pygame.draw.ellipse(_surf,(96,200,128),(gxp+dx-2,gyp-7+(abs(dx)),4,3))
            pygame.draw.ellipse(_surf,ink,(gxp+dx-2,gyp-7+(abs(dx)),4,3),1)
    elif t=="ore":    # 紫晶
        pygame.draw.polygon(_surf,ink,[(gxp-3,gyp),(gxp-1,gyp-5),(gxp+3,gyp-4),(gxp+4,gyp+1),(gxp, gyp+2)])
        pygame.draw.polygon(_surf,(150,110,190),[(gxp-3,gyp),(gxp-1,gyp-5),(gxp+3,gyp-4),(gxp+4,gyp+1),(gxp, gyp+2)])
        pygame.draw.line(_surf,(238,238,255),(gxp-1,gyp-4),(gxp+2,gyp+1),1)
    elif t=="crystal":  # 魔晶（采集回魔）
        pygame.draw.polygon(_surf,ink,[(gxp,gyp-6),(gxp+4,gyp),(gxp,gyp+5),(gxp-4,gyp)])
        pygame.draw.polygon(_surf,(120,180,255),[(gxp,gyp-4),(gxp+3,gyp),(gxp,gyp+3),(gxp-3,gyp)])
        pygame.draw.line(_surf,(220,240,255),(gxp,gyp-4),(gxp,gyp-1),1)
    elif t in ("beast_blood","dragon_blood"):   # 精血/龙血（炼化改造体质）
        _bc=(180,50,70) if t=="beast_blood" else (220,160,50)
        pygame.draw.rect(_surf,ink,(gxp-3,gyp-5,6,9),border_radius=2)
        pygame.draw.rect(_surf,_bc,(gxp-2,gyp-4,4,7),border_radius=1)
        pygame.draw.rect(_surf,ink,(gxp-2,gyp-8,4,3),border_radius=1)
    return _surf

def draw_resource_anim(screen,overlay,r):
    """资源精灵：28×28 画布按 (type,尺寸档) 缓存成 56×56 精灵，消除每帧矢量重绘+scale。"""
    gx,gy=r["pos"]; t=r["type"]
    rgx,rgy=grid_ground(gx,gy)                       # 真实屏幕落点
    s=int(min(12,max(6,5+r["amount"]//3)))
    key=(t,s)
    spr=_RES_SPR.get(key)
    if spr is None:
        spr=pygame.transform.scale(_resource_canvas(t,s),(56,56))
        _RES_SPR[key]=spr
    screen.blit(spr,(rgx-28,rgy-44))
    _draw_shadow(overlay,rgx,rgy,16,5)

# ---- NPC 聊天气泡（M2.7 渲染层）----
# 台词为确定性派生：crc32(aid) 错峰开口 + tick 轮换选句，零世界 RNG 消耗；
# 内容四层表格（需求危机 > 位阶台词 > 状态台词 > 通用闲聊），文案 [自创]，
# 世界观名词（职阶/元素）溯源同 demo/vocations.py 口径。
VOCATION_LINES={
    "铁匠":"炉火正好，打铁去","农民":"地里的活不等人","矿工":"井下黑得很",
    "樵夫":"好木在深林","渔夫":"今日鱼汛不错","厨师":"火候差半分",
    "商人":"价钱好商量","行商":"下一站再赚一笔","见习法师":"咒文背到第三段了",
    "法师":"冥想凝核，勿扰","学徒":"师父说，先识字","医者":"伤药还剩三副",
    "酒保":"来杯热的？","吟游诗人":"新编了段谣曲，要听吗","猎户":"林子里有蹄印",
    "守林人":"生木不可乱砍","信使":"加急件，让让！","弓手":"靶心又偏了一寸",
    "剑士":"一日不练手生","骑士":"誓约在身","教堂杂役":"愿光眷顾",
    "教区祭司":"圣事莫迟","教授":"午后答疑","冰晶技师":"网络又结霜了",
    "探界者":"北边有一条新路","符文匠":"这一笔要一气呵成","魔药师":"药材要趁鲜",
    "大商人":"商路即命脉","御风船员":"风向正好","魔工师":"魔晶又该换了",
}

def npc_line(a, tick):
    """NPC 当前应说的台词；返回 None = 本 tick 不开口（错峰窗口外）。"""
    n=a.needs
    crc=zlib.crc32(a.aid.encode("utf-8"))
    if (tick+crc)%360>=110:          # 约 1/3 时间窗口，全员错峰
        return None
    pool=[]
    if n.get("physiology",100)<30: pool=["肚子咕咕叫…","谁有多余的吃的吗","好饿，找点吃的去"]
    elif n.get("safety",100)<30: pool=["晚上不敢出门","想有间自己的屋子"]
    elif n.get("belonging",100)<30: pool=["好久没人跟我说话了","想找个伴"]
    elif n.get("esteem",100)<30: pool=["总得做出点成绩来","没人记得我做过什么"]
    elif a.energy<20: pool=["累瘫了…","得歇口气"]
    elif n.get("self_actualization",50)>=70: pool=["有个想法，想试试","想创作一件东西"]
    if not pool:
        v=getattr(a,"vocation",None)
        if v in VOCATION_LINES:
            pool=[VOCATION_LINES[v]]
        else:
            st=a.state.value
            if st=="resting": pool=["歇一会儿","晒晒太阳真好"]
            elif st=="trading": pool=["成交？","这货紧俏"]
            elif st=="socializing": pool=["天气不错啊","近来可好？"]
            elif st=="learning": pool=["学无止境"]
            elif st=="creating": pool=["灵感来了！"]
            elif st=="working": pool=["活儿干不完哟","再干一会儿"]
            else: pool=["嗯……","今天风挺大"]
        el=getattr(a,"element",None)             # 元素彩蛋混入轮换池
        if el=="火": pool.append("火总得有燃料")
        elif el=="水": pool.append("水是生命之源")
        elif el=="光": pool.append("向着光走")
    return pool[((tick+crc)//120)%len(pool)]

def draw_speech_bubble(screen,font,x,y,text):
    """白色圆角气泡 + 下垂尾巴，画在 (x,y)=气泡锚点（小人头顶上方）。"""
    if font is None or not text: return
    tw=font.size(text)[0]
    bw=tw+12; bh=15
    bx=max(2,min(WMAP_W-bw-2,x-bw//2)); by=y-bh
    _rounded(screen,(bx,by,bw,bh),(250,250,246),radius=6,outline=PAL["ink"],ow=1,alpha=235)
    pygame.draw.polygon(screen,(250,250,246),[(x-4,by+bh-1),(x+4,by+bh-1),(x,by+bh+4)])
    pygame.draw.line(screen,PAL["ink"],(x-4,by+bh-1),(x,by+bh+4),1)
    pygame.draw.line(screen,PAL["ink"],(x+4,by+bh-1),(x,by+bh+4),1)
    screen.blit(font.render(text,True,(40,36,48)),(bx+6,by+2))

def draw_agent_anim(screen,overlay,a,selected,tick,world,warn_surf,font=None,allow_bubble=True,
        render_xy=None,tick_f=None):
    gx,gy=a.pos.x,a.pos.y
    gxp,gyp=grid_ground(*(render_xy if render_xy is not None else (gx,gy)))
    if not a.alive:
        _draw_shadow(overlay,gxp,gyp,12,4)
        pygame.draw.rect(screen,(120,124,138),(gxp-6,gyp-9,12,9),border_radius=3)
        pygame.draw.rect(screen,(150,154,168),(gxp-5,gyp-8,10,7),border_radius=3)
        pygame.draw.line(screen,(90,92,104),(gxp-3,gyp-8),(gxp+3,gyp-2),2)
        pygame.draw.line(screen,(90,92,104),(gxp+3,gyp-8),(gxp-3,gyp-2),2)
        return
    state=a.state.value
    _vv=getattr(a,"vocation",None)          # StoryWorld 身份化 NPC：职阶配色+势力徽章
    cloth=pspr.vocation_cloth(_vv) if _vv else COLORS.get("agent_"+state,COLORS["agent_idle"])
    hair=GEN_COLORS[a.generation%len(GEN_COLORS)]
    # 坎公风像素小人：四向行走 / 弹跳步态 / 厚描边（pixel_sprites 渲染，含阴影）。
    # NPC 行走相位由 tick+坐标派生（确定性，不消耗 RNG）；朝向由移动向量维护。
    # 一倍速步态：每 tick 走 1 格，相位 +0.5/tick（2 格一个完整步态周期），腿频与位移匹配。
    _mvv = render_xy is not None and (abs(render_xy[0]-a.fx)>1e-6 or abs(render_xy[1]-a.fy)>1e-6)
    _moving = _mvv or (state == "working")
    _tf = tick if tick_f is None else tick_f          # 连续仿真时间：1 格一个步态周期，与位移同步
    _spr=NPC_SPR.get(agent_skin_key(a.aid,_vv)) if NPC_SPR else None
    if _spr is not None:
        _top=draw_agent_skin(screen,overlay,gxp,gyp,_spr,_tf,_moving,getattr(a,"element",None))
    else:
        pspr.draw_chibi(screen, overlay, gxp, gyp, cloth=cloth, hair=hair,
            direction=getattr(a, "facing", "down"),
            phase=((_tf * 1.0) + ((abs(gx) * 31 + gy) % 7) * 0.09) % 1.0 if _moving else 0.0,
            state=state, idle_t=tick, hero=False,
            badge=pspr.faction_badge(getattr(a, "faction", None)) if _vv else None,
            aura=pspr.ELEMENT_AURA.get(getattr(a, "element", None)),
            gear=pspr.vocation_gear(_vv) if _vv else None)
        _top=gyp-36
    hx, hy = gxp, _top   # 气泡/爱心/选中框的坐标基准（立绘/像素精灵头顶）
    # 配偶爱心（浮动）
    if a.partner_id:
        p=world.find_agent(a.partner_id)
        if p and p.alive:
            by=hy-20+int(math.sin(tick*0.12)*1.5)
            pygame.draw.circle(screen,(240,110,160),(hx-2,by-1),2)
            pygame.draw.circle(screen,(240,110,160),(hx+2,by-1),2)
            pygame.draw.polygon(screen,(240,110,160),[(hx-3,by-1),(hx+3,by-1),(hx,by+2)])
    # 需求危机气泡
    if min(a.needs.values())<15:
        bx,byy=hx+8,hy-16
        pygame.draw.circle(screen,PAL["ink"],(bx,byy),6)
        pygame.draw.circle(screen,(238,96,84),(bx,byy),5)
        screen.blit(warn_surf,(bx-3,byy-5))
    # 选中框
    if selected and a.aid==selected.aid:
        _bw=int(round(44*PXS)); _bh=int(round(52*PXS))
        _rounded(screen,(hx-_bw//2,hy-int(round(14*PXS)),_bw,_bh),(255,238,120),radius=8,outline=(120,100,30),ow=1)
        _rounded(screen,(hx-_bw//2+1,hy-int(round(13*PXS)),_bw-2,_bh-2),(255,238,120),radius=8,outline=(255,238,120),ow=2)
    # 聊天气泡（错峰开口，台词确定性轮换；画在最上层；de-clutter 由调用方按网格控制）
    _line=npc_line(a,tick) if allow_bubble else None
    if _line:
        draw_speech_bubble(screen,font,gxp,hy-8,_line)   # 锚在立绘头顶（随 sprite 高度自适应）

_EFF_CN={"gather_bonus":"采集","herb_bonus":"草药","regen_bonus":"进食回复","energy_cost":"省力",
         "build_bonus":"建造","trade_bonus":"交易","trade_radius":"交易范围","give_bonus":"赠予",
         "magic_xp":"魔力吸收","body_xp":"体能","all":"全属性","growth":"成长","speed_bonus":"移速",
         "needs_resist":"抗衰减","rest_bonus":"休息","wealth_start":"家资","deadline_bonus":"目标期限",
         "blood_drain":"吸血","sword_power":"剑威","spell_power":"法术",
         "affinity_bonus":"元素亲和","cleanse_bonus":"净化"}   # 效果键中文名（抽签屏展示用）

def apply_move_input(player,dx,dy,world_size):
    """方向键/WSAD 移动落地（GUI 主循环与「每纪元移动自检」共用同一实现）。
    返回是否真的发生了位移。"""
    if not dx and not dy: return False
    _x0,_y0=player.fx,player.fy
    player.move(dx,dy,world_size)
    return (player.fx,player.fy)!=(_x0,_y0)


def _make_sky(seed,w,h):
    """构造静态天空底（按 seed 确定性）+ 闪烁星列表。
    亮色黄昏星图：靛蓝天顶 → 湖蓝中天 → 暖金地平线（原版近黑底已废弃）。"""
    import random
    surf=pygame.Surface((w,h))
    _r=random.Random("sky:%d"%seed)
    _top=(26,38,80); _mid=(72,110,164); _low=(198,178,150)
    for y in range(h):
        t=y/float(max(1,h-1))
        if t<0.58:
            u=t/0.58
            col=(int(_top[0]+(_mid[0]-_top[0])*u),int(_top[1]+(_mid[1]-_top[1])*u),
                 int(_top[2]+(_mid[2]-_top[2])*u))
        else:
            u=(t-0.58)/0.42
            col=(int(_mid[0]+(_low[0]-_mid[0])*u),int(_mid[1]+(_low[1]-_mid[1])*u),
                 int(_mid[2]+(_low[2]-_mid[2])*u))
        pygame.draw.line(surf,col,(0,y),(w,y))
    # 地平线暖调由渐变本身承担，不再叠光斑（叠椭圆会出现硬边）
    tw=[]
    for _ in range(250):                    # 星点：更亮更大
        x=_r.randrange(w); y=_r.randrange(h); b=_r.randint(130,255)
        pygame.draw.circle(surf,(min(255,b+30),min(255,b+22),b),(x,y),_r.choice([1,1,1,2,2]))
        if _r.random()<0.14: tw.append((x,y,b))
    return surf,tw

def _draw_sky(screen,sky,tw,tick):
    """贴天空底 + 星星呼吸闪烁（静态底只画一次，闪烁星逐帧重画）。"""
    screen.blit(sky,(0,0))
    for i,(x,y,b) in enumerate(tw):
        _a=0.45+0.55*abs(math.sin(tick*0.03+i*1.7))
        pygame.draw.circle(screen,(255,int(250*_a),int(225*_a)),(x,y),1)

# —— 无边框悬浮卡窗（用户口径 2026-11-22：窗口样式改透明）——
# 方案沿革：先试 LWA_COLORKEY 色键透明，真机键色沿边渗出成「紫边」→ 弃用。
# 现方案：NOFRAME 紧贴内容 + Win11 DWM 自动圆角 + 内容层金边内缩；窗口整体可拖。
# 顺带修「进地图无法移动」：四屏 set_mode 反复重建窗口后，新窗可能不带键盘焦点，
# 统一提供 _force_focus() 在重建后强制归焦。

def _shape_window_key(disp):
    """取窗口句柄供拖动/归焦用（不再设分层色键——真机紫边，方案废弃）。"""
    try:
        import sys
        if sys.platform!="win32": return None
        return disp.get_wm_info().get("window")
    except Exception:
        return None

def _force_focus(disp):
    """主窗重建后强制键盘焦点回归（SW_SHOW + SetForegroundWindow + SetFocus）。"""
    try:
        import sys, ctypes
        if sys.platform!="win32": return
        hwnd=disp.get_wm_info().get("window")
        if not hwnd: return
        u=ctypes.windll.user32
        u.ShowWindow(hwnd,9)                 # SW_SHOW
        u.SetForegroundWindow(hwnd)
        u.SetFocus(hwnd)
    except Exception:
        pass

def _win_drag_move(hwnd,dx,dy):
    """无边框窗整体拖动：GetWindowRect + SetWindowPos（NOSIZE|NOZORDER|NOACTIVATE）。"""
    if not hwnd: return
    import ctypes
    class _R(ctypes.Structure):
        _fields_=[("l",ctypes.c_long),("t",ctypes.c_long),("r",ctypes.c_long),("b",ctypes.c_long)]
    rc=_R()
    if ctypes.windll.user32.GetWindowRect(hwnd,ctypes.byref(rc)):
        ctypes.windll.user32.SetWindowPos(hwnd,0,rc.l+dx,rc.t+dy,0,0,0x0001|0x0002|0x0010)

def _mask_round(surf,rect,radius=24,outline=None,ow=2):
    """整窗内容裁成圆角卡片（外区 alpha=0 → 键色透明）；金边沿圆角画出。"""
    w,h=surf.get_size()
    mask=pygame.Surface((w,h),pygame.SRCALPHA)
    pygame.draw.rect(mask,(255,255,255,255),rect,border_radius=radius)
    surf.blit(mask,(0,0),special_flags=pygame.BLEND_RGBA_MULT)
    if outline is not None:
        pygame.draw.rect(surf,outline,rect,border_radius=radius,width=ow)

# ---- 开局屏动效工具（纯渲染层，不碰仿真）----
def _ease_out(t):
    """三次缓出：快进慢停。"""
    t=max(0.0,min(1.0,t)); return 1.0-(1.0-t)**3

def _ease_back(t):
    """回弹缓出：略过冲后回落，适合节点/卡片入场。"""
    t=max(0.0,min(1.0,t)); c=1.70158
    return 1.0+(c+1.0)*(t-1.0)**3+c*(t-1.0)**2

def _blit_a(dst,surf,pos,a):
    """带透明度贴图（a=0..255）；a>=255 直接贴，避免多余拷贝。"""
    if a<=0: return
    if a>=255:
        dst.blit(surf,pos); return
    _c=surf.copy(); _c.set_alpha(int(a)); dst.blit(_c,pos)

_DIM_SURF_CACHE={}
def _dim_surface(w,h,color):
    """暗场面缓存（同尺寸同色复用）：弹层每帧新建整屏 SRCALPHA 是 pygame 常见浪费点。"""
    key=(int(w),int(h),tuple(color))
    d=_DIM_SURF_CACHE.get(key)
    if d is None:
        if len(_DIM_SURF_CACHE)>8: _DIM_SURF_CACHE.clear()
        d=pygame.Surface((int(w),int(h)),pygame.SRCALPHA); d.fill(color)
        _DIM_SURF_CACHE[key]=d
    return d

def _era_title_img(key):
    """纪元艺术字缓存加载（make_assets.make_era_titles 产出；缺图返回 None 回退纯金字）。"""
    if key not in _ERA_TITLE_CACHE:
        _ERA_TITLE_CACHE[key]=_load_asset("era_title_"+key)
    return _ERA_TITLE_CACHE[key]

_ERA_TITLE_CACHE={}

def _era_card_img(key):
    """时代长廊卡片缓存加载（make_assets.make_era_cards 产出；缺图返回 None 跳过该卡）。"""
    if key not in _ERA_CARD_CACHE:
        _ERA_CARD_CACHE[key]=_load_asset("era_card_"+key)
    return _ERA_CARD_CACHE[key]

_ERA_CARD_CACHE={}

def run_era_selection(seed=0, snap=None, screen=None):
    """历史纪元选择（深空星图版）：星轨上的节点=纪元，越古远离当下越远（左端最古远）；
    右侧详情面板展示纪元说明与预演成本；←→ 选节点，Enter 确认，ESC 跳过（默认当下）。
    screen=None 时自开无边框窗；传入 screen 则在主窗星空上居中弹出紧凑纪元卡
    （与性别/抽签/路线同一小弹窗视觉语言，用户口径 2026-11-22）。
    snap=路径时只渲染一帧存图后返回（UI 预览用）。"""
    import pygame, os
    pygame.init()
    standalone=screen is None
    _disp=None; _wd_hwnd=None; _wd_drag=False; _wd_last=(0,0)
    SW,SH=960,640
    if standalone:
        SW,SH=960,640
        disp=pygame.display.set_mode((SW,SH),pygame.NOFRAME)
        _wd_hwnd=_shape_window_key(disp); _force_focus(disp)   # 无边框悬浮卡 + 焦点回归
        _wd_drag=False; _wd_last=(0,0)
        pygame.display.set_caption("选择历史纪元 — 恩利尔大陆")
        _flip=disp
    else:
        _flip=screen                       # 主窗显示面：内容铺满整窗（不再居中 960×640 卡片）
        SW,SH=_flip.get_size()
    screen=pygame.Surface((SW,SH),pygame.SRCALPHA)   # 内容层
    flogo=load_cjk_font(38,display=True)
    ft=load_cjk_font(22,display=True); fn=load_cjk_font(15,True)
    fm=load_cjk_font(13); fd=load_cjk_font(19,display=True); fh=load_cjk_font(14)
    sky,tw=_make_sky(seed,SW,SH)
    eras=EraCalendar.ERAS; n=len(eras); sel=n-1
    GOLD=(252,212,120); CREAM=(255,248,232); TEXT=(242,246,255)
    DIM=(210,222,242); HINT=(236,242,252)
    PANEL=(26,38,72); EDGE=(206,170,104)
    ERA_COL={"genesis":(180,138,240),"theocracy":(244,208,124),"schism":(124,200,212),
             "academy":(112,168,244),"mingyir":(244,152,122),"ayyas":(230,124,154),
             "alpha":(126,240,186)}
    # 星轨：左端=最古远（神代），右端=当下（阿尔法纪）；沿弧线排布
    X0,X1=118,572; YC=404
    def _pos(i):
        t=i/float(n-1)
        return (X0+(X1-X0)*t, YC-120*t+46*math.sin(t*math.pi))
    clock=pygame.time.Clock(); tick=0
    leaving=False; leave_t=0; sel_age=99      # sel_age=距上次切换的帧数（驱动详情滑入 / 节点回弹）
    sel_from=float(sel); _sel_f=float(sel)     # 长廊滑动插值：从旧选中平滑滑向新选中
    _card_rects={}                             # 每帧重建的卡片命中区（点击选卡用）
    while True:
        tick+=1
        sel_age+=1
        if not standalone and tuple(_flip.get_size())!=(SW,SH):   # 主窗 resize：浮层即时重排（自适应）
            SW,SH=_flip.get_size()
            screen=pygame.Surface((SW,SH),pygame.SRCALPHA)
            sky,tw=_make_sky(seed,SW,SH)
        if snap:                                  # 预览：直接落到入场动画结束后的稳态帧
            tick=32; sel_age=99
        for ev in pygame.event.get():
            # 不在此拆 SDL：run_gui 紧随其后自建窗口，中途 pygame.quit() 会把键盘
            # 焦点/键态一并拆掉（Windows 真窗下重建后 WASD 失灵的嫌疑源）。
            if ev.type==pygame.QUIT: return "alpha"
            if ev.type==pygame.KEYDOWN:
                if ev.key==pygame.K_ESCAPE: return "alpha"
                if ev.key in (pygame.K_LEFT,pygame.K_a,pygame.K_UP,pygame.K_w):
                    sel_from=_sel_f; sel=(sel-1)%n; sel_age=0
                elif ev.key in (pygame.K_RIGHT,pygame.K_d,pygame.K_DOWN,pygame.K_s):
                    sel_from=_sel_f; sel=(sel+1)%n; sel_age=0
                elif ev.key in (pygame.K_RETURN,pygame.K_SPACE):
                    leaving=True                        # 进入纪元：先播穿梭转场，再返回
        # 无边框窗拖动（空隙处拖窗；点卡片=选卡，口径 2026-11-27）：按住左键拖卡片
            if ev.type==pygame.MOUSEBUTTONDOWN and ev.button==1:
                _hit=None
                for _ci,_cr in _card_rects.items():
                    if _cr.collidepoint(ev.pos): _hit=_ci; break
                if _hit is not None:
                    if _hit==sel and sel_age>12: leaving=True      # 再点选中卡=确认
                    else: sel=_hit; sel_age=0
                elif standalone:
                    _wd_drag=True; _wd_last=ev.pos
            elif ev.type==pygame.MOUSEMOTION and _wd_drag:
                _win_drag_move(_wd_hwnd,ev.pos[0]-_wd_last[0],ev.pos[1]-_wd_last[1]); _wd_last=ev.pos
            elif ev.type==pygame.MOUSEBUTTONUP and ev.button==1:
                _wd_drag=False
        _draw_sky(screen,sky,tw,tick)
        # —— 时代长廊：横向卡片轨道（2026-11-27 重设计，替代星轨+节点+右侧面板）——
        # 动效：logo 滑入；卡片逐张回弹入场；切换时整排缓动滑动；选中卡辉光+上浮+呼吸。
        _s=max(1.0,SW/960.0)                                  # 面板内部间距随窗口缩放
        _in=_ease_out(tick/26.0)
        _lt=flogo.render("第 二 现 实",True,GOLD)
        _ls=fm.render("S E C O N D   R E A L I T Y      恩 利 尔 大 陆",True,DIM)
        _ly=int(SH*0.035)-int((1.0-_in)*34)
        _blit_a(screen,_lt,((SW-_lt.get_width())//2,_ly),int(255*_in))
        pygame.draw.rect(screen,GOLD,((SW-int(_lt.get_width()*0.55))//2,
                                      _ly+_lt.get_height()+6,
                                      int(_lt.get_width()*0.55),2))
        _blit_a(screen,_ls,((SW-_ls.get_width())//2,_ly+_lt.get_height()+14),int(255*_in))
        _st=fm.render("选择历史纪元 · seed=%d"%seed,True,DIM)
        screen.blit(_st,(SW-_st.get_width()-18,int(SH*0.028)))
        # 卡片横排固定位置（全部可见）；选中态在下方循环内处理
        _cy=int(SH*0.455)
        _cw0=int(SW*0.146); _ch0=int(_cw0*376/264)     # 卡基准尺寸先算，间距据此封顶
        _sp=int(max(64,min(SW*0.150,(SW-_cw0*1.5)/max(1,n-1))))   # 间距自适应：窄窗不溢出、宽窗不满屏散开
        # 轨道基线：横贯卡片下方的微光虚线 + 滑行光点（保留一点星盘感）
        _rail=pygame.Surface((SW,SH),pygame.SRCALPHA)
        _lx0=int(SW/2-(n-1)*_sp); _lx1=int(SW/2+(n-1)*_sp)
        for _sx in range(max(0,_lx0),min(SW,_lx1),14):
            _a=max(20,90-int(60*abs((_sx-SW/2)/max(1,SW/2))))
            pygame.draw.line(_rail,(186,206,246,_a),(_sx,_cy+int(108*_s)),(_sx+8,_cy+int(108*_s)),2)
        if not snap:
            _u=(tick*0.0024)%1.0
            _px=_lx0+(_lx1-_lx0)*_u
            pygame.draw.circle(_rail,(255,238,190,150),(int(_px),_cy+int(108*_s)),3)
        screen.blit(_rail,(0,0))
        # 卡片轨道
        _card_rects.clear()
        for i,e in enumerate(eras):
            _col=ERA_COL.get(e["key"],GOLD)
            _x=SW/2+(i-(n-1)/2)*_sp
            _sel=(i==sel)
            _anin=_ease_back(min(1.0,max(0.0,(tick-4-i*3)/20.0)))
            _sc=(1.18 if _sel else 0.80)*(0.6+0.4*_anin)
            _card=_era_card_img(e["key"])
            if _card is None: continue
            _w=max(8,int(_cw0*_sc)); _h=max(11,int(_ch0*_sc))
            _img=pygame.transform.smoothscale(_card,(_w,_h))
            _y=_cy-int(_h//2)+(0 if _sel else int(SH*0.02))
            if _sel:
                _y-=int(SH*0.012)+int(math.sin(tick*0.05)*3)
                _p=0.5+0.5*math.sin(tick*0.08)
                _gl=pygame.Surface((_w+140,_h+140),pygame.SRCALPHA)
                pygame.draw.rect(_gl,(_col[0],_col[1],_col[2],int(40+60*_p)),
                                 (70,70,_w,_h),border_radius=26)
                screen.blit(_gl,(int(_x)-(_w+140)//2,_y-70))
                _bd=pygame.Surface((_w+12,_h+12),pygame.SRCALPHA)
                pygame.draw.rect(_bd,(255,246,214,int(120+90*_p)),(0,0,_w+12,_h+12),
                                 width=3,border_radius=20)
                screen.blit(_bd,(int(_x)-(_w+12)//2,_y-6))
            _la=int((255 if _sel else 112)*_anin)
            _blit_a(screen,_img,(int(_x-_w/2),_y),_la)
            _card_rects[i]=pygame.Rect(int(_x-_w/2),_y,_w,_h)
        # 底部信息栏：左=横排艺术字纪元名，右=说明 / 年代 / 预演成本 / 确认提示
        e=eras[sel]; _col=ERA_COL.get(e["key"],GOLD)
        _sx2=_ease_out(min(1.0,sel_age/14.0))
        _bw=int(SW*0.86); _bh=int(SH*0.245)
        _bx=(SW-_bw)//2; _by=SH-_bh-int(SH*0.045)+int((1.0-_sx2)*18)
        _pc=pygame.Surface((_bw,_bh),pygame.SRCALPHA)
        _rounded(_pc,(0,0,_bw,_bh),PANEL,radius=16,outline=EDGE,ow=2,alpha=232)
        pygame.draw.rect(_pc,_col,(0,0,_bw,4))
        _era_art=_era_title_img(e["key"])
        if _era_art is not None:
            # 等比缩放装进左栏内容框（以高度为先）：短名不再被放大裁切，
            # 任何纪元的大字都完整落在面板内（用户口径 2026-11-27）
            _boxw=int(_bw*0.40); _boxh=_bh-int(24*_s)
            _sc=min(_boxw/_era_art.get_width(),_boxh/_era_art.get_height())
            _aw=max(1,int(_era_art.get_width()*_sc)); _ah=max(1,int(_era_art.get_height()*_sc))
            _art2=pygame.transform.smoothscale(_era_art,(_aw,_ah))
            _pc.blit(_art2,(int(20*_s),int((_bh-_ah)//2)+int(math.sin(tick*0.05)*2)))
        else:
            _t1=fd.render(e["name"],True,GOLD)
            _pc.blit(_t1,(24,int(_bh/2-_t1.get_height()/2)))
        _vx=int(_bw*0.44)
        pygame.draw.line(_pc,(120,140,190),(_vx,int(16*_s)),(_vx,_bh-int(16*_s)),1)
        _rx0=_vx+int(20*_s)
        _rwd=_bw-_rx0-int(20*_s)
        _yy=int(14*_s)
        _dl=_wrap_text(e["desc"],_rwd,fm)
        for _ln in _dl:
            _pc.blit(fm.render(_ln,True,TEXT),(_rx0,_yy)); _yy+=int(22*_s)
        _yy+=int(6*_s)
        _ya_txt=("距今 %.0f 亿年前"%(e["alpha_years_ago"]/10000.0)) if e["alpha_years_ago"]>=10000 \
            else (("距今 %d 万年前"%e["alpha_years_ago"]) if e["alpha_years_ago"]>0 else "阿尔法纪 · 当下")
        _pc.blit(fm.render(_ya_txt+" · 预演成本 %d tick"%e["start_tick"],True,DIM),(_rx0,_yy))
        _pc.blit(fm.render("按 Enter 进入该纪元 · 点击卡片选择 / 再点确认",True,GOLD),(_rx0,_yy+int(26*_s)))
        _blit_a(screen,_pc,(_bx,_by),int(255*_sx2))
        # 底部操作条
        _hb=fh.render("← → 选择纪元  ·  Enter 确认  ·  ESC 跳过（默认当下）",True,HINT)
        _blit_a(screen,_hb,(int(SW*0.055),SH-int(SH*0.014)),int(230*_ease_out((tick-12)/24.0)))
        pygame.draw.rect(screen,EDGE,(2,2,SW-4,SH-4),width=2,border_radius=16)
        # 进入转场：选中节点扩散光环 + 白场淡出
        if leaving:
            leave_t+=1
            _w=min(1.0,leave_t/18.0)
            _cr=_card_rects.get(sel)
            _cx,_cy=(_cr.center if _cr is not None else (int(SW/2),_cy))
            _ring=pygame.Surface((SW,SH),pygame.SRCALPHA)
            pygame.draw.circle(_ring,(224,240,255,int(150*(1.0-_w))),(int(_cx),int(_cy)),
                               int(40+_w*max(SW,SH)*0.75),3)
            screen.blit(_ring,(0,0))
            if _w>0.35:
                _fl=pygame.Surface((SW,SH),pygame.SRCALPHA)
                _fl.fill((255,252,240,int(210*((_w-0.35)/0.65))))
                screen.blit(_fl,(0,0))
        if standalone:
            disp.fill((8,10,16)); disp.blit(screen,(0,0))
        else:                                 # 主窗内：内容铺满整窗（不再居中缩放到 960×640）
            _flip.fill((8,10,16))
            _flip.blit(screen,(0,0))
        pygame.display.flip()
        if snap:
            pygame.image.save(screen,snap); return "alpha"  # 内容层已含圆角透明 alpha；不拆 SDL，后续屏复用会话
        if leaving and leave_t>=20:
            return eras[sel]["key"]           # 转场播完再交棒
        clock.tick(60)

def _ui_title_img(key):
    """界面标题艺术字缓存加载（make_assets.make_ui_titles 产出；缺图返回 None 回退纯金字）。"""
    if key not in _UI_TITLE_CACHE:
        _UI_TITLE_CACHE[key]=_load_asset("ui_title_"+key)
    return _UI_TITLE_CACHE[key]

_UI_TITLE_CACHE={}

def run_birth_reveal(player, screen=None, snap=None, portrait=None):
    """降生抽签揭示（只抽两样）：职阶 + 魔力特性。
    元素亲和不单列——它随职阶或魔力特性同抽同得（用户口径 2026-11-17）；
    魔力特性觉醒率极低（演示层 ≈2%），多数时候显示「未觉醒」。
    screen=None 时自开窗口；传入 screen 则画为游戏窗口上的居中小弹窗
    （用户口径 2026-11-18：抽签揭示不要全屏，与路线选择卡同一视觉语言）。
    snap=路径时只渲染一帧存图后返回（UI 预览用）。
    portrait=玩家立绘 Surface（可选）：传入时弹窗加宽、立绘置左、文本右移；
      不传则行为与原来完全一致（不崩、不画图）。"""
    import pygame, os
    standalone=screen is None
    _disp=None; _wd_hwnd=None; _wd_drag=False; _wd_last=(0,0)
    if standalone:
        pygame.init()
        _disp=pygame.display.set_mode((900,600),pygame.NOFRAME)   # 2026-11-28 卡片化：640×420 → 900×600
        _wd_hwnd=_shape_window_key(_disp); _force_focus(_disp)
        pygame.display.set_caption("降生抽签 — 职阶与魔力特性")
        _flip=_disp
        SW,SH=900,600
    else:
        _flip=screen                       # 主窗显示面
        SW,SH=screen.get_width(),screen.get_height()
    screen=pygame.Surface((SW,SH),pygame.SRCALPHA)   # 内容层
    ft=load_cjk_font(24,True,display=True); fn=load_cjk_font(17,True); fs=load_cjk_font(14)
    sky,tw=_make_sky(7,SW,SH)
    GOLD=(252,212,120); DIM=(210,222,242); TEXT=(242,246,255); HINT=(236,242,252)
    _voc=getattr(player,"vocation",None)
    _tier=getattr(player,"vocation_tier",None)
    _rar=voc.RARITY_NAMES.get(_tier,"普通") if _tier is not None else "普通"
    _stars=voc.RARITY_STARS.get(_tier,"★") if _tier is not None else ""
    _eff="、".join("%s %s"%(_EFF_CN.get(k,k),
                            ("%d%%"%int(v*100)) if k in ("energy_cost","needs_resist") else "+%d%%"%int(v*100))
                   for k,v in sorted((getattr(player,"vocation_effects",{}) or {}).items()))
    _aff=getattr(player,"affinity",None)
    # 立绘：按性别取，缩放到弹窗内（缩放结果缓存，避免每帧重算）
    _pv=None; _pvw=0; _pvh=0
    if portrait is not None:
        try:
            _sw,_sh=portrait.get_width(),portrait.get_height()
            _pvh=max(1,min(int(SH*0.40),_sh)); _pvw=max(1,int(_pvh*_sw/max(1,_sh)))
            _pv=pygame.transform.smoothscale(portrait,(_pvw,_pvh))
        except Exception:
            _pv=None; _pvw=0; _pvh=0
    import random
    _ROLL=56                                  # 滚轮帧数：约 0.9 秒（60fps）
    _roll_names=voc.vocation_names() or ["剑士","法师","骑士","贤者"]
    _roll_base=zlib.crc32(str(getattr(player,"vocation","")).encode("utf-8"))
    seed_roll=zlib.crc32(("%s|%s"%(getattr(player,"vocation",""),getattr(player,"pid","")))
                         .encode("utf-8"))
    _parts=None                               # 星屑（定格那一帧生成一次）
    clock=pygame.time.Clock(); tick=0
    while True:
        tick+=1
        if not standalone and tuple(_flip.get_size())!=(SW,SH):   # 主窗 resize：浮层即时重排
            SW,SH=_flip.get_size()
            screen=pygame.Surface((SW,SH),pygame.SRCALPHA)
            sky,tw=_make_sky(7,SW,SH)
        if snap: tick=200         # 预览：直接落到揭示完成的帧
        for ev in pygame.event.get():
            if ev.type==pygame.QUIT:
                return
            if ev.type==pygame.KEYDOWN:
                if ev.key in (pygame.K_RETURN,pygame.K_SPACE,pygame.K_ESCAPE):
                    return
            if ev.type==pygame.MOUSEBUTTONDOWN and ev.button==1:
                _wd_drag=True; _wd_last=ev.pos        # 本屏无鼠标交互 → 整窗拖动
            elif ev.type==pygame.MOUSEMOTION and _wd_drag:
                _win_drag_move(_wd_hwnd,ev.pos[0]-_wd_last[0],ev.pos[1]-_wd_last[1]); _wd_last=ev.pos
            elif ev.type==pygame.MOUSEBUTTONUP and ev.button==1:
                _wd_drag=False
        _draw_sky(screen,sky,tw,tick)
        # —— 抽签动效（卡片化 2026-11-28）：圆角结果卡 + 艺术字标题 + 滚轮/星屑保留 ——
        _tin=_ease_out(tick/16.0)
        _cw=int(SW*0.88); _ch=int(SH*0.88)          # 铺满窗口（去掉 900×620 上限——大窗不再小块居中）
        _cx0=(SW-_cw)//2; _cy0=(SH-_ch)//2+int((1.0-_tin)*36)
        _s2=min(1.6,max(1.0,SW/900.0))              # 上限 1.6：超宽窗偏移不再失控
        _card=pygame.Surface((_cw,_ch),pygame.SRCALPHA)
        _rounded(_card,(0,0,_cw,_ch),(23,25,42),radius=18,outline=(206,170,104),ow=2,alpha=240)
        pygame.draw.rect(_card,GOLD,(0,0,_cw,4))
        _ua=_ui_title_img("birth")
        if _ua is not None:
            _uh=int(_ch*0.15); _uw=max(1,int(_uh*_ua.get_width()/max(1,_ua.get_height())))   # 高度按卡高定，宽窗不再膨胀撞副标题
            _ua2=pygame.transform.smoothscale(_ua,(_uw,_uh))
            _card.blit(_ua2,((_cw-_uw)//2,int(16*_s2)+int(math.sin(tick*0.05)*2)))
            _t1h=int(16*_s2)+_uh
        else:
            _t1=ft.render("降 生 抽 签",True,GOLD)
            _card.blit(_t1,((_cw-_t1.get_width())//2,int(18*_s2)))
            _t1h=int(18*_s2)+_t1.get_height()
        _t2=fs.render("抽两样：职阶 · 魔力特性（元素亲和随其中同得）",True,DIM)
        _card.blit(_t2,((_cw-_t2.get_width())//2,_t1h+10))   # 动态跟随标题底边，任意窗口不叠字
        _ccx=_cw//2; _ccy=int(_ch*0.52)
        if tick<_ROLL:
            # 滚轮：位移随缓出递减（先快后慢），营造"转盘停下"的手感
            _u=tick/float(_ROLL)
            _step=int(26*(1.0-(1.0-_u)**2.2))
            _nm=_roll_names[(_roll_base+_step)%len(_roll_names)]
            _rl=fn.render(_nm,True,(206,216,240))
            _ry=int(_ch*0.40)
            _card.blit(_rl,(_ccx-_rl.get_width()//2,_ry))
            _rr=int(_ch*0.16)
            _ring=pygame.Surface((_rr*2+8,_rr*2+8),pygame.SRCALPHA)
            _a0=tick*0.35
            pygame.draw.arc(_ring,(255,214,130,220),(4,4,_rr*2,_rr*2),_a0,_a0+2.2,3)
            pygame.draw.arc(_ring,(120,150,210,120),(4,4,_rr*2,_rr*2),0,2*math.pi,1)
            _card.blit(_ring,(_ccx-_rr-4,_ry+_rl.get_height()//2-_rr-4))
            _q=fs.render("抽签中…",True,DIM)
            _card.blit(_q,(_ccx-_q.get_width()//2,_ry+_rl.get_height()+26))
        else:
            _age=tick-_ROLL
            # 定格：星屑迸发（只生成一次，之后按帧推进）
            if _parts is None:
                _parts=[]
                _rnd=random.Random(seed_roll)
                for _i in range(46):
                    _ang=_rnd.random()*2*math.pi; _spd=2.2+_rnd.random()*5.0
                    _parts.append((_ang,_spd,_rnd.random()*0.9+0.6))
            if _age<=30:
                for _ang,_spd,_sp in _parts:
                    _t2v=min(1.0,_age/30.0)
                    _dist=_spd*_age*(1.0-0.35*_t2v)
                    _px=_ccx+math.cos(_ang)*_dist*3.2; _py=_ccy+math.sin(_ang)*_dist*2.0
                    _al=int(220*(1.0-_t2v))
                    if _al>0:
                        _sz=max(1,int(3*(1.0-_t2v*0.6)))
                        _dot=pygame.Surface((_sz*2+2,_sz*2+2),pygame.SRCALPHA)
                        pygame.draw.circle(_dot,(255,236,180,_al),(_sz+1,_sz+1),_sz)
                        _card.blit(_dot,(int(_px)-_sz,int(_py)-_sz))
            # —— 左：立绘（带金框）；右：两张结果子卡（职阶 / 魔力特性）——
            _pa=_ease_out(min(1.0,_age/16.0))
            _ih=int(_ch*0.52); _iw=max(1,int(_ih*_pvw/max(1,_pvh)))
            _lx=int(_cw*0.27)-_iw//2
            _ly=_ccy-_ih//2+int((1.0-_pa)*40)
            if _pv is not None:
                try: _pim=pygame.transform.smoothscale(_pv,(_iw,_ih))
                except Exception: _pim=None
                if _pim is not None:
                    _blit_a(_card,_pim,(_lx,_ly),int(255*_pa))
                    pygame.draw.rect(_card,(198,166,104),(_lx-4,_ly-4,_iw+8,_ih+8),2,border_radius=12)
            _rx=int(_cw*0.46); _ry=int(_ch*0.24)
            _rw=_cw-_rx-int(24*_s2)
            # 子卡一：职阶（稀有度色带 + 名 + 星 + 加成）
            _rh1=int(_ch*0.34)
            _band=voc.RARITY_COLORS.get(_tier,(150,160,190)) if _tier is not None else (150,160,190)
            _rounded(_card,(_rx,_ry,_rw,_rh1),(30,34,54),radius=14,outline=_band,ow=2,alpha=232)
            pygame.draw.rect(_card,_band,(_rx,_ry,_rw,4))
            _yy=_ry+int(_rh1*0.20)         # 内容垂直居中（卡高随窗口放大，勿贴顶堆）
            _card.blit(fs.render("降生结果 · %s"%_rar,True,(150,168,200)),(_rx+int(16*_s2),_yy)); _yy+=int(26*_s2)
            _l1=fn.render("%s  %s"%(_voc or "未抽签",_stars),True,GOLD)
            _card.blit(_l1,(_rx+int(16*_s2),_yy)); _yy+=int(fn.get_linesize()*1.5)
            for _ln in _wrap_text(("加成："+_eff) if _eff else "加成：无",_rw-int(32*_s2),fs):
                _card.blit(fs.render(_ln,True,TEXT),(_rx+int(16*_s2),_yy)); _yy+=int(fs.get_linesize()*1.35)
            # 子卡二：魔力特性
            _ry2=_ry+_rh1+int(14*_s2); _rh2=max(1,_ch-_ry2-int(56*_s2))
            _rounded(_card,(_rx,_ry2,_rw,_rh2),(32,28,50),radius=14,outline=(168,104,242),ow=2,alpha=232)
            pygame.draw.rect(_card,(168,104,242),(_rx,_ry2,_rw,4))
            _yy=_ry2+int(_rh2*0.25)        # 内容垂直居中（同卡一）
            if _aff:
                _card.blit(fn.render("魔力特性：%s"%_aff,True,(200,160,255)),(_rx+int(16*_s2),_yy)); _yy+=int(fn.get_linesize()*1.4)
                for _ln in _wrap_text(getattr(player,"affinity_text",""),_rw-int(32*_s2),fs):
                    _card.blit(fs.render(_ln,True,DIM),(_rx+int(16*_s2),_yy)); _yy+=int(fs.get_linesize()*1.3)
            else:
                _card.blit(fn.render("魔力特性：未觉醒",True,(170,176,196)),(_rx+int(16*_s2),_yy)); _yy+=int(fn.get_linesize()*1.4)
                _card.blit(fs.render("十分之一者才有 —— 本次你不在其中",True,DIM),(_rx+int(16*_s2),_yy))
        _th=fs.render("Enter / ESC 继续",True,HINT)
        _card.blit(_th,((_cw-_th.get_width())//2,_ch-int(30*_s2)))
        screen.blit(_card,(_cx0,_cy0))
        _flip.blit(screen,(0,0))
        pygame.display.flip()
        if snap:
            pygame.image.save(screen,snap)
            return
        clock.tick(60)

def run_gender_selection(seed=0, screen=None, snap=None, portraits=None):
    """开局性别选择（男 / 女，各带立绘预览）——与路线选择卡同一视觉语言。
    返回 "male" / "female"；ESC 或取消回落默认 "male"（不得让玩家卡在选择界面）。
    portraits={"male":Surface,"female":Surface} 可选，缺失则该项只显示文字标签。
    screen=None 时自开窗口；传入 screen 则画为游戏窗口上的浮层（不夺显示）。
    snap=路径时只渲染一帧存图后返回（UI 预览用）。"""
    import pygame, os
    standalone=screen is None
    _disp=None; _wd_hwnd=None; _wd_drag=False; _wd_last=(0,0)
    if standalone:
        pygame.init()
        _disp=pygame.display.set_mode((900,600),pygame.NOFRAME)
        _wd_hwnd=_shape_window_key(_disp); _force_focus(_disp)
        pygame.display.set_caption("选择性别 — 男 / 女")
        _flip=_disp
        SW,SH=900,600
    else:
        _flip=screen                       # 主窗显示面
        SW,SH=screen.get_width(),screen.get_height()
    screen=pygame.Surface((SW,SH),pygame.SRCALPHA)   # 内容层
    ft=load_cjk_font(22,display=True); fn=load_cjk_font(20,display=True)
    fs=load_cjk_font(15); fh=load_cjk_font(14)
    sky,tw=_make_sky(seed+3,SW,SH)
    GOLD=(252,212,120); DIM=(210,222,242); TEXT=(242,246,255); HINT=(236,242,252)
    opts=[("male","男","男性立绘 · 沉稳坚毅"),("female","女","女性立绘 · 灵动机敏")]
    sel=0; clock=pygame.time.Clock(); tick=0
    leaving=False; leave_t=0
    _gsel_sc=[1.0,1.0]                 # 选中卡放大动画：逐帧向目标档缓动（选中1.14/未选0.95）
    _hit_rects=[]                      # 两张卡的点击热区（首帧绘制前即为空表，鼠标事件安全）
    while True:
        tick+=1
        if not standalone and tuple(_flip.get_size())!=(SW,SH):   # 主窗 resize：浮层即时重排
            SW,SH=_flip.get_size()
            screen=pygame.Surface((SW,SH),pygame.SRCALPHA)
            sky,tw=_make_sky(seed+3,SW,SH)
        if snap: tick=60                              # 预览：落到入场动画结束后的稳态帧
        for ev in pygame.event.get():
            if ev.type==pygame.QUIT:
                return "male"
            if ev.type==pygame.KEYDOWN:
                if ev.key==pygame.K_ESCAPE:
                    return "male"
                if ev.key in (pygame.K_UP,pygame.K_w,pygame.K_LEFT,pygame.K_a): sel=0
                elif ev.key in (pygame.K_DOWN,pygame.K_s,pygame.K_RIGHT,pygame.K_d): sel=1
                elif ev.key in (pygame.K_RETURN,pygame.K_SPACE):
                    leaving=True                      # 先播确认转场，再返回
            if ev.type==pygame.MOUSEBUTTONDOWN and ev.button==1:
                for i in (0,1):
                    if _hit_rects and i<len(_hit_rects) and _hit_rects[i].collidepoint(ev.pos):
                        sel=i; leaving=True
                if not leaving:
                    _wd_drag=True; _wd_last=ev.pos        # 点在卡外 → 拖动异形窗
            elif ev.type==pygame.MOUSEMOTION and _wd_drag:
                _win_drag_move(_wd_hwnd,ev.pos[0]-_wd_last[0],ev.pos[1]-_wd_last[1]); _wd_last=ev.pos
            elif ev.type==pygame.MOUSEBUTTONUP and ev.button==1:
                _wd_drag=False
        _draw_sky(screen,sky,tw,tick)
        # —— 全屏沉浸：大标题 + 两张大立绘卡（错峰入场 / 选中放大 / 确认转场）——
        _tin=_ease_out(tick/20.0)
        _t1=ft.render("选择性别",True,GOLD)
        _blit_a(screen,_t1,((SW-_t1.get_width())//2,int(SH*0.075)-int((1.0-_tin)*26)),int(255*_tin))
        _t2=fs.render("你的角色形象将贯穿整个世界",True,DIM)
        _blit_a(screen,_t2,((SW-_t2.get_width())//2,int(SH*0.075)+_t1.get_height()+12),
                int(220*_ease_out((tick-6)/20.0)))
        _hit_rects=[]
        # 一左一右各占半屏：卡宽 46%×2 + 中缝 2% + 边距 3%×2；高度 70% 铺满主体区
        _cw=int(SW*0.46); _ch=int(SH*0.70)
        _gap=int(SW*0.02); _ix0=(SW-_cw*2-_gap)//2; _iy=int(SH*0.18)
        for i,(_k,name,desc) in enumerate(opts):
            _is=(i==sel)
            _ain=_ease_back(min(1.0,(tick-i*6)/22.0))        # 两卡错峰回弹
            _dy=int((1.0-_ain)*70)
            _tgt=1.05 if _is else 0.97         # 选中放大 + 未选中缩小（半屏大卡：幅度收敛防越界）
            _gsel_sc[i]+=(_tgt-_gsel_sc[i])*0.18
            _sc=_gsel_sc[i]+(0.006*math.sin(tick*0.08) if _is else 0.0)   # 选中后呼吸脉动
            _cwi=int(_cw*_sc); _chi=int(_ch*_sc)
            _ix=_ix0+i*(_cw+_gap)-(_cwi-_cw)//2
            _iyy=_iy+_dy-(_chi-_ch)//2
            if _is:
                _p=0.5+0.5*math.sin(tick*0.08)
                _gs=pygame.Surface((SW,SH),pygame.SRCALPHA)
                pygame.draw.rect(_gs,(255,212,120,int(22+28*_p)),(_ix-7,_iyy-7,_cwi+14,_chi+14),border_radius=22)
                screen.blit(_gs,(0,0))
            _card=pygame.Surface((_cwi,_chi),pygame.SRCALPHA)
            _rounded(_card,(0,0,_cwi,_chi),(22,26,44),radius=14,
                     outline=GOLD if _is else (96,106,140),ow=3 if _is else 1,alpha=246)
            _pv=None
            if portraits:
                try: _pv=portraits.get(_k)
                except Exception: _pv=None
            if _pv is not None:
                _phh=_chi-76; _phw=max(1,int(_phh*_pv.get_width()/max(1,_pv.get_height())))
                if _phw>_cwi-24:
                    _phw=_cwi-24; _phh=max(1,int(_phw*_pv.get_height()/max(1,_pv.get_width())))
                try: _im=pygame.transform.smoothscale(_pv,(_phw,_phh))
                except Exception: _im=None
                if _im is not None:
                    _card.blit(_im,((_cwi-_phw)//2,12))
            _nl=fn.render(name,True,GOLD if _is else TEXT)
            _card.blit(_nl,((_cwi-_nl.get_width())//2,_chi-66))
            _dl=fs.render(desc,True,DIM if _is else (140,150,175))
            _card.blit(_dl,((_cwi-_dl.get_width())//2,_chi-32))
            _blit_a(screen,_card,(_ix,_iyy),int(255*min(1.0,max(0.0,(tick-i*6)/18.0))))
            _hit_rects.append(pygame.Rect(_ix,_iyy,_cwi,_chi))
        _th=fh.render("← → 选择 · Enter 确认 · ESC 默认男 · 也可点击卡片",True,HINT)
        _blit_a(screen,_th,((SW-_th.get_width())//2,int(SH*0.92)),int(210*_ease_out((tick-10)/20.0)))
        if leaving:                                          # 确认转场：对侧淡出 + 白场收束
            leave_t+=1
            _w=min(1.0,leave_t/14.0)
            _fl=pygame.Surface((SW,SH),pygame.SRCALPHA)
            _fl.fill((255,250,238,int(150*max(0.0,_w-0.3)/0.7)))
            screen.blit(_fl,(0,0))
        _flip.blit(screen,(0,0))
        pygame.display.flip()
        if snap:
            pygame.image.save(screen,snap)
            return "male"
        if leaving and leave_t>=14:
            return opts[sel][0]
        clock.tick(60)

def run_route_selection(seed=0, screen=None, snap=None):
    """修炼路线选择（深空版，与纪元星图同一视觉语言）：
    法师=魔核起步 +10；剑士=体能起步 +10 与步履轻快——仅起手侧重，
    三线（魔核/魔力环/体能）开局全开、并行成长（用户口径 2026-11-18）。
    screen=None 时自开窗口；传入 screen 则画为游戏窗口上的全屏浮层（不夺显示）。
    snap=路径时只渲染一帧存图后返回（UI 预览用）。"""
    import pygame, os
    standalone=screen is None
    _disp=None; _wd_hwnd=None; _wd_drag=False; _wd_last=(0,0)
    if standalone:
        pygame.init()
        _disp=pygame.display.set_mode((900,600),pygame.NOFRAME)
        _wd_hwnd=_shape_window_key(_disp); _force_focus(_disp)
        pygame.display.set_caption("选择修炼路线 — 法师 / 剑士")
        _flip=_disp
        SW,SH=900,600
    else:
        _flip=screen                       # 主窗显示面
        SW,SH=screen.get_width(),screen.get_height()
    screen=pygame.Surface((SW,SH),pygame.SRCALPHA)   # 内容层
    def _lf(sz,b=False):
        for p in CJK_FONT_FILES:
            if os.path.exists(p):
                try:
                    f=pygame.font.Font(p,sz)
                    if b: f.set_bold(True)
                    return f
                except Exception: pass
        try: return pygame.font.SysFont("microsoftyahei,simhei,arial",sz,bold=b)
        except Exception: return pygame.font.Font(None,sz+2)
    ft=load_cjk_font(24,display=True); fn=load_cjk_font(17,display=True); fm=load_cjk_font(13)
    fs=load_cjk_font(13); fh=load_cjk_font(14)
    sky,tw=_make_sky(seed+1,SW,SH)
    GOLD=(252,212,120); DIM=(210,222,242); TEXT=(242,246,255); HINT=(236,242,252)
    routes=[("magic","法师","冥想法 · 蕴养魔核","魔核+10 · 魔力池回复+25%",
             "三线开局全开（魔核/魔力环/体能）· 仅起手侧重魔核"),
            ("sword","剑士","呼吸法 · 蕴养心脏","体能+10 · 移速+5%",
             "三线开局全开（魔核/魔力环/体能）· 仅起手侧重体能")]
    sel=0; clock=pygame.time.Clock(); tick=0
    leaving=False; leave_t=0
    _card_rects=[pygame.Rect(0,0,0,0),pygame.Rect(0,0,0,0)]   # 路线卡热区（绘制时刷新；补鼠标点击选卡）
    while True:
        tick+=1
        if not standalone and tuple(_flip.get_size())!=(SW,SH):   # 主窗 resize：浮层即时重排
            SW,SH=_flip.get_size()
            screen=pygame.Surface((SW,SH),pygame.SRCALPHA)
            sky,tw=_make_sky(seed+1,SW,SH)
        if snap: tick=60                              # 预览：落到入场动画结束后的稳态帧
        for ev in pygame.event.get():
            if ev.type==pygame.QUIT:
                return "magic"
            if ev.type==pygame.KEYDOWN:
                if ev.key==pygame.K_ESCAPE:
                    return "magic"
                if ev.key in (pygame.K_UP,pygame.K_w,pygame.K_LEFT,pygame.K_a): sel=0
                elif ev.key in (pygame.K_DOWN,pygame.K_s,pygame.K_RIGHT,pygame.K_d): sel=1
                elif ev.key in (pygame.K_RETURN,pygame.K_SPACE):
                    leaving=True
            if ev.type==pygame.MOUSEBUTTONDOWN and ev.button==1:
                _hit2=False
                for _ci,_cr in enumerate(_card_rects):   # 点击卡片：点未选中卡=选中，点已选中卡=确认
                    if _cr.width>0 and _cr.collidepoint(ev.pos):
                        if sel!=_ci: sel=_ci
                        else: leaving=True
                        _hit2=True; break
                if not _hit2:
                    _wd_drag=True; _wd_last=ev.pos        # 未命中卡片 → 整窗拖动
            elif ev.type==pygame.MOUSEMOTION and _wd_drag:
                _win_drag_move(_wd_hwnd,ev.pos[0]-_wd_last[0],ev.pos[1]-_wd_last[1]); _wd_last=ev.pos
            elif ev.type==pygame.MOUSEBUTTONUP and ev.button==1:
                _wd_drag=False
        _draw_sky(screen,sky,tw,tick)
        # —— 全屏沉浸：两条满幅路线横幅（左右错峰滑入 + 流光粒子 + 选中呼吸）——
        _tin=_ease_out(tick/20.0)
        _ua=_ui_title_img("route")
        if _ua is not None:
            _uw=int(SW*0.28); _uh=max(1,int(_ua.get_height()*_uw/_ua.get_width()))
            _ua2=pygame.transform.smoothscale(_ua,(_uw,_uh))
            _blit_a(screen,_ua2,((SW-_uw)//2,int(SH*0.075)-int((1.0-_tin)*26)-int(_uh/3)),int(255*_tin))
            _t1h=_uh
        else:
            _t1=ft.render("选择修炼路线",True,GOLD)
            _blit_a(screen,_t1,((SW-_t1.get_width())//2,int(SH*0.075)-int((1.0-_tin)*26)),int(255*_tin))
            _t1h=_t1.get_height()
        _t2=fm.render("法师=魔核起步 +10；剑士=体能起步 +10 与步履轻快——三线开局全开、并行成长",True,DIM)
        _blit_a(screen,_t2,((SW-_t2.get_width())//2,int(SH*0.075)+_t1h+12),int(220*_tin))
        _ry=int(SH*0.30); _rh=int(SH*0.21)
        _flow={"magic":(120,180,255),"sword":(255,150,110)}
        for i,(_k,name,l1,l2,l3) in enumerate(routes):
            _sel=(i==sel)
            _iy=_ry+i*int(_rh*1.30)
            _ix=int(SW*0.14); _iw=int(SW*0.72)
            _ain=_ease_out(min(1.0,(tick-i*7)/22.0))
            _off=int((1.0-_ain)*SW*0.10)                    # 左/右两侧错峰滑入
            _bx=_ix+(_off if i==0 else -_off)
            _ca=int(255*_ain)
            # 选中呼吸外光
            if _sel:
                _p=0.5+0.5*math.sin(tick*0.08)
                _gs=pygame.Surface((SW,SH),pygame.SRCALPHA)
                pygame.draw.rect(_gs,(255,212,120,int(16+24*_p)),(_bx-8,_iy-8,_iw+16,_rh+16),border_radius=18)
                screen.blit(_gs,(0,0))
            _card=pygame.Surface((_iw,_rh),pygame.SRCALPHA)
            _rounded(_card,(0,0,_iw,_rh),(22,28,54),radius=16,
                     outline=GOLD if _sel else (96,106,140),ow=3 if _sel else 1,alpha=246)
            # 流光粒子：沿横幅横向流动的能量点（法师=蓝向上，剑士=赤向右）
            _col=_flow.get(_k,(200,200,220))
            for _pi in range(14):
                _u=((tick*0.9)/max(1.0,_rh)+_pi*0.071)%1.0
                _px=int(_iw*(0.06+0.88*((_pi*0.37+tick*0.006)%1.0)))
                _py=int(_rh*_u) if _k=="magic" else int(_rh*(_pi%7)/7.0+_rh*0.06)
                _al=int(60+90*(0.5+0.5*math.sin(tick*0.1+_pi)))
                pygame.draw.circle(_card,(_col[0],_col[1],_col[2],_al),(_px,_py),2 if _sel else 1)
            _card.blit(fn.render(name,True,GOLD if _sel else TEXT),(int(_iw*0.04),int(_rh*0.10)))
            _card.blit(fs.render("%s ｜ %s"%(l1,l2),True,TEXT),(int(_iw*0.04),int(_rh*0.46)))
            _card.blit(fs.render(l3,True,DIM),(int(_iw*0.04),int(_rh*0.70)))
            if _sel:
                _bar=pygame.Surface((6,_rh-20),pygame.SRCALPHA)
                _bar.fill((GOLD[0],GOLD[1],GOLD[2],180))
                _card.blit(_bar,(int(_iw*0.012),10))
            _blit_a(screen,_card,(_bx,_iy),_ca)
            _card_rects[i]=pygame.Rect(_bx,_iy,_iw,_rh)   # 刷新热区（入场动画结束后位置稳定）
        _th=fh.render("← → 选择 · Enter 确认 · ESC 默认法师 · 也可点击卡片",True,HINT)
        _blit_a(screen,_th,((SW-_th.get_width())//2,int(SH*0.92)),int(210*_ease_out((tick-10)/20.0)))
        if leaving:
            leave_t+=1
            _w=min(1.0,leave_t/14.0)
            _fl=pygame.Surface((SW,SH),pygame.SRCALPHA)
            _fl.fill((255,250,238,int(150*max(0.0,_w-0.3)/0.7)))
            screen.blit(_fl,(0,0))
        _flip.blit(screen,(0,0))
        pygame.display.flip()
        if snap:
            pygame.image.save(screen,snap)
            return routes[sel][0]
        if leaving and leave_t>=14:
            return routes[sel][0]
        clock.tick(60)

def _wrap_text(txt,wpx,font):
    """按像素宽硬折行（路线卡片描述用，无标点断句依赖）。"""
    out=[]; cur=""
    for ch in txt:
        if font.size(cur+ch)[0]>wpx and cur: out.append(cur); cur=ch
        else: cur+=ch
    if cur: out.append(cur)
    return out

def render_ui_previews(outdir="ui_preview", seed=0):
    """生成开局四屏预览图（纪元星图 / 性别选择 / 抽签揭示 / 路线选择），供 UI 走查。"""
    import os as _os
    _os.makedirs(outdir,exist_ok=True)
    os.environ.setdefault("SDL_VIDEODRIVER","dummy")
    run_era_selection(seed=seed, snap=_os.path.join(outdir,"ui_era.png"))
    _w=NohnWorld(WorldConfig(world_size=24,initial_agents=4,initial_resources=6,
                             initial_buildings=1,seed=seed))
    _p=_w.add_player(route=None)
    _prts={}
    for _g in ("male","female"):
        _im=_player_portrait(_g)
        if _im is not None: _prts[_g]=_im
    run_gender_selection(seed=seed, snap=_os.path.join(outdir,"ui_gender.png"), portraits=_prts)
    run_birth_reveal(_p, snap=_os.path.join(outdir,"ui_birth.png"),
                     portrait=_player_portrait("male"))
    run_route_selection(seed=seed, snap=_os.path.join(outdir,"ui_route.png"))
    print("UI 预览已生成：%s"%_os.path.abspath(outdir))

def run_gui(tps=1, max_ticks=None, seed=0, screenshot=None, start_tick=0, config=None,
            auto_story=False, fullscreen=False, route=None, auto_birth=False, map_shot=None,
            era=None):
    global WW,WH,MAP_W,MAP_H,PANEL_W,STATS_H    # 布局随窗口尺寸重算（HUD 读的是这几个）
    import pygame
    from collections import deque
    pygame.init()
    # 窗口自适应 + 全屏 + 缩放相机：世界按 1:1 画进 WMAP_W×WMAP_H 画布，
    # 窗口按 zoom 缩放显示其中一块（滚轮缩放 / 拖拽平移），面板与状态条贴窗口边缘且宽度分档自适应。
    settings=load_settings()       # GUI 设置持久化：只影响渲染/交互层，不进 state_hash
    _view=viewport.Display("Second Reality v2.0 - Anime World (seed=%d)"%seed,
                           fullscreen=fullscreen)
    screen=_view.screen
    world_surf=pygame.Surface((WMAP_W,WMAP_H))
    WW,WH=_view.size
    global UI_FONT_SCALE
    UI_FONT_SCALE=max(1.2,min(2.0,WW/1600.0))   # 窗口越宽字越大（高分屏 4K 到 2.0 上限）
    zoom_auto=True
    cam_x=0.0; cam_y=0.0
    cam_free=False                            # 自由镜头（M）：True 时解除相机软跟随
    _btn_rects={}                          # 玩家卡按钮的面板局部矩形（绘制时刷新）：action→(x,y,w,h)
    _screen_btns={}                        # 屏幕坐标按钮（星标等，绘制时刷新）：点击用屏幕坐标判定
    _floating_rects=[]                     # 悬浮 HUD 矩形（每帧刷新）：点击/拖拽不落到地图
    panel_surf=None; panel_scroll=0; panel_content_h=0   # 右侧面板离屏画布 + 滚动
    import os
    def _load_font(size,bold=False):
        for p in CJK_FONT_FILES:
            if os.path.exists(p):
                try:
                    f=pygame.font.Font(p,size)
                    if bold: f.set_bold(True)
                    return f
                except Exception: pass
        try: return pygame.font.SysFont("microsoftyahei,simhei,notosanscjk,arial",size,bold=bold)
        except Exception: return pygame.font.Font(None,size+2)
    font=_load_font(15); font_b=_load_font(16,True); font_s=_load_font(12)   # 用户口径 2026-11-22：HUD 字号加大
    font_t=_load_font(20,True)
    _font_cache={}                     # 缩放补偿用的动态字号缓存（避免每帧重载字体）
    def _font_at(size,bold=False):
        key=(int(size),bool(bold)); f=_font_cache.get(key)
        if f is None:
            f=_load_font(int(size),bold); _font_cache[key]=f
        return f
    clock=pygame.time.Clock()

    def _compact_legend_h():
        """紧凑流式图例的实际高度（按字体宽度模拟换行）。"""
        rh=font_s.get_linesize()+2
        x=10; rows=1
        for gname,items,_shape in _legend_groups():
            gw=font_b.size(gname)[0]+10
            if x+gw>WW-16: x=10; rows+=1
            x+=gw
            for lab,_col in items:
                iw=14+font_s.size(lab)[0]+12
                if x+iw>WW-16: x=10; rows+=1
                x+=iw
            x+=8
        return rows*rh

    def _legend_rows(w):
        """紧凑流式图例在给定宽度下的行数（与 draw_legend 紧凑分支同口径）。"""
        rh=font_s.get_linesize()+2
        x=10; rows=1
        for gname,items,_shape in _legend_groups():
            gw=font_b.size(gname)[0]+10
            if x+gw>w: x=10; rows+=1
            x+=gw
            for lab,_col in items:
                iw=14+font_s.size(lab)[0]+12
                if x+iw>w: x=10; rows+=1
                x+=iw
            x+=8
        return rows

    def _apply_layout():
        """地图铺满整窗，HUD 全部改为悬浮卡片（原神式）——不再有右侧/底部的死黑大边。"""
        global PANEL_W,STATS_H,MAP_W,MAP_H
        PANEL_W,STATS_H=_layout_sizes(WW,WH)
        MAP_W=max(240,WW); MAP_H=max(180,WH)

    _apply_layout()
    # zoom=1 为 1:1 像素；默认自适应把整岛铺进视口（小窗口看全图，大窗口不放大糊像素）
    def _fit_zoom():
        return max(0.15,min(1.0,MAP_W/float(WMAP_W),MAP_H/float(WMAP_H)))
    zoom=1.0; zoom_auto=False   # 默认 1:1 像素（清晰优先，相机跟随玩家）；0 键可切全图概览
    config=config or WorldConfig(world_size=WORLD_SIZE,initial_agents=30,initial_resources=350,initial_buildings=8,seed=seed,ticks_per_year=GUI_TPY)
    import goal_system as goal_mod
    import factions as story_mod
    if start_tick==0 and era is None and not auto_birth and screenshot is None and map_shot is None:
        era=run_era_selection(seed=seed, screen=screen)   # 纪元星图=主窗内浮层（单窗口，不重建窗）
    if era is not None:
        start_tick=EraCalendar.get_era(era)["start_tick"]
    world=story_mod.StoryWorld(config)   # 目标层+剧情层随 tick 自动步进（M2.6/M2.7）
    if start_tick>0:                     # 纪元开局：快进至纪元 start_tick（纪元=已演化的世界状态）
        print("[era] 纪元预演：快进 %d tick（一次性成本，以已演化世界状态开局）…"%start_tick,flush=True)
        world.demo_ff=True               # 预演冻结生育：人口由世代补齐维持（防指数爆炸挂死）
        _lr=0
        for _ in range(start_tick):
            world.tick()
            if world._tick-_lr>=world.config.ticks_per_year*5:
                _replenish_era_population(world); _lr=world._tick   # 每 5 年世代补齐
            if (_+1)%100==0:
                # 防未响应：预演在主线程同步跑，必须泵事件并把进度画上窗口
                # （否则 Windows 约 5 秒即标记「未响应」，观感=打不开游戏）
                pygame.event.pump()
                screen.fill((16,18,30))
                _r=font_t.render("纪元预演 %d / %d tick …"%(world._tick,start_tick),True,(245,200,90))
                screen.blit(_r,(screen.get_width()//2-_r.get_width()//2,
                                screen.get_height()//2-_r.get_height()//2))
                pygame.display.flip()
            if (_+1)%1000==0:
                print("[era] 预演进度 %d/%d"%(world._tick,start_tick),flush=True)
        world.demo_ff=False
        _rp=_replenish_era_population(world)   # 世代补齐：新迁入一代补至开局规模
        print("[era] 预演完成：tick=%d 存活居民=%d（世代补齐 +%d）"%(
            world._tick,len([a for a in world.agents if a.alive]),_rp),flush=True)
    # 降生流程（用户口径）：纪元 → 抽签（职阶+魔力特性）→ 选修炼路线 → 进入游戏
    if auto_birth:                          # 无人值守（截图/自动化）：跳过抽签屏与路线屏
        player=world.add_player(route=route or "magic")
    else:
        player=world.add_player(route=None)
    player.facing=math.pi/2                  # 初始面朝下（像素小人四向）
    if not auto_birth:
        # 开局顺序：纪元 → 性别选择 → 出生揭示 → 路线选择——全部主窗内浮层
        # （单窗口状态机，业界标准做法 2026-11-22：不再各开 OS 窗，紫边/焦点丢失根除）
        _prts={}
        for _g in ("male","female"):
            _p=_player_portrait(_g)
            if _p is not None: _prts[_g]=_p
        _gsel=run_gender_selection(seed=seed, portraits=_prts, screen=screen)
        player.gender=_gsel if _gsel in ("male","female") else "male"
        run_birth_reveal(player, portrait=_player_portrait(player.gender), screen=screen)
        if route is None: route=run_route_selection(seed=seed, screen=screen)
        if route is None: route="magic"
        player.apply_route(route)
        _force_focus(screen)                 # 保险：主窗终身不重建，焦点天然稳定，此处兜底
    player_walk_phase=0.0
    player_anim_state="idle"           # 玩家动画态：idle/walk/run/happy（run=Shift 长按，happy=正反馈事件）
    player_happy_until=0.0             # happy 持续到的时刻（pygame.time.get_ticks 毫秒）；到期回落 walk/idle
    _atk_anim={"t0":0,"ang":0.0}       # 普攻动作动画：出手时刻+朝向（弧长 260ms；渲染层读，触发层写键）
    drag=None                          # 左键/右键/中键拖拽平移相机（点击另走 _do_click）
    drag_mode="cam"                    # 拖拽模式："cam"=平移相机 / "player"=拖玩家走位
    _drag_target=None                  # 拖玩家时鼠标下的目标格（拖动中实时刷新，松手才生效）
    player_move_target=None            # 走位目标格（松手记录；到达即清空；键盘优先时清空）
    cam_hold=False; cam_hold_pos=(0.0,0.0)   # 拖动驻留：松手后镜头停在原地，玩家一移动才恢复软跟随
    click_fx=[0,0,0]                   # 点击脉冲：[gx,gy,剩余帧]
    _pickups=[]                        # 拾取飞行动画：[{sx,sy,t0,col,label}]（采集物品飞向玩家）
    build_mode=False; build_type="house"
    running=True; paused=False; speed=max(1,int(settings.get("speed",tps) or tps)); selected=None
    _acc=0.0                           # 固定步长积分器：1 真实秒 = 1 sim tick（speed 倍速）
    _prev_pos={}                       # sim tick 前位置快照（渲染插值用）
    render_frac=0.0                    # 当前 tick 内插值进度 0..1
    help_dialog=False; help_tab="keys"                 # 按键/设置弹窗（H/F1 或右上按钮）
    ctx_menu=None; ctx_sel=0                           # 上下文交互菜单（E 键）
    death_note=None                                    # 玩家死亡原因（非 None → 结算遮罩；Esc=旁观模式）
    _life_warned=False                                 # 寿命透支首告警（信息栏只提示一次）
    _quest={"idx":0,"cnt":0}                           # 主线任务链进度（QUEST_CHAIN；F5 重开复位）
    rebind_action=None; settings_scroll=0              # 键位重绑定捕获 / 设置列表滚动
    _ui_rects=[]                                       # 本帧弹窗可点项（draw 时重建）
    goals_open=False                   # 任务列表大弹窗（J/TAB 开关；左上角通知栏已废除 2026-11-29）
    show_heat=bool(settings.get("heat",True))
    show_graph=bool(settings.get("graph",True))
    show_eventfx=bool(settings.get("eventfx",True))
    show_daynight=bool(settings.get("daynight",True))
    show_helpbar=bool(settings.get("helpbar",True))
    panel_open=bool(settings.get("panel_open",False))   # 角色屏开关（星标 / K 键）
    char_tab="attr"                                    # 角色屏分页：attr=属性 / bag=背包（未激活）
    _char_btns={}                                      # 角色屏屏幕坐标按钮（每帧重建；星标清理不影响它）
    load_generated_assets()                        # 生成资产就位则纹理化，缺项回退程序化
    _load_player_anim()                            # 玩家 3D 精灵帧（缺帧回退旧渲染路径）
    sea_surf=build_sea(seed)
    props=terrain_props(seed,world.buildings)          # 林木/岩石/花丛（只画，不参与仿真）
    ground_surf=build_ground(seed,world.buildings)     # 地形 + 广场 + 道路（以初始建筑为准）
    overlay=pygame.Surface((WMAP_W,WMAP_H),pygame.SRCALPHA)
    warn_surf=font_b.render("!",True,(255,255,255))
    fx=[]; feed=deque(maxlen=8)
    hist={"pop":deque(maxlen=240),"gini":deque(maxlen=240),
          "need":deque(maxlen=240),"money":deque(maxlen=240)}
    last_wb=world._wb

    def spawn_fx(gx,gy,txt,col,ttl=90):   # ttl 按渲染帧计：60fps 下约 1.5s
        cx,cy=tile_center(gx,gy)
        fx.append({"x":cx,"y":cy,"t":txt,"c":col,"ttl":ttl,"age":0})
        if len(fx)>70: del fx[0]

    def note_events(evts):
        nonlocal last_wb,death_note
        for e in evts:
            v=e.etype.value
            if v=="world":
                feed.append("t%-5d ◆ 世界事件 %s：%s（%s）"%(
                    e.tick,e.data.get("name",""),e.data.get("desc",""),
                    "开始" if e.data.get("phase")=="start" else "结束"))
            if v=="death" and e.actor==player.pid:
                death_note=e.data.get("cause","hp_overdraw")   # 玩家死亡：结算画面由主循环接管
            if v in EVENT_LABEL:
                feed.append("t%-5d %-4s %s%s"%(e.tick,EVENT_LABEL[v],e.actor,("->"+e.target) if e.target else ""))
            if v in ("marriage","death","trade","violation") and show_eventfx:
                a=world.find_agent(e.actor)
                if a:
                    txt={"marriage":"+","death":"x","trade":"$","violation":"!"}[v]
                    spawn_fx(a.pos.x,a.pos.y,txt,EVENT_COLOR.get(v,(200,200,200)))
        if world._wb>last_wb:
            for a in world.agents[-(world._wb-last_wb):]:
                if show_eventfx: spawn_fx(a.pos.x,a.pos.y,"*",EVENT_COLOR["birth"],120)
                feed.append("t%-5d %-4s %s (gen%d)"%(world._tick,EVENT_LABEL["birth"],a.aid,a.generation))
            last_wb=world._wb

    def draw_heat_glow(visible):
        """财富热力 → 角色脚下的暖光晕（动漫风格化）；visible(x,y) 做可视区剔除。"""
        if not show_heat: return
        denom=math.log1p(1200.0)
        for a in world.agents:
            if not a.alive: continue
            n=math.log1p(max(0.0,a.wealth))/denom
            if n<=0.02: continue
            gxp,gyp=grid_ground(a.pos.x,a.pos.y)
            if not visible(gxp,gyp): continue
            col=(255,196,110) if n<0.5 else (255,150,70)
            for rr,al in ((13,22),(9,36),(6,54)):
                pygame.draw.circle(overlay,col+(al,),(gxp,gyp-4),rr)

    def draw_world(rect):
        """按可视 rect 局部重绘：zoom=1 时成本≈视口面积，与画布大小解耦；
        zoom<1（全图概览）时 rect 覆盖全幅，退化为整幅重绘。"""
        sx,sy,sw,sh=rect
        def _in(x,y,pad=64):
            return (sx-pad)<=x<=(sx+sw+pad) and (sy-pad)<=y<=(sy+sh+pad)
        def _seg_in(x1,y1,x2,y2,pad=64):
            return not (max(x1,x2)<sx-pad or min(x1,x2)>sx+sw+pad or
                        max(y1,y2)<sy-pad or min(y1,y2)>sy+sh+pad)
        screen.set_clip(rect)
        screen.blit(sea_surf,(sx,sy),rect)
        screen.blit(ground_surf,(sx,sy),rect)
        overlay.set_clip(rect)
        overlay.fill((0,0,0,0),rect)
        # 海面波光：随 tick 漂移的短划高光（只画可视海面，岛内不画）
        for _i in range(64):
            _bx=int(_hash2(_i*13+9,101)*(WMAP_W-40)); _by=int(_hash2(_i*17+5,103)*(WMAP_H-40))
            _wx=(_bx+world._tick*3)%WMAP_W; _wy=(_by+world._tick)%WMAP_H
            if OX-14<=_wx<=OX+ISLAND_W+14 and OY-14<=_wy<=OY+ISLAND_H+14: continue
            if not _in(_wx,_wy): continue
            if (world._tick+int(_hash2(_i,107)*260))%260>140: continue   # 明暗相位错开，闪烁不齐
            _ln=4+int(_hash2(_i,109)*7)
            pygame.draw.line(overlay,(210,236,252,170),(_wx,_wy),(_wx+_ln,_wy),2)
        draw_heat_glow(_in)
        # 关系线（半透明层）；两端都在视口外的连线跳过
        for a in world.agents:
            if not a.alive: continue
            ax,ay=grid_ground(a.pos.x,a.pos.y)
            if a.partner_id:
                p=world.find_agent(a.partner_id)
                if p and p.alive:
                    px,py=grid_ground(p.pos.x,p.pos.y)
                    if _seg_in(ax,ay,px,py):
                        pygame.draw.line(overlay,COLORS["partner"]+(120,),(ax,ay),(px,py),2)
            if show_graph:
                for fid in a.friends:
                    if fid<=a.aid: continue
                    f=world.find_agent(fid)
                    if f and f.alive:
                        fx2,fy2=grid_ground(f.pos.x,f.pos.y)
                        if _seg_in(ax,ay,fx2,fy2):
                            pygame.draw.line(overlay,COLORS["friend"]+(54,),(ax,ay),(fx2,fy2),2)
        # 地面阴影（建筑/资源/角色）
        for b in world.buildings:
            if BLD_SPR.get(b["type"]) is not None: continue   # 生成立绘自带阴影
            gxp,gyp=grid_ground(b["pos"][0],b["pos"][1])
            if not _in(gxp,gyp): continue
            _draw_shadow(overlay,gxp,gyp,30,8)
        for r in world.resources:
            if r["amount"]<=0: continue
            gxp,gyp=grid_ground(r["pos"][0],r["pos"][1])
            if not _in(gxp,gyp): continue
            _draw_shadow(overlay,gxp,gyp,12,4)
        for a in world.agents:
            gxp,gyp=grid_ground(a.pos.x,a.pos.y)
            if not _in(gxp,gyp): continue
            _draw_shadow(overlay,gxp,gyp,22,7)
        # 昼夜/季节色调（只铺可视区）
        if show_daynight:
            ph=(world._tick%240)/240.0
            tint=_lerp_color((15,25,65),(75,50,10),abs(math.sin(ph*math.pi)))
            overlay.fill(tint+(18,),rect)
        screen.blit(overlay,(sx,sy),rect)
        # 拖拽走位指示：玩家 → 目标格（拖拽中用实时格，已松手走位用锁定目标）
        # 画在世界画布上而不是 overlay：overlay 会被昼夜色调 fill 覆盖掉。
        _mt=_drag_target if _drag_target is not None else player_move_target
        if _mt is not None and player is not None:
            _sx=OX+player.fx*CELL+CELL//2; _sy=OY+player.fy*CELL+CELL//2
            _tx,_ty=tile_center(_mt[0],_mt[1])
            if _seg_in(_sx,_sy,_tx,_ty):
                pygame.draw.line(screen,(255,225,120),(_sx,_sy),(_tx,_ty),3)
            pygame.draw.polygon(screen,(255,242,190),
                [(_tx,_ty-TH2),(_tx+TW2,_ty),(_tx,_ty+TH2),(_tx-TW2,_ty)],2)
        # 实体按深度排序（画家算法：近的晚画）；先按可视 rect+64 剔除再排序
        ents=[]
        for p in props:
            if not _in(*tile_center(p["gx"],p["gy"])): continue
            ents.append((p["gx"]+p["gy"],-1,("t",p)))
        for b in world.buildings:
            if not _in(*grid_ground(b["pos"][0],b["pos"][1])): continue
            ents.append((b["pos"][0]+b["pos"][1],0,("b",b)))
        for r in world.resources:
            if r["amount"]<=0: continue
            if not _in(*grid_ground(r["pos"][0],r["pos"][1])): continue
            ents.append((r["pos"][0]+r["pos"][1],1,("r",r)))
        for a in world.agents:
            if not _in(*grid_ground(a.pos.x,a.pos.y)): continue
            ents.append((a.pos.x+a.pos.y,2,("a",a)))
        if world.player:
            if _in(*grid_ground(*_render_xy(world.player))):
                ents.append((world.player.fx+world.player.fy,3,("p",world.player)))
        for c in LORE_NPCS:
            if CHAR_SPR.get(c[0]) is None or not _lore_visible(c[0],world._tick): continue
            if c[0] not in _LORE_ANCHOR:            # 现身瞬间定格锚点（玩家近旁，确定性偏移）
                _px,_py=(int(player.fx),int(player.fy)) if world.player else (30,30)
                _h=zlib.crc32(c[0].encode("utf-8"))
                _LORE_ANCHOR[c[0]]=(max(0,min(WORLD_SIZE-1,_px+(_h//11)%9-4)),
                    max(0,min(WORLD_SIZE-1,_py+(_h//17)%9-4)),world._tick)
            elif _LORE_ANCHOR[c[0]][2]+_lore_cycle_stay(c[0])[1]<world._tick:
                del _LORE_ANCHOR[c[0]]              # 离场清锚点（下次现身重定）
            if c[0] in _LORE_ANCHOR:
                _ax,_ay,_t0=_LORE_ANCHOR[c[0]]
                if not _in(*grid_ground(_ax,_ay)): continue
                ents.append((_ax+_ay,2,("c",(c[0],c[1],_ax,_ay))))
        ents.sort(key=lambda e:(e[0],e[1]))
        # 气泡去重叠：同一屏幕网格内只让一个开口，选中的必开口
        _bub_ok=set(); _bub_seen={}
        for a in sorted(world.agents,key=lambda x:(x.pos.x+x.pos.y,x.aid)):
            if not a.alive: continue
            gxp,_gyp=grid_ground(a.pos.x,a.pos.y)
            if not _in(gxp,_gyp): continue
            k=gxp//56
            if _bub_seen.get(k): continue
            _bub_seen[k]=1; _bub_ok.add(a.aid)
        if selected and selected.alive: _bub_ok.add(selected.aid)
        for _,_,(kind,obj) in ents:
            if kind=="b": draw_building_anim(screen,overlay,obj,world._tick)
            elif kind=="r": draw_resource_anim(screen,overlay,obj)
            elif kind=="t": draw_prop(screen,overlay,obj,world._tick)
            elif kind=="c": draw_lore_npc(screen,obj,world._tick,font_s)
            elif kind=="a": draw_agent_anim(screen,overlay,obj,selected,world._tick,world,warn_surf,font_s,
                    allow_bubble=(obj.aid in _bub_ok),render_xy=_render_xy(obj),tick_f=world._tick+render_frac)
            else:
                gxp,gyp=grid_ground(*_render_xy(obj))
                pygame.draw.ellipse(screen,(0,0,0),(gxp-15,gyp+2,30,9))
                # 无主角：玩家与居民同一渲染路径；职阶配色+势力徽章+元素光环
                pdir=pspr.dir_from_vector(math.cos(player.facing),math.sin(player.facing))
                _peng=getattr(world,"story_engine",None)
                _pfac=getattr(getattr(_peng,"state",None),"faction",None) if _peng else None
                # 朝向镜像：cos(facing)<0 即朝左 → 取预生成镜像帧组（加载时变换，零每帧分配）
                _pflip=math.cos(player.facing)<-0.01
                _pfr=_player_anim_frame(getattr(player,"gender","male"),bool(player_walk_phase),
                                        player_walk_phase,world._tick+render_frac,
                                        state=player_anim_state,flip=_pflip)
                _pspr=None if _pfr is not None else (NPC_SPR.get(agent_skin_key(getattr(player,"aid","player"),player.vocation)) if NPC_SPR else None)
                if _pfr is not None:
                    # 3D 精灵帧路径：底边锚定脚底 + 行走弹跳 + 元素光环（用户口径 2026-11-27）
                    _col2=pspr.ELEMENT_AURA.get(player.element)
                    if _col2:
                        pygame.draw.ellipse(overlay,_col2+(36,),(gxp-17,gyp-4,34,9))
                        pygame.draw.ellipse(overlay,_col2+(58,),(gxp-12,gyp-4,24,7))
                    _pw2,_ph3=_pfr.get_size()
                    _idle=player_anim_state=="idle"
                    _bob2=int(math.sin((world._tick+render_frac)*(0.6 if _idle else 0.35))*1.5)
                    # 普攻动作（260ms）：朝目标突进-回位 + 武器扫击弧光（透明度随进度衰减）
                    _atk_dx=_atk_dy=0
                    _anow=pygame.time.get_ticks()
                    _atk_live=(_atk_anim["t0"] and _anow<_atk_anim["t0"]+260)
                    if _atk_live:
                        _aprog=(_anow-_atk_anim["t0"])/260.0
                        _lunge=int(math.sin(_aprog*math.pi)*12)
                        _atk_dx=int(math.cos(_atk_anim["ang"])*_lunge)
                        _atk_dy=int(math.sin(_atk_anim["ang"])*_lunge*0.6)
                    screen.blit(_pfr,(gxp-_pw2//2+_atk_dx,gyp-_ph3+4-abs(_bob2)+_atk_dy))
                    if _atk_live:
                        # 挥击弧光画在精灵之后（此前被立绘完全遮住，2026-11-29 修复）：
                        # 弧心朝攻击方向偏出身体，扫角随进度推进
                        _aprog=(_anow-_atk_anim["t0"])/260.0
                        _cx2=gxp+int(math.cos(_atk_anim["ang"])*26)
                        _cy2=gyp-30+int(math.sin(_atk_anim["ang"])*16)
                        _a0=_atk_anim["ang"]-1.2+_aprog*1.6
                        pygame.draw.arc(screen,(255,232,170,int(230*(1-_aprog))),
                            pygame.Rect(_cx2-24,_cy2-24,48,48),_a0,_a0+1.0,4)
                elif _pspr is not None:
                    draw_agent_skin(screen,overlay,gxp,gyp,_pspr,world._tick+render_frac,bool(player_walk_phase),player.element)
                else:
                    pspr.draw_chibi(screen,overlay,gxp,gyp,
                        cloth=pspr.vocation_cloth(player.vocation),hair=(110,84,60),
                        direction=pdir,phase=(player_walk_phase+render_frac*0.5)%1.0,state="idle",
                        idle_t=world._tick,hero=False,
                        badge=pspr.faction_badge(_pfac),
                        aura=pspr.ELEMENT_AURA.get(player.element),
                        gear=pspr.vocation_gear(player.vocation))
                if build_mode:
                    pygame.draw.rect(screen,(100,255,100),(gxp-int(round(16*PXS)),gyp-int(round(16*PXS)),
                        int(round(32*PXS)),int(round(32*PXS))),2)
                _bob=int(math.sin(world._tick*0.1)*3)          # 玩家标识：人群里一眼认出
                # 缩放补偿：标记画在世界画布上（随整体缩放），缩得越小越要放大画，
                # 否则玩家标记会在小比例下糊成一团。k=max(1, 1/zoom)，上限 3；再乘 PXS 随瓦片比例缩放。
                _k=max(1.0,min(3.0,1.0/max(zoom,0.2)))*PXS
                # 脚下高亮光环：外圈实线描边 + 内圈淡光晕（半径大于居民可见范围 VISION 格）
                _hr=max(int(round(17*_k)),int(round((VISION*CELL+8)*_k)))
                _gl=_AURA_GLOW_CACHE.get(_hr)
                if _gl is None:
                    _gl=pygame.Surface((_hr*2+16,_hr*2+16),pygame.SRCALPHA)
                    pygame.draw.circle(_gl,(255,206,96,52),(_hr+8,_hr+8),_hr+6)
                    pygame.draw.circle(_gl,(255,236,176,86),(_hr+8,_hr+8),max(2,_hr//3))
                    if len(_AURA_GLOW_CACHE)>24: _AURA_GLOW_CACHE.clear()
                    _AURA_GLOW_CACHE[_hr]=_gl
                screen.blit(_gl,(gxp-_hr-8,gyp+2-_hr-8))
                pygame.draw.circle(screen,(255,238,180),(gxp,gyp+2),_hr,max(1,int(round(2*_k))))
                pygame.draw.circle(screen,PAL["gold"],(gxp,gyp+2),_hr+2,1)
                # 头顶名牌：深色底板 + 金色描边 + "你"（浅色地形上也可读）
                _fnt=_font_at(max(9,int(round(13*_k))),True)
                _tw=_fnt.size("你")[0]; _th=_fnt.get_linesize()
                _pw=_tw+int(round(12*_k)); _phh=_th+int(round(8*_k))
                _pbot=gyp-int(round(70*_k))+_bob      # 70*PXS ≈ 立绘头顶高度（96px 立绘）
                _plate=pygame.Rect(gxp-_pw//2,_pbot-_phh,_pw,_phh)
                _rounded(screen,_plate,(26,22,32),radius=max(3,int(round(6*_k))),
                         outline=(255,214,120),ow=max(1,int(round(2*_k))),alpha=240)
                screen.blit(_fnt.render("你",True,(255,240,180)),
                            (gxp-_tw//2,_pbot-_phh+int(round(4*_k))))
                pygame.draw.polygon(screen,(255,214,120),
                    [(gxp-int(round(5*_k)),_pbot+1),(gxp+int(round(5*_k)),_pbot+1),
                     (gxp,_pbot+int(round(7*_k)))])
                _pline=("就这里吧…" if build_mode else
                        ("做个买卖？" if player.action_mode=="trade" else None))
                if _pline:
                    draw_speech_bubble(screen,font_s,gxp,gyp-int(round(72*PXS)),_pline)   # 玩家意图气泡
        # 目标标记：活跃目标锁定的 NPC 头顶金色浮标（坎公式任务标记；视口剔除）
        if getattr(world,"goal_generator",None):
            for _g in world.goal_generator.active:
                _aid=_g.context.get("npc_aid") or _g.context.get("friend_aid")
                _ma=world.find_agent(_aid) if _aid else None
                if _ma and _ma.alive:
                    _mx,_my=grid_ground(_ma.pos.x,_ma.pos.y)
                    if not _in(_mx,_my): continue
                    _my2=_my-30+int(math.sin(world._tick*0.15+_ma.pos.x)*2)
                    pygame.draw.polygon(screen,(255,210,80),[(_mx,_my2-5),(_mx+4,_my2),(_mx,_my2+4),(_mx-4,_my2)])
                    pygame.draw.polygon(screen,PAL["ink"],[(_mx,_my2-5),(_mx+4,_my2),(_mx,_my2+4),(_mx-4,_my2)],1)
        # 事件浮字（带描边；按 (文本，色) 缓存渲染结果 + 视口剔除）
        for f in fx:
            if not _in(f["x"],f["y"]): continue
            rise=int(f["age"]*0.4)
            _fk=(f["t"],f["c"])
            _ft=_FX_TEXT_CACHE.get(_fk)
            if _ft is None:
                _t1=font_b.render(f["t"],True,PAL["ink"])
                _t2=font_b.render(f["t"],True,f["c"])
                _ft=pygame.Surface((_t1.get_width()+8,_t1.get_height()+8),pygame.SRCALPHA)
                for oxx,oyy in ((3,4),(5,4),(4,3),(4,5)):
                    _ft.blit(_t1,(oxx,oyy))
                _ft.blit(_t2,(4,4))
                if len(_FX_TEXT_CACHE)>96: _FX_TEXT_CACHE.clear()
                _FX_TEXT_CACHE[_fk]=_ft
            screen.blit(_ft,(f["x"]-4,f["y"]-rise-4))
        # 拾取飞行动画：采集的物品沿弧线飞向玩家，抵达弹 "+1"（拾取动作的可见反馈）
        _pnow=world._tick+render_frac
        for pk in _pickups[:]:
            _pp=min(1.0,max(0.0,(_pnow-pk["t0"])/0.45))
            _txp,_typ=grid_ground(player.fx,player.fy)
            _px2=pk["sx"]+(_txp-pk["sx"])*_pp
            _py2=pk["sy"]+(_typ-pk["sy"])*_pp-int(math.sin(_pp*math.pi)*20)
            pygame.draw.circle(screen,pk["col"],(int(_px2),int(_py2)),4)
            pygame.draw.circle(screen,PAL["ink"],(int(_px2),int(_py2)),4,1)
            if _pp>=1.0:
                _pickups.remove(pk)
                spawn_fx(player.fx,player.fy,"+1 %s"%pk["label"],(140,255,160))
        screen.set_clip(None)
        overlay.set_clip(None)
        # 天穹裂变（tick≥800 纪元界）：天穹裂痕辉光叠在地图最上层，纯渲染层
        # 天穹裂痕不上地图（用户口径：属剧情动画素材）——SKY_RIFT 改懒加载（_sky_rift()）

    def draw_need_bar(x,y,val,w=150,h=10,col=None):
        _rounded(screen,(x-1,y-1,w+2,h+2),PAL["ink"],radius=int(h/2)+2)
        _rounded(screen,(x,y,w,h),(44,48,70),radius=int(h/2))
        bc=col if col is not None else (COLORS["need_high"] if val>60 else (COLORS["need_mid"] if val>30 else COLORS["need_low"]))
        bw=int(w*min(1.0,val/100))
        if bw>2:
            _rounded(screen,(x,y,bw,h),bc,radius=int(h/2))
            _rounded(screen,(x,y,bw,int(h*0.42)),_lerp_color(bc,(255,255,255),0.45),radius=int(h/2))

    def draw_chart(x,y,w,h,series):
        _rounded(screen,(x,y,w,h),COLORS["chart_bg"],radius=8,outline=(52,56,82),ow=1)
        for dq,col,lab in series:
            if len(dq)<2: continue
            mx=max(max(dq),1e-9); n=len(dq)
            pts=[(x+3+int((w-6)*i/max(1,n-1)),y+h-3-int((h-8)*min(1.0,v/mx))) for i,v in enumerate(dq)]
            pygame.draw.lines(screen,(20,22,40),False,pts,4)
            pygame.draw.lines(screen,col,False,pts,2)
            if pts:
                pygame.draw.circle(screen,col,pts[-1],3)
                pygame.draw.circle(screen,(255,255,255),pts[-1],3,1)

    def draw_chart_legend(x,y,items):
        for k,(dq,col,lab) in enumerate(items):
            pygame.draw.circle(screen,col,(x+5+k*92,y+4),3)
            screen.blit(font_s.render("%s %.2f"%(lab,dq[-1] if dq else 0.0),True,col),(x+12+k*92,y))

    def draw_legend(x0,y0,compact=False,wrapw=None):
        _lh=font_s.get_linesize()      # 行距=真实行高（旧 10px 行距会让中文标签上下叠字）
        if (not compact) and WH-y0>=43+11*_lh+8:
            # 完整三列图例（底栏高度足够时）
            screen.blit(font_b.render("图例",True,(140,190,240)),(x0,y0))
            c1=x0; c2=x0+190; c3=x0+390
            def dot(x,y,col):
                pygame.draw.circle(screen,col,(x+4,y+5),4)
                pygame.draw.circle(screen,PAL["ink"],(x+4,y+5),4,1)
            def head(x,y,t): screen.blit(font_s.render(t,True,(140,175,215)),(x,y))
            y=y0+16; head(c1,y,"agent 状态"); y+=_lh
            for st,lab in STATE_LABELS.items():
                dot(c1,y,COLORS.get("agent_"+st,COLORS["agent_idle"]))
                screen.blit(font_s.render(lab,True,COLORS["text"]),(c1+12,y)); y+=_lh
            y+=3; head(c1,y,"发色=代际"); y+=_lh
            for g in range(4):
                pygame.draw.circle(screen,GEN_COLORS[g],(c1+4,y+5),4)
                screen.blit(font_s.render("gen%d"%g,True,COLORS["text"]),(c1+12,y)); y+=_lh
            y=y0+16; head(c2,y,"资源（小图标）"); y+=_lh
            for rt,lab in RES_LABELS.items():
                pygame.draw.circle(screen,COLORS.get(rt,(128,128,128)),(c2+4,y+5),4)
                pygame.draw.circle(screen,(0,0,0),(c2+4,y+5),4,1)
                screen.blit(font_s.render(lab,True,COLORS["text"]),(c2+12,y)); y+=_lh
            y+=3
            pygame.draw.circle(screen,COLORS["warm"],(c2+4,y+5),4)
            screen.blit(font_s.render("财富热力光圈",True,COLORS["text"]),(c2+12,y))
            y=y0+16; head(c3,y,"建筑"); y+=_lh
            for bt,lab in BLD_LABELS.items():
                pygame.draw.rect(screen,COLORS.get(bt,(128,128,128)),(c3,y+2,8,8),border_radius=2)
                pygame.draw.rect(screen,(0,0,0),(c3,y+2,8,8),1,border_radius=2)
                screen.blit(font_s.render(lab,True,COLORS["text"]),(c3+12,y)); y+=_lh
            y+=3; head(c3,y,"事件标记"); y+=_lh
            for txt,col in [("*",EVENT_COLOR["birth"]),("+",EVENT_COLOR["marriage"]),
                            ("$",EVENT_COLOR["trade"]),("x",EVENT_COLOR["death"]),
                            ("!",(255,90,90))]:
                screen.blit(font_b.render(txt,True,col),(c3,y))
                screen.blit(font_s.render({"*":"出生","+":"结婚","$":"交易","x":"死亡","!":"危机"}[txt],True,COLORS["text"]),(c3+12,y)); y+=_lh
            return
        # 紧凑流式图例（低底栏）：全部条目横排自动换行，一行一项不叠字
        groups=_legend_groups()
        W=(wrapw if wrapw else WW-16)
        x=x0; y=y0; rh=_lh+2
        for gname,items,shape in groups:
            gw=font_b.size(gname)[0]+10
            if x+gw>x0+W: x=x0; y+=rh
            screen.blit(font_b.render(gname,True,(140,175,215)),(x,y)); x+=gw
            for lab,col in items:
                iw=14+font_s.size(lab)[0]+12
                if x+iw>x0+W: x=x0; y+=rh
                if shape=="dot":
                    pygame.draw.circle(screen,col,(x+4,y+6),4)
                    pygame.draw.circle(screen,PAL["ink"],(x+4,y+6),4,1)
                else:
                    pygame.draw.rect(screen,col,(x,y+2,8,8),border_radius=2)
                    pygame.draw.rect(screen,PAL["ink"],(x,y+2,8,8),1,border_radius=2)
                screen.blit(font_s.render(lab,True,COLORS["text"]),(x+12,y))
                x+=iw
            x+=8

    def draw_tooltip():
        wx,wy=pygame.mouse.get_pos()
        if wx>=MAP_W or wy>=MAP_H: return
        mx,my=_s2w(wx,wy)
        g=screen_to_grid(mx,my)
        if not g: return
        gx,gy=g
        _lh=font_s.get_linesize()
        for a in world.agents:
            if a.alive and a.pos.x==gx and a.pos.y==gy:
                lines=["%s (%s) gen%d"%(a.name,a.aid,a.generation),
                       "%s  age %d"%(a.state.value,a.age),
                       "wealth %.0f  energy %.0f"%(a.wealth,a.energy),
                       "mem %d  friends %d"%(a.memory.stats()["total_memories"],len(a.friends))]
                tw=max(font_s.size(t)[0] for t in lines)+18
                th=len(lines)*_lh+16
                tx=max(4,min(wx+12,MAP_W-tw-4)); ty=max(4,min(wy+12,MAP_H-th-4))
                _rounded(screen,(tx,ty,tw,th),(16,18,30),radius=8,outline=(110,120,150),ow=1,alpha=235)
                pygame.draw.rect(screen,(245,200,90),(tx+6,ty+4,2,th-8),border_radius=1)
                for i,t in enumerate(lines):
                    screen.blit(font_s.render(t,True,COLORS["text"]),(tx+14,ty+7+i*_lh))
                return

    def draw_goals_popup():
        """任务列表大弹窗（J/TAB 开关，2026-11-29 用户口径：不再是左上角通知栏）：
        暗场 + 居中大面板，列出涌现目标与剧情线，带剩余时间与人话描述。"""
        gen=world.goal_generator
        if not goals_open or gen is None: return
        _hs=min(1.7,max(1.0,MAP_W/1280.0))
        def _hf(sz,b=False):
            _k=(int(round(sz*_hs)),bool(b)); fo=_font_cache.get(_k)
            if fo is None:
                fo=load_cjk_font(int(round(sz*_hs)),b); _font_cache[_k]=fo
            return fo
        _dim=_dim_surface(MAP_W,MAP_H,(8,10,16,150)); screen.blit(_dim,(0,0))
        # 组装内容行：主线链置顶（用户口径 2026-11-29 长链多步骤任务），其后涌现目标与剧情线
        rows=[]                                            # (文本,颜色)
        if _quest["idx"]<len(QUEST_CHAIN):
            _st=QUEST_CHAIN[_quest["idx"]]
            rows.append(("―― 主线 %d/%d：%s ――"%(_quest["idx"]+1,len(QUEST_CHAIN),_st["title"]),(236,196,120)))
            rows.append(("   %s（进度 %d/%d）"%(_st["desc"],_quest["cnt"],_st["need"]),(226,232,248)))
            rows.append(("",(0,0,0)))
        else:
            rows.append(("―― 主线任务链全部完成 ★ ――",(160,230,170)))
        for g in gen.active[:8]:
            rows.append(("◆ %s"%g.title,(255,238,150)))
            rows.append(("   %s"%(g.describe(),),(226,232,248)))
            _rem=max(0,g.deadline_tick-world._tick)
            rows.append(("     剩余 %d tick（1 游戏小时 = 2 现实小时）"%_rem,(150,168,200)))
        if not rows:
            rows.append(("（此刻风平浪静——目标会从世界中涌现）",(150,168,200)))
        _seng=getattr(world,"story_engine",None)
        if _seng is not None:
            _st=_seng.state
            rows.append(("―― 剧情线 ――",(236,196,120)))
            if _st.faction is None:
                rows.append(("◇ 尚未入线——按 U 选择势力或自由线",(200,214,240)))
            else:
                rows.append(("◇ %s · %s"%(story_mod.faction_display(_st.faction),
                    story_mod.stage_display(_st.faction,_st.stage)),(200,214,240)))
                if _st.quest is not None:
                    rows.append(("   ◆ %s"%_st.quest.title,(255,238,150)))
                    rows.append(("     %s"%_st.quest.describe(),(226,232,248)))
                    rows.append(("     剩余 %d tick"%max(0,_st.quest.deadline_tick-world._tick),(150,168,200)))
                elif _st.decision is not None:
                    rows.append(("   ！分支待抉择——按 U 打开剧情菜单",(255,200,120)))
                elif _st.line_done:
                    rows.append(("   ★ 时间线已完结",(160,230,170)))
        if not rows or rows[-1][0]!="":
            rows.append(("",(0,0,0)))
        rows.append(("F 拾取/对话 · R 切磋 · 1-0 技能 · U 剧情 · J/TAB 关闭",(140,150,178)))
        # 版式：居中大面板（随窗宽缩放，同帮助弹窗口径）
        _lh=int(30*_hs)
        _pw=min(int(MAP_W*0.62),int(760*_hs))
        _ph=int(56*_hs)+len(rows)*_lh
        _px=max(12,(MAP_W-_pw)//2); _py=max(12,(MAP_H-_ph)//2-10)
        _rounded(screen,(_px,_py,_pw,_ph),(23,25,42),radius=14,outline=(198,166,104),ow=2,alpha=250)
        _ti=_hf(20,True).render("任 务 列 表",True,PAL["gold"])
        screen.blit(_ti,(_px+int(20*_hs),_py+int(14*_hs)))
        for i,(txt,col) in enumerate(rows):
            yy=_py+int(56*_hs)+i*_lh
            screen.blit(_hf(14).render(_fit_text(txt,_pw-int(40*_hs),_hf(14)),True,col),
                        (_px+int(20*_hs),yy+int(6*_hs)))

    def draw_stats():
        nonlocal screen,panel_surf,panel_scroll,panel_content_h
        pw=PANEL_W
        # 面板画进离屏 surface：内容高于视口时滚轮滚动，不再溢出压到底部状态条。
        need_h=max(MAP_H,panel_content_h+80)   # 画布保持够大（滚动用），卡片可见高度按内容裁切
        if panel_surf is None or panel_surf.get_width()!=pw or panel_surf.get_height()<need_h:
            panel_surf=pygame.Surface((pw,need_h),pygame.SRCALPHA)
        panel_surf.fill((24,28,42,176))
        _real_screen=screen; screen=panel_surf
        px=0
        _lhS=font_s.get_linesize(); _lhM=font.get_linesize(); _lhB=font_b.get_linesize()
        y=10
        _rounded(screen,(px+8,y,pw-16,30),(30,35,52),radius=9,outline=(198,166,104),ow=1)
        screen.blit(font_t.render("Second Reality",True,PAL["gold"]),(px+18,y+6))
        _sub="玩家数据 · Anime 2.5D"
        if pw-168>=font_s.size(_sub)[0]:
            screen.blit(font_s.render(_sub,True,(140,170,215)),(px+pw-8-font_s.size(_sub)[0],y+11))
        y+=36
        screen.blit(font.render(_fit_text("Tick %d · %s · 缩放%d%% · seed=%d"%(
            world._tick,"[暂停]" if paused else "%d tps"%speed,int(round(zoom*100)),seed),pw-20,font),
            True,PAL["text_dim"]),(px+10,y)); y+=_lhM+1
        if world.player:
            p=world.player
            _rounded(screen,(px+8,y,pw-16,366),(30,35,52),radius=12,outline=(198,166,104),ow=1,alpha=236)   # 悬浮卡：金边圆角（原神式）
            _stars=voc.RARITY_STARS.get(p.vocation_tier,"★") if p.vocation else ""
            _voc=("%s  %s"%(p.vocation,_stars)) if p.vocation else "未抽签"
            # 魔力特性不分级：不再显示稀有度后缀，只显示名称与效果
            _aff=((p.affinity+("｜"+p.affinity_text if p.affinity_text else ""))) if p.affinity else "未觉醒"
            _elm=p.element if p.element else "—"
            screen.blit(font_b.render("◆ 你（玩家）｜元素亲和：%s"%_elm,True,PAL["gold"]),(px+16,y+5)); y+=19
            screen.blit(font_b.render(_fit_text("职阶：%s"%_voc,pw-32,font_b),True,
                voc.RARITY_COLORS.get(p.vocation_tier,(225,232,248))),(px+16,y)); y+=18
            screen.blit(font_s.render(_fit_text("魔力特性：%s"%_aff,pw-32,font_s),True,(170,190,225)),(px+16,y)); y+=_lhS
            screen.blit(font_s.render("位阶：%s"%p.rank_title(),True,(255,238,150)),(px+16,y)); y+=_lhS
            # —— 生存/成长显示（三线并行·用户口径 2026-11-18）：HP+寿命倒计时(随最高线阶) /
            #     魔力池(随魔核阶) / 魔核强度 / 魔力环 / 体能（各自独立阶位）+ 冥想·呼吸·炼化 ——
            _lifespan=p.LIFESPAN_BY_RANK.get(max(p.magic_rank,p.sword_rank,p.body_rank),100)
            _rem=max(0,_lifespan-p.age)
            _hp_col=(150,255,190) if p.hp>50 else ((255,200,90) if p.hp>25 else (255,120,110))
            screen.blit(font_s.render("HP %.0f/100   寿命余 %d 年%s"%(
                p.hp,_rem,"（透支！每秒-2）" if _rem<=0 else ""),True,_hp_col),(px+16,y))
            draw_need_bar(px+16,y+13,p.hp,pw-32,h=6); y+=26
            screen.blit(font_s.render("魔力池 %.0f/%.0f"%(p.mana,p.mana_max()),True,(150,190,250)),(px+16,y))
            draw_need_bar(px+16,y+13,100.0*p.mana/max(1.0,p.mana_max()),pw-32,h=6); y+=26
            def _track_line(lab,col,rank,xp,titles):
                nonlocal y
                _nx=p.RANK_XP[rank] if rank<10 else 0
                _pv=p.RANK_XP[rank-1]
                _frac=100.0 if rank>=10 else 100.0*(xp-_pv)/max(1.0,_nx-_pv)
                screen.blit(font_s.render("%s %d阶%s  XP %.0f/%s"%(lab,rank,titles[rank],xp,
                    str(_nx) if rank<10 else "MAX"),True,col),(px+16,y))
                draw_need_bar(px+16,y+13,min(100.0,_frac),pw-32,h=6); y+=26
            _track_line("魔核强度",(255,238,150),p.magic_rank,p.magic_xp,p.MAGIC_TITLES)
            _track_line("魔力环",(200,160,255),p.sword_rank,p.sword_xp,p.SWORD_TITLES)
            _track_line("体能",(255,180,140),p.body_rank,p.body_xp,p.BODY_TITLES)
            _btn_rects.clear(); _bx=px+16
            for _bid,_blab in (("meditate","冥想(Y)"),
                               ("breathe","呼吸(O)"),
                               ("refine","炼化(J)")):
                _r=(_bx,y,72,15)
                _btn_rects[_bid]=_r
                _rounded(screen,_r,(70,76,110),radius=6,outline=(100,108,150),ow=1)
                screen.blit(font_s.render(_blab,True,(255,220,140)),(_r[0]+7,_r[1]+1))
                _bx+=76
            if p.meditate_left>0 or p.breathe_left>0:
                screen.blit(font_s.render("修炼中：冥想 %d tick · 呼吸法 %d tick"%(
                    p.meditate_left,p.breathe_left),True,(255,214,130)),(px+16,y+16)); y+=_lhS
            y+=_lhS+2
            screen.blit(font.render(_fit_text("坐标: (%.1f, %.1f)  精力: %.0f/%.0f  年龄: %d"%(p.fx,p.fy,p.energy,100,p.age),pw-20,font),True,PAL["text"]),(px+10,y)); y+=_lhM
            screen.blit(font.render(_fit_text("财富: %.0f  模式: %s"%(p.wealth,p.action_mode),pw-20,font),True,PAL["text"]),(px+10,y)); y+=_lhM
            if build_mode: screen.blit(font_s.render("建造: %s (左键放置, 9切换)"%build_type,True,(140,170,215)),(px+10,y)); y+=_lhS
            inv_str=str({RES_LABELS.get(k,k):v for k,v in p.inventory.items()}) if p.inventory else "无"
            screen.blit(font_s.render(_fit_text("背包: "+inv_str,pw-20,font_s),True,PAL["text_dim"]),(px+10,y)); y+=_lhS
            if p.owned_buildings: screen.blit(font_s.render("资产: %d 处房产"%len(p.owned_buildings),True,(255,220,100)),(px+10,y)); y+=_lhS
            # 玩家立绘卡：独立成卡（不挤进数值卡，避免遮挡坐标/背包等行）
            _thumb=_player_thumb(getattr(p,"gender","male"),56,84)
            if _thumb is not None:
                _tw2=_thumb.get_width(); _th2=_thumb.get_height()
                _rounded(screen,(px+8,y,pw-16,_th2+26),(30,35,52),radius=12,
                         outline=(198,166,104),ow=1,alpha=236)
                screen.blit(_thumb,(px+14,y+6))
                _gn="男" if getattr(p,"gender","male")=="male" else "女"
                screen.blit(font_b.render("你的角色 · %s"%_gn,True,PAL["gold"]),(px+14+_tw2+10,y+8))
                screen.blit(font_s.render("立绘随性别切换",True,(150,168,200)),
                            (px+14+_tw2+10,y+28))
                y+=_th2+32
        # ---- 世界状态不再展示（用户口径 2026-11-18）：人口/死亡/出生/违规/财富/
        #      货币/五层需求均值/实时曲线/事件流全部移除，玩家不可见；面板只承载玩家数据。 ----
        _lh=font_s.get_linesize()
        if selected:
            a=selected
            _rounded(screen,(px+8,y,pw-16,52),(40,36,60),radius=8,outline=(120,110,80),ow=1)
            if not a.alive:
                screen.blit(font_b.render(_fit_text("[已故] %s (%s)"%(a.name,a.aid),pw-32,font_b),True,COLORS["agent_dead"]),(px+16,y+6)); y+=52
            else:
                screen.blit(font_b.render(_fit_text("%s (%s) gen%d"%(a.name,a.aid,a.generation),pw-84,font_b),True,(255,238,150)),(px+16,y+6))
                screen.blit(font_s.render("状态: %s  年龄: %d"%(a.state.value,a.age),True,PAL["text"]),(px+16,y+24))
                screen.blit(font_s.render("财富: %.0f  精力: %.0f"%(a.wealth,a.energy),True,PAL["text"]),(px+16,y+38))
                _skp=NPC_SPR.get(agent_skin_key(a.aid,getattr(a,"vocation",None))) if NPC_SPR else None
                if _skp is not None:
                    screen.blit(_skp,(px+pw-56,y+2))
                else:
                    _prt=pspr.chibi_portrait(COLORS.get("agent_"+a.state.value,COLORS["agent_idle"]),
                        GEN_COLORS[a.generation%len(GEN_COLORS)],state=a.state.value,scale=2,
                        gear=pspr.vocation_gear(getattr(a,"vocation",None)))
                    screen.blit(_prt,(px+pw-56,y+2))
                y+=52
                screen.blit(font.render(_fit_text("声望: %.0f  知识: %.1f"%(a.reputation,a.knowledge),pw-20,font),True,PAL["text"]),(px+10,y)); y+=_lhM
                ms=a.memory.stats()
                screen.blit(font.render(_fit_text("记忆: %d (S:%d L:%d) 创造: %.1f"%(ms["total_memories"],ms["stm_count"],ms["ltm_count"],a.creativity),pw-20,font),True,PAL["text"]),(px+10,y)); y+=_lhM
                for i,n in enumerate(FIVE_LAYER_NEEDS):
                    screen.blit(font_s.render(NEED_LABELS_CN[i],True,PAL["text"]),(px+10,y))
                    draw_need_bar(px+50,y,a.needs[n],pw-78,h=7); y+=_lhS
                y+=4
                inv_str=str(dict(a.inventory)) if a.inventory else "无"
                screen.blit(font_s.render(_fit_text("物品: "+inv_str,pw-20,font_s),True,PAL["text_dim"]),(px+10,y)); y+=_lhS
                if a.partner_id:
                    p=world.find_agent(a.partner_id); pn=p.name if p else "?"
                    screen.blit(font_s.render(_fit_text("配偶: %s  好友: %d  子女: %d"%(pn,len(a.friends),len(a.children_ids)),pw-20,font_s),True,PAL["text"]),(px+10,y)); y+=_lhS
                recent=a.memory.recall(k=3)
                if recent:
                    screen.blit(font_s.render("最近记忆:",True,(150,190,250)),(px+10,y)); y+=_lhS
                    for m in recent[:3]:
                        screen.blit(font_s.render(_fit_text("  "+m.content,pw-20,font_s),True,(140,162,196)),(px+10,y)); y+=_lh
        panel_content_h=y+10
        screen=_real_screen
        max_scroll=max(0,panel_content_h-MAP_H)
        panel_scroll=max(0,min(panel_scroll,max_scroll))
        _ph=max(60,min(WH-24,panel_content_h))          # 卡片可见高度=内容高度
        # 居中模态弹窗（用户口径 2026-11-22）：暗场 + 面板浮在正中，玩家看得清
        _vx=max(12,(WW-pw)//2); _vy=max(12,(MAP_H-_ph)//2)
        _dim=_dim_surface(WW,WH,(6,8,16,120))
        screen.blit(_dim,(0,0))
        screen.blit(panel_surf,(_vx,_vy),(0,panel_scroll,pw,min(_ph,panel_surf.get_height()-panel_scroll)))
        pygame.draw.rect(screen,(198,166,104),(_vx-2,_vy-2,pw+4,_ph+4),1,border_radius=12)
        _floating_rects.append((_vx,_vy,pw,_ph))
        if max_scroll>0:                       # 自定义滚动条（面板右缘，金色拇指）
            _th=max(28,int(_ph*_ph/float(panel_content_h)))
            _ty=_vy+int((_ph-_th)*(panel_scroll/float(max_scroll)))
            pygame.draw.rect(screen,(30,34,56),(_vx+pw+3,_vy,5,_ph),border_radius=2)
            pygame.draw.rect(screen,PAL["gold"],(_vx+pw+3,_ty,5,_th),border_radius=2)
        # ---- 底部图例条已移除（用户口径）：图例与键位说明改由 H 帮助弹窗承载 ----

    def draw_character_screen():
        """全屏角色屏：左侧大立绘，右侧「属性 / 背包」分页（背包未激活）。

        用户口径 2026-11-23：原先居中单列卡片把职阶/三线/背包挤成一团，
        改为铺满整窗的左右分栏；字号随 UI_FONT_SCALE 走，高分屏不发虚。"""
        _char_btns.clear()
        _floating_rects.append((0,0,WW,WH))            # 整屏吞点击，不穿透到地图
        p=world.player
        if p is None: return
        s=min(UI_FONT_SCALE,max(1.0,(WH*0.84)/560.0))   # 大字号时按可用高度收缩（内容≈512·s px + 头部），防底部行溢出面板（2026-11-28）
        def _f(sz,b=False):
            key=(int(sz*s),bool(b)); fo=_font_cache.get(key)
            if fo is None:
                fo=load_cjk_font(int(sz*s),b); _font_cache[key]=fo
            return fo
        # —— 背景：暗场 ——
        _dim=_dim_surface(WW,WH,(4,6,12,210)); screen.blit(_dim,(0,0))
        mx=int(WW*0.035); my=int(WH*0.05); cw=WW-mx*2; ch=WH-my*2
        _rounded(screen,(mx,my,cw,ch),(16,20,33),radius=int(20*s),outline=(198,166,104),ow=2,alpha=252)
        pad=int(26*s); lw=int(cw*0.40)
        # —— 左：姓名/职阶（顶部）+ 立绘（占满剩余高度）——
        _stars=voc.RARITY_STARS.get(p.vocation_tier,"") if p.vocation else ""
        _vcol=voc.RARITY_COLORS.get(p.vocation_tier,(225,232,248))
        _ey=my+pad
        screen.blit(_f(22,True).render("你",True,PAL["gold"]),(mx+pad,_ey)); _ey+=int(30*s)
        screen.blit(_f(16,True).render("%s %s"%(p.vocation or "未抽签",_stars),True,_vcol),(mx+pad,_ey)); _ey+=int(26*s)
        screen.blit(_f(13).render("元素亲和：%s"%(p.element or "—"),True,PAL["text_dim"]),(mx+pad,_ey)); _ey+=int(22*s)
        _aff_txt="魔力特性：%s"%((p.affinity+("｜"+p.affinity_text if p.affinity_text else "")) if p.affinity else "未觉醒")
        screen.blit(_f(13).render(_fit_text(_aff_txt,lw-pad*2,_f(13)),True,(170,190,225)),(mx+pad,_ey))
        _ptop=_ey+int(24*s)
        _ph_h=my+ch-pad-_ptop
        _pv=_player_thumb(getattr(p,"gender","male"),lw-pad*2,_ph_h)
        if _pv is not None:
            _px=mx+(lw-_pv.get_width())//2
            _py=_ptop+_ph_h-_pv.get_height()
            _rounded(screen,(_px-6,_py-6,_pv.get_width()+12,_pv.get_height()+12),(24,28,44),
                     radius=int(12*s),outline=(120,106,70),ow=1,alpha=240)
            screen.blit(_pv,(_px,_py))
        else:
            screen.blit(_f(15).render("（立绘缺失）",True,PAL["text_dim"]),(mx+pad,_ptop+40))
        # 中缝
        pygame.draw.line(screen,(70,76,104),(mx+lw,my+pad),(mx+lw,my+ch-pad),1)
        # —— 右：分页 ——
        rx=mx+lw+pad; rw=mx+cw-pad-rx
        y=my+pad
        screen.blit(_f(17,True).render("角  色",True,PAL["gold"]),(rx,y))
        _xr=pygame.Rect(mx+cw-pad-int(30*s),y-int(4*s),int(30*s),int(30*s))
        _rounded(screen,_xr,(84,52,60),radius=int(8*s),outline=(170,96,108),ow=1)
        _xt=_f(16,True).render("×",True,(255,170,170))
        screen.blit(_xt,(_xr.centerx-_xt.get_width()//2,_xr.centery-_xt.get_height()//2))
        _char_btns["char_close"]=(_xr.x,_xr.y,_xr.w,_xr.h)
        y+=int(42*s)
        # 分页标签（两页均已实现：正常配色，点击切换）
        _tabs=(("attr","属性",char_tab=="attr"),("bag","背包",char_tab=="bag"))
        _tx=rx
        for tid,lab,on in _tabs:
            _tw=len(lab)*int(15*s)+int(28*s)
            _tr=pygame.Rect(_tx,y,_tw,int(30*s))
            _rounded(screen,_tr,(72,60,36) if on else (34,38,56),
                     radius=int(8*s),outline=(226,196,120) if on else (70,76,105),ow=1)
            _lc=PAL["gold"] if on else PAL["text_dim"]
            _lt=_f(12,True).render(lab,True,_lc)
            screen.blit(_lt,(_tr.centerx-_lt.get_width()//2,_tr.centery-_lt.get_height()//2))
            _char_btns["char_tab_"+tid]=(_tr.x,_tr.y,_tr.w,_tr.h)
            _tx+=_tw+int(12*s)
        y+=int(46*s)
        pygame.draw.line(screen,(60,66,92),(rx,y),(mx+cw-pad,y),1); y+=int(16*s)

        if char_tab=="attr":
            # HP / 寿命
            _lifespan=p.LIFESPAN_BY_RANK.get(max(p.magic_rank,p.sword_rank,p.body_rank),100)
            _rem=max(0,_lifespan-p.age)
            _hp_col=(150,255,190) if p.hp>50 else ((255,200,90) if p.hp>25 else (255,120,110))
            screen.blit(_f(13).render("生命 HP %.0f / 100"%p.hp,True,_hp_col),(rx,y)); y+=int(18*s)
            draw_need_bar(rx,y,p.hp,rw,int(10*s),_hp_col); y+=int(26*s)
            screen.blit(_f(13).render("魔力池 %.0f / %.0f"%(p.mana,p.mana_max()),True,(150,190,250)),(rx,y)); y+=int(18*s)
            draw_need_bar(rx,y,100.0*p.mana/max(1.0,p.mana_max()),rw,int(10*s),(120,166,250)); y+=int(26*s)
            _warn="（寿命透支！每秒 -2 HP）" if _rem<=0 else ""
            screen.blit(_f(12).render("寿命余 %d 年 · 年龄 %d%s"%(_rem,p.age,_warn),True,
                (255,140,120) if _rem<=0 else PAL["text_dim"]),(rx,y)); y+=int(30*s)
            # 三线并行：大圆环 + 阶位 + XP
            _cw3=max(120,int((rw-int(24*s)*2)/3))
            _rows=(("魔核",(255,238,150),p.magic_rank,p.magic_xp,p.MAGIC_TITLES),
                   ("魔力环",(200,160,255),p.sword_rank,p.sword_xp,p.SWORD_TITLES),
                   ("体能",(255,180,140),p.body_rank,p.body_xp,p.BODY_TITLES))
            for i,(lab,col,rank,xp,titles) in enumerate(_rows):
                _cx=rx+i*(_cw3+int(24*s)); _cy=y
                _rounded(screen,(_cx,_cy,_cw3,int(96*s)),(26,30,48),radius=int(12*s),
                         outline=(72,78,108),ow=1,alpha=235)
                _r=int(26*s)
                _ccx=_cx+_r+int(20*s); _ccy=_cy+int(48*s)
                _nx=p.RANK_XP[rank] if rank<10 else 0
                _pv0=p.RANK_XP[rank-1]
                _frac=1.0 if rank>=10 else max(0.0,min(1.0,(xp-_pv0)/max(1.0,_nx-_pv0)))
                _rc=pygame.Rect(_ccx-_r,_ccy-_r,_r*2,_r*2)
                pygame.draw.circle(screen,(40,44,66),(_ccx,_ccy),_r+int(4*s))
                pygame.draw.arc(screen,(74,79,112),_rc,0,2*math.pi,int(5*s))
                if _frac>0.01:
                    pygame.draw.arc(screen,col,_rc,3*math.pi/2,3*math.pi/2+2*math.pi*_frac,int(5*s))
                _rn=_f(18,True).render(str(rank),True,(245,248,255))
                screen.blit(_rn,(_ccx-_rn.get_width()//2,_ccy-_rn.get_height()//2))
                screen.blit(_f(13,True).render(lab,True,col),(_ccx+_r+int(14*s),_cy+int(26*s)))
                screen.blit(_f(11).render(titles[rank]+("·MAX" if rank>=10 else ""),True,(150,168,200)),
                            (_ccx+_r+int(14*s),_cy+int(48*s)))
                screen.blit(_f(11).render("XP %.0f/%s"%(xp,str(_nx) if rank<10 else "MAX"),True,(130,150,180)),
                            (_cx+int(16*s),_cy+int(74*s)))
            y+=int(96*s)+int(18*s)
            # 修炼按钮
            _bw=int(96*s); _bh=int(32*s); _bx=rx
            for _bid,_blab in (("meditate","冥想 Y"),("breathe","呼吸 O"),("refine","炼化精血")):
                _r0=pygame.Rect(_bx,y,_bw,_bh)
                _rounded(screen,_r0,(70,76,110),radius=int(8*s),outline=(100,108,150),ow=1)
                _lt=_f(12,True).render(_blab,True,(255,220,140))
                screen.blit(_lt,(_r0.centerx-_lt.get_width()//2,_r0.centery-_lt.get_height()//2))
                _char_btns[_bid]=(_r0.x,_r0.y,_r0.w,_r0.h)
                _bx+=_bw+int(12*s)
            if p.meditate_left>0 or p.breathe_left>0:
                screen.blit(_f(12).render("修炼中：冥想 %d tick · 呼吸法 %d tick"%(p.meditate_left,p.breathe_left),
                    True,(255,214,130)),(rx+3*(_bw+int(12*s)),y+int(8*s)))
            y+=_bh+int(20*s)
            # 底部信息格（坐标为调试信息，右侧 stats 面板已有——角色屏不再重复，补年龄）
            _cells=(("精力","%.0f / 100"%p.energy),
                    ("财富","%.0f"%p.wealth),("位阶",p.rank_title()),
                    ("年龄","%d 岁（余 %d）"%(p.age,_rem)))
            _cwid=(rw-int(12*s)*3)//4
            for i,(k,v) in enumerate(_cells):
                _cx=rx+i*(_cwid+int(12*s))
                _rounded(screen,(_cx,y,_cwid,int(58*s)),(26,30,48),radius=int(10*s),outline=(66,72,100),ow=1,alpha=225)
                screen.blit(_f(11).render(k,True,PAL["text_dim"]),(_cx+int(12*s),y+int(8*s)))
                screen.blit(_f(13,True).render(_fit_text(str(v),_cwid-int(20*s),_f(13)),True,PAL["text"]),
                            (_cx+int(12*s),y+int(28*s)))
            y+=int(58*s)+int(14*s)
            # 资产行保留（背包详情见背包页）；原「随身物品」摘要行与背包页完全重复，已删（2026-11-28）
            _asset="房产 %d 处"%len(p.owned_buildings) if p.owned_buildings else "房产 —"
            _rounded(screen,(rx,y,rw,int(52*s)),(24,27,42),radius=int(10*s),outline=(60,66,92),ow=1,alpha=225)
            screen.blit(_f(12,True).render(_asset,True,(255,220,140)),(rx+int(14*s),y+int(14*s)))
            y+=int(52*s)
        else:
            # 背包页（B 键直达，用户口径 2026-11-27）：物品格 + 财富/房产
            _items=sorted(p.inventory.items(),key=lambda kv:(-kv[1],kv[0]))
            if not _items:
                _rc=pygame.Rect(rx,y,rw,int(120*s))
                _rounded(screen,_rc,(24,27,42),radius=int(14*s),outline=(66,72,100),ow=1,alpha=230)
                _t1=_f(14).render("背包空空如也 —— 左键采集 / 与居民交易获得物品",True,(150,158,180))
                screen.blit(_t1,(_rc.centerx-_t1.get_width()//2,_rc.y+int(50*s)))
                y+=int(120*s)
            else:
                _cell=max(1,int(96*s)); _cols=max(1,(rw-int(24*s))//_cell)
                _rows=(len(_items)+_cols-1)//_cols
                _bh=_rows*int(64*s)+int(8*s)
                _rc=pygame.Rect(rx,y,rw,_bh)
                _rounded(screen,_rc,(24,27,42),radius=int(14*s),outline=(66,72,100),ow=1,alpha=230)
                _cx0=rx+int(12*s); _cy=y+int(8*s)
                for _i,(k,v) in enumerate(_items):
                    _cxl=_cx0+(_i%_cols)*_cell; _cyl=_cy+(_i//_cols)*int(64*s)
                    _cc=pygame.Rect(_cxl,_cyl,_cell-int(10*s),int(56*s))
                    _rounded(screen,_cc,(30,34,52),radius=int(8*s),outline=(60,66,92),ow=1,alpha=235)
                    screen.blit(_f(12,True).render(RES_LABELS.get(k,k),True,(226,232,248)),(_cc.x+int(8*s),_cc.y+int(8*s)))
                    screen.blit(_f(13,True).render("×%d"%v,True,(255,214,120)),(_cc.x+int(8*s),_cc.y+int(30*s)))
                y+=_bh
            _rounded(screen,(rx,y,rw,int(52*s)),(24,27,42),radius=int(10*s),outline=(60,66,92),ow=1,alpha=225)
            screen.blit(_f(12,True).render("财富 %.0f 魔晶"%p.wealth,True,(255,220,140)),(rx+int(14*s),y+int(8*s)))
            _asset2="房产 %d 处"%len(p.owned_buildings) if p.owned_buildings else "房产 —"
            screen.blit(_f(11).render(_asset2,True,(150,168,200)),(rx+int(14*s),y+int(28*s)))
            y+=int(52*s)
        _hint=_f(11).render("Esc / K / C 关闭 · B 直达背包 · 点击上方标签切换",True,(120,128,148))
        screen.blit(_hint,(mx+cw-pad-_hint.get_width(),my+ch-int(26*s)))

    def _step_toward(gx,gy,dt):
        """拖拽走位（渲染帧级）：朝目标格直线推进 speed*dt 格，不是曼哈顿折线。

        位移交给 PlayerAgent.move_step；修炼中它自行拒绝（返回 0），目标保留。
        剩余距离不足一步时按剩余距离收步，避免一步跨过目标来回抖。"""
        nonlocal player_move_target
        dx=float(gx)-player.fx; dy=float(gy)-player.fy
        d=math.hypot(dx,dy)
        if d<=0.35:
            player_move_target=None            # 到达目标：清除目标，停下
            return 0.0
        _mv=player.move_step(dx,dy,min(max(0.0,player.speed*dt),d),world.size)
        if player_move_target is not None and d-_mv<=0.35:
            player_move_target=None
        return _mv

    # —— 技能栏（1-0 十槽 · 战斗按键系统；不设位阶限制，右键槽位配置）——
    _skillbar=[x for x in (settings.get("skillbar") or [])][:10]
    _skillbar=[x if (x and isinstance(x,str)) else None for x in _skillbar]
    _skillbar+= [None]*(10-len(_skillbar))            # 归一化到恰好 10 槽
    _skill_menu=None                                  # {"slot":i} 技能配置菜单态
    _skill_menu_rects=[]                              # (idx,name,Rect) 每帧刷新
    _skill_bar_rects={}                               # 槽位命中区（绘制时刷新）
    def _skill_pool():
        """全部可配置技能（剑5+魔5=10 个）：不设位阶限制（用户口径），威力按轨效果倍率折算。"""
        _e=player.vocation_effects
        out={}
        for s in voc.SWORD_ARTS:
            out[s["name"]]={"name":s["name"],"track":"sword","rank":s["rank"],
                "power":s["power"]*(1.0+_e.get("sword_power",0.0)),
                "cost":s["cost"],"cost_type":"energy"}
        for s in voc.MAGIC_SPELLS:
            out[s["name"]]={"name":s["name"],"track":"magic","rank":s["rank"],
                "power":s["power"]*(1.0+_e.get("spell_power",0.0)
                        +(0.05 if player.element else 0.0)+_e.get("affinity_bonus",0.0)),
                "cost":s["cost"],"cost_type":"magic","element":player.element}
        return out
    def _cast_slot(i):
        """施放槽位技能：最近可及目标（≤3.5 格），走 resolve_duel 结算（伤/反击/赏金全保留）。"""
        name=_skillbar[i] if 0<=i<10 else None
        if not name or name not in _skill_pool():
            spawn_fx(int(round(player.fx)),int(round(player.fy)),"…",(180,190,210))
            feed.append("槽位 %d 为空——右键技能栏槽位配置技能"%((i+1)%10)); return
        sk=_skill_pool()[name]
        best=None
        for a in world.agents:
            if not a.alive or a.aid==player.pid: continue
            d=math.hypot(a.pos.x-player.fx,a.pos.y-player.fy)
            if d<=3.5 and (best is None or d<best[0]): best=(d,a)
        if best is None:
            spawn_fx(int(round(player.fx)),int(round(player.fy)),"…",(255,150,150))
            feed.append("附近没有可施放目标（走近居民再按 %d）"%((i+1)%10)); return
        r=world.resolve_duel(player,best[1],sk=sk)
        if r is None:
            feed.append("%s：%s不足（需%d）"%(name,"精力" if sk["cost_type"]=="energy" else "魔力",sk["cost"]))
            spawn_fx(int(round(player.fx)),int(round(player.fy)),"…",(255,150,150)); return
        nx,ny=grid_ground(best[1].pos.x,best[1].pos.y)
        spawn_fx(nx,ny,("-"+str(r["counter"])) if r["win"] else str(r["dmg"]),
                 (255,210,90) if r["win"] else (235,120,120))
        feed.append("%s · %s：%s（伤%d 还%d）"%(
            sk["name"],best[1].name,"胜" if r["win"] else "负",r["dmg"],r["counter"]))
        if r["win"]: _quest_on("duel_win")
    def _assign_slot(i,name):
        """配置槽位并落盘（settings.skillbar）。name=None = 清空。"""
        nonlocal _skillbar
        _skillbar[i]=name
        settings["skillbar"]=[x for x in _skillbar]
        save_settings(settings)
        feed.append("槽位 %d ← %s"%((i+1)%10,name or "（清空）"))
    def _quest_on(ev):
        """主线链推进：当前步骤的事件命中 → 计数+1；达标则进入下一步（奖励灵魂 XP）。
        事件乱序不打断——只认当前步骤的事件键（QUEST_CHAIN）。"""
        if _quest["idx"]>=len(QUEST_CHAIN): return
        st=QUEST_CHAIN[_quest["idx"]]
        if st["ev"]!=ev: return
        _quest["cnt"]+=1
        if _quest["cnt"]<st["need"]:
            feed.append("◆ 主线·%s 进度 %d/%d"%(st["title"],_quest["cnt"],st["need"])); return
        _quest["idx"]+=1; _quest["cnt"]=0
        player.gain_xp("soul",3)                       # 三成长·灵魂：主线推进酬赏
        spawn_fx(int(round(player.fx)),int(round(player.fy)),"✓",(130,255,160))
        feed.append("✓ 主线完成：%s（%d/%d）"%(st["title"],_quest["idx"],len(QUEST_CHAIN)))
        if _quest["idx"]<len(QUEST_CHAIN):
            _nx=QUEST_CHAIN[_quest["idx"]]
            feed.append("→ 新主线：%s——%s"%(_nx["title"],_nx["desc"]))
        else:
            feed.append("★ 主线任务链全部完成！")

    def _gather_fx(rt):
        """拾取反馈：采集物从资源点沿弧线飞向玩家 + grab 姿势（到达时 draw_world 弹 +1）。"""
        nonlocal player_happy_until
        _gres=None; _gd=1e9
        for _r in world.resources:
            _d=math.hypot(_r["pos"][0]-player.fx,_r["pos"][1]-player.fy)
            if _d<_gd: _gd=_d; _gres=_r
        _sx,_sy=grid_ground(*_gres["pos"]) if _gres is not None else grid_ground(player.fx,player.fy)
        _pickups.append({"sx":_sx,"sy":_sy,"t0":world._tick+render_frac,
            "col":PICK_COL.get(rt,(252,212,120)),"label":RES_LABELS.get(rt,rt)})
        player_happy_until=pygame.time.get_ticks()+400
        _quest_on("gather")

    def _do_click(pos):
        """点击地图：选人 / 采集 / 交易 / 建造。pos 是窗口坐标。"""
        nonlocal selected,click_fx
        if pos[0]>=MAP_W or pos[1]>=MAP_H: return     # 地图视口外的点击不落到地图
        for _r in _floating_rects:                    # 悬浮 HUD（右侧面板/底部卡）上的点击不落到地图
            if pygame.Rect(_r).collidepoint(pos): return
        _wmx,_wmy=_s2w(pos[0],pos[1])
        g=screen_to_grid(_wmx,_wmy)
        if not g: return
        gx,gy=g
        click_fx=[gx,gy,12]                          # 点击处画一圈扩散菱形，看得见反应
        for a in world.agents:
            if a.alive and a.pos.x==gx and a.pos.y==gy:
                _d=math.hypot(a.pos.x-player.fx,a.pos.y-player.fy)
                _ks=pygame.key.get_pressed()
                if _d<=4.0 and not (_ks[pygame.K_LSHIFT] or _ks[pygame.K_RSHIFT]):
                    _do_basic_attack(a)          # 普攻：左键点居民=攻击（射程 4 格）
                else:
                    selected=a                   # 超射程 / Shift+点击=查看
                return
        selected=None
        if player.action_mode=="build":
            if player.build(world,build_type):
                aid,ch=world.assets.register("building",player.pid,
                    {"type":build_type,"pos":player.pos.__dict__,"tick":world._tick})
                feed.append("Built %s  asset=%s"%(build_type,aid[:20])); _quest_on("build")
            else: feed.append("Cannot build here")
        elif player.action_mode=="trade":
            for a in world.agents:
                if a.alive and a.pos.x==gx and a.pos.y==gy:
                    result=player.trade(a,world)
                    if result: feed.append("Traded %s for %d"%(result[0],result[1])); _quest_on("trade")
                    else: feed.append("Trade failed")
                    break
        else:
            rt,g2=player.gather(world)
            if rt:
                feed.append("Gathered %dx %s"%(g2,rt))
                _gather_fx(rt)                     # 拾取动作：物品飞向玩家 + grab 姿势
            else:
                spawn_fx(gx,gy,"✧",(190,205,235))  # 普攻挥击落空（左键=普攻，空地无目标）
                _atk_anim["t0"]=pygame.time.get_ticks()                    # 挥空同样播出手动作
                _atk_anim["ang"]=math.atan2(gy-player.fy,gx-player.fx)

    def _do_basic_attack(target):
        """普攻（鼠标左键，用户口径 2026-11-29）：零耗基础攻击，走 resolve_duel 同一结算
        （伤害/反击/赏金全保留）。威力 10，按较高一线的威力加成折算。"""
        _sword_first=player.sword_rank>=player.magic_rank
        _track="sword" if _sword_first else "magic"
        sk={"name":"普攻","track":_track,"rank":1,
            "power":10.0*(1.0+player.vocation_effects.get(
                "sword_power" if _sword_first else "spell_power",0.0)),
            "cost":0,"cost_type":"energy"}
        r=world.resolve_duel(player,target,sk=sk)
        if r is None:
            spawn_fx(int(round(player.fx)),int(round(player.fy)),"…",(255,150,150)); return
        _atk_anim["t0"]=pygame.time.get_ticks()   # 普攻动作：突进-回位 + 挥击弧光（渲染层读取）
        _atk_anim["ang"]=math.atan2(target.pos.y-player.fy,target.pos.x-player.fx)
        nx,ny=grid_ground(target.pos.x,target.pos.y)
        spawn_fx(nx,ny,("-"+str(r["counter"])) if r["win"] else str(r["dmg"]),
                 (255,210,90) if r["win"] else (235,120,120))
        feed.append("普攻 · %s：%s（伤%d 还%d）"%(
            target.name,"胜" if r["win"] else "负",r["dmg"],r["counter"]))
        if r["win"]: _quest_on("duel_win")

    # —— 交互键（坎公式：一个 E 键管上下文交互）——
    def _nearest_trade_npc(radius=None):
        if radius is None:
            radius=2.5*(1.0+player.vocation_effects.get("trade_radius",0.0))   # 交互半径（基准 2.5 格，职阶按百分比加成）
        best=None
        for a in world.agents:
            if a.alive and a.inventory:
                d=math.hypot(a.pos.x-player.fx,a.pos.y-player.fy)
                if d<=radius and (best is None or d<best[0]): best=(d,a)
        return best[1] if best else None
    def _do_interact(target=None):
        a=target if (target is not None and target.alive) else _nearest_trade_npc()
        if a is None:
            feed.append("附近没有可交易的 NPC（走近持货居民再按 E）")
            spawn_fx(int(round(player.fx)),int(round(player.fy)),"…",(255,150,150))
            return
        result=player.trade(a,world)
        if result:
            feed.append("Traded %s for %d"%(result[0],result[1])); _quest_on("trade")
            spawn_fx(a.pos.x,a.pos.y,"$",EVENT_COLOR["trade"])
        else:
            feed.append("Trade failed（没钱或对方无货）")
            spawn_fx(int(round(player.fx)),int(round(player.fy)),"✗",(255,120,120))
    def _do_create():
        nonlocal player_happy_until
        if not player.inventory:
            feed.append("背包为空——先采集材料（左键）"); return
        title="作品#%d"%world._tick
        aid,ch=player.create_work(world,title)
        if aid:
            feed.append("创作《%s》 asset=%s"%(title,aid[:18])); _quest_on("create")
            spawn_fx(int(round(player.fx)),int(round(player.fy)),"✦",(255,230,120))
            player_happy_until=pygame.time.get_ticks()+1000   # happy 动画：播约一个 8 帧循环（1 秒）
    def _do_legacy():
        best=None
        for a in world.agents:
            if (not a.alive) and a.wealth>0:
                if best is None or a.wealth>best.wealth: best=a
        if best is None:
            feed.append("附近没有待结算的遗产"); return
        res=goal_mod.settle_legacy(world,best.aid,by=player.pid)
        if res:
            player.gain_xp("soul",5)         # 三成长·灵魂：送行
            feed.append("遗产 %.0f → %s"%(res["amount"],
                ("继承:"+res["heir"]) if res["route"]=="heir" else "国库"))
            spawn_fx(best.pos.x,best.pos.y,"❦",(230,200,120))
    def _do_give(target=None):
        nonlocal player_happy_until
        best=None
        for a in world.agents:
            if not a.alive: continue
            mn=min(a.needs[n] for n in FIVE_LAYER_NEEDS)
            d=math.hypot(a.pos.x-player.fx,a.pos.y-player.fy)
            if d<=3.0 and mn<40 and (best is None or mn<best[0]): best=(mn,a)
        a=target if (target is not None and target.alive) else (best[1] if best else None)
        if a is None:
            feed.append("附近没有陷入困境的 NPC"); return
        item=None
        for t in ("food","water","fruit"):
            if player.inventory.get(t,0)>0: item=t; break
        if item is None and player.inventory:
            item=sorted(player.inventory.keys())[-1]
        if item is None:
            feed.append("背包为空——无物可赠"); return
        player.inventory[item]-=1
        if player.inventory[item]<=0: del player.inventory[item]
        _boost=30.0*(1.0+player.vocation_effects.get("give_bonus",0.0))   # 慈悲者：赠予+15%
        if item in ("food","water","fruit"):
            a.needs["physiology"]=min(100.0,a.needs["physiology"]+_boost)
        else:
            a.needs["belonging"]=min(100.0,a.needs["belonging"]+_boost)
        a.memory.remember("收到 %s 赠予"%item,0.6,"grateful",["gift"])
        player.gain_xp("soul",3)             # 三成长·灵魂：赠予
        feed.append("赠予 %s 一件 %s"%(a.name,item)); _quest_on("give")
        spawn_fx(a.pos.x,a.pos.y,"♥",(255,140,180))
        player_happy_until=pygame.time.get_ticks()+1000   # happy 动画：播约一个 8 帧循环（1 秒）

    # —— 切磋键（R 键：剑法/魔法自动选轨的近身切磋，战斗 v1）——
    def _do_duel(target=None):
        best=None
        for a in world.agents:
            if not a.alive: continue
            d=math.hypot(a.pos.x-player.fx,a.pos.y-player.fy)
            if d<=3.0 and (best is None or d<best[0]): best=(d,a)
        a=target if (target is not None and target.alive) else (best[1] if best else None)
        if a is None:
            feed.append("附近没有可切磋的居民（走近再按 R）"); return
        r=world.resolve_duel(player,a)
        if r is None:
            feed.append("精力或魔力不足——歇一会再战（Z 休息）")
            spawn_fx(int(round(player.fx)),int(round(player.fy)),"…",(255,150,150))
            return
        nx,ny=grid_ground(a.pos.x,a.pos.y)
        spawn_fx(nx,ny,("-"+str(r["counter"])) if r["win"] else str(r["dmg"]),
                 (255,210,90) if r["win"] else (235,120,120))
        feed.append("切磋·%s：%s（伤%d 还%d%s）"%(
            r["skill"],"胜" if r["win"] else "负",r["dmg"],r["counter"],
            (" 赏金%.0f"%r["bounty"]) if r["bounty"] else ""))
        if r["win"]: _quest_on("duel_win")

    # —— 键位注册表（单一事实源：分发 / 弹窗 / 冲突检测共用同一张表）——
    def _act_pause():
        nonlocal paused
        paused=not paused
    def _act_speed_up():
        nonlocal speed
        speed=min(32,max(2,speed*2)); settings["speed"]=speed; save_settings(settings)
    def _act_speed_down():
        nonlocal speed
        speed=max(1,speed//2); settings["speed"]=speed; save_settings(settings)
    # _act_save 已移除（2026-11-29 审查）：save_state 有写无读；F6 键位随之撤销。
    def _act_shot():
        shot="second_reality_%06d.png"%world._tick
        pygame.image.save(screen,shot); print("Screenshot saved: "+shot)
    def _act_reset():
        nonlocal world,player,selected,story_menu,route,death_note,_life_warned
        world=story_mod.StoryWorld(config)
        for _i in range(start_tick):               # 重开回同纪元（与启动口径一致）
            world.tick()
            if (_i+1)%100==0: pygame.event.pump()  # 预演同口径：泵事件防「未响应」
        _replenish_era_population(world)           # 世代补齐（重开同口径）
        _LORE_ANCHOR.clear()                       # 传说现身锚点随世界重置
        player=world.add_player(route=route)
        selected=None; fx.clear(); feed.clear(); story_menu=None
        death_note=None; _life_warned=False        # 死亡/寿命告警随重开复位
        _quest["idx"]=0; _quest["cnt"]=0           # 主线链随重开复位
    def _act_help():
        nonlocal help_dialog
        help_dialog=not help_dialog
    def _act_heat():
        nonlocal show_heat; show_heat=not show_heat
        settings["heat"]=show_heat; save_settings(settings)
    def _act_graph():
        nonlocal show_graph; show_graph=not show_graph
        settings["graph"]=show_graph; save_settings(settings)
    def _act_eventfx():
        nonlocal show_eventfx; show_eventfx=not show_eventfx
        settings["eventfx"]=show_eventfx; save_settings(settings)
    def _act_daynight():
        nonlocal show_daynight; show_daynight=not show_daynight
        settings["daynight"]=show_daynight; save_settings(settings)
    def _act_goals():
        nonlocal goals_open; goals_open=not goals_open   # 任务列表大弹窗（J/TAB）
    def _act_home(): _center_on_player()
    def _act_fit():
        nonlocal zoom,zoom_auto,cam_hold
        zoom_auto=True; zoom=_fit_zoom(); cam_hold=False; _center_on_player()
    def _act_zoom_out(): _zoom_at(zoom/1.18,MAP_W/2.0,MAP_H/2.0)
    def _act_zoom_in(): _zoom_at(zoom*1.18,MAP_W/2.0,MAP_H/2.0)
    def _act_interact():
        """F 键拾取/对话二合一：脚下有资源→拾取（飞行动画+grab 姿势）；
        否则打开近旁交互菜单（对话/交易/切磋/赠予/创作/采集）。"""
        rt,g2=player.gather(world)
        if rt:
            feed.append("拾取 %dx %s"%(g2,RES_LABELS.get(rt,rt)))
            _gather_fx(rt)
            return
        _open_context_menu()
    def _act_duel(): _do_duel()
    def _act_create(): _do_create()
    def _act_give(): _do_give()
    def _act_legacy(): _do_legacy()
    def _act_story(): _story_open()
    def _act_build():
        nonlocal build_mode
        build_mode=not build_mode
        player.action_mode="build" if build_mode else "observe"
    def _act_buildtype():
        nonlocal build_type
        bt_list=["house","market","workshop","garden","library"]
        bi=bt_list.index(build_type) if build_type in bt_list else 0
        build_type=bt_list[(bi+1)%len(bt_list)]
    def _act_trademode():
        player.action_mode="trade" if player.action_mode!="trade" else "observe"
    def _act_meditate():
        if player.start_meditate():
            feed.append("冥想开始：吸收大气魔力蕴养魔核（%d tick）"%player.MEDITATE_TICKS); _quest_on("meditate")
        else:
            feed.append("冥想进行中，暂不能再次入定")
    def _act_breathe():
        if player.start_breathe():
            feed.append("呼吸法开始：用魔力蕴养心脏（%d tick）"%player.BREATHE_TICKS)
        else:
            feed.append("魔力不足或呼吸法进行中")
    def _act_refine():
        _n,_a=player.refine()
        if _n:
            feed.append("炼化 %s：体质改造 体能 +%.0f"%(_n,_a))
            spawn_fx(int(round(player.fx)),int(round(player.fy)),"❂",(230,120,110))
        else:
            feed.append("背包里没有魔兽精血/龙血")
    def _act_panel_toggle():
        """星标 / K：展开或收起全屏角色屏。"""
        nonlocal panel_open

        panel_open=not panel_open
        settings["panel_open"]=panel_open; save_settings(settings)
        feed.append("角色屏：%s"%("展开" if panel_open else "收起"))

    def _act_char_c():
        """C（用户口径 2026-11-27）：展开角色屏（属性页）；已展开则收起。"""
        nonlocal panel_open,char_tab
        if panel_open:
            panel_open=False; settings["panel_open"]=False
        else:
            panel_open=True; char_tab="attr"; settings["panel_open"]=True
        save_settings(settings)
        feed.append("角色屏：%s"%("展开" if panel_open else "收起"))

    def _act_bag():
        """B（用户口径 2026-11-27）：直达背包页；已在背包页则收起。"""
        nonlocal panel_open,char_tab
        if panel_open and char_tab=="bag":
            panel_open=False; settings["panel_open"]=False
        else:
            panel_open=True; char_tab="bag"; settings["panel_open"]=True
        save_settings(settings)
        feed.append("背包：%s"%("展开" if panel_open else "收起"))

    def _act_char_close():
        nonlocal panel_open
        panel_open=False
        settings["panel_open"]=False; save_settings(settings)

    def _act_char_tab(tid):
        def _f():
            nonlocal char_tab
            char_tab=tid
        return _f

    def _act_cam_free():
        nonlocal cam_free,cam_hold
        cam_free=not cam_free; cam_hold=False
        feed.append("自由镜头：%s"%("开（解除跟随）" if cam_free else "关（恢复跟随）"))

    _btn_act={"meditate":_act_meditate,
              "breathe":_act_breathe,"refine":_act_refine,
              "panel_toggle":_act_panel_toggle,
              "char_close":_act_char_close,
              "char_tab_attr":_act_char_tab("attr"),
              "char_tab_bag":_act_char_tab("bag")}   # 玩家卡按钮 → 动作

    KEYBINDS=[  # (action_id, 键标签, pygame 键|None, 说明, 类别, 动作)
        ("move","WASD/方向键",None,"移动（长按）","基础",None),
        ("pause","SPACE",pygame.K_SPACE,"暂停 / 继续","基础",_act_pause),
        ("speed_up","+",pygame.K_EQUALS,"加速","基础",_act_speed_up),
        ("speed_down","-",pygame.K_MINUS,"减速","基础",_act_speed_down),
        # F6 存档已移除（2026-11-29 审查）：save_state 有写无读（全仓无 load 路径），
        # 写盘无语义，徒增误导。恢复存档需先补 load_state 完整回读设计。
        ("shot","P",pygame.K_p,"截图保存","基础",_act_shot),
        ("reset","F5",pygame.K_F5,"重开新世界","基础",_act_reset),
        ("help","H",pygame.K_h,"按键 / 设置弹窗","基础",_act_help),
        ("home","HOME",pygame.K_HOME,"镜头回角色","视角",_act_home),
        ("fit","0",pygame.K_0,"复位视角（自适应 + 回角色）","视角",_act_fit),
        ("zoom_out","Z",pygame.K_z,"缩小","视角",_act_zoom_out),
        ("zoom_in","X",pygame.K_x,"放大","视角",_act_zoom_in),
        ("heat","I",pygame.K_i,"热力图开关","显示",_act_heat),
        ("graph","E",pygame.K_e,"曲线图开关","显示",_act_graph),
        ("eventfx","V",pygame.K_v,"事件浮字开关","显示",_act_eventfx),
        ("daynight","N",pygame.K_n,"昼夜色调开关","显示",_act_daynight),
        ("goals","J",pygame.K_j,"任务列表（大弹窗）","显示",_act_goals),
        ("char","K",pygame.K_k,"角色屏（属性 / 背包）","显示",_act_panel_toggle),
        ("char_c","C",pygame.K_c,"角色面板","显示",_act_char_c),
        ("bag","B",pygame.K_b,"背包（角色屏·背包页）","显示",_act_bag),
        ("interact","F",pygame.K_f,"拾取/对话（资源=拾取 · 居民=对话菜单）","交互",_act_interact),
        ("duel","R",pygame.K_r,"切磋","交互",_act_duel),
        ("attack","左键",None,"普攻（点居民=攻击 · 空地=挥击 · Shift+点居民=查看）","交互",None),
        ("skillbar","1-0",None,"技能栏施放（左键槽位同效；右键槽位配置）","交互",None),
        ("create","F菜单",None,"创作（交互菜单内）","交互",_act_create),
        ("refine","角色屏",None,"炼化精血（改造体质→体能）","交互",None),
        ("give","G",pygame.K_g,"赠予","交互",_act_give),
        ("legacy","L",pygame.K_l,"遗产结算","交互",_act_legacy),
        ("story","U",pygame.K_u,"剧情菜单","交互",_act_story),
        ("build","Q",pygame.K_q,"建造模式开关","交互",_act_build),
        ("buildtype","9",pygame.K_9,"建造类型切换（建造模式中）","交互",_act_buildtype),
        ("meditate","Y",pygame.K_y,"冥想（蕴养魔核，占时）","交互",_act_meditate),
        ("breathe","O",pygame.K_o,"呼吸法（蕴养心脏，耗魔力）","交互",_act_breathe),
        ("cam_free","M",pygame.K_m,"自由镜头（解除/恢复跟随）","视角",_act_cam_free),
        ("trademode","T",pygame.K_t,"交易模式切换","交互",_act_trademode),
    ]
    KEY_ALIAS={pygame.K_F1:"help",pygame.K_KP_PLUS:"speed_up",
               pygame.K_PLUS:"speed_up",pygame.K_KP_MINUS:"speed_down",
               pygame.K_TAB:"goals"}   # TAB=J 任务列表别名（老习惯保留）
    _act_by_id={a:h for a,_l,_k,_d,_c,h in KEYBINDS}
    def _build_keyact():
        """KEYBINDS + settings.keybinds（重绑定）→ {键: (动作id, 动作)}；后写覆盖。"""
        ka={}
        for a,_l,k,_d,_c,h in KEYBINDS:
            if k is not None: ka[k]=(a,h)
        for k,a in KEY_ALIAS.items():
            if a in _act_by_id and k not in ka: ka[k]=(a,_act_by_id[a])
        for a,k in (settings.get("keybinds") or {}).items():
            h=_act_by_id.get(a)
            if h is not None and k is not None:
                ka[int(k)]=(a,h)
        return ka
    _base_keys=[k for _a,_l,k,_d,_c,_h in KEYBINDS if k is not None]
    if len(set(_base_keys))!=len(_base_keys):
        raise ValueError("键位注册表存在重复绑定：%s"%sorted(_base_keys))
    KEYACT=_build_keyact()

    # —— 按键/设置弹窗（Tab：按键说明 / 设置；H/F1 或右上按钮开合）——
    def _apply_setting(key,val):
        """设置写入 → 同步 GUI 旗标 → 落盘（写穿）。"""
        nonlocal show_heat,show_graph,show_eventfx,show_daynight,show_helpbar,speed
        settings[key]=val; save_settings(settings)
        if key=="heat": show_heat=bool(val)
        elif key=="graph": show_graph=bool(val)
        elif key=="eventfx": show_eventfx=bool(val)
        elif key=="daynight": show_daynight=bool(val)
        elif key=="helpbar": show_helpbar=bool(val)
        elif key=="speed": speed=int(val)
    def _render_xy(a):
        """渲染坐标：前后 sim tick 位置按积分进度插值（消除 1tps 的瞬移感）。
        位移超过 2 格（降生/世代补齐/重开）不插值，直接落位。
        玩家例外：它已由 move_step 逐帧连续推进，再插值会多叠一 tick 的滞后。"""
        if world.player is not None and a is world.player:
            return a.fx,a.fy
        pv=_prev_pos.get(getattr(a,"aid",""))
        if pv is None: return a.fx,a.fy
        _dx=a.fx-pv[0]; _dy=a.fy-pv[1]
        if abs(_dx)>2 or abs(_dy)>2: return a.fx,a.fy
        return pv[0]+_dx*render_frac, pv[1]+_dy*render_frac
    def _help_btn_rect():
        return pygame.Rect(WW-152,16,100,26)
    def _help_dlg_rect():
        _hs=min(1.7,max(1.0,MAP_W/1280.0))     # 面板随窗宽放大：大窗下字号与版式同步放大（2026-11-29 用户反馈）
        w=int(760*_hs); h=int(470*_hs)
        return pygame.Rect(max(0,(MAP_W-w)//2),max(0,(MAP_H-h)//2-16),w,h)
    def _help_ui_hit(mx,my):
        """弹窗 UI 点击命中：右上开关钮 / Tab / 设置行 / 改键行 / 关闭钮；
        弹窗打开时吞掉地图区其余点击，点外部 = 关闭。"""
        nonlocal help_dialog,help_tab,settings_scroll,rebind_action,speed
        if _help_btn_rect().collidepoint(mx,my):
            help_dialog=not help_dialog; return True
        if not help_dialog: return False
        r=_help_dlg_rect()
        _hs=min(1.7,max(1.0,MAP_W/1280.0))     # 与绘制同一缩放因子（关闭钮命中区同步）
        xr=pygame.Rect(r.right-int(30*_hs),r.y+int(10*_hs),int(22*_hs),int(22*_hs))
        if xr.collidepoint(mx,my):
            help_dialog=False; return True
        if not r.collidepoint(mx,my):
            help_dialog=False; return True               # 点外部关闭
        for (rc,kind,payload) in _ui_rects:
            if not rc.collidepoint(mx,my): continue
            if kind=="tab": help_tab=payload
            elif kind=="toggle":
                _apply_setting(payload,not bool(settings.get(payload,True)))
            elif kind=="speed":
                _cy=(1,2,4,8,16,32)
                _apply_setting("speed",_cy[(_cy.index(speed)+1)%len(_cy)])
            elif kind=="rebind": rebind_action=payload
            elif kind=="resetbinds":
                settings["keybinds"]={}; save_settings(settings)
                KEYACT.clear(); KEYACT.update(_build_keyact())
            return True
        return True                                   # 弹窗内空白：吞掉
    def draw_event_banner():
        if not world.world_events: return
        x=max(8,MAP_W//2-160); y=8
        for ev in world.world_events:
            rem=max(0,ev["until"]-world._tick)
            t="%s · 剩余 %d"%(ev["name"],rem)
            w=font_s.size(t)[0]+26
            _bad=ev["id"] in ("drought","cold")
            _rounded(screen,(x,y,w,24),(70,36,42) if _bad else (30,44,66),
                     radius=8,outline=(190,110,90) if _bad else (110,140,190),ow=1,alpha=225)
            screen.blit(font_s.render(t,True,
                (255,170,150) if _bad else (255,214,130)),(x+13,y+4))
            x+=w+10
    def draw_player_status_bar():
        """地图下方常驻状态条（三线并行·圆环徽章式·用户口径 2026-11-18）：
        左区 HP/魔力池=图标+大号数值+渐变加粗条；右区三线=阶位大数字嵌 XP 进度圆环
        （原神圣遗物风）。数值口径与右侧面板 draw_stats 完全一致，面板完整版保留不动。"""
        p=world.player
        if p is None: return
        bar_h=76
        bx=12; by=WH-bar_h-12
        bw=WW-24-((PANEL_W+20) if panel_open else 0)
        _rounded(screen,(bx,by,bw,bar_h),(24,28,42),radius=10,outline=(198,166,104),ow=1,alpha=210)
        _floating_rects.append((bx,by,bw,bar_h))
        pad=16
        lw=int((bw-pad*2)*0.18)                       # 左区单块宽（HP/魔力池，两块合计 36%）
        gw2=int((bw-pad*2)*0.58/3)                    # 右区单线宽（三线合计 58%）
        def _grad_bar(x,y,w,h,col,frac):
            """主题色渐变进度条：主题色填充 + 右半暗化 + 上高光。"""
            _rounded(screen,(x-1,y-1,w+2,h+2),PAL["ink"],radius=int(h/2)+2)
            _rounded(screen,(x,y,w,h),(44,48,70),radius=int(h/2))
            _bw=int(w*max(0.0,min(1.0,frac)))
            if _bw>2:
                _rounded(screen,(x,y,_bw,h),col,radius=int(h/2))
                for _cw,_al in ((0.60,150),(0.25,110)):   # 右侧两级暗化→渐变阶梯
                    _half=max(1,int(_bw*_cw))
                    _sh=pygame.Surface((_half,h),pygame.SRCALPHA)
                    _sh.fill((16,18,30,_al))
                    screen.blit(_sh,(x+_bw-_half,y))
                _rounded(screen,(x+1,y+1,max(1,_bw-2),max(1,int(h*0.45))),
                         _lerp_color(col,(255,255,255),0.40),radius=max(2,int(h*0.22)))
        def _ring(cx,cy,r,frac,col,rank):
            """阶位徽章圆环：底盘+底环+进度弧（顶部起顺时针）+内亮细弧+环心大字阶位。"""
            _rc=pygame.Rect(cx-r,cy-r,r*2,r*2)
            pygame.draw.circle(screen,(40,44,66),(cx,cy),r+2)
            pygame.draw.arc(screen,(74,79,112),_rc,0,2*math.pi,4)
            _fr=max(0.0,min(1.0,frac))
            if _fr>0.02:
                pygame.draw.arc(screen,col,_rc,3*math.pi/2,3*math.pi/2+2*math.pi*_fr,4)
                pygame.draw.arc(screen,_lerp_color(col,(255,255,255),0.5),
                    pygame.Rect(cx-r+3,cy-r+3,(r-3)*2,(r-3)*2),
                    3*math.pi/2,3*math.pi/2+2*math.pi*_fr,1)
            _num=font_b.render(str(rank),True,(245,248,255))
            screen.blit(_num,(cx-_num.get_width()//2,cy-_num.get_height()//2))
        def _vital(idx,icon,icol,txt,col,frac):
            x=bx+pad+idx*(lw+14)
            screen.blit(font_b.render(icon,True,(20,22,36)),(x+1,by+11))   # 图标描边
            screen.blit(font_b.render(icon,True,icol),(x,by+10))
            _vt=font_b.render(_fit_text(txt,lw-34,font_b),True,col)
            screen.blit(_vt,(x+22,by+10))
            _grad_bar(x,by+32,lw-14,10,col,frac)
        def _track(idx,lab,col,rank,xp,titles):
            x=bx+pad+2*(lw+14)+idx*gw2
            _nx=p.RANK_XP[rank] if rank<10 else 0
            _pv=p.RANK_XP[rank-1]
            _f=1.0 if rank>=10 else (xp-_pv)/max(1.0,_nx-_pv)
            _ring(x+22,by+40,17,_f,col,rank)
            _tl=font_s.render(_fit_text(lab,gw2-46,font_s),True,col)
            screen.blit(_tl,(x+46,by+22))
            _tt=font_s.render(_fit_text(titles[rank]+("·MAX" if rank>=10 else ""),
                gw2-46,font_s),True,(150,168,200))
            screen.blit(_tt,(x+46,by+40))
        _hp_col=(150,255,190) if p.hp>50 else ((255,200,90) if p.hp>25 else (255,120,110))
        _vital(0,"♥",(255,80,100),"%.0f/100"%p.hp,_hp_col,p.hp/100.0)
        _vital(1,"✧",(170,205,255),"%.0f/%.0f"%(p.mana,p.mana_max()),(160,200,255),
            p.mana/max(1.0,p.mana_max()))
        # 寿命透支警告：HP 正在被寿命扣除时，状态条上方常驻红字——掉血的真实来源必须可见
        _life=p.LIFESPAN_BY_RANK.get(max(p.magic_rank,p.sword_rank,getattr(p,"body_rank",1)),100)
        if p.age>=_life and p.alive:
            _warn="⚠ 寿命透支 %d 岁 / 寿限 %d 岁：-2 HP/秒（提升任一线阶位可延寿）"%(p.age,_life)
            _bt=font_b.render(_warn,True,(255,120,110))
            _bx2=bx+pad; _by2=by-int(30)
            _rounded(screen,(_bx2,_by2,_bt.get_width()+20,24),(60,20,24),radius=7,
                     outline=(220,90,80),ow=1,alpha=228)
            screen.blit(_bt,(_bx2+10,_by2+4))
        _track(0,"魔核",(255,238,150),p.magic_rank,p.magic_xp,p.MAGIC_TITLES)
        _track(1,"魔环",(200,160,255),p.sword_rank,p.sword_xp,p.SWORD_TITLES)
        _track(2,"体能",(255,180,140),p.body_rank,p.body_xp,p.BODY_TITLES)
    def draw_feed_line():
        """玩家操作反馈（地图左下角·底部状态条上方）：只显示玩家动作消息，
        按「t数字」前缀过滤世界事件（用户口径 2026-11-18：世界状态不给玩家看）。"""
        _msgs=[m for m in feed if not (m.startswith("t") and len(m)>1 and m[1].isdigit())]
        if not _msgs: return
        t=_msgs[-1]
        w=font_s.size(t)[0]+18
        y0=WH-76-12-26
        _rounded(screen,(12,y0,w,22),(24,28,42),radius=7,outline=(90,100,140),ow=1,alpha=200)
        screen.blit(font_s.render(_fit_text(t,WW-40,font_s),True,(200,214,235)),(21,y0+4))
    def draw_help_button():
        r=_help_btn_rect()
        _rounded(screen,r,(70,76,110) if help_dialog else (40,44,66),
                 radius=8,outline=(100,108,150),ow=1)
        t=("× 关闭" if help_dialog else "按键/设置(H)")
        screen.blit(font_s.render(t,True,PAL["text"]),
                    (r.x+(r.w-font_s.size(t)[0])//2,r.y+5))
    def _draw_key_chip(cx,yy,txt,hs=1.0,fo=None):
        fo=fo or font_s
        _kw=int(58*hs); _kh=int(17*hs)
        pygame.draw.rect(screen,(52,56,82),(cx,yy+int(3*hs),_kw,_kh),border_radius=4)
        screen.blit(fo.render(_fit_text(txt,_kw-2,fo),True,PAL["gold"]),(cx+int(3*hs),yy+int(5*hs)))
    def draw_help_dialog():
        nonlocal _ui_rects,settings_scroll
        _ui_rects=[]
        if not help_dialog: return
        r=_help_dlg_rect()
        _hs=min(1.7,max(1.0,MAP_W/1280.0))     # 与面板同因子：字号/行高/控件全部随窗放大
        def _hf(sz,b=False):
            _k=(int(round(sz*_hs)),bool(b)); fo=_font_cache.get(_k)
            if fo is None:
                fo=load_cjk_font(int(round(sz*_hs)),b); _font_cache[_k]=fo
            return fo
        _dim=_dim_surface(MAP_W,MAP_H,(8,10,16,110)); screen.blit(_dim,(0,0))
        _rounded(screen,r,(23,25,42),radius=12,outline=(100,108,150),ow=1)
        for i,(tid,lab) in enumerate((("keys","按键说明"),("settings","设置"))):
            tr=pygame.Rect(r.x+int(14*_hs)+i*int(118*_hs),r.y+int(12*_hs),int(108*_hs),int(28*_hs))
            on=(help_tab==tid)
            _rounded(screen,tr,(70,76,110) if on else (36,40,66),radius=8,
                     outline=(120,130,170) if on else (70,76,105),ow=1)
            _lt=_hf(13,True).render(lab,True,PAL["gold"] if on else PAL["text_dim"])
            screen.blit(_lt,(tr.centerx-_lt.get_width()//2,tr.centery-_lt.get_height()//2))
            _ui_rects.append((tr,"tab",tid))
        xr=pygame.Rect(r.right-int(30*_hs),r.y+int(10*_hs),int(22*_hs),int(22*_hs))
        _rounded(screen,xr,(84,52,60),radius=6,outline=(170,96,108),ow=1)
        _xt=_hf(13).render("×",True,(255,170,170))
        screen.blit(_xt,(xr.centerx-_xt.get_width()//2,xr.centery-_xt.get_height()//2))
        _hint_x=r.x+int(256*_hs)
        if help_tab=="keys":
            screen.blit(_hf(12).render("←/→ 切换到设置页；设置页可改键",
                        True,PAL["text_dim"]),(_hint_x,r.y+int(18*_hs)))
            rows=[(lab,desc) for a,lab,k,desc,c,h in KEYBINDS]
            rows.append(("鼠标","左键普攻/采集 · 拖拽平移 · 滚轮缩放"))
            rows.append(("面板滚轮","滚动右栏"))
            rows.append(("星标","展开/收起右侧统计面板"))
            _rowh=int(28*_hs)
            _yb=r.y+int(52*_hs); _colw=(r.w-int(44*_hs))//3
            _rpc=max(6,int((r.bottom-int(30*_hs)-_yb)//_rowh))          # 按面板高度自适应每列行数
            for i,(k,d) in enumerate(rows):
                cx=r.x+int(20*_hs)+(i//_rpc)*_colw
                yy=_yb+(i%_rpc)*_rowh
                if cx+_colw>r.right-int(8*_hs) or yy>r.bottom-int(30*_hs): break
                _draw_key_chip(cx,yy,k,_hs,_hf(12))
                screen.blit(_hf(12).render(_fit_text(d,_colw-int(70*_hs),_hf(12)),True,PAL["text"]),
                            (cx+int(70*_hs),yy+int(6*_hs)))
            _lg="图例：状态/资源=圆点 · 建筑=方块 · 事件 *出生 +结婚 $交易 x死亡 !危机 · 代际=发色"
            screen.blit(_hf(11).render(_fit_text(_lg,r.w-int(40*_hs),_hf(11)),True,PAL["text_dim"]),
                        (r.x+int(20*_hs),r.bottom-int(26*_hs)))
        else:
            screen.blit(_hf(12).render("点击即时生效并保存",True,PAL["text_dim"]),
                        (_hint_x,r.y+int(18*_hs)))
            y=r.y+int(50*_hs)
            for lab,key in (("热力图","heat"),("曲线图","graph"),("事件浮字","eventfx"),
                            ("昼夜色调","daynight"),
                            ("底部帮助条","helpbar")):
                v=bool(settings.get(key,True))
                _bs=int(18*_hs)
                bx=pygame.Rect(r.x+int(24*_hs),y,_bs,_bs)
                pygame.draw.rect(screen,(52,56,82),bx,border_radius=4)
                if v: pygame.draw.rect(screen,(120,220,140),
                        (bx.x+int(3*_hs),bx.y+int(3*_hs),_bs-int(6*_hs),_bs-int(6*_hs)),border_radius=3)
                _lb=_hf(13).render(lab,True,PAL["text"])
                screen.blit(_lb,(bx.right+int(10*_hs),y+int(1*_hs)))
                _ui_rects.append((pygame.Rect(bx.x-int(4*_hs),y-int(2*_hs),
                    _bs+int(10*_hs)+_lb.get_width(),int(24*_hs)),"toggle",key))
                y+=int(30*_hs)
            sb=pygame.Rect(r.x+int(24*_hs),y+int(4*_hs),int(150*_hs),int(26*_hs))
            _rounded(screen,sb,(52,56,82),radius=6,outline=(90,96,130),ow=1)
            screen.blit(_hf(12).render("倍速：×%d（1=1:1）"%speed,True,PAL["text"]),
                        (sb.x+int(10*_hs),y+int(9*_hs)))
            _ui_rects.append((sb,"speed",None))
            y+=int(44*_hs)
            screen.blit(_hf(12).render("键位（点 [改键] 后按新键；ESC 取消）",
                        True,PAL["text_dim"]),(r.x+int(24*_hs),y))
            y+=int(26*_hs)
            _cur={a:k for a,_l,k,_d,_c,_h in KEYBINDS if k is not None}
            for a,k in (settings.get("keybinds") or {}).items():
                if k is not None: _cur[a]=int(k)
            scroll_top=y
            _bindable=[b for b in KEYBINDS if b[2] is not None]
            _rowh=int(26*_hs)
            max_scroll=max(0,len(_bindable)*_rowh+int(34*_hs)-(r.bottom-int(20*_hs)-scroll_top))
            settings_scroll=max(0,min(settings_scroll,max_scroll))
            y-=settings_scroll
            for a,lab,k0,d,c,h in _bindable:
                if y>r.bottom-int(14*_hs) or y<scroll_top-int(24*_hs):
                    y+=_rowh; continue
                row=pygame.Rect(r.x+int(20*_hs),y,r.w-int(40*_hs),int(24*_hs))
                if a==rebind_action:
                    _rounded(screen,row,(90,70,30),radius=5,outline=(240,200,90),ow=1)
                    screen.blit(_hf(13).render("请按新键…（ESC 取消）",True,(255,220,120)),
                                (row.x+int(8*_hs),y+int(2*_hs)))
                else:
                    screen.blit(_hf(13).render(lab,True,PAL["text"]),(row.x+int(8*_hs),y+int(2*_hs)))
                    screen.blit(_hf(13).render(pygame.key.name(_cur.get(a,0) or 0),
                                True,PAL["gold"]),(row.x+int(200*_hs),y+int(2*_hs)))
                    screen.blit(_hf(13).render("[改键]",True,(140,170,230)),(row.x+int(270*_hs),y+int(2*_hs)))
                _ui_rects.append((row,"rebind",a))
                y+=_rowh
            rb=pygame.Rect(r.x+int(20*_hs),y+int(8*_hs),int(150*_hs),int(24*_hs))
            _rounded(screen,rb,(52,56,82),radius=6,outline=(90,96,130),ow=1)
            screen.blit(_hf(13).render("全部恢复默认",True,PAL["text"]),(rb.x+int(8*_hs),y+int(13*_hs)))
            _ui_rects.append((rb,"resetbinds",None))

    # —— 上下文交互菜单（E 键：按近旁目标状态动态生成动作；数字键/鼠标选择）——
    def _open_context_menu():
        nonlocal ctx_menu,ctx_sel
        items=context_actions(player,world)
        if player.inventory:
            items.append(("create","创作（消耗背包材料）",None))   # 创作 8 键迁入菜单（数字键让位给技能栏）
        if len(items)<=1:
            feed.append("附近没有可交互对象（走近居民/资源再按 E）")
            spawn_fx(int(round(player.fx)),int(round(player.fy)),"…",(255,150,150))
            ctx_menu=None; return
        ctx_menu=items; ctx_sel=0
    def _w2s(wx,wy):
        """世界画布坐标 → 窗口坐标（_s2w 的逆变换；HUD 锚定世界对象用）。"""
        ox,oy=_view_off()
        return ((wx-cam_x)*zoom+ox,(wy-cam_y)*zoom+oy)
    def _ctx_menu_rect():
        """交互菜单锚在人物脚下（用户口径 2026-11-29：不再固定左上角）。
        水平居中于玩家、脚下 26px 起；贴近视口底边时翻到人物上方。"""
        n=len(ctx_menu) if ctx_menu else 1
        w=320; h=40+max(1,n)*28
        px,py=_w2s(*grid_ground(player.fx,player.fy))
        x=int(max(6,min(MAP_W-w-6,px-w//2)))
        y=int(py+26)
        if y+h>MAP_H-8: y=int(max(6,py-h-44))
        return pygame.Rect(x,y,w,h)
    def _ctx_ui_hit(mx,my):
        """上下文菜单点击：项命中=执行；点菜单外部=关闭。"""
        nonlocal ctx_menu
        if not ctx_menu: return False
        r=_ctx_menu_rect()
        if not r.collidepoint(mx,my):
            ctx_menu=None; return True
        i=(my-r.y-40)//28
        if 0<=i<len(ctx_menu):
            _exec_context(i)
        return True
    def _exec_context(i):
        nonlocal ctx_menu
        if not ctx_menu or i>=len(ctx_menu): return
        aid,_lab,tgt=ctx_menu[i]
        t=world.find_agent(tgt) if tgt else None
        if aid=="trade": _do_interact(t)
        elif aid=="duel": _do_duel(t)
        elif aid=="give": _do_give(t)
        elif aid=="legacy": _do_legacy()
        elif aid=="create": _do_create()
        elif aid=="story": _story_open()
        elif aid=="gather":
            rt,g2=player.gather(world)
            if rt:
                feed.append(("采集 %dx %s"%(g2,rt)))
                _gather_fx(rt)                     # 拾取动作（E 菜单路径同款）
            else:
                feed.append("脚下没有资源")
        ctx_menu=None
    def draw_context_menu():
        if not ctx_menu: return
        r=_ctx_menu_rect()
        _rounded(screen,r,(23,25,42),radius=10,outline=(120,130,170),ow=1,alpha=235)
        screen.blit(font_b.render("交互（F）",True,PAL["gold"]),(r.x+14,r.y+10))
        screen.blit(font_s.render("数字键 / ↑↓回车 / 点击；ESC 关闭",
                    True,PAL["text_dim"]),(r.x+110,r.y+14))
        for i,(aid,lab,tgt) in enumerate(ctx_menu):
            yy=r.y+38+i*28
            on=(i==ctx_sel)
            if on:
                _rounded(screen,(r.x+8,yy-3,r.w-16,26),(70,76,110),radius=6)
            screen.blit(font_s.render("%d"%((i+1)%10),True,PAL["gold"]),(r.x+16,yy+2))
            screen.blit(font_s.render(_fit_text(lab,r.w-70,font_s),True,
                (255,238,150) if on else PAL["text"]),(r.x+40,yy+2))

    # —— 剧情菜单（U 键：入会决策 / 分支选择 / 时间线详情，M2.7）——
    story_menu=None; story_sel=0; story_items=[]
    def _story_open():
        nonlocal story_menu, story_sel, story_items
        eng=getattr(world,"story_engine",None)
        if eng is None:
            feed.append("剧情层未挂载"); return
        st=eng.state
        if st.decision is not None:
            story_items=[(c["label"],"分支节点 · 第 %d 阶完成"%(st.decision["stage"]+1),
                          ("decide",c["key"])) for c in st.decision["choices"]]
            story_menu="branch"
        elif st.faction is None:
            story_items=[]
            for k in eng.offers():
                if k==story_mod.FREELANCE_KEY:
                    _lab="【自由职业线】不入任何势力"
                else:
                    _lab="加入 "+story_mod.faction_display(k)
                story_items.append((_lab,"职阶「%s」的资格线"%player.vocation,("join",k)))
            story_menu="join"
        else:
            story_menu="info"
        story_sel=0

    def _wrap_cn(t,n):
        return [t[i:i+n] for i in range(0,len(t),n)] or [""]

    def draw_story_menu():
        if story_menu is None: return
        eng=getattr(world,"story_engine",None)
        if eng is None: return
        st=eng.state
        dim=_dim_surface(MAP_W,MAP_H,(8,10,22,150)); screen.blit(dim,(0,0))
        cw=min(520,MAP_W-24)                   # 小视口收窄菜单，不画出地图区
        _lh=font_s.get_linesize()
        _cpl=max(8,(cw-32)//max(1,font_s.size("测")[0]))   # 按像素宽换算每行字数
        if story_menu=="info":
            lines=[]
            _fn=story_mod.faction_display(st.faction) if st.faction else "未入线"
            _sn=story_mod.stage_display(st.faction,st.stage) if st.faction else ""
            lines.append(("◆ 时间线 · %s · %s"%(_fn,_sn),(255,238,150)))
            if st.line_done:
                for _seg in _wrap_cn(st.line_lore,_cpl): lines.append((_seg,(255,220,130)))
            else:
                if st.quest is not None:
                    for _seg in _wrap_cn("【%s】%s"%(st.quest.title,st.quest.describe()),_cpl):
                        lines.append((_seg,(230,240,255)))
                    for _seg in _wrap_cn(st.quest.lore,_cpl):
                        lines.append(("   "+_seg,(150,168,205)))
                    lines.append(("   剩余 %d tick"%max(0,st.quest.deadline_tick-world._tick),(150,168,205)))
                if st.decision is not None:
                    lines.append(("！分支待抉择——按 E 进入选择",(255,190,110)))
                lines.append(("节点记录 %d 条 · 锁死势力：%s"%(len(st.history),
                    "、".join(story_mod.faction_display(k) for k in st.locked) or "无"),(150,168,205)))
            lines=lines[:max(1,(MAP_H-16-40)//_lh)]
            chh=40+len(lines)*_lh
            bx=(MAP_W-cw)//2; by=max(8,(MAP_H-chh)//2)
            _rounded(screen,(bx,by,cw,chh),(16,18,30),radius=10,outline=(120,130,170),ow=1,alpha=240)
            for i,(t,c) in enumerate(lines):
                screen.blit(font_s.render(_fit_text(t,cw-32,font_s),True,c),(bx+16,by+12+i*_lh))
            screen.blit(font_s.render("U / Esc 关闭",True,(140,150,180)),(bx+16,by+chh-16))
        else:
            _title=("分支选择——这条时间线从此处改变" if story_menu=="branch"
                    else "入会决策——选择你的剧情线")
            _max_items=max(1,(MAP_H-16-70)//34)
            _start=max(0,min(story_sel-1,len(story_items)-_max_items))
            _vis=story_items[_start:_start+_max_items]
            chh=70+len(_vis)*34
            bx=(MAP_W-cw)//2; by=max(8,(MAP_H-chh)//2)
            _rounded(screen,(bx,by,cw,chh),(16,18,30),radius=10,outline=(120,130,170),ow=1,alpha=240)
            screen.blit(font_b.render(_fit_text(_title,cw-36,font_b),True,(255,238,150)),(bx+18,by+12))
            for i,(lab,desc,_act) in enumerate(_vis):
                iy=by+40+i*34
                sel=(_start+i==story_sel)
                _rounded(screen,(bx+12,iy,cw-24,30),(60,64,100) if sel else (30,34,56),
                         radius=7,outline=(255,220,120) if sel else (70,78,110),ow=1)
                _dtxt=_fit_text(desc,150,font_s)
                screen.blit(font_b.render(_fit_text(("▶ " if sel else "　 ")+lab,cw-58-font_s.size(_dtxt)[0],font_b),True,
                    (255,240,180) if sel else (210,220,240)),(bx+22,iy+7))
                screen.blit(font_s.render(_dtxt,True,(150,168,205)),
                            (bx+cw-16-font_s.size(_dtxt)[0],iy+10))
            screen.blit(font_s.render(_fit_text("W/S 选择 · E / 回车 确认 · U / Esc 关闭",cw-36,font_s),True,(140,150,180)),
                        (bx+18,by+chh-16))

    def sample_history():
        s=world.get_stats()
        hist["pop"].append(s["alive"])
        hist["gini"].append(_gini([a.wealth for a in world.agents if a.alive]))
        hist["need"].append(sum(s["avg_needs"].values())/len(s["avg_needs"]))
        hist["money"].append(s["money_supply"])

    def _view_off():
        """缩得比视口还小时，世界居中显示的留白偏移（letterbox）。"""
        return (max(0.0,(MAP_W-WMAP_W*zoom)/2.0),max(0.0,(MAP_H-WMAP_H*zoom)/2.0))

    def _s2w(mx,my):
        """窗口坐标 → 世界画布坐标（含缩放与留白偏移）。"""
        ox,oy=_view_off()
        return ((mx-ox)/zoom+cam_x,(my-oy)/zoom+cam_y)

    def _player_hit(mx,my):
        """鼠标是否命中玩家精灵（窗口坐标）。
        以「脚下格中心」为锚点向上留出身体高度，命中半径 18 世界像素按 zoom 折算
        成屏幕像素（下限 10px），保证缩得再小也点得到玩家。"""
        if player is None: return False
        px=OX+player.fx*CELL+CELL//2
        py=OY+player.fy*CELL+CELL//2
        ox,oy=_view_off()
        ax=(px-cam_x)*zoom+ox; ay=(py-cam_y)*zoom+oy
        bx=ax; by=ay-30.0*zoom               # 头顶（身体高度）
        vx,vy=bx-ax,by-ay
        qx,qy=mx-ax,my-ay
        l2=vx*vx+vy*vy
        t=0.0 if l2<=1e-9 else max(0.0,min(1.0,(qx*vx+qy*vy)/l2))
        return math.hypot(qx-vx*t,qy-vy*t)<=max(10.0,18.0*zoom)

    def _clamp_cam():
        nonlocal cam_x,cam_y
        vw=MAP_W/zoom; vh=MAP_H/zoom
        if WMAP_W>vw: cam_x=max(0.0,min(float(WMAP_W-vw),cam_x))
        else: cam_x=0.0
        if WMAP_H>vh: cam_y=max(0.0,min(float(WMAP_H-vh),cam_y))
        else: cam_y=0.0

    def _zoom_at(nz,mx,my):
        """以窗口点 (mx,my) 为锚点缩放：该点下的世界坐标保持不动。"""
        nonlocal zoom,zoom_auto,cam_x,cam_y
        nz=max(0.15,min(3.0,nz))
        wx,wy=_s2w(mx,my)
        zoom=nz; zoom_auto=False
        ox=max(0.0,(MAP_W-WMAP_W*zoom)/2.0); oy=max(0.0,(MAP_H-WMAP_H*zoom)/2.0)
        cam_x=wx-(mx-ox)/zoom; cam_y=wy-(my-oy)/zoom
        _clamp_cam()

    def relayout():
        global WW,WH
        nonlocal screen,zoom,panel_scroll
        WW,WH=_view.size
        _apply_layout()
        screen=_view.screen
        if zoom_auto: zoom=_fit_zoom()
        panel_scroll=0
        _clamp_cam()

    def _center_on_player():
        nonlocal cam_x,cam_y
        px,py=grid_ground(player.pos.x,player.pos.y)
        cam_x=px-MAP_W/(2.0*zoom); cam_y=py-MAP_H/(2.0*zoom)
        _clamp_cam()

    _star_glow_cache={"surf":None,"wh":None}   # 星标光晕小面缓存（64×64，resize 重建）
    _zoom_blit={"key":None,"surf":None}        # zoom≠1 时底图缩放结果缓存（相机/zoom 未变即复用）
    def draw_panel_toggle():
        """右上角星标（🌟）：点它展开/收起玩家数据视窗（默认收起，不挡视野）。"""
        _screen_btns.clear()
        b=pygame.Rect(WW-42,12,30,30)
        if _star_glow_cache["surf"] is None or _star_glow_cache["wh"]!=(WW,WH):
            _g=pygame.Surface((64,64),pygame.SRCALPHA)   # 只画一个 r=17 圆，不再按整窗分配（每帧省约 8MB alloc，估算）
            pygame.draw.circle(_g,(255,210,90,58),(32,32),17)
            _star_glow_cache["surf"]=_g; _star_glow_cache["wh"]=(WW,WH)
        screen.blit(_star_glow_cache["surf"],(b.centerx-32,b.centery-32))
        # FPS 仪表：恒显于星标下方——输入手感是否迟滞直接看这个数（60=满速，<30=机器/规模瓶颈）
        _fps_v=int(clock.get_fps())
        _fps_t=font_s.render("%d FPS"%_fps_v,True,(255,120,110) if _fps_v<30 else (150,168,200))
        screen.blit(_fps_t,(WW-_fps_t.get_width()-14,48))
        # 世界时钟（统一口径 2026-11-29：1 游戏小时 = 2 现实小时，即 1 现实秒 = 0.5 游戏秒）
        _gsec=world._tick*(365*24*3600)//max(1,world.config.ticks_per_year)   # 游戏内经过的秒数
        _wday=_gsec//86400+1; _wr=_gsec%86400
        _clk_t=font_s.render("第%d天 %02d:%02d:%02d"%(_wday,_wr//3600,_wr//60%60,_wr%60),
            True,(150,168,200))
        screen.blit(_clk_t,(WW-_clk_t.get_width()-14,68))
        cx,cy=b.center; pts=[]
        for i in range(10):
            ang=-math.pi/2+i*math.pi/5
            rad=11.0 if i%2==0 else 4.4
            pts.append((cx+rad*math.cos(ang),cy+rad*math.sin(ang)))
        pygame.draw.polygon(screen,(255,214,120),pts)
        pygame.draw.polygon(screen,(255,246,206),pts,1)

        _screen_btns["panel_toggle"]=(b.x,b.y,b.w,b.h)

    def draw_skill_bar():
        """技能栏 HUD（地图底部居中，1-0 十槽）：左键/数字键施放，右键槽位配置。
        槽位配色：剑术=橙（耗精力）、魔法=蓝（耗魔力）；空槽灰。"""
        _pool=_skill_pool()
        _bw2=34; _gap=6
        _total=10*_bw2+9*_gap
        _bx=int((MAP_W-_total)/2); _by=MAP_H-_bw2-14
        _skill_bar_rects.clear()
        for _i in range(10):
            _r=pygame.Rect(_bx+_i*(_bw2+_gap),_by,_bw2,_bw2)
            _skill_bar_rects[_i]=(_r.x,_r.y,_r.w,_r.h)
            _nm=_skillbar[_i]
            _hot=(_skill_menu is not None and _skill_menu.get("slot")==_i)
            _rounded(screen,_r,(30,34,52) if _nm else (18,20,30),radius=7,
                     outline=(226,196,120) if _hot else (70,76,105),ow=2 if _hot else 1)
            _kf=font_s.render(str((_i+1)%10),True,(150,168,200))
            screen.blit(_kf,(_r.x+3,_r.y+2))
            if _nm:
                _sd=_pool.get(_nm)
                _col=(255,150,110) if (_sd and _sd["track"]=="sword") else (120,160,255)
                _nf=font_s.render(_nm[:2],True,_col)
                screen.blit(_nf,(_r.centerx-_nf.get_width()//2,_r.y+13))
                if _sd:
                    _cf=font_s.render("%d%s"%(_sd["cost"],"精" if _sd["cost_type"]=="energy" else "魔"),
                        True,(140,150,175))
                    screen.blit(_cf,(_r.centerx-_cf.get_width()//2,_r.y+_bw2-13))
            else:
                _ef=font_s.render("空",True,(90,96,120))
                screen.blit(_ef,(_r.centerx-_ef.get_width()//2,_r.y+14))

    def draw_skill_menu():
        """技能配置菜单：全技能列表（不设位阶限制）+ 清空；点击项写入槽位并落盘。"""
        if not _skill_menu: return
        _pool=_skill_pool()
        _names=sorted(_pool.keys())
        _items=[(nm,_pool[nm]) for nm in _names]+[(None,None)]   # 末项=清空
        _mw=320; _mh=46+len(_items)*26
        _mx=(WW-_mw)//2; _my=max(20,(WH-_mh)//2)
        _rounded(screen,(_mx,_my,_mw,_mh),(20,24,40),radius=10,outline=(226,196,120),ow=1,alpha=246)
        _ti=font_b.render("槽位 %d · 选择技能（不限位阶）"%((_skill_menu["slot"]+1)%10),True,PAL["gold"])
        screen.blit(_ti,(_mx+14,_my+10))
        _skill_menu_rects.clear()
        for _j,(nm,sd) in enumerate(_items):
            _yy=_my+44+_j*26
            _r=pygame.Rect(_mx+12,_yy,_mw-24,22)
            if _r.collidepoint(pygame.mouse.get_pos()):
                _rounded(screen,_r,(58,66,104),radius=5)
            if nm is None:
                screen.blit(font_s.render("✕ 清空槽位",True,(235,120,110)),(_r.x+10,_yy+3))
            else:
                _lc=(255,150,110) if sd["track"]=="sword" else (120,160,255)
                _lab="%s  %s%d%s  威力%.0f  位阶%d"%(
                    nm,"耗",sd["cost"],"精" if sd["cost_type"]=="energy" else "魔",
                    sd["power"],sd["rank"])
                screen.blit(font_s.render(_lab,True,_lc),(_r.x+10,_yy+3))
            _skill_menu_rects.append((_j,nm,_r))

    def render_frame(with_tooltip=False):
        nonlocal screen
        _floating_rects.clear()
        if _view.size!=(WW,WH): relayout()
        screen=world_surf
        # 可视裁剪区：先算 rect，draw_world 只重绘这块（整幅 blit 的旧路径已去掉）
        vw=min(float(WMAP_W),MAP_W/zoom); vh=min(float(WMAP_H),MAP_H/zoom)
        sx=max(0,min(WMAP_W-int(vw),int(cam_x))); sy=max(0,min(WMAP_H-int(vh),int(cam_y)))
        cw=max(1,min(int(vw),WMAP_W-sx)); ch=max(1,min(int(vh),WMAP_H-sy))
        draw_world((sx,sy,cw,ch))
        # 天气层：确定性天气段（900 tick 一段，hash 定型：晴/雨/雪），雨雪以世界坐标粒子铺在世界上
        _seg=world._tick//900; _ph=world._tick%900
        _wt=_hash2(_seg*3+5,201)
        _inten=max(0.0,min(1.0,_ph/70.0,(900-_ph)/70.0))
        if _inten>0 and _wt>=0.42:
            _snow=_wt>=0.72
            _n=int((70 if _snow else 110)*_inten)
            overlay.set_clip((sx,sy,cw,ch))
            overlay.fill((0,0,0,0),(sx,sy,cw,ch))
            for _i in range(_n):
                _h1=_hash2(_i*29+1,211); _h2=_hash2(_i*31+2,213)
                if _snow:
                    _px=sx+int((_h1*cw+world._tick*(1.2+_h2*0.8))%cw)
                    _py=sy+int((_h2*ch+world._tick*(0.5+_h1*0.4))%ch)
                    _px+=int(math.sin((world._tick+_i*40)*0.15)*2)
                    pygame.draw.circle(overlay,(236,244,252,200),(_px,_py),2)
                else:
                    _px=sx+int((_h1*cw+world._tick*(3.0+_h2*1.5))%cw)
                    _py=sy+int((_h2*ch+world._tick*(6.5+_h1*2.5))%ch)
                    pygame.draw.line(overlay,(176,200,228,150),(_px,_py),(_px-2,_py-9),1)
            screen.blit(overlay,(sx,sy),(sx,sy,cw,ch))
        _hx,_hy=pygame.mouse.get_pos()          # 鼠标下的地块高亮，告诉用户地图可点可拖
        if _hx<MAP_W and _hy<MAP_H:
            _wmx,_wmy=_s2w(_hx,_hy)
            _hg=screen_to_grid(_wmx,_wmy)
            if _hg:
                _cx,_cy=tile_center(_hg[0],_hg[1])
                pygame.draw.polygon(screen,(255,242,190),
                    [(_cx,_cy-TH2),(_cx+TW2,_cy),(_cx,_cy+TH2),(_cx-TW2,_cy)],2)
        if click_fx[2]>0:
            click_fx[2]-=1
            _pcx,_pcy=tile_center(click_fx[0],click_fx[1])
            _st=12-click_fx[2]; _pw=10+2*_st; _ph=5+_st
            pygame.draw.polygon(screen,(255,236,150),
                [(_pcx,_pcy-_ph),(_pcx+_pw,_pcy),(_pcx,_pcy+_ph),(_pcx-_pw,_pcy)],2)
        screen=_view.screen
        screen.fill((8,10,16))
        # 按缩放比重绘地块：从世界画布取可视裁剪区，缩放到视口尺寸。
        # zoom<1 用 smoothscale（缩小平滑）；zoom>1 用最近邻（放大保像素感）；zoom=1 直 blit。
        dw=max(1,min(MAP_W,int(round(cw*zoom)))); dh=max(1,min(MAP_H,int(round(ch*zoom))))
        ox,oy=_view_off()
        if abs(zoom-1.0)<1e-6:
            screen.blit(world_surf,(int(ox),int(oy)),(sx,sy,cw,ch))
        else:
            # 相机与 zoom 均未变时复用上一帧缩放结果（读 UI/挂机观测时缩放开销归零）；
            # 实体动画由上层独立重绘，此缓存只针对底图缩放（zoom≠1 路径才有此开销）。
            # 相机与 zoom 均未变时复用上帧缩放结果；缓存键必须含仿真时刻——
            # world_surf 每帧都在重绘实体，键不含时刻则镜头静止时实体全部冻结成残影（2026-11-28 回归修复）
            _ck=(sx,sy,cw,ch,round(zoom,4),dw,dh,world._tick,round(render_frac,3))
            if _zoom_blit["key"]!=_ck:
                _crop=world_surf.subsurface((sx,sy,cw,ch))
                # 整数倍预降采样（最近邻，保像素感）再 smoothscale：把每帧缩放开销压回基线
                _f=1
                while zoom*_f<=0.5 and _f<4: _f*=2
                if _f>1:
                    _crop=pygame.transform.scale(_crop,(max(1,cw//_f),max(1,ch//_f)))
                _zoom_blit["surf"]=(pygame.transform.smoothscale(_crop,(dw,dh)) if zoom*_f<1.0
                         else pygame.transform.scale(_crop,(dw,dh)))
                _zoom_blit["key"]=_ck
            screen.blit(_zoom_blit["surf"],(int(ox),int(oy)))
        if not panel_open:
            # 角色屏打开时，其余 HUD 一律让位：否则目标卡/事件横幅会压在角色屏上面
            draw_player_status_bar(); draw_feed_line()
            draw_event_banner(); draw_help_button()   # 任务通知栏已废除：任务列表改 J 大弹窗（2026-11-29）
        draw_panel_toggle()
        if not panel_open: draw_skill_bar()    # 技能栏（角色屏打开时让位）
        if panel_open: draw_character_screen()
        draw_skill_menu()
        draw_goals_popup()                     # 任务列表大弹窗（J/TAB；模组浮层最后画）
        draw_story_menu()
        if with_tooltip and not panel_open: draw_tooltip()
        draw_help_dialog(); draw_context_menu()
        if death_note is not None:             # 玩家死亡结算：暗场 + 死因 + 出路（Esc=旁观/F5=重开）
            # 注：GUI 1:1 时间下寿命路径不可达（约 26 亿 tick），此 UI 保留给未来战斗致死系统。
            _dd=_dim_surface(WW,WH,(20,4,8,190)); screen.blit(_dd,(0,0))
            _t1=load_cjk_font(34,display=True)
            _s1=_t1.render("生命归零",True,(255,120,110))
            screen.blit(_s1,((WW-_s1.get_width())//2,int(WH*0.40)))
            _cause={"hp_overdraw":"寿命透支"}.get(
                death_note,death_note)
            _t2=load_cjk_font(17)
            _s2=_t2.render("死因：%s"%_cause,True,(230,226,238))
            screen.blit(_s2,((WW-_s2.get_width())//2,int(WH*0.40)+56))
            _t3=load_cjk_font(15)
            _s3=_t3.render("F5 重开新世界 · Esc 旁观世界继续",True,(210,200,170))
            screen.blit(_s3,((WW-_s3.get_width())//2,int(WH*0.40)+92))
        _view.present()

    _center_on_player()

    if screenshot or map_shot:
        _seng=getattr(world,"story_engine",None)
        if screenshot and _seng is not None and auto_story:
            _ok,_msg=story_mod.story_join(world,_seng.offers()[0])
            print("[auto-story] %s"%_msg)          # 验收注入：自动入线
        for _ in range(max_ticks or 600):
            note_events(world.tick()); sample_history()
        for _ in range(8): sample_history()
        del fx[:-8]
        if screenshot and _seng is not None and auto_story:
            _story_open()                          # 验收注入：打开剧情菜单
        if screenshot:
            render_frame()
            if os.environ.get("SRDEMO_DUMP"):
                pygame.image.save(_view.screen,os.environ["SRDEMO_DUMP"])
            pygame.image.save(_view.screen,screenshot)
            print("Screenshot saved: %s (tick=%d)"%(screenshot,world._tick))
        if map_shot:
            # 无 HUD 整图导出：把整幅世界（海/岛/地形/道路/建筑/资源/居民/玩家）
            # 按 1:1 画进 world_surf 全幅，再单独存盘——不碰 _view.screen，
            # 故属性面板/图例/事件横幅/故事菜单/tooltip/鼠标悬停高亮一律不进来。
            screen=world_surf
            draw_world((0,0,WMAP_W,WMAP_H))       # 全幅 rect：与 zoom/相机无关
            screen=_view.screen
            pygame.image.save(world_surf,map_shot)
            print("Map shot saved: %s (tick=%d, %dx%d)"%(map_shot,world._tick,WMAP_W,WMAP_H))
        pygame.quit(); return world

    while running:
        for ev in pygame.event.get():
            if _view.handle_event(ev, allow_esc=(story_menu is None and not help_dialog and ctx_menu is None)):
                if ev.type==pygame.QUIT: running=False
                continue
            elif ev.type==pygame.KEYDOWN:
                if death_note is not None:          # 死亡结算态：Esc=旁观，F5=重开，其余全部吞掉
                    if ev.key==pygame.K_ESCAPE: death_note=None
                    elif ev.key!=pygame.K_F5: continue
                if story_menu is not None:
                    # 菜单态吞掉按键：W/S/E 不再触发热力图/存档/交互
                    if ev.key in (pygame.K_u,pygame.K_ESCAPE): story_menu=None
                    elif ev.key in (pygame.K_UP,pygame.K_w): story_sel=max(0,story_sel-1)
                    elif ev.key in (pygame.K_DOWN,pygame.K_s):
                        story_sel=min(len(story_items)-1,story_sel+1)
                    elif ev.key in (pygame.K_e,pygame.K_RETURN,pygame.K_SPACE):
                        if story_menu=="info":
                            story_menu=None
                        elif story_items:
                            _lab,_desc,_act=story_items[max(0,story_sel)]
                            _ok,_m=(story_mod.story_join(world,_act[1])
                                    if _act[0]=="join" else story_mod.story_decide(world,_act[1]))
                            _quest_on("story_join" if _act[0]=="join" else "story_decide")
                            feed.append(("✓ " if _ok else "✗ ")+_m)
                            if _ok:
                                spawn_fx(int(round(player.fx)),int(round(player.fy)),
                                         "★",(255,230,120))
                            _story_open()
                    continue
                if ctx_menu is not None:            # 上下文菜单：数字/↑↓/回车 选择，ESC 关
                    if ev.key==pygame.K_ESCAPE: ctx_menu=None
                    elif ev.key in (pygame.K_UP,pygame.K_w):
                        ctx_sel=max(0,ctx_sel-1)
                    elif ev.key in (pygame.K_DOWN,pygame.K_s):
                        ctx_sel=min(len(ctx_menu)-1,ctx_sel+1)
                    elif ev.key in (pygame.K_RETURN,pygame.K_e,pygame.K_SPACE):
                        _exec_context(ctx_sel)
                    elif pygame.K_1<=ev.key<=pygame.K_9:
                        _i=ev.key-pygame.K_1
                        if _i<len(ctx_menu): _exec_context(_i)
                    continue
                if help_dialog:                     # 弹窗态：H/F1/ESC 关；←/→ 切 Tab；重绑定捕获
                    if rebind_action is not None:
                        if ev.key==pygame.K_ESCAPE:
                            rebind_action=None
                        else:
                            settings.setdefault("keybinds",{})[rebind_action]=int(ev.key)
                            save_settings(settings)
                            KEYACT.clear(); KEYACT.update(_build_keyact())
                            rebind_action=None
                            feed.append("键位已更新")
                    elif ev.key in (pygame.K_h,pygame.K_F1,pygame.K_ESCAPE):
                        help_dialog=False
                    elif ev.key in (pygame.K_LEFT,pygame.K_RIGHT):
                        help_tab="settings" if help_tab=="keys" else "keys"
                    continue
                if not build_mode and not panel_open and pygame.K_0<=ev.key<=pygame.K_9:
                    _cast_slot(9 if ev.key==pygame.K_0 else ev.key-pygame.K_1)   # 战斗按键：1-0=技能栏
                    continue
                if panel_open and ev.key==pygame.K_ESCAPE:
                    _act_char_close(); continue
                _hit=KEYACT.get(ev.key)
                if _hit is not None: _hit[1]()
            elif ev.type==pygame.MOUSEBUTTONDOWN and ev.button in (4,5):
                _mx,_my=ev.pos
                if help_dialog and _help_dlg_rect().collidepoint(_mx,_my):
                    settings_scroll+=(-40 if ev.button==4 else 40)   # 弹窗内滚轮=滚设置键位列表
                    continue
                if _mx>=MAP_W and _my<MAP_H:
                    panel_scroll+=(-48 if ev.button==4 else 48)   # 面板上滚轮=滚动面板
                elif _mx<MAP_W and _my<MAP_H:
                    _zoom_at(zoom*(1.18 if ev.button==4 else 1.0/1.18),_mx,_my)
            elif ev.type==pygame.MOUSEBUTTONDOWN and ev.button in (1,2,3):
                if _skill_menu is not None:            # 技能配置菜单吞掉全部点击
                    for _j,_nm,_r in _skill_menu_rects:
                        if _r.collidepoint(ev.pos):
                            _assign_slot(_skill_menu["slot"],_nm); _skill_menu=None; break
                    else:
                        _skill_menu=None               # 点外部=关闭
                    continue
                if ev.pos[0]<MAP_W and ev.pos[1]<MAP_H:
                    if ev.button==3 and not panel_open:   # 右键技能槽=打开配置菜单
                        for _i,_r in _skill_bar_rects.items():
                            if pygame.Rect(_r).collidepoint(ev.pos):
                                _skill_menu={"slot":_i}; break
                        if _skill_menu is not None: continue
                    if ctx_menu is not None and _ctx_ui_hit(*ev.pos): continue
                    if _help_ui_hit(*ev.pos): continue   # 弹窗 UI 吞掉点击（不进拖拽）
                _btn_hit=False
                if ev.button==1 and not _btn_hit and _skill_bar_rects and not panel_open:   # 左键技能槽=施放
                    for _i,_r in _skill_bar_rects.items():
                        if pygame.Rect(_r).collidepoint(ev.pos):
                            _cast_slot(_i); _btn_hit=True; break
                if ev.button==1 and _char_btns:            # 角色屏按钮（屏幕坐标，优先于星标）
                    for _bid,_r in list(_char_btns.items()):
                        if pygame.Rect(_r).collidepoint(ev.pos):
                            _btn_act.get(_bid,lambda:None)(); _btn_hit=True; break
                if ev.button==1 and not _btn_hit and _screen_btns:          # 屏幕坐标按钮（星标·修复点击无效）
                    for _bid,_r in list(_screen_btns.items()):
                        if pygame.Rect(_r).collidepoint(ev.pos):
                            _btn_act.get(_bid,lambda:None)(); _btn_hit=True; break
                if ev.button==1 and not _btn_hit and _btn_rects:   # 玩家卡按钮（面板局部坐标换算）
                    _lx,_ly=ev.pos[0]-MAP_W,ev.pos[1]+panel_scroll
                    for _bid,_r in list(_btn_rects.items()):
                        if _lx>=0 and pygame.Rect(_r).collidepoint(_lx,_ly):
                            _btn_act.get(_bid,lambda:None)(); _btn_hit=True; break
                if _btn_hit: continue
                if any(pygame.Rect(_r).collidepoint(ev.pos) for _r in _floating_rects): continue
                if ev.button==1 and _player_hit(*ev.pos):
                    drag_mode="player"               # 命中玩家 → 拖拽走位（不动相机）
                else:
                    drag_mode="cam"                  # 其余一律相机平移（右/中键永不触发走位）
                drag=[ev.pos[0],ev.pos[1],cam_x,cam_y,ev.button,False,drag_mode]
            elif ev.type==pygame.MOUSEBUTTONUP and ev.button in (1,2,3):
                if drag is not None and drag[4]==1 and not drag[5]:
                    _do_click(ev.pos)                  # 没拖动过 → 当作一次点击
                elif drag is not None and drag[5]:
                    if drag[4]==1 and drag[6]=="player":
                        player_move_target=_drag_target  # 拖玩家松手 → 记录走位目标（不驻留相机）
                    else:
                        cam_hold=True                      # 真拖动过 → 松手停镜，不弹回玩家
                        cam_hold_pos=(player.fx,player.fy)
                drag=None
                _drag_target=None
            elif ev.type==pygame.MOUSEMOTION and drag is not None:
                _dx=ev.pos[0]-drag[0]; _dy=ev.pos[1]-drag[1]
                if not drag[5] and (abs(_dx)>4 or abs(_dy)>4):
                    drag[5]=True                       # 超过阈值才算拖拽，不吞掉正常点击
                if drag[5]:
                    if drag[6]=="player":
                        _wx,_wy=_s2w(ev.pos[0],ev.pos[1])   # 拖玩家：实时更新目标格
                        _drag_target=screen_to_grid(_wx,_wy)
                    else:
                        cam_x=drag[2]-_dx/zoom; cam_y=drag[3]-_dy/zoom
                        _clamp_cam()
        keys=pygame.key.get_pressed()
        dx=((1 if keys[pygame.K_RIGHT] or keys[pygame.K_d] else 0)
            -(1 if keys[pygame.K_LEFT] or keys[pygame.K_a] else 0))
        dy=((1 if keys[pygame.K_DOWN] or keys[pygame.K_s] else 0)
            -(1 if keys[pygame.K_UP] or keys[pygame.K_w] else 0))
        if story_menu is not None or help_dialog or ctx_menu is not None:
            dx=dy=0          # 弹窗/菜单态：封锁方向键移动（W/S 在菜单里是导航）
        if dx!=0 or dy!=0: player_move_target=None   # 键盘优先：拖拽走位目标让位给方向键
        _dt=clock.tick(60)/1000.0                  # 渲染恒 60fps：输入/浮字/悬停与仿真解耦
        # —— 玩家位移：渲染帧级连续推进 ——
        # 旧实现把位移放在 sim tick 循环里（1tps 下最快 1 秒落地一次、单次 4 格），
        # 再叠一层 _render_xy 的 tick 插值，观感就是「按键后先不动、然后瞬移」。
        # 现改为每帧按 dt 推进，位置当帧即用于渲染，输入到画面 0 帧延迟。
        _moved=0.0
        if not paused and player.alive:            # 玩家已死亡：位移一律拒绝（游魂模式只旁观）
            if dx!=0 or dy!=0:
                _moved=player.move_step(dx,dy,player.speed*_dt,world.size)
            elif (player_move_target is not None and story_menu is None
                  and not help_dialog and ctx_menu is None):
                _moved=_step_toward(player_move_target[0],player_move_target[1],_dt)
        if _moved>0.0:
            player_walk_phase=(player_walk_phase+_moved*0.5)%1.0
            _running=(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]) and (dx!=0 or dy!=0)
            _now_ms=pygame.time.get_ticks()   # 模块级毫秒时钟（Clock 无 get_ticks，误用即主循环首帧崩溃）
            if player_happy_until>_now_ms:
                player_anim_state="happy"   # 正反馈未播完：优先播完 happy 循环
            else:
                player_anim_state="run" if _running else "walk"
        else:
            player_walk_phase=0.0          # 停止即归零：站定回落 idle 帧（修复首次移动后永久播走路帧）
            _now_ms=pygame.time.get_ticks()
            player_anim_state="happy" if player_happy_until>_now_ms else "idle"
        if cam_hold and (abs(player.fx-cam_hold_pos[0])>1e-6 or abs(player.fy-cam_hold_pos[1])>1e-6):
            cam_hold=False                     # 玩家一移动：驻留结束，恢复软跟随
        if drag is None and not cam_free and not cam_hold and world.player:   # 相机软跟随玩家（自由镜头/拖拽/驻留时让位）
            _px,_py=grid_ground(player.fx,player.fy)
            if dx or dy:                       # 视线前导：朝行进方向轻微让出视野（2%，过大即「晃动」主因）
                _n=math.hypot(dx,dy); _lead=(MAP_W/zoom)*0.02
                _px+=dx/_n*_lead; _py+=dy/_n*_lead
            _tx=_px-MAP_W/(2.0*zoom); _ty=_py-MAP_H/(2.0*zoom)
            _k=min(1.0,_dt*8.0)                # 跟随增益 14→8：抑制变向/停步时的镜头甩动
            cam_x+=(_tx-cam_x)*_k; cam_y+=(_ty-cam_y)*_k
            _clamp_cam()
        if paused: _acc=0.0                        # 暂停不累积，防解除后爆冲
        else: _acc+=_dt
        _need=1.0/max(1,speed)                     # 1:1 现实流速：speed=1 → 1 真实秒 = 1 sim tick
        _sim=0
        while _acc>=_need and running and _sim<=speed*2+2:   # 掉帧上限，防螺旋追赶
            _acc-=_need; _sim+=1
            _prev_pos[player.pid]=(player.fx,player.fy)
            for _aa in world.agents:
                if _aa.alive: _prev_pos[_aa.aid]=(_aa.fx,_aa.fy)
            if dx!=0 or dy!=0 or player_move_target is not None:
                if player.energy<5: player.rest()   # 精力枯竭：每秒强制休息一次（沿用 tick 口径）
            note_events(world.tick()); sample_history()
            for _tr in getattr(world,"last_goal_transitions",[]) or []:
                if _tr["status"]=="active":
                    feed.append("★ 新目标：%s"%_tr["title"])
                    spawn_fx(int(round(player.fx)),int(round(player.fy)),"★",(255,230,120))
                else:
                    _ic={"completed":"✓","failed":"✗","expired":"⌛"}.get(_tr["status"],"·")
                    feed.append("%s %s %s"%(_ic,_tr["title"],_tr.get("reason","")))
                    if _tr["status"]=="completed":
                        player.gain_xp("soul",2)     # 三成长·灵魂：目标达成
                        if _tr.get("gtype")=="element_resonance":
                            player.gain_xp("magic",30)   # 元素共鸣：bug 级特性的稀有厚酬
                        if show_eventfx:
                            spawn_fx(int(round(player.fx)),int(round(player.fy)),"✓",(130,255,160))
            if max_ticks and world._tick>=max_ticks: running=False
        if _sim>2: _acc=0.0                        # 积压丢弃（实时语义，不螺旋追赶）
        if player.alive and player.age>=world.player_lifespan() and not _life_warned:
            _life_warned=True
            feed.append("⚠ 寿限已到：每秒 -2 HP——提升任一线阶位可延寿（K 键看寿命/年龄）")
            spawn_fx(int(round(player.fx)),int(round(player.fy)),"⚠",(255,120,110))
        render_frac=min(1.0,max(0.0,_acc/_need)) if not paused else 0.0
        for f in fx: f["age"]+=1
        fx=[f for f in fx if f["age"]<f["ttl"]]
        render_frame(with_tooltip=True)
    pygame.quit()
    return world

def build_demo_config(agents=None, world_size=None, resources=None, buildings=None, seed=0):
    """按人口规模配平世界。

    硬约束：_regenerate_resources 把资源总量锁在 size²×16%，
    因此 1000 人必须配上约 200×200 的图（上限 3200），否则资源不够必然饥荒。
    资源密度（用户口径 2026-11-29「地图上要放很多采集物」）：350 资源 / 30 人 ≈ 11.7 每人。
    agents=None 时沿用旧默认人口（60×60/30/8）。
    """
    if agents is None:
        return WorldConfig(world_size=world_size or 60,initial_agents=30,
            initial_resources=resources if resources is not None else 350,
            initial_buildings=buildings if buildings is not None else 8,seed=seed)
    n=max(1,int(agents))
    ws=int(world_size) if world_size is not None else max(60,int(math.ceil(math.sqrt(n*40.0))))
    cap=int(ws*ws*0.16)
    want=int(resources) if resources is not None else int(round(n*350.0/30.0))
    res=min(want,cap)
    bld=int(buildings) if buildings is not None else max(8,n//4)
    cfg=WorldConfig(world_size=ws,initial_agents=n,initial_resources=res,
        initial_buildings=bld,seed=seed)
    cfg._demo_note={"requested_resources":want,"resource_cap":cap,"capped":want>cap}
    return cfg

def _print_demo_note(cfg):
    note=getattr(cfg,"_demo_note",None)
    if note and note.get("capped"):
        print("[warn] 资源需求 %d 超过本图上限 %d（size²×16%%），已截为上限；\n"
              "       人口密度过高会导致饥荒，请同时放大 --world-size。"
              % (note["requested_resources"],note["resource_cap"]))

def run_headless(ticks=1000, verbose=False, seed=0, config=None, start_tick=0):
    config=config or WorldConfig(world_size=60,initial_agents=30,initial_resources=80,initial_buildings=8,seed=seed)
    world=NohnWorld(config)
    if start_tick>0:
        print("[era] 纪元预演：快进 %d tick…"%start_tick,flush=True)
        world.demo_ff=True
        _lr=0
        for _ in range(start_tick):
            world.tick()
            if world._tick-_lr>=world.config.ticks_per_year*5:
                _replenish_era_population(world); _lr=world._tick
        world.demo_ff=False
    _replenish_era_population(world)              # 世代补齐（headless 同口径）
    t0=time.time()
    for i in range(ticks):
        world.tick()
        if verbose and (i+1)%100==0:
            s=world.get_stats()
            print("Tick %d: Pop=%d AvgW=%.1f Phys=%.0f Safe=%.0f Know=%.1f Resid=%.2e"%(
                i+1,s["alive"],s["avg_wealth"],s["avg_needs"]["physiology"],s["avg_needs"]["safety"],
                s["avg_knowledge"],s["money_residual"]))
    el=time.time()-t0; s=world.get_stats(); r=world.get_simulation_metrics()
    print("\n=== Simulation Complete (%d ticks, %.1fs, seed=%d) ==="%(ticks,el,seed))
    print("State hash (sha256): %s"%world.state_hash())
    print("Population: %d alive / %d dead  Births: %d  Deaths: %d"%(s["alive"],s["dead"],s["births"],s["deaths"]))
    print("Wealth: %.0f total / %.1f avg  Created: %.0f  Trades: %d"%(s["total_wealth"],s["avg_wealth"],s["wealth_created"],s["total_trades"]))
    print("Money: supply=%.0f treasury=%.0f inflation=%.4f violations=%d"%(
        s["money_supply"],s["treasury"],s["inflation_rate"],s["violations"]))
    print("Conservation residual: %.3e  (=0 时 Σwealth+treasury+inflation_created+genesis_unallocated == money_supply)"%s["money_residual"])
    print("Knowledge: %.1f  Creativity: %.1f  Total memories: %d"%(s["avg_knowledge"],s["avg_creativity"],s["total_memory"]))
    needs_str="  ".join("%s=%.0f"%(NEED_LABELS_CN[i],s["avg_needs"][n]) for i,n in enumerate(FIVE_LAYER_NEEDS))
    print("Five-layer needs:",needs_str)
    print("\nSimulation self-metrics (NOT constitutional audit): %.1f/100"%r["overall_score"])
    for dim,sc in r["dimensions"].items(): print("  %s: %.1f"%(dim,sc))
    return world

def verify_determinism(ticks=300, seed=42, agents=None, world_size=None):
    """同 (config, seed) 跑两遍互相独立的世界，比对状态指纹——对外可复现性的当场证据。"""
    def run_once():
        w=NohnWorld(build_demo_config(agents=agents,world_size=world_size,seed=seed))
        for _ in range(ticks): w.tick()
        return w.state_hash()
    h1,h2=run_once(),run_once()
    ok=(h1==h2)
    print("=== Determinism verification (seed=%d, %d ticks) ==="%(seed,ticks))
    print("  run#1 state hash: %s"%h1)
    print("  run#2 state hash: %s"%h2)
    print("  VERDICT: %s"%("PASS - identical byte-for-byte" if ok else "FAIL - world is not reproducible"))
    return ok

def print_constitutional_audit(world):
    """对本世界跑宪法级 25 项审计并打印结论。

    演示层不改写、不豁免任何一项：未通过就是未通过。
    下面三段「如实声明」是**原因说明**，不是申诉——记录的是演示层的真实边界。
    """
    try:
        report=world.run_constitutional_audit()
    except Exception as exc:
        print("=== 宪法审计无法执行：%s"%exc)
        print("  审计层 audit_engine 依赖 system/（鉴权六层自测 + 可选二阶因果内核）。")
        print("  请在仓库根目录运行：python demo/virtual_world.py --headless --ticks N --audit")
        return None
    print("\n"+report.summary())
    print("\n--- 宪法侧状态（不进入 state_hash，仅供审计与取证）---")
    print(json.dumps(world.export_constitution_state(),ensure_ascii=False,indent=2,default=str))
    print("\n--- 演示层如实声明：以下未通过项是真实结论，不是待修 bug ---")
    print("  1) interoperable / economic_compliance：本演示世界是封闭虚拟经济，")
    print("     未与现实法币 1:1 锚定、无现实赎回通道、未接入预言机；")
    print("     宪法层据此在「并网审查（第九条）」与「经济法」两层判失败。")
    print("     让它们通过的正确做法是接入 system/ 的真实经济实现，而不是改判定。")
    print("  2) identity_compliance：演示层不生成真实 Ed25519 密钥对（依赖 cryptography），")
    print("     也不拿随机字节冒充公钥（那只是形式合规），故公钥绑定校验失败。")
    print("     真实密钥链路见 system/keys.py。")
    print("  3) auth_security / causal_second_perspective：由审计层对 system/ 自测，")
    print("     与本演示世界的逻辑无关（审计层使用 :memory: 隔离账本，不碰本世界账本）。")
    return report

if __name__=="__main__":
    import argparse, sys, os
    try: sys.stdout.reconfigure(encoding="utf-8")   # Windows 控制台默认 GBK，会把中文输出打成乱码
    except Exception: pass
    ap=argparse.ArgumentParser(description="Second Reality v2.0 - Virtual World Model (Anime 2.5D)")
    ap.add_argument("--headless",action="store_true",help="run without GUI")
    ap.add_argument("--ticks",type=int,default=1000,help="ticks to simulate (headless / determinism / screenshot)")
    ap.add_argument("--seed",type=int,default=0,help="world RNG seed; same seed + same config => reproducible")
    ap.add_argument("--era",metavar="KEY",default=None,
        help="开局纪元 key（genesis/theocracy/schism/academy/mingyir/ayyas/alpha）。"
             "纪元=快进至该纪元 start_tick 的已演化世界；GUI 未指定时先弹纪元选择界面")
    ap.add_argument("--route",choices=["magic","sword"],default=None,
        help="开局修炼路线（magic=法师 / sword=剑士）；GUI 未指定时弹选择界面")
    ap.add_argument("--metrics",action="store_true",
        help="print machine-readable simulation self-metrics (NOT the constitutional 25-dim audit)")
    ap.add_argument("--verify-determinism",action="store_true",
        help="run two independent same-seed worlds and compare state hashes")
    ap.add_argument("--audit",action="store_true",
        help="run the 25-dim constitutional audit (audit_engine.SecondPerspectiveAuditor) "
             "on the simulated world; unmet dimensions are reported as-is")
    ap.add_argument("--auto-story",action="store_true",
                    help="screenshot 模式：自动入线并打开剧情菜单（GUI 验收用）")
    ap.add_argument("--screenshot",metavar="PATH",
        help="render one frame to PNG and exit (no display needed: forces SDL_VIDEODRIVER=dummy)")
    ap.add_argument("--map-shot",metavar="PATH",default=None,
        help="export the whole world map (3600x3600, no HUD) to PNG and exit "
             "(can be combined with --screenshot; no display needed: forces SDL_VIDEODRIVER=dummy)")
    ap.add_argument("--ui-preview",metavar="DIR",default=None,
        help="生成开局四屏预览图（纪元星图 / 性别 / 抽签揭示 / 路线选择）到 DIR 后退出")
    ap.add_argument("--agents",type=int,default=None,
        help="人口规模（如 1000）。给定后自动配平 world-size / 资源 / 建筑；不给定则沿用旧默认 30")
    ap.add_argument("--world-size",type=int,default=None,help="地图边长（格）；1000 人建议 200")
    ap.add_argument("--resources",type=int,default=None,help="初始资源数（默认按人口配平，受 size²×16%% 上限约束）")
    ap.add_argument("--buildings",type=int,default=None,help="初始建筑数")
    ap.add_argument("--tps",type=int,default=1,help="GUI 每秒 sim tick 数；1=1:1 现实流速（一秒等于一秒）")
    ap.add_argument("--fullscreen",action="store_true",
                    help="GUI 直接全屏启动（F11 / Alt+Enter 随时切换，ESC 退出全屏）")
    ap.add_argument("--window",metavar="WxH",default=None,
                    help="GUI 初始窗口尺寸，如 1600x900；默认按屏幕 92%% 取最大等比窗口")
    args=ap.parse_args()
    demo_cfg=build_demo_config(agents=args.agents,world_size=args.world_size,
        resources=args.resources,buildings=args.buildings,seed=args.seed)
    # GUI 渲染器的地图边长写死在 WORLD_SIZE（tile_center 按该常量算屏幕坐标）。
    # 若 config 的 world_size 与它不一致（默认 build_demo_config 给 60），投射后大半智能体
    # 会落在画布外——看得见的世界与跑着的世界不一致，这是"演示骗人"的典型形态。
    # 故 GUI 路径强制地图边长 = WORLD_SIZE，并把资源压在上限内；要跑别的尺寸请加 --headless。
    if (not args.headless) and args.world_size is None:
        demo_cfg=build_demo_config(agents=args.agents,world_size=WORLD_SIZE,
            resources=args.resources,buildings=args.buildings,seed=args.seed)
        print("[info] GUI 演示的地图锁定 %d×%d（渲染器常量）；初始资源 %d，再生上限 %d。"
              "算力更大的世界请用 --headless --world-size N。"
              % (WORLD_SIZE,WORLD_SIZE,demo_cfg.initial_resources,
                 int(WORLD_SIZE*WORLD_SIZE*0.16)))
    if args.verify_determinism:
        raise SystemExit(0 if verify_determinism(ticks=args.ticks,seed=args.seed,
            agents=args.agents,world_size=args.world_size) else 1)
    if not args.headless:
        demo_cfg.ticks_per_year=GUI_TPY   # GUI：游戏时钟 1:1 现实（1 秒=1 秒，年龄不每秒跳）
    if args.era is not None and EraCalendar.get_era(args.era) is None:
        raise SystemExit("未知纪元：%s（可选：%s）"%(
            args.era,",".join(e["key"] for e in EraCalendar.ERAS)))
    if args.ui_preview:
        render_ui_previews(args.ui_preview, seed=args.seed)
        raise SystemExit(0)
    if args.screenshot or args.map_shot:
        os.environ.setdefault("SDL_VIDEODRIVER","dummy")   # 必须在 pygame.init() 之前设置
        if args.window: os.environ["SRDEMO_WINDOW"]=args.window
        run_gui(tps=args.tps,seed=args.seed,max_ticks=args.ticks,screenshot=args.screenshot,config=demo_cfg,
                auto_story=args.auto_story,route=args.route or "magic",auto_birth=True,
                map_shot=args.map_shot,
                start_tick=EraCalendar.get_era(args.era)["start_tick"] if args.era else 0)
        raise SystemExit(0)
    _print_demo_note(demo_cfg)
    if args.window: os.environ["SRDEMO_WINDOW"]=args.window
    if args.headless:
        world=run_headless(args.ticks,verbose=True,seed=args.seed,config=demo_cfg,
                           start_tick=EraCalendar.get_era(args.era)["start_tick"] if args.era else 0)
    else:
        # 开局四屏全部在主窗内完成（单窗口状态机 2026-11-22）：纪元选择由 run_gui 承载
        world=run_gui(tps=args.tps,seed=args.seed,config=demo_cfg,fullscreen=args.fullscreen,
                      era=args.era,route=args.route)
    if args.metrics:
        print(json.dumps(world.get_simulation_metrics(),ensure_ascii=False,indent=2,default=str))
    if args.audit:
        print_constitutional_audit(world)