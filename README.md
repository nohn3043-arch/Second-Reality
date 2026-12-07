<div align="center">
  <img src="assets/banner.png" alt="Second Reality Distributed System banner" width="100%" />
</div>

<p align="center">
  <img src="https://img.shields.io/badge/metaverse-D4AF37?style=flat-square" alt="metaverse" />
  <img src="https://img.shields.io/badge/infrastructure-D4AF37?style=flat-square" alt="infrastructure" />
  <img src="https://img.shields.io/badge/constitution-D4AF37?style=flat-square" alt="constitution" />
  <img src="https://img.shields.io/badge/second--perspective-D4AF37?style=flat-square" alt="second-perspective" />
</p>

<p align="center">
  <em>Virtual World & Metaverse Infrastructure Base</em>
</p>

<p align="center">
  A runnable infrastructure base for virtual worlds and the metaverse: a persistent ledger, 2/3 referendum consensus, need-driven agents, and a 25-dimension constitutional auditor that referees any world.
</p>

<p align="center">
  <a href="README-zh.md">简体中文</a> | English
</p>

<div style="max-width: 1100px; margin: 0 auto; padding: 0 16px; font-family: 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif; color: #2b2b2b; line-height: 1.8;">

## ✦ About

<p style="font-size: 16px; line-height: 1.9; color: #2F2F2F; margin: 0 0 24px;">
  <strong>SECOND REALITY DISTRIBUTED SYSTEM</strong> is a runnable infrastructure base for virtual worlds and the metaverse, organized as a "Constitution — Law — Bridge" stack with a real implementation layer (<code>system/</code>) underneath. It delivers:
</p>

<ul>
  <li><strong>An end-to-end account &amp; world runtime</strong> — persistent hash-chained ledger, ≥2/3 referendum consensus, need-driven agents, headless tick loop, REST + WebSocket API, and a multi-layer account system (credentials → sessions → tiered authorization → social recovery) wired together for real.</li>
  <li><strong>The Second Perspective Cognitive Auditor</strong> as the neutral referee — a 25-dimension compliance review (including a functionally executed authentication-security dimension and five primordial-frame dimensions) that can be run on demand against any world instance.</li>
  <li><strong>Geo-distributed readiness</strong> — hybrid logical clocks, spatial sharding with handover, AOI delta sync, partition guard with Merkle diff-merge, and hierarchical (intra-DC fast ring + inter-DC epoch) consensus, all speaking over real TCP and verified by a 3-node local cluster smoke test.</li>
  <li><strong>AR / edge access</strong> — an Edge SDK for device-credential login, AOI viewport sync, and cross-DC relocation, plus roaming, account-abstraction and key-rotation modules.</li>
</ul>

<p><strong>Cross-world interoperability goals</strong></p>
<ul>
  <li><strong>One digital identity.</strong> Users register once and use the same digital identity to enter participating virtual worlds.</li>
  <li><strong>One place to manage assets across worlds.</strong> Users can view and manage the assets they own in worlds they have visited through a single interface. Each world records ownership of the assets it hosts and applies its own rules to operations on those assets.</li>
  <li><strong>Two-way Agent roaming.</strong> With authorization, native Agents from participating platforms and worlds can enter other participating worlds, interact with local users and other Agents, and perform tasks permitted by the destination world.</li>
</ul>

<div align="center">
  <img src="assets/overview.png" alt="Second Reality Distributed System overview" width="100%" />
</div>

</div>

<p align="center">— ✦ —</p>

## ✦ Quick Start

