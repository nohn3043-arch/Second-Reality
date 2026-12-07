<div align="center">
  <img src="assets/banner.png" alt="Second Reality Distributed System 横幅" width="100%" />
</div>

<p align="center">
  <img src="https://img.shields.io/badge/metaverse-D4AF37?style=flat-square" alt="metaverse" />
  <img src="https://img.shields.io/badge/infrastructure-D4AF37?style=flat-square" alt="infrastructure" />
  <img src="https://img.shields.io/badge/constitution-D4AF37?style=flat-square" alt="constitution" />
  <img src="https://img.shields.io/badge/second--perspective-D4AF37?style=flat-square" alt="second-perspective" />
</p>

<p align="center">
  <em>虚拟世界与元宇宙基础设施基座</em>
</p>

<p align="center">
  <a href="README.md">English</a> | 简体中文
</p>

<div style="max-width: 1100px; margin: 0 auto; padding: 0 16px; font-family: 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif; color: #2b2b2b; line-height: 1.8;">

## ✦ 关于

<p style="font-size: 16px; line-height: 1.9; color: #2F2F2F; margin: 0 0 24px;">
  <strong>SECOND REALITY DISTRIBUTED SYSTEM</strong> 是一个可运行的虚拟世界与元宇宙基础设施基座，以"宪法 — 法律 — 桥"三级栈组织，并在其下配有真实实现层（<code>system/</code>）。它交付：
</p>

<ul>
  <li><strong>端到端的账户与世界运行时</strong> —— 持久化哈希链账本、≥2/3 公投共识、需求驱动智能体、无头 tick 循环、REST + WebSocket API，以及多层账户系统（凭据 → 会话 → 分级授权 → 社交恢复）已被真正打通。</li>
  <li><strong>第二视角认知审计器</strong>作为中立裁判 —— 一套 25 维合规审查（含一个功能性执行的认证安全维度与五个原始框架维度），可按需对任意世界实例运行。</li>
  <li><strong>地理分布式就绪</strong> —— 混合逻辑时钟、带迁移交接的空间分片、AOI 增量同步、带 Merkle 差异合并的分区守护，以及分层共识（数据中心内快环 + 跨数据中心 epoch），全部走真实 TCP，并经 3 节点本地集群冒烟测试验证。</li>
  <li><strong>AR / 边缘接入</strong> —— 用于设备凭据登录、AOI 视口同步与跨数据中心迁移的 Edge SDK，另有漫游、账户抽象与密钥轮换模块。</li>
</ul>

<p><strong>跨世界互通的设计目标</strong></p>
<ul>
  <li><strong>数字身份通行。</strong> 用户用同一个数字身份进入已接入的虚拟世界，免去逐个注册账户。</li>
  <li><strong>各世界资产统一管理。</strong> 用户可在一个界面查看和管理自己在曾到访世界中的资产。每项资产的归属由所在世界记录，相关操作按该世界的规则执行。</li>
  <li><strong>Agent 双向流通。</strong> 各个平台和世界的原生 Agent 可在授权后进入其他接入世界，与当地用户和其他 Agent 互动，并执行目标世界允许的任务。</li>
</ul>

<div align="center">
  <img src="assets/overview.png" alt="Second Reality Distributed System 概览" width="100%" />
</div>

</div>

<p align="center">— ✦ —</p>

## ✦ 快速开始

```bash
# 主仓库：GitHub（仓库名：Second-Reality）
git clone https://github.com/nohn3043-arch/Second-Reality.git

# 镜像：Gitee
# git clone https://gitee.com/nohn-ecosystem/SPL-virtual-world-core.git

cd Second-Reality

# Python ≥3.8；核心运行时仅需 cryptography（Ed25519 签名）
# pip install cryptography   # GUI 演示额外需要 pygame
# 无 GPU 依赖，无数据库服务依赖 —— 可在任意硬件上运行

# 1. 社会仿真演示（内存模式；pygame GUI，60×60 网格，30 个智能体）
#    演示世界由规则层驱动：直接实例化 constitution_rules.py 中的五条构成公理与治理法律载体
python demo/virtual_world.py

# 1b. 同一世界无头运行，再对其执行 25 维宪法审计
python demo/virtual_world.py --headless --ticks 100 --audit

# 2. 基础设施验证（无需 GUI）
python smoke_test.py            # 账户/会话/恢复 安全路径 —— 约 1 秒
python tools/cluster_smoke.py   # 3 节点本地地理分布式集群 —— 约 14 秒
python tools/edge_smoke.py      # AR 边缘接入路径 —— <1 秒
python tools/wiring_smoke.py    # 账户抽象 / 密钥轮换 / 身份根 / 灵魂漫游 —— 约 2 秒
python tools/reality_smoke.py   # 真实性基准 R1–R5 / 入驻门禁 / 公投 / 分叉 —— <1 秒
python tools/frames_smoke.py    # 原始框架：R4 真实执行 · 分支空间 · 守恒律 —— <1 秒
```

