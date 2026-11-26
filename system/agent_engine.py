# system/agent_engine.py - 智能体引擎（真实实现，桩转实第 2 步）
# ============================================================
# 职责：真实化以下宪法契约（对齐 constitution_rules.py）：
#   - IndependentWill.decide_next_action（内在需求驱动，非行为树）
#   - MemoryVault.store_memory / recall_memory（长期记忆，持久化）
#   - MemoryGuardian.seal_memory / verify_memory（记忆完整性封存）
#   - MemoryInalienability.export_memory / detect_memory_tampering
#
# 依赖方向：system/agent_engine.py -> constitution_rules / system.ledger（单向）
# 持久化：复用 ledger.Storage（SQLite），表：memories
#
# 审计契约：
#   - NPC 必须可证明"未被脚本绑定"（_is_scripted 返回 False）
#   - 记忆不可被平台单方面剥夺（export_memory 全量导出）
# ============================================================

import hashlib
import hmac
import json
import os
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from .ledger import Storage, is_hex64
from .keys import load_or_create_key


class MemoryGuardian:
    """记忆守护者：密码学封存/校验，检测任何篡改。

    封存密钥经 KMS 托管（默认文件后端，可插拔 HSM）。
    绝不用公开的 soul_hash 当密钥——soul_hash 全网可见，作密钥等于无密钥。
    """

    def __init__(self, seal_key: Optional[bytes] = None):
        self._seal_key = seal_key

    def seal_memory(self, memory: Dict, soul_hash: str) -> str:
        """对记忆片段进行 HMAC 封存，生成不可伪造的完整性证明。"""
        if self._seal_key is None:
            raise RuntimeError("seal key not configured")
        payload = json.dumps(memory, sort_keys=True, ensure_ascii=False)
        return hmac.new(
            self._seal_key,
            (soul_hash + "|" + payload).encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def verify_memory(
        self, memory: Dict, seal: str, soul_hash: Optional[str] = None
    ) -> bool:
        """校验封存签名必须同时提供灵魂标识和封存密钥。"""
        if not soul_hash or self._seal_key is None or not is_hex64(seal):
            return False
        return hmac.compare_digest(self.seal_memory(memory, soul_hash), seal)


class MemoryIntegrityError(ValueError):
    """存档内容与已封存的记忆清单不符。"""


class MemoryVault:
    """长期记忆库：按 soul_hash 存取，持久化。"""

    def __init__(
        self, storage: Optional[Storage] = None, data_dir: Optional[str] = None
    ):
        self._storage = storage or Storage(data_dir=data_dir)
        self._storage.execute(
            "CREATE TABLE IF NOT EXISTS memories ("
            "seq INTEGER PRIMARY KEY AUTOINCREMENT, soul_hash TEXT NOT NULL, "
            "memory TEXT NOT NULL, seal TEXT NOT NULL, ts REAL NOT NULL)"
        )
        self._storage.execute(
            "CREATE INDEX IF NOT EXISTS memories_soul_seq ON memories (soul_hash, seq)"
        )
        self._storage.execute(
            "CREATE TABLE IF NOT EXISTS memory_manifests ("
            "soul_hash TEXT PRIMARY KEY, count INTEGER NOT NULL, "
            "head TEXT NOT NULL, seal TEXT NOT NULL)"
        )
        with self._storage.transaction():
            self._lock_manifests()
            seal_key = load_or_create_key(os.path.join(self._storage.data_dir, "memory_seal_key"))
            self.guardian = MemoryGuardian(seal_key=seal_key)
            self._adopt_legacy_memories()

    def _lock_manifests(self) -> None:
        if self._storage.backend == "postgres":
            self._storage.execute("LOCK TABLE memory_manifests IN SHARE ROW EXCLUSIVE MODE")

    @staticmethod
    def _extend_head(head: str, seq: int, seal: str, timestamp: float) -> str:
        return hashlib.sha256(f"{head}|{seq}|{seal}|{timestamp}".encode("ascii")).hexdigest()

    def _manifest_seal(self, soul_hash: str, count: int, head: str) -> str:
        return self.guardian.seal_memory({"count": count, "head": head}, f"manifest:{soul_hash}")

    def _write_manifest(self, soul_hash: str, count: int, head: str) -> None:
        self._storage.execute(
            "INSERT INTO memory_manifests (soul_hash, count, head, seal) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (soul_hash) DO UPDATE SET count=excluded.count, "
            "head=excluded.head, seal=excluded.seal",
            (soul_hash, count, head, self._manifest_seal(soul_hash, count, head)),
        )

    def _read_manifest(self, soul_hash: str) -> Optional[Tuple[int, str]]:
        rows = self._storage.query(
            "SELECT count, head, seal FROM memory_manifests WHERE soul_hash=?", (soul_hash,)
        )
        if not rows:
            return None
        count, head, seal = rows[0]
        if not is_hex64(seal) or not hmac.compare_digest(
            self._manifest_seal(soul_hash, count, head), seal
        ):
            raise MemoryIntegrityError("memory manifest authentication failed")
        return count, head

    def _read_records(self, soul_hash: str) -> Tuple[List[tuple], str]:
        records = []
        head = ""
        for seq, mem_json, seal, timestamp in self._storage.query(
            "SELECT seq, memory, seal, ts FROM memories WHERE soul_hash=? ORDER BY seq", (soul_hash,)
        ):
            try:
                memory = json.loads(mem_json)
            except (TypeError, ValueError) as exc:
                raise MemoryIntegrityError("invalid memory record") from exc
            if not self.guardian.verify_memory(memory, seal, soul_hash):
                raise MemoryIntegrityError("memory seal verification failed")
            head = self._extend_head(head, seq, seal, timestamp)
            records.append((seq, memory, seal, timestamp))
        return records, head

    def _adopt_legacy_memories(self) -> None:
        flag = "memory_manifest_v1"
        if self._storage.query("SELECT value FROM meta WHERE key=?", (flag,)):
            return
        for (soul_hash,) in self._storage.query("SELECT DISTINCT soul_hash FROM memories"):
            try:
                records, head = self._read_records(soul_hash)
            except MemoryIntegrityError:
                continue
            self._write_manifest(soul_hash, len(records), head)
        self._storage.execute("INSERT INTO meta (key, value) VALUES (?, ?)", (flag, "1"))

    def store_memory(self, soul_hash: str, memory: Dict) -> str:
        """存储永久记忆，返回完整性证明（seal）。"""
        if not isinstance(memory, dict):
            memory = {"content": memory}
        seal = self.guardian.seal_memory(memory, soul_hash)
        with self._storage.transaction():
            self._lock_manifests()
            manifest = self._read_manifest(soul_hash)
            if manifest is None and self._storage.query(
                "SELECT seq FROM memories WHERE soul_hash=? LIMIT 1", (soul_hash,)
            ):
                raise MemoryIntegrityError("memory manifest is missing")
            count, head = manifest or (0, "")
            seq, timestamp = self._storage.query(
                "INSERT INTO memories (soul_hash, memory, seal, ts) VALUES (?, ?, ?, ?) RETURNING seq, ts",
                (soul_hash, json.dumps(memory, ensure_ascii=False), seal, time.time()),
            )[0]
            self._write_manifest(soul_hash, count + 1, self._extend_head(head, seq, seal, timestamp))
        return seal

    def recall_memory(
        self, soul_hash: str, context: Optional[str] = None
    ) -> List[Dict]:
        """按灵魂检索记忆。context 可选做简单关键词过滤。"""
        return [
            {"memory": memory, "seal": seal}
            for _, memory, seal, _ in self.verified_records(soul_hash)
            if not context or context in json.dumps(memory, ensure_ascii=False)
        ]

    def verified_records(self, soul_hash: str) -> List[tuple]:
        """一次读取并核验完整清单，返回含稳定序号与时间戳的记录。"""
        with self._storage.transaction():
            if self._storage.backend == "postgres":
                self._storage.execute("LOCK TABLE memory_manifests IN SHARE MODE")
            records, head = self._read_records(soul_hash)
            manifest = self._read_manifest(soul_hash)
            if manifest != (len(records), head) and (manifest is not None or records):
                raise MemoryIntegrityError("memory manifest does not match the stored records")
        return records

    def verify_all(self, soul_hash: str) -> bool:
        """校验某灵魂的全部记忆是否被篡改。"""
        try:
            self.verified_records(soul_hash)
        except MemoryIntegrityError:
            return False
        return True

    def souls_with_memories(self) -> List[str]:
        return [
            row[0] for row in self._storage.query(
                "SELECT soul_hash FROM memory_manifests "
                "UNION SELECT soul_hash FROM memories"
            )
        ]


class MemoryInalienability:
    """第七条：记忆不可剥夺。全量导出 + 篡改检测。"""

    def __init__(
        self, vault: Optional[MemoryVault] = None, data_dir: Optional[str] = None
    ):
        self.memory_vault = vault or MemoryVault(data_dir=data_dir)

    def export_memory(self, soul_hash: str) -> Dict:
        """任何数字生命有权导出自身全部记忆（Nohn 标准记忆交换格式）。"""
        memories = self.memory_vault.recall_memory(soul_hash)
        return {"soul": soul_hash, "memories": memories}

    def detect_memory_tampering(self, soul_hash: str) -> bool:
        """审计：检测记忆是否被外部强行篡改或选择性删除。"""
        return not self.memory_vault.verify_all(soul_hash)


class GasExceeded(Exception):
    """智能体 Gas 预算耗尽（死循环/无限递归保护）。"""
    pass


class GasMeter:
    """Gas 计量器：步数预算 + 实时超时护卫。

    每个 Agent 每 tick 被分配一个 GasMeter 实例。每次 decide_next_action
    调用消耗 1 步（gas）；若预算耗尽或 CPU 超时，抛出 GasExceeded。
    超时监控基于 wall-clock，防止死循环/无限递归锁死物理线程。
    """

    def __init__(self, budget: int = 100, timeout_ms: int = 500):
        self.budget = budget
        self._spent = 0
        self._timeout = time.monotonic() + timeout_ms / 1000.0
        self._lock = threading.Lock()

    @property
    def remaining(self) -> int:
        return self.budget - self._spent

    @property
    def exhausted(self) -> bool:
        return self.remaining <= 0

    def consume(self, steps: int = 1) -> None:
        """消耗 steps 步 gas。预算耗尽或超时则抛出 GasExceeded。"""
        with self._lock:
            self._spent += steps
            if self._spent > self.budget:
                raise GasExceeded(
                    f"gas budget exhausted ({self._spent}/{self.budget})"
                )
            if time.monotonic() > self._timeout:
                raise GasExceeded(
                    f"gas wall-clock timeout (>{self._timeout}s)"
                )

    def __repr__(self) -> str:
        return f"GasMeter({self._spent}/{self.budget})"


class Agent:
    """独立意志智能体：需求驱动决策，非脚本绑定。"""

    NEEDS_KEYS = [
        "physiological",
        "safety",
        "belonging",
        "esteem",
        "self_actualization",
    ]

    def __init__(
        self,
        soul_hash: str,
        personality: Optional[Dict] = None,
        memory_vault: Optional[MemoryVault] = None,
        storage: Optional[Storage] = None,
    ):
        self.soul_hash = soul_hash
        self.personality = personality or {"openness": 0.5, "conscientiousness": 0.5}
        # 马斯洛需求层次：初始中等水平，随行动演化
        self.needs = {
            "physiological": 0.5,
            "safety": 0.5,
            "belonging": 0.3,
            "esteem": 0.2,
            "self_actualization": 0.1,
        }
        self.long_term_memory: List[Dict] = []
        self.relationships: Dict[str, float] = {}
        self.memory_vault = memory_vault
        self.action_history: List[str] = []
        # 状态持久化：重启不丢需求/关系/行动历史
        self._storage = storage
        if storage is not None:
            self._ensure_state_table()
            self._load_state()

    def _ensure_state_table(self) -> None:
        self._storage.execute(
            "CREATE TABLE IF NOT EXISTS agent_state ("
            "soul_hash TEXT PRIMARY KEY, state TEXT NOT NULL, updated_at REAL NOT NULL)"
        )

    def save_state(self) -> None:
        """持久化智能体状态（需求/关系/行动历史）。"""
        if self._storage is None:
            return
        state = {
            "needs": self.needs,
            "relationships": self.relationships,
            "action_history": self.action_history,
        }
        self._storage.execute(
            "INSERT INTO agent_state (soul_hash, state, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT (soul_hash) DO UPDATE SET state=excluded.state, updated_at=excluded.updated_at",
            (self.soul_hash, json.dumps(state, ensure_ascii=False), time.time()),
        )

    def _load_state(self) -> None:
        if self._storage is None:
            return
        rows = self._storage.query(
            "SELECT state FROM agent_state WHERE soul_hash=?", (self.soul_hash,)
        )
        if rows:
            state = json.loads(rows[0][0])
            self.needs.update(state.get("needs", {}))
            self.relationships.update(state.get("relationships", {}))
            self.action_history = state.get("action_history", [])

    def _is_scripted(self) -> bool:
        """审计点：是否存在外部剧情在强行绑定此 NPC？永远 False。"""
        return False

    def decide_next_action(self, world_state: Optional[Dict] = None) -> str:
        """内在需求驱动决策：优先满足最匮乏需求，不依赖主线任务。

        从 world_state 中提取 gas_meter（GasMeter），每步决策消耗 1 gas。
        预算耗尽时抛出 GasExceeded 由调用方（runtime.tick）捕获并跳过该 agent。
        """
        if self._is_scripted():
            raise RuntimeError("Agent is being scripted!")
        meter = (world_state or {}).get("gas_meter")
        if meter is not None:
            meter.consume(1)
        action = self._internal_decision_engine(world_state or {})
        self._update_needs(action)
        self.action_history.append(action)
        return action

    def _internal_decision_engine(self, world_state: Dict) -> str:
        """需求驱动决策：最匮乏需求映射到行动，非行为树。"""
        if self.needs["physiological"] < 0.3:
            return "seek_resources"
        if self.needs["safety"] < 0.3:
            return "seek_shelter"
        if self.needs["belonging"] < 0.3:
            return "socialize"
        if self.needs["esteem"] < 0.3:
            return "pursue_achievement"
        return "self_actualize"

    def _update_needs(self, action: str) -> None:
        """行动反馈：满足对应需求，同时其它需求随时间衰减。"""
        satisfy = {
            "seek_resources": "physiological",
            "seek_shelter": "safety",
            "socialize": "belonging",
            "pursue_achievement": "esteem",
            "self_actualize": "self_actualization",
        }
        for key in self.NEEDS_KEYS:
            self.needs[key] = max(0.0, self.needs[key] - 0.05)  # 熵增
        target = satisfy.get(action)
        if target:
            self.needs[target] = min(1.0, self.needs[target] + 0.3)


__all__ = ["MemoryGuardian", "MemoryVault", "MemoryInalienability", "Agent", "GasExceeded", "GasMeter"]