```bash
# Primary source: GitHub (repository: Second-Reality)
git clone https://github.com/nohn3043-arch/Second-Reality.git

# Mirror: Gitee
# git clone https://gitee.com/nohn-ecosystem/SPL-virtual-world-core.git

cd Second-Reality

# Python ≥3.8; core runtime requires only cryptography (Ed25519 signing)
# pip install cryptography   # GUI demo additionally requires pygame
# No GPU dependency, no database service dependency — runs on any hardware

# 1. Society simulation demo (in-memory; pygame GUI, 60×60 grid, 30 agents)
#    The demo world is rule-layer driven: it instantiates the five constitutive
#    axioms and the governance-law carriers straight from constitution_rules.py.
python demo/virtual_world.py

# 1b. Same world headless, then run the 25-dimension constitutional audit on it
python demo/virtual_world.py --headless --ticks 100 --audit

# 2. Infrastructure verification (no GUI required)
python smoke_test.py            # account/session/recovery security paths — ~1s
python tools/cluster_smoke.py   # 3-node local geo-distributed cluster — ~14s
python tools/edge_smoke.py      # AR edge access path — <1s
python tools/wiring_smoke.py    # account abstraction / key rotation / identity root / roaming — ~2s
python tools/reality_smoke.py   # reality baseline R1–R5 / onboarding gate / referendum / fork — <1s
python tools/frames_smoke.py    # primordial frames: R4 really executed · branch space · conservation — <1s
```

### Programmatic Launch (Reference World)

```python
from system.runtime import World
from system.keys import generate_user_keypair, build_genesis_proof
from system.ledger import derive_soul_hash

world = World("my-world", data_dir="./my_data")
device = generate_user_keypair()   # Private key stays on device, never uploaded
genesis_proof = build_genesis_proof(device["secret"], {"genesis_id": "my-first-soul"})
soul_hash = derive_soul_hash(genesis_proof)
world.spawn_agent(soul_hash=soul_hash, genesis_proof=genesis_proof)
world.tick()
print(world.audit_summary())       # 25-dimension Second Perspective audit
```

### API Service

```python
from system.api import serve
serve(world, host="0.0.0.0", port=8000)
```

<p align="center">— ✦ —</p>

## ✦ Architecture

> **In one sentence:** one vertical flow — the rules are frozen at genesis, the running world records and enforces them, and the whole thing can be re-run and re-verified by anyone.