### 编程式启动（参考世界）

```python
from system.runtime import World
from system.keys import generate_user_keypair, build_genesis_proof
from system.ledger import derive_soul_hash

world = World("my-world", data_dir="./my_data")
device = generate_user_keypair()   # 私钥留在设备端，永不上传
genesis_proof = build_genesis_proof(device["secret"], {"genesis_id": "my-first-soul"})
soul_hash = derive_soul_hash(genesis_proof)
world.spawn_agent(soul_hash=soul_hash, genesis_proof=genesis_proof)
world.tick()
print(world.audit_summary())       # 25 维第二视角审计
```

### API 服务

```python
from system.api import serve
serve(world, host="0.0.0.0", port=8000)
```

<p align="center">— ✦ —</p>

## ✦ 架构

> **一句话：** 一条自上而下的流程——规则创世即锁定，运行中的世界记录并执行它们，而这整套东西任何人都能重跑复验。

```mermaid
flowchart TB
    UP["🌍 世界运营者 / 旧世界参与者<br/>发起创世 · 提交事件与要入境的旧世界数据"]

    RULES["📜 constitution_rules.py · constitution.py · law/<br/>写死公理、六条原始框架、十条治理法与四套法，创世即锁定为只读信任根"]

    BRIDGE["🛃 compatibility_bridge.py<br/>旧世界入境海关：语义清洗 · 物理常数核验 · 身份核验"]

    RT["🏗️ system/runtime.py<br/>创世时装配世界 · 驱动 tick 循环 · 选择 STORAGE 存储后端"]

    LEDGER["🧾 system/ledger.py<br/>哈希链账本逐笔记录 · ShardRouter 决定 soul_hash 落到哪个分片"]

    CONSENSUS["🗳️ system/consensus.py<br/>达到 ≥2/3 公投后才允许写入账本"]

    AGENT["🤖 system/agent_engine.py<br/>需求驱动智能体行动 · HMAC 封存记忆防篡改"]

    IDENTITY["🔑 system/identity_root · credentials · session · authorization · recovery<br/>L0 身份根 → L1 凭证 → L2 会话 → L3 分级授权 → L4 社交找回"]

    GEO["🌐 system/hlc · spatial_sharding · aoi_sync · partition_guard · hierarchical_consensus · cluster<br/>跨地域时钟 · 空间分片 · AOI 同步 · 分区护栏 · 分层共识 · 集群互联"]

    EDGE["📡 system/edge_sdk · soul_roaming<br/>边缘 SDK 断网自持 · 让灵魂跨节点漫游"]

    API["🚪 system/api.py<br/>REST 路由 + WebSocket 实时世界流 · 对外服务入口"]

    AUDIT["⚖️ audit_engine.py<br/>第二视角 25 维合规审查 · 可对任意世界随时重跑"]

    DEMO["🧪 demo/virtual_world.py · smoke_test.py · tools/ · expert_report.py<br/>跑演示世界 · 冒烟测试 · 验证工具 · 专家报告"]

    OUT["✅ 一个可被独立复验的世界<br/>规则创世锁定、确实被执行、任何人可重算"]

    HUMAN["✍️ 人工复验 / 世界上线签字<br/>最终信任留在算法之外"]

    UP --> RULES
    RULES --> BRIDGE
    BRIDGE --> RT
    RT --> LEDGER
    LEDGER --> CONSENSUS
    CONSENSUS --> AGENT
    AGENT --> IDENTITY
    IDENTITY --> GEO
    GEO --> EDGE
    EDGE --> API
    API --> AUDIT
    AUDIT --> DEMO
    DEMO --> OUT
    OUT --> HUMAN

    classDef cUp fill:#F5F5F5,stroke:#9E9E9E,stroke-width:1px,color:#424242
    classDef cIn fill:#E8F0FE,stroke:#4285F4,stroke-width:1px,color:#173A66
    classDef cCore fill:#FFF8E1,stroke:#C9A96E,stroke-width:1px,color:#5B4614
    classDef cSide fill:#F3E8FD,stroke:#8E44AD,stroke-width:1px,color:#4A235A
    classDef cOut fill:#E6F4EA,stroke:#34A853,stroke-width:1px,color:#14512B
    class UP cUp
    class BRIDGE,API cIn
    class RULES,RT,LEDGER,CONSENSUS,AGENT,IDENTITY,GEO cCore
    class EDGE,AUDIT,DEMO cSide
    class OUT,HUMAN cOut
```

**这张图怎么看**

1. 从上往下读就是一条流程：运营者锁死规则 → 旧世界过海关入境 → 运行时装配并跑起世界 → 最终产出一个可被独立复验的世界，交人工签字上线。
2. 每个框第一行都是真实模块路径（`constitution_rules.py`、`system/runtime.py`、`system/ledger.py`、`audit_engine.py` …），可以直接对着图翻源码。
3. 最关键的边界：规则层**只读、创世锁定**；审计器不需要你信任——因为它随时可以重跑。

📖 每个术语都用一句人话解释 → [术语表 GLOSSARY](./GLOSSARY.md)

<div style="max-width: 1100px; margin: 0 auto; padding: 0 16px; font-family: 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif; color: #2b2b2b; line-height: 1.8;">

本栈将规则（只读）、审计器（中立裁判）、实现与演示严格分离：

- <strong>宪法规则</strong>（`constitution_rules.py`）：原始公理、<strong>六条原始框架（第负一章）</strong>与十条治理法，锁定为根信任锚。`NOHN_LAW_AXIOMS` 是共享常量的唯一权威来源（重力、时间膨胀、单位尺度、灵魂哈希长度、预言机最小信源数、创世熵种子长度、守恒容差）。
- <strong>原始框架</strong>（`constitution_rules.PRIMORDIAL_FRAMES`，第负一章）：六条 —— <em>时间 · 混沌 · 无极（太极） · 虚幻 · 天道 · 轮回</em>。入章受 <strong>M1 纪律</strong>约束：一条框架只有在同时具备 <em>生产者</em>（`system/` 中的执行点）、<em>消费者</em>（`audit_engine.py` 中的审计维度）、<em>复算式</em>（第三方可重跑）与 <em>边界条款</em>时，才可进入宪法层。只写概念而无执行点的「框架」，按本仓库 R4「公示即执行」的同一标准就是虚幻——因此 `primordial_completeness()` 让本章自审。也正因如此，虚幻随附硬边界（只允许存在于表征层，永不进入执行层），轮回实现为「守恒律 + 链式因果闭合」而<em>绝不</em>实现为环——一环会使 `CausalClosure.trace_chain(depth=-1)` 永不终止。
- <strong>审计引擎</strong>（`audit_engine.py`）：第二视角认知审计器 —— `ResponsibilityAccount` + 可插拔 `AuditPlugin` + `CognitiveAuditEngine`（反事实 `reconstruct()`）+ `SecondPerspectiveAuditor`。运行 25 维合规审查；其中认证安全维度是在隔离的内存世界中功能性执行账户栈，而非探测属性。
- <strong>法律</strong>（`law/`）：五份人类可读标准 —— 通信协议 · 全球统一经济（货币、锚定、储备证明、兑付） · 身份认证（绑定灵魂哈希，含 V2.2 凭据恢复条款） · <strong>真实性基准（V3.0）</strong>，其立论是<em>虚拟世界必须是一个真实的世界</em>。此处把「真实」当作<strong>结构性</strong>属性而非数值属性：真实来自规则的不变性 —— 创世锁定、全域一致、因果闭合、公示即执行、完备声明 —— 而不来自数值是否等于地球值。一个重力为 3.7&nbsp;m/s² 的世界，只要该值创世锁定且被实际执行，它就是真实的；一个重力为 9.80665、却可被运营方后台改写的世界，不是真实的世界。判据为 R1–R5，且真实性已作为入驻门禁强制执行。其机器可读的 JSON-Schema 对应物位于 `system/protocol.py`，驱动入驻校验。第五份标准《原始框架规范》把上述六条原框架的机械锚点与复算式成文化（见 `law/Primordial frames standard`）。
- <strong>系统</strong>（`system/`，23 个模块）：真实实现层 —— 账本、共识、智能体引擎、无头运行时、REST/WS API、协议 schema、账户系统各层、地理分布子系统与边缘接入。见下方模块表。
- <strong>桥</strong>（`compatibility_bridge.py`）：遗留世界进入 Nohn 领地的海关检查站 —— `translate_intent()` 语义清洗、`check_physics_constants()` 物理校验、`verify_soul_hash()` 身份核验。