```mermaid
flowchart TB
    UP["🌍 World operator / legacy-world participants<br/>start genesis · submit events and legacy-world data"]

    RULES["📜 constitution_rules.py · constitution.py · law/<br/>freeze the axioms, the six primordial frames, ten governance laws and the four law sets as a read-only trust root"]

    BRIDGE["🛃 compatibility_bridge.py<br/>legacy-world customs: semantic cleansing · physics-constant check · soul-hash check"]

    RT["🏗️ system/runtime.py<br/>assemble the world at genesis · drive the tick loop · pick the STORAGE backend"]

    LEDGER["🧾 system/ledger.py<br/>hash-chained ledger of every record · ShardRouter decides which shard a soul_hash lands in"]

    CONSENSUS["🗳️ system/consensus.py<br/>a write is allowed only after a ≥2/3 referendum"]

    AGENT["🤖 system/agent_engine.py<br/>need-driven agents act · HMAC seals memory against tampering"]

    IDENTITY["🔑 system/identity_root · credentials · session · authorization · recovery<br/>L0 identity root → L1 credential → L2 session → L3 tiered authorization → L4 social recovery"]

    GEO["🌐 system/hlc · spatial_sharding · aoi_sync · partition_guard · hierarchical_consensus · cluster<br/>cross-region clock · spatial shards · AOI sync · partition guard · hierarchical consensus · cluster mesh"]

    EDGE["📡 system/edge_sdk · soul_roaming<br/>edge SDK keeps running offline · souls roam across nodes"]

    API["🚪 system/api.py<br/>REST routes + WebSocket live world stream · the service entry"]

    AUDIT["⚖️ audit_engine.py<br/>second-perspective 25-dimension compliance audit · re-runnable against any world, any time"]

    DEMO["🧪 demo/virtual_world.py · smoke_test.py · tools/ · expert_report.py<br/>run a demo world · smoke tests · verification tools · expert report"]

    OUT["✅ A world that can be independently re-verified<br/>rules locked at genesis, actually enforced, recomputable by anyone"]

    HUMAN["✍️ Human re-check / launch sign-off<br/>the final trust stays outside the algorithm"]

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

**How to read it**

1. Read it top-to-bottom as one flow: an operator locks the rules, legacy worlds pass customs, the runtime assembles and runs the world, and it ends as an independently re-verifiable world that a human signs off on.
2. Every first line is a real module path — `constitution_rules.py`, `system/runtime.py`, `system/ledger.py`, `audit_engine.py` … — so you can open the source straight from the diagram.
3. The key boundary: the rule layer is **read-only and locked at genesis**, and the auditor never needs to be trusted, because anyone can re-run it.

📖 Every term explained in one plain sentence → [Glossary](./GLOSSARY.md)

<div style="max-width: 1100px; margin: 0 auto; padding: 0 16px; font-family: 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif; color: #2b2b2b; line-height: 1.8;">

The stack keeps rules (read-only), the auditor (neutral referee), the implementation, and the demo strictly separated:

- <strong>Constitution Rules</strong> (`constitution_rules.py`): original axioms, <strong>the six primordial frames (Chapter &minus;1)</strong> and ten governance laws, locked as the root trust anchor. `NOHN_LAW_AXIOMS` is the single authoritative source for shared constants (gravity, time dilation, unit scale, soul-hash length, oracle minimum sources, genesis-seed length, conservation tolerance).
- <strong>Primordial Frames</strong> (`constitution_rules.PRIMORDIAL_FRAMES`, Chapter &minus;1): six frames — <em>Time · Chaos · Wuji (Taiji) · Illusion · Heavenly Way · Samsara</em>. Admission is gated by the <strong>M1 discipline</strong>: a frame may enter the constitution only if it carries a <em>producer</em> in `system/`, a <em>consumer</em> in `audit_engine.py`, a <em>recompute</em> formula a third party can rerun, and a <em>boundary</em> clause. A frame with a concept but no execution point would be, by this repository's own R4 standard, an illusion — so `primordial_completeness()` audits the chapter against itself. Illusion therefore ships with a hard boundary (representation layer only, never the execution layer), and Samsara is implemented as a conservation law plus chain-linked causation — <em>never</em> as a cycle, because a cycle would make `CausalClosure.trace_chain(depth=-1)` non-terminating.
- <strong>Audit Engine</strong> (`audit_engine.py`): Second Perspective Cognitive Auditor — `ResponsibilityAccount` + pluggable `AuditPlugin` + `CognitiveAuditEngine` (counterfactual `reconstruct()`) + `SecondPerspectiveAuditor`. Runs a 25-dimension compliance review; the authentication-security dimension functionally executes the account stack in an isolated in-memory world rather than probing attributes.
- <strong>Law</strong> (`law/`): five human-readable standards — Communication Protocol · Unified Global Economy (currency, pegging, reserve proof, redemption) · Identity Attestation (soul-hash-bound, with the V2.2 credential-recovery clause) · <strong>Reality Baseline (V3.0)</strong>, built on the thesis that <em>a virtual world must be a real world</em>. Reality is treated as a <em>structural</em> property, not a numeric one: it is the invariance of the rules — genesis-locked, globally consistent, causally closed, published-as-executed, complete — not whether their values equal Earth's. A world with gravity 3.7&nbsp;m/s² is real if that value is locked at genesis and actually enforced; a world with gravity 9.80665 that an operator can edit from a back office is not. The criteria are R1–R5, and reality is enforced as an onboarding gate. Their machine-readable JSON-Schema counterparts live in `system/protocol.py` and drive onboarding validation. The fifth standard, <em>Primordial Frames</em>, writes down the mechanical anchor and recompute formula of each frame above (see `law/Primordial frames standard`).
- <strong>System</strong> (`system/`, 23 modules): the real implementation layer — ledger, consensus, agent engine, headless runtime, REST/WS API, protocol schema, account-system layers, geo-distributed subsystems, and edge access. See the module table below.
- <strong>Bridge</strong> (`compatibility_bridge.py`): the customs checkpoint for legacy worlds entering Nohn territory — `translate_intent()` semantic cleansing, `check_physics_constants()` verification, `verify_soul_hash()` identity verification.

### System Modules (23)

Core runtime:

| Module | Role | Notes |
|---|---|---|
| `runtime.py` | World genesis assembly + tick loop + causal chain + snapshots | STORAGE backend selection |
| `ledger.py` | Persistent ledger: soul / history hash chain / economy / snapshot + ShardRouter | SQLite (default), memory, PostgreSQL |
| `consensus.py` | Proposal referendum (≥2/3 supermajority), governance, genesis bootstrap exemption | Real TCP transport |
| `agent_engine.py` | Need-driven agent decisions + HMAC memory sealing + gas metering | Memory inalienability guarantee |
| `api.py` | REST + WebSocket service, challenge-response auth, rate limiting | Pure standard library |
| `protocol.py` | Four law standards as machine-readable JSON Schema + onboarding validator | — |
| `keys.py` | Ed25519 keys, Shamir secret sharing, KMS abstraction (file / cloud) | — |

Account system:

| Module | Layer | Role |
|---|---|---|
| `credentials.py` | Credential (L1) | One soul, multi-device credentials (server stores public keys only) |
| `session.py` | Authentication (L2) | Stateful access/refresh tokens, revocable; store pluggable (SQLite / Memory / Redis) |
| `authorization.py` | Authorization (L3) | Tiered authorization (instant / delayed / multisig / manual) + risk scoring |
| `recovery.py` | Recovery (L4) | Social recovery (3/5 guardian vote) + 7-day cancellable time lock |
| `identity_root.py` | Identity root (L0) | Master keypair + Shamir(3,5) sharing; server-side helper for thin clients (`POST /identity/root/generate`, zero key material persisted) |
| `account_abstraction.py` | Session keys (ERC-4337-style) | Session keys with spend-limit / expiry / action-scope constraints; daily operations signed by session keys via challenge-response — the master key stays offline (`/aa/*`) |
| `key_rotation.py` | Key lifecycle | Server signing keys rotated on a schedule; tokens embed a key ID — retired keys keep verifying old tokens, revoked keys kill them instantly (`/keys/*`, wired into session signing) |

Geo-distributed (wired into the runtime as the horizon-2 subsystem):

| Module | Role |
|---|---|
| `hlc.py` | Hybrid logical clock — consistent cross-node event ordering |
| `spatial_sharding.py` | Geographic shards + `ShardRouter` + migration handover protocol |
| `aoi_sync.py` | Area-of-interest delta synchronization (`AoiTracker` / `DeltaSync` / `SyncScheduler`) |
| `partition_guard.py` | Partition detection, local-autonomy degradation, Merkle diff-tree merge |
| `hierarchical_consensus.py` | Intra-DC fast ring + inter-DC epoch slow ring (eventual consistency) |
| `cluster.py` | Cluster wiring, heartbeat loop, inbound whitelist, transport dispatcher |

Edge & roaming:

| Module | Role |
|---|---|
| `edge_sdk.py` | AR-glasses access: device credential enrollment, challenge login, AOI viewport sync, nearest-DC routing, cross-DC relocation |
| `soul_roaming.py` | Cross-world identity roaming: certificates signed by the source world, verified (signature + expiry + soul-hash derivation + optional user challenge-response) by the target world, with local soul mapping (`/roaming/*`; memory transfer channel still forthcoming) |

**Multi-Backend Deployment (same codebase, four backends)**

Select the storage backend via the `STORAGE` environment variable before running; default `sqlite`:

| STORAGE | Ledger | Session | Use Case |
|---|---|---|---|
| `sqlite` (default) | On-disk SQLite (`.world_data/world-<SHA-256 of world_id>/`) | Same database as ledger | Single machine / demo |
| `memory` | In-process `:memory:` (no disk) | In-memory dict | Testing / stateless demo |
| `redis` | Local SQLite | Redis (requires `pip install redis`; falls back to SQLite if absent) | Multi-instance shared sessions |
| `postgres` | PostgreSQL via psycopg2 (DSN from `DATABASE_URL` or `pg_dsn`) | SQLite | Large-scale ledger — requires the driver, does not silently fall back |

```bash
STORAGE=redis REDIS_URL=redis://cache:6379/0 python -m system.api            # scale-out
STORAGE=postgres DATABASE_URL=postgresql://user:pass@db:5432/world python -m system.api
```

Supporting deployment-level abstractions: `ShardRouter` (routing by `soul_hash`, default single shard), `SessionStore` (externalized session state), `CloudKmsProvider` (cloud KMS envelope encryption; falls back to the file backend when no cloud client is injected). Multi-datacenter deployment means laying out shard units — not code changes.

**Hardware Requirements & Deployment Topology**

Workload is pure CPU logical simulation (need state machine + SHA-256 hash chain + Ed25519 signing): no matrix operations, no local LLM inference, no GPU dependency. Runs on anything from a Raspberry Pi to a multi-datacenter cluster.

| Tier | Scenario | Reference Hardware | Storage Backend |
|---|---|---|---|
| Minimum | Demo / smoke tests / audit trail | 1 CPU core · 256MB–1GB RAM | `memory` / `sqlite` |
| Standard | Hundred-level agents + full 25-dimension audit | 2–4 cores · 2–4GB · SSD | `sqlite` |
| Scale | Thousand-level agents / production multi-instance | 4–8 cores · 8–16GB · SSD · Redis/PG | `redis` / `postgres` |

- Single agent decision is constant time; world tick is O(N) (N = agent count). The cost of scale is ledger I/O and disk growth, not compute.
- The only path that introduces external compute is LLM augmentation (via external API); the local core stays low-configuration.

</div>

<p align="center">— ✦ —</p>

## ✦ Demo & Verification

<div style="max-width: 1100px; margin: 0 auto; padding: 0 16px;">

**Society Simulation Demo** (`demo/virtual_world.py`) — an in-memory society simulation that demonstrates the agent and economic dynamics of the stack. It is **rule-layer driven**, not a self-contained toy: the five constitutive axioms (space · time · causation · existence · genesis) and the governance-law carriers are instantiated from `constitution_rules.py`, physics constants and the conservation tolerance come from `NOHN_LAW_AXIOMS`, and world history is a real SHA-256 chain (changing one block invalidates every block after it). It still does not import `system/` — the implementation layer stays in `system/` — and `audit_engine` can be pointed straight at it:

- 60×60 grid world, 30 initial agents, 80 resource nodes, 8 buildings
- Need-driven agents (five-level need model) with perceive → think → act loops and STM→LTM memory consolidation
- Economy with periodic UBI (every 10 ticks), wealth tax (every 30), inflation (every 50), and a wealth hard-cap rule; issuance is account-based, so the conservation identity is recomputable by a third party
- `run_gui()` renders the live world with pygame (pause / speed control / agent inspection); `run_headless(n)` runs n ticks and prints statistics plus a **7-dimension self-assessment** — which is not the constitutional audit

**Auditing the demo world** — `--audit` runs the Second Perspective Auditor against the simulated world. Its legacy full-admission configuration includes these checks.

| Dimension | Why it fails in the demo |
|---|---|
| Economic Law (1:1 peg) | The demo runs a closed virtual economy: no real-currency peg, no redemption channel, no oracles. |
| Interoperability (Law IX) | The demo's legacy configuration is checked for anchored settlement. A world applying for basic interoperability declares `interoperability_scope: basic`. |
| Identity Law (attestation) | The demo does not mint real Ed25519 keypairs (that lives in `system/keys.py`) and refuses to pass random bytes off as a public key — form-only compliance is not compliance. |

Full admission requires the applicable economy and identity evidence.

**Verification scripts** (all currently pass):

| Script | Scope | Runtime |
|---|---|---|
| `smoke_test.py` | Genesis proof → soul hash, challenge-response signing, session issuance, per-device revocation, auth-security audit, shard router, recovery pollution checks | ~1s |
| `tools/cluster_smoke.py` | 3-node local cluster: heartbeat, epoch broadcast, AOI replication, HLC convergence, migration handover, partition degradation & recovery | ~14s |
| `tools/edge_smoke.py` | Edge device: credential enrollment, challenge login, AOI viewport deltas, nearest-DC routing, cross-DC relocation, revocation | <1s |
| `tools/wiring_smoke.py` | Account abstraction (session-key issue → challenge → execute → constraints → revoke), key rotation (retired verifies / revoked kills tokens), identity root (Shamir 3-of-5 recovery), soul roaming (issue → tamper rejection → verify → map) | ~2s |
| `tools/reality_smoke.py` | Reality baseline R1–R5, basic and anchored-settlement admission across the protocol, bridge and audit, fail-closed referendums, and fork-only amendment | <1s |
| `tools/frames_smoke.py` | Primordial frames (Chapter &minus;1): the chapter self-audit (M1 discipline), the entropy seed entering the commitment, R4 **really executed** plus a regression probe proving the old hand-written literal now fails, the branch space rebuilt from the ledger, representation-layer isolation, the fairness form invariant, and the conservation law — including detection of a deliberately broken ledger, and fork ids staying unique across a restart — 56 checks | <1s |

**Designing your own tests?** See **[VERIFICATION.md](VERIFICATION.md)** — a claim inventory, test interfaces, and test-design techniques for independent teams.

**Expert Review Reports** (`expert_report.py`) — exports the auditor's machine-readable verdicts plus ledger hash anchors as a locally reproducible Markdown report (see `reports/`). The report itself is a display layer; every anchor (hash / verdict) points back to re-runnable primitives, so reviewers never need to trust the report.

</div>

<p align="center">— ✦ —</p>

## ✦ Enterprise Integration

<div style="max-width: 1100px; margin: 0 auto; padding: 0 16px;">

This base is a <strong>protocol guardian + reference implementation</strong>, not a single-operator platform. Three integration paths:

### A. Protocol Participant (Self-hosted, Data Stays Local)

Use an implementation that meets the Nohn standards for the requested scope. Set `world_config.interoperability_scope` to `basic` for identity, Agent visits, and authorized asset management. Basic admission checks communication, physics, reality, and identity.

```python
from system.protocol import ProtocolValidator

basic_config = dict(world_config, interoperability_scope="basic")
ok, failures = ProtocolValidator().validate(basic_config)
```

For anchored settlement, declare `anchored_settlement` and supply the economy configuration. Legacy configurations without a scope use the complete checks, including economy. Admission applies to the requested scope. Operators introducing real-world currency must meet the applicable requirements and arrange their own regulatory and financial-institution coordination. See the [Global Economic Unified Standard](law/Global%20economic%20unified%20standard).

<strong>Hard constraint</strong>: raw data (souls, assets, memories, world state) never leaves the data center. The protocol layer only exchanges verifiable proofs — hashes, signatures, Merkle roots, reserve proofs.

### B. Reference Implementation (Embedded)

Use the audited reference world directly — see "Programmatic Launch" above. Private keys stay in the device's memory; the ledger stores only public keys and hashes.

### C. API Integration (REST + WebSocket)

Key endpoints: `GET /health`, `GET /world`, `POST /world/tick`, `POST /world/snapshot`, `GET /audit`, `GET /audit/full`, `POST /agent/spawn`, `POST /protocol/validate`, `/auth/*` (challenge → issue → refresh → revoke, delayed-operation approve/cancel/process), `/credentials/*` (bind / list / revoke), `/aa/*` (account abstraction: session-key issue / list / revoke / challenge / execute), `/keys/*` (signing-key list / rotate / revoke), `POST /identity/root/generate`, `/roaming/*` (world register / certificate issue / verify / map / mapping lookup), `/recovery/*` (initiate / guardian/add / approve / cancel / finalize), `/economy/*` (por / issue / deposit / redeem), and the persistent WebSocket stream `/ws/world`.

- Register with a signed genesis declaration, then sign the login challenge with the registered private key to obtain a session. An optional public registration `personality` must match the signed declaration. Supply the access token in the WebSocket upgrade's `Authorization: Bearer ...` header.
- HTTP issue and deposit return `503` pending a verified reserve settlement integration. Trusted local callers of `issue_pegged` must supply an explicit, fully funded `initial_reserve`.
- To reopen a legacy single-world database, pass its directory as `data_dir` and use the original world ID. Mixed-world databases are rejected. Keep the same data directory and its memory seal key across restarts. Legacy memory seals establish a baseline from the surviving verified records.
- Governance uses the distinct Ed25519 public keys passed as `governance_keys` to `World`. Nodes enroll by signing their node ID and sign each ballot using `vote_message`. Pass a finalized proposal ID to `fork_world` for the matching `{"type": "fork_world", "changes": ...}` action. Each proposal authorizes one fork.

<strong>⚠ Production Hardening Notice</strong> — this is a reference implementation, not a turnkey production deployment. Before exposing any instance, operators MUST apply their own hardening. Known gaps an integrator is expected to close:

<ul>
  <li><strong>Admin gating on privileged endpoints</strong>: <code>/keys/rotate</code> and <code>/keys/revoke</code> currently require only an authenticated soul — no role model exists yet. Gate them at your reverse proxy (IP allowlist / mTLS) or extend the authorization layer with an admin role. Un-gated, a malicious authenticated soul could rotate server keys (disruption) or revoke the active key (mass session invalidation).</li>
  <li><strong>Cluster transport security</strong>: the inter-node TCP transport has no TLS and no node authentication — a node that can reach the cluster port can inject votes. Restrict cluster ports to a private network segment or front them with a VPN/mesh.</li>
  <li><strong>Key storage backend</strong>: the default KMS is a plain file backend (and <code>key_rotation</code> stores key material in the ledger database). For production, inject a real KMS client into <code>CloudKmsProvider</code> and back <code>KeyRotationManager</code> with it.</li>
  <li><strong>Proxy trust</strong>: the API trusts <code>X-Forwarded-For</code> for rate limiting — only run it behind a trusted proxy, or clients can spoof source IPs.</li>
</ul>


</div>

<p align="center">— ✦ —</p>

## ✦ Project Structure

```text
Second-Reality/
├── constitution_rules.py        # Constitution: axioms + primordial frames (Ch. −1) + ten laws + NOHN_LAW_AXIOMS
├── audit_engine.py              # Second Perspective Auditor: 25-dimension compliance review
├── constitution.py              # Aggregation layer (backward-compatible re-exports)
├── compatibility_bridge.py      # Legacy world "customs": semantic / physics / soul verification
├── demo/
│   └── virtual_world.py         # Society simulation demo (rule-layer driven; pygame GUI / headless / --audit)
├── smoke_test.py                # Account & session security verification
├── expert_report.py             # Expert review report export (auditor verdicts + hash anchors)
├── system/                      # Real implementation layer (23 modules)
│   ├── runtime.py               #   Genesis assembly + tick loop + STORAGE selection
│   ├── ledger.py                #   Persistent ledger + ShardRouter + PG/memory backends
│   ├── consensus.py             #   ≥2/3 referendum consensus + governance
│   ├── agent_engine.py          #   Need-driven agent + memory sealing
│   ├── api.py                   #   REST + WS + challenge-response auth + rate limiting
│   ├── protocol.py              #   Machine-readable law schema + validator
│   ├── keys.py                  #   Ed25519 + Shamir + KMS abstraction
│   ├── credentials.py           #   Account L1: multi-device credentials
│   ├── session.py               #   Account L2: stateful revocable sessions
│   ├── authorization.py         #   Account L3: tiered authorization + risk engine
│   ├── recovery.py              #   Account L4: social recovery + time lock
│   ├── identity_root.py         #   Account L0: master key + Shamir (server-side thin-client helper)
│   ├── account_abstraction.py   #   Session keys with spend/expiry/scope constraints (/aa/*)
│   ├── key_rotation.py          #   Server signing-key rotation, wired into session tokens (/keys/*)
│   ├── hlc.py                   #   Hybrid logical clock
│   ├── spatial_sharding.py      #   Geo sharding + migration handover
│   ├── aoi_sync.py              #   AOI delta synchronization
│   ├── partition_guard.py       #   Partition detection + Merkle diff-merge
│   ├── hierarchical_consensus.py#   Intra-DC fast ring + inter-DC epoch
│   ├── cluster.py               #   Cluster wiring + heartbeat + dispatcher
│   ├── edge_sdk.py              #   AR / edge device access SDK
│   └── soul_roaming.py          #   Cross-world roaming certificates + soul mapping (/roaming/*)
├── law/                         # Communication / Economic / Identity / Physics / Primordial frames standards (text)
├── tools/                       # cluster_smoke / edge_smoke / frames_smoke / doc generation utilities
├── reports/                     # Exported expert review reports
├── assets/                      # banner.svg/png, overview.svg/png
├── .gitignore
├── LICENSE
└── README.md
```

<p align="center">— ✦ —</p>

## ✦ Ecosystem

SECOND REALITY DISTRIBUTED SYSTEM is a member of the NOHN AI ecosystem - a family built on deterministic executive kernels and auditable causal semantics. Public projects:

| Project | Repository | Role |
|---|---|---|
| **Second-Perspective Engine** | [nohn3043-arch/second-perspective-open](https://github.com/nohn3043-arch/second-perspective-open) | AI decision control infrastructure - public trust layer (spec / verifier / evidence) |
| **Antares** | [nohn3043-arch/Antares](https://github.com/nohn3043-arch/Antares) | GFSIP v1.0 - federated stable interoperability protocol with causal audit |
| **ai-draw** | [NOHN-AI/ai-draw](https://github.com/NOHN-AI/ai-draw) | AI-drawing prompt console |
| **Second-Reality** | [nohn3043-arch/Second-Reality](https://github.com/nohn3043-arch/Second-Reality) | Virtual-world infrastructure (Constitution / Law / Bridge) |

<p align="center">— ✦ —</p>

## ✦ License & Authorization

This repository is <strong>not open source</strong>. Dual-track model: free for personal non-commercial research; paid commercial license required for government / enterprise use. See [LICENSE](./LICENSE).

<strong>Trademark Notice</strong>: "Nohn™" and "Second Perspective™" are unregistered trademarks in the virtual world domain, protected by unfair competition law and common law passing-off principles. Any unauthorized commercial use constitutes infringement.

<strong>License Inquiries</strong>: International / Global — [ai@nohnlins.com](mailto:ai@nohnlins.com) · China — [lin@secondai.top](mailto:lin@secondai.top)

<p align="center">
  <a href="https://github.com/nohn3043-arch">GitHub</a>
  &nbsp;·&nbsp;
  <a href="https://www.nohnlins.com/">nohnlins.com</a>
  &nbsp;·&nbsp;
  <a href="mailto:ai@nohnlins.com">ai@nohnlins.com</a>
</p>
<p align="center"><sub>NOHN AI · SECOND REALITY DISTRIBUTED SYSTEM</sub></p>