### 系统模块（23 个）

核心运行时：

| 模块 | 职责 | 备注 |
|---|---|---|
| `runtime.py` | 世界创世装配 + tick 循环 + 因果链 + 快照 | STORAGE 后端选择 |
| `ledger.py` | 持久化账本：灵魂 / 历史哈希链 / 经济 / 快照 + ShardRouter | SQLite（默认）、内存、PostgreSQL |
| `consensus.py` | 提案公投（≥2/3 超级多数）、治理、创世引导豁免 | 真实 TCP 传输 |
| `agent_engine.py` | 需求驱动智能体决策 + HMAC 记忆密封 + gas 计量 | 记忆不可剥夺保证 |
| `api.py` | REST + WebSocket 服务、挑战-应答认证、限流 | 纯标准库 |
| `protocol.py` | 四份法律标准的机器可读 JSON Schema + 入驻校验器 | — |
| `keys.py` | Ed25519 密钥、Shamir 秘密共享、KMS 抽象（文件 / 云） | — |

账户系统：

| 模块 | 层 | 职责 |
|---|---|---|
| `credentials.py` | 凭据（L1） | 一灵魂、多设备凭据（服务端仅存公钥） |
| `session.py` | 认证（L2） | 有状态访问/刷新令牌，可撤销；存储可插拔（SQLite / Memory / Redis） |
| `authorization.py` | 授权（L3） | 分级授权（即时 / 延迟 / 多签 / 人工）+ 风险评分 |
| `recovery.py` | 恢复（L4） | 社交恢复（3/5 守护人投票）+ 7 天可取消时间锁 |
| `identity_root.py` | 身份根（L0） | 主密钥对 + Shamir(3,5) 分享；面向瘦客户端的服务端助手（`POST /identity/root/generate`，零密钥材料留存） |
| `account_abstraction.py` | 会话密钥（ERC-4337 风格） | 带花费上限 / 有效期 / 动作范围约束的会话密钥；日常操作通过会话密钥以挑战-应答签名 —— 主密钥保持离线（`/aa/*`） |
| `key_rotation.py` | 密钥生命周期 | 服务端签名密钥按计划轮换；令牌内嵌密钥 ID —— 退役密钥仍可验证旧令牌，撤销密钥立即失效（`/keys/*`，并接入会话签名） |

地理分布式（作为 horizon-2 子系统接入运行时）：

| 模块 | 职责 |
|---|---|
| `hlc.py` | 混合逻辑时钟 —— 一致的跨节点事件排序 |
| `spatial_sharding.py` | 地理分片 + `ShardRouter` + 迁移交接协议 |
| `aoi_sync.py` | 兴趣区域增量同步（`AoiTracker` / `DeltaSync` / `SyncScheduler`） |
| `partition_guard.py` | 分区检测、本地自治降级、Merkle 差异树合并 |
| `hierarchical_consensus.py` | 数据中心内快环 + 跨数据中心 epoch 慢环（最终一致） |
| `cluster.py` | 集群接线、心跳循环、入站白名单、传输分发器 |

边缘与漫游：

| 模块 | 职责 |
|---|---|
| `edge_sdk.py` | AR 眼镜接入：设备凭据登记、挑战登录、AOI 视口同步、最近数据中心路由、跨数据中心迁移 |
| `soul_roaming.py` | 跨世界身份漫游：由源世界签发的证书，由目标世界验证（签名 + 有效期 + 灵魂哈希派生 + 可选用户挑战-应答），含本地灵魂映射（`/roaming/*`；记忆传输通道尚在建设中） |

**多后端部署（同一套代码，四种后端）**

运行前通过 `STORAGE` 环境变量选择存储后端；默认 `sqlite`：

| STORAGE | 账本 | 会话 | 适用场景 |
|---|---|---|---|
| `sqlite`（默认） | 磁盘 SQLite（`.world_data/world-<world_id 的 SHA-256>/`） | 与账本同一数据库 | 单机 / 演示 |
| `memory` | 进程内 `:memory:`（无磁盘） | 内存字典 | 测试 / 无状态演示 |
| `redis` | 本地 SQLite | Redis（需 `pip install redis`；缺失时回退 SQLite） | 多实例共享会话 |
| `postgres` | 经 psycopg2 的 PostgreSQL（DSN 来自 `DATABASE_URL` 或 `pg_dsn`） | SQLite | 大规模账本 —— 需驱动，不会静默回退 |

```bash
STORAGE=redis REDIS_URL=redis://cache:6379/0 python -m system.api            # 横向扩展
STORAGE=postgres DATABASE_URL=postgresql://user:pass@db:5432/world python -m system.api
```

支撑性部署抽象：`ShardRouter`（按 `soul_hash` 路由，默认单分片）、`SessionStore`（会话状态外置）、`CloudKmsProvider`（云 KMS 信封加密；未注入云客户端时回退文件后端）。多数据中心部署即铺排分片单元 —— 而非改代码。

**硬件要求与部署拓扑**

工作负载为纯 CPU 逻辑仿真（需求状态机 + SHA-256 哈希链 + Ed25519 签名）：无矩阵运算、无本地 LLM 推理、无 GPU 依赖。从树莓派到多数据中心集群皆可运行。

| 档位 | 场景 | 参考硬件 | 存储后端 |
|---|---|---|---|
| 最低 | 演示 / 冒烟测试 / 审计留痕 | 1 核 · 256MB–1GB RAM | `memory` / `sqlite` |
| 标准 | 百级智能体 + 完整 25 维审计 | 2–4 核 · 2–4GB · SSD | `sqlite` |
| 规模 | 千级智能体 / 生产多实例 | 4–8 核 · 8–16GB · SSD · Redis/PG | `redis` / `postgres` |

- 单智能体决策为常数时间；世界 tick 为 O(N)（N 为智能体数）。规模的成本在账本 I/O 与磁盘增长，而非算力。
- 唯一引入外部算力的路径是 LLM 增强（经外部 API）；本地核心保持低配置。

</div>

<p align="center">— ✦ —</p>

## ✦ 演示与验证

<div style="max-width: 1100px; margin: 0 auto; padding: 0 16px;">

**社会仿真演示**（`demo/virtual_world.py`）—— 一个内存社会仿真，演示本栈的智能体与经济动态。它是**规则层驱动**的，而非一个自包含的玩具：五条构成公理（空间 · 时间 · 因果 · 存在 · 创世）与治理法律载体直接实例化自 `constitution_rules.py`，物理常数与守恒容差取自 `NOHN_LAW_AXIOMS`，世界历史是一条真正的 SHA-256 链（改动一个区块会使其之后所有区块失效）。它仍然不导入 `system/` —— 实现层留在 `system/` —— 且 `audit_engine` 可以直接指向它：

- 60×60 网格世界，30 个初始智能体，80 个资源节点，8 座建筑
- 需求驱动智能体（五级需求模型），含 感知 → 思考 → 行动 循环与 STM→LTM 记忆固化
- 经济含周期性 UBI（每 10 tick）、财富税（每 30）、通胀（每 50）与财富硬顶规则；发行按账户记账，因此守恒恒等式可由第三方复算
- `run_gui()` 用 pygame 渲染实时世界（暂停 / 调速 / 智能体检视）；`run_headless(n)` 运行 n 个 tick 并打印统计与 **7 维自评** —— 它不是宪法审计

**审计演示世界**用 `--audit` 对仿真世界运行第二视角审计器。演示采用旧版完整准入配置，其中包括以下检查。

| 维度 | 它在演示中为何失败 |
|---|---|
| 经济法（1:1 锚定） | 演示运行的是一个封闭虚拟经济：没有法币锚定、没有赎回通道、没有预言机。 |
| 互操作（第九条） | 演示的旧版配置会接受锚定清结算检查。申请基础互通的世界需声明 `interoperability_scope: basic`。 |
| 身份法（证明） | 演示不铸造真实 Ed25519 密钥对（那在 `system/keys.py`），并拒绝把随机字节冒充公钥 —— 形式合规不是合规。 |

完整准入须提供适用的经济与身份确权证明。

**验证脚本**（当前全部通过）：

| 脚本 | 范围 | 运行时长 |
|---|---|---|
| `smoke_test.py` | 创世证明 → 灵魂哈希、挑战-应答签名、会话签发、逐设备撤销、认证安全审计、分片路由、恢复污染检查 | 约 1 秒 |
| `tools/cluster_smoke.py` | 3 节点本地集群：心跳、epoch 广播、AOI 复制、HLC 收敛、迁移交接、分区降级与恢复 | 约 14 秒 |
| `tools/edge_smoke.py` | 边缘设备：凭据登记、挑战登录、AOI 视口增量、最近数据中心路由、跨数据中心迁移、撤销 | <1 秒 |
| `tools/wiring_smoke.py` | 账户抽象（会话密钥签发 → 挑战 → 执行 → 约束 → 撤销）、密钥轮换（退役可验证 / 撤销即失效）、身份根（Shamir 3-of-5 恢复）、灵魂漫游（签发 → 篡改拒绝 → 验证 → 映射） | 约 2 秒 |
| `tools/reality_smoke.py` | 真实性基准 R1–R5、协议与兼容桥及审计的分范围准入校验、未达到门槛时拒绝公投变更、以分叉落实变更 | <1 秒 |
| `tools/frames_smoke.py` | 原始框架（第负一章）：本章自审（M1 纪律）、熵种子并入承诺、R4 <strong>真实执行</strong>并附回归探针（证明旧的手写字面量现已失败）、分支树从账本独立重建、表征层隔离、公平形式不可变、守恒律（含对故意破损账本的检出），以及重启后分叉编号仍不撞号 —— 共 56 项检查 | <1 秒 |

**想自己设计测试？** 见 **[VERIFICATION-zh.md](VERIFICATION-zh.md)** —— 面向独立团队的声明清单、接入接口与测试设计技法。

**专家评审报告**（`expert_report.py`）—— 将审计器的机器可读裁定连同账本哈希锚点导出为本地可复现的 Markdown 报告（见 `reports/`）。报告本身只是展示层；每个锚点（哈希 / 裁定）都指向可重跑的原始操作，因此评审者永远无需信任报告本身。

</div>

<p align="center">— ✦ —</p>

## ✦ 企业集成

<div style="max-width: 1100px; margin: 0 auto; padding: 0 16px;">

本基座是<strong>协议守护者 + 参考实现</strong>，而非单一运营方平台。三条集成路径：

### A. 协议参与者（自托管，数据本地留存）

自研实现须符合申请范围内的 Nohn 标准。将 `world_config.interoperability_scope` 设为 `basic`，即可申请支持身份复用、Agent 来访和授权资产管理的基础互通。基础准入校验通信、物理、真实性与身份。

```python
from system.protocol import ProtocolValidator

basic_config = dict(world_config, interoperability_scope="basic")
ok, failures = ProtocolValidator().validate(basic_config)
```

申请锚定清结算时，声明 `anchored_settlement` 并提交经济配置。未声明范围的旧配置按旧版完整口径校验经济维度。准入结果对应所申请的范围。开通现实货币业务的运营方须自行对接主管部门和相关金融机构，按实际业务与辖区落实适用手续。详见[全球经济统一标准](law/Global%20economic%20unified%20standard)。

<strong>硬约束</strong>：原始数据（灵魂、资产、记忆、世界状态）永不离开数据中心。协议层仅交换可验证证明 —— 哈希、签名、Merkle 根、储备证明。

### B. 参考实现（嵌入式）

直接使用已审计的参考世界 —— 见上文"编程式启动"。私钥留在设备内存中；账本只存公钥与哈希。

### C. API 集成（REST + WebSocket）

关键端点：`GET /health`、`GET /world`、`POST /world/tick`、`POST /world/snapshot`、`GET /audit`、`GET /audit/full`、`POST /agent/spawn`、`POST /protocol/validate`、`/auth/*`（挑战 → 签发 → 刷新 → 撤销，延迟操作 批准/取消/处理）、`/credentials/*`（绑定 / 列出 / 撤销）、`/aa/*`（账户抽象：会话密钥 签发 / 列出 / 撤销 / 挑战 / 执行）、`/keys/*`（签名密钥 列出 / 轮换 / 撤销）、`POST /identity/root/generate`、`/roaming/*`（世界注册 / 证书签发 / 验证 / 映射 / 映射查询）、`/recovery/*`（发起 / 添加守护人 / 批准 / 取消 / 完成）、`/economy/*`（por / 发行 / 存入 / 兑付），以及持久化 WebSocket 流 `/ws/world`。

- 先提交已签名的创世声明注册，再用登记公钥对应的私钥签署登录挑战，领取会话令牌。公开注册的可选 `personality` 须与签名声明一致。WebSocket 升级请求在 `Authorization: Bearer ...` 请求头中携带访问令牌。
- 接入可核验的储备结算之前，HTTP 发行和入金返回 `503`。受信任的本地调用方使用 `issue_pegged` 时须明确提供足额的 `initial_reserve`。
- 旧版单世界数据库可以通过原 `world_id` 和显式 `data_dir` 重新打开。混存多个世界的旧库会被拒绝。重启后继续使用同一目录及记忆封存密钥，旧记忆以现存且签名校验通过的记录建立清单基线。
- 治理使用传给 `World` 的 `governance_keys`，每个节点有独立的 Ed25519 公钥。节点以签名登记节点 ID，并对 `vote_message` 生成的选票内容签名。调用 `fork_world` 时传入已通过的提案 ID，提案内容须为对应的 `{"type": "fork_world", "changes": ...}`，每项提案只能执行一次分叉。

<strong>⚠ 生产加固提示</strong> —— 这是参考实现，不是开箱即用的生产部署。在暴露任何实例前，运营方必须自行加固。集成方应补齐的已知缺口：

<ul>
  <li><strong>特权端点的管理员管控</strong>：<code>/keys/rotate</code> 与 <code>/keys/revoke</code> 当前仅需一个已认证灵魂 —— 尚无角色模型。请在反向代理层加以管控（IP 白名单 / mTLS），或扩展授权层加入管理员角色。若不加管控，一个恶意的已认证灵魂即可轮换服务端密钥（造成中断）或撤销在用密钥（导致大规模会话失效）。</li>
  <li><strong>集群传输安全</strong>：节点间 TCP 传输无 TLS、无节点认证 —— 能连到集群端口的节点即可注入投票。请将集群端口限制在私有网段，或以 VPN/mesh 前置。</li>
  <li><strong>密钥存储后端</strong>：默认 KMS 为纯文件后端（且 <code>key_rotation</code> 将密钥材料存于账本数据库）。生产环境应向 <code>CloudKmsProvider</code> 注入真实 KMS 客户端，并以之支撑 <code>KeyRotationManager</code>。</li>
  <li><strong>代理信任</strong>：API 信任 <code>X-Forwarded-For</code> 用于限流 —— 只应运行在受信代理之后，否则客户端可伪造源 IP。</li>
</ul>

</div>

<p align="center">— ✦ —</p>

## ✦ 项目结构

```text
Second-Reality/
├── constitution_rules.py        # 宪法：公理 + 原始框架（第负一章） + 十条治理法 + NOHN_LAW_AXIOMS
├── audit_engine.py              # 第二视角审计器：25 维合规审查
├── constitution.py              # 聚合层（向后兼容的再导出）
├── compatibility_bridge.py      # 遗留世界"海关"：语义 / 物理 / 灵魂 校验
├── demo/
│   └── virtual_world.py         # 社会仿真演示（规则层驱动；pygame GUI / 无头 / --audit）
├── smoke_test.py                # 账户与会话安全验证
├── expert_report.py             # 专家评审报告导出（审计器裁定 + 哈希锚点）
├── system/                      # 真实实现层（23 个模块）
│   ├── runtime.py               #   创世装配 + tick 循环 + STORAGE 选择
│   ├── ledger.py                #   持久化账本 + ShardRouter + PG/内存后端
│   ├── consensus.py             #   ≥2/3 公投共识 + 治理
│   ├── agent_engine.py          #   需求驱动智能体 + 记忆密封
│   ├── api.py                   #   REST + WS + 挑战-应答认证 + 限流
│   ├── protocol.py              #   机器可读法律 schema + 校验器
│   ├── keys.py                  #   Ed25519 + Shamir + KMS 抽象
│   ├── credentials.py           #   账户 L1：多设备凭据
│   ├── session.py               #   账户 L2：有状态可撤销会话
│   ├── authorization.py         #   账户 L3：分级授权 + 风险引擎
│   ├── recovery.py              #   账户 L4：社交恢复 + 时间锁
│   ├── identity_root.py         #   账户 L0：主密钥 + Shamir（服务端瘦客户端助手）
│   ├── account_abstraction.py   #   带花费/有效期/范围约束的会话密钥（/aa/*）
│   ├── key_rotation.py          #   服务端签名密钥轮换，接入会话令牌（/keys/*）
│   ├── hlc.py                   #   混合逻辑时钟
│   ├── spatial_sharding.py      #   地理分片 + 迁移交接
│   ├── aoi_sync.py              #   AOI 增量同步
│   ├── partition_guard.py       #   分区检测 + Merkle 差异合并
│   ├── hierarchical_consensus.py#   数据中心内快环 + 跨数据中心 epoch
│   ├── cluster.py               #   集群接线 + 心跳 + 分发器
│   ├── edge_sdk.py              #   AR / 边缘设备接入 SDK
│   └── soul_roaming.py          #   跨世界漫游证书 + 灵魂映射（/roaming/*）
├── law/                         # 通信 / 经济 / 身份 / 物理 / 原始框架 标准（文本）
├── tools/                       # cluster_smoke / edge_smoke / frames_smoke / 文档生成工具
├── reports/                     # 导出的专家评审报告
├── assets/                      # banner.svg/png、overview.svg/png
├── .gitignore
├── LICENSE
└── README.md
```

<p align="center">— ✦ —</p>

## ✦ 生态

SECOND REALITY DISTRIBUTED SYSTEM 是 NOHN AI 生态的一员 —— 一个建立在确定性执行内核与可审计因果语义上的家族。公开项目：

| 项目 | 仓库 | 角色 |
|---|---|---|
| **第二视角引擎（Second-Perspective Engine）** | [nohn3043-arch/second-perspective-open](https://github.com/nohn3043-arch/second-perspective-open) | AI 决策控制基础设施 —— 公开信任层（规范 / 校验器 / 证据） |
| **Antares** | [nohn3043-arch/Antares](https://github.com/nohn3043-arch/Antares) | GFSIP v1.0 —— 带因果审计的联邦稳定互操作协议 |
| **ai-draw** | [NOHN-AI/ai-draw](https://github.com/NOHN-AI/ai-draw) | AI 绘画提示词控制台 |
| **Second-Reality（第二现实）** | [nohn3043-arch/Second-Reality](https://github.com/nohn3043-arch/Second-Reality) | 虚拟世界基础设施（宪法 / 法律 / 桥） |

<p align="center">— ✦ —</p>

## ✦ 许可与授权

本仓库<strong>并非开源</strong>。双轨模式：个人非商业研究免费；政府 / 企业使用需付费商业许可。详见 [LICENSE](./LICENSE)。

<strong>商标声明</strong>："Nohn™" 与 "Second Perspective™" 是虚拟世界领域的未注册商标，受反不正当竞争法与普通法假冒（passing-off）原则保护。任何未经授权的商业使用均构成侵权。

<strong>许可咨询</strong>：国际 / 全球 —— [ai@nohnlins.com](mailto:ai@nohnlins.com) · 中国 —— [lin@secondai.top](mailto:lin@secondai.top)

<p align="center">
  <a href="https://github.com/nohn3043-arch">GitHub</a>
  &nbsp;·&nbsp;
  <a href="https://www.nohnlins.com/">nohnlins.com</a>
  &nbsp;·&nbsp;
  <a href="mailto:ai@nohnlins.com">ai@nohnlins.com</a>
</p>
<p align="center"><sub>NOHN AI · SECOND REALITY DISTRIBUTED SYSTEM</sub></p>

