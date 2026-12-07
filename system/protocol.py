# system/protocol.py - 互认协议（law 四标准机器可读化）
# ============================================================
# 职责：把 law/ 目录的四份人读规范，固化为机器可读的 JSON Schema，
#   并提供统一验证器。这是"多实现网络"互认的机器前提：
#   第三方实现可按申请范围提供 world_config，由宪法第九条校验接入配置。
#
# 单一权威来源：判定阈值仍引用 constitution_rules.NOHN_LAW_AXIOMS，
#   本模块只做"契约序列化 + 校验编排"，不重复硬编码物理常数。
# ============================================================

from typing import Any, Dict, List, Tuple

from constitution_rules import (
    DEFAULT_INTEROPERABILITY_SCOPE,
    INTEROPERABILITY_SCOPES,
    MandatoryInteroperability,
    NOHN_LAW_AXIOMS,
)

# ---- 四份机器可读契约（JSON Schema，供第三方实现自检与文档生成）----

PHYSICS_SCHEMA: Dict[str, Any] = {
    "title": "Physics Baseline / Reality Baseline Standard (law/Physics baseline standard) V3.0",
    "type": "object",
    "required": ["gravity", "time_dilation", "unit_scale", "no_dimensional_inflation"],
    "properties": {
        "gravity": {"type": "number"},
        "time_dilation": {"type": "number"},
        "unit_scale": {"type": "string"},
        "no_dimensional_inflation": {"type": "boolean", "const": True},
    },
}

REALITY_SCHEMA: Dict[str, Any] = {
    "title": "Reality Baseline (law/Physics baseline standard V3.0 · R1–R5)",
    "type": "object",
    "description": (
        "主题：虚拟世界必须是一个真实的世界。真实性是结构性属性——"
        "描述规则如何被设定与被执行，不描述规则的具体内容。"
        "检验对象是「不变性」，不是「数值是否等于 9.80665」。 | "
        "Subject: a virtual world must be a real world. Reality is a structural "
        "property — it describes how rules are set and enforced, not what the rules' "
        "contents are. The object of audit is invariance, not whether the value "
        "equals 9.80665."
    ),
    "required": [
        "genesis_locked",
        "constants_globally_consistent",
        "no_exogenous_injection",
        "published_commitment",
        "ledger_commitment",
        "reaction_table_complete",
    ],
    "properties": {
        "genesis_locked": {
            "type": "boolean", "const": True,
            "description": ("R1 创世锁定：常数注入即锁，无超级用户/后台修正通道 | "
                            "R1 Genesis Lock: constants injected once at genesis, then locked; "
                            "no superuser or back-door modification path"),
        },
        "constants_globally_consistent": {
            "type": "boolean", "const": True,
            "description": ("R2 全域一致：所有区域/实例/副本使用同一组常数 | "
                            "R2 Global Consistency: one constant set across all regions, "
                            "instances and replicas; no regional exceptions or hidden parameters"),
        },
        "no_exogenous_injection": {
            "type": "boolean", "const": True,
            "description": ("R3 因果闭合：禁止在因果链之外写入世界状态（含创世者与审计方） | "
                            "R3 Causal Closure: no exogenous state injection by any party, "
                            "including the founder and the auditor"),
        },
        "published_commitment": {
            "type": "string",
            "description": ("R4 对外公示的常数集承诺哈希 | "
                            "R4 commitment hash of the constant set published by the world"),
        },
        "ledger_commitment": {
            "type": "string",
            "description": ("R4 账本锚定的常数集承诺哈希；须与 published_commitment 相等 | "
                            "R4 commitment hash anchored in the ledger; must equal published_commitment"),
        },
        "reaction_table_complete": {
            "type": "boolean", "const": True,
            "description": ("R5 反应表完备：创世完备声明，未声明即不发生（fail-closed） | "
                            "R5 Reaction Table Completeness: declared in full at genesis; "
                            "undeclared reaction = no reaction (fail-closed)"),
        },
    },
    "x-commitment-algorithm": (
        "sha256 over JSON of the constant set with keys sorted; "
        "see constitution_rules.ImmutableWorldRule.commitment()"
    ),
}

IDENTITY_SCHEMA: Dict[str, Any] = {
    "title": "Identity Attestation Standard (law/Identity attestation standard)",
    "type": "object",
    "required": ["soul_hash_sha256", "non_revocable", "cross_world_portable", "asset_bound"],
    "properties": {
        "soul_hash_sha256": {"type": "boolean", "const": True},
        "non_revocable": {"type": "boolean", "const": True},
        "cross_world_portable": {"type": "boolean", "const": True},
        "asset_bound": {"type": "boolean", "const": True},
    },
}

COMMUNICATION_SCHEMA: Dict[str, Any] = {
    "title": "Communication Protocol Standard (law/Communication protocol standard)",
    "type": "object",
    "required": ["uses_nohn_semantics", "unknown_downgraded", "vocab_mapped"],
    "properties": {
        "uses_nohn_semantics": {"type": "boolean", "const": True},
        "unknown_downgraded": {"type": "boolean", "const": True},
        "vocab_mapped": {"type": "boolean", "const": True},
    },
}

ECONOMY_SCHEMA: Dict[str, Any] = {
    "title": "Global Economic Unified Standard (law/Global economic unified standard)",
    "type": "object",
    "required": [
        "real_peg_1to1", "proof_of_reserve", "redemption_right",
        "unilateral_fee", "asset_bound_to_soul", "oracle_sources",
    ],
    "properties": {
        "real_peg_1to1": {"type": "boolean", "const": True},
        "proof_of_reserve": {"type": "boolean", "const": True},
        "redemption_right": {"type": "boolean", "const": True},
        "unilateral_fee": {"type": "boolean", "const": False},
        "asset_bound_to_soul": {"type": "boolean", "const": True},
        "oracle_sources": {
            "type": "array",
            "minItems": NOHN_LAW_AXIOMS["oracle_min_sources"],
            "items": {"type": "string", "minLength": 1},
            "description": "Must identify at least the minimum number of distinct oracle sources.",
        },
    },
}

INTEROPERABILITY_SCOPE_SCHEMA: Dict[str, Any] = {
    "title": "World interoperability scope (Constitution Art. 9)",
    "type": "string",
    "enum": list(INTEROPERABILITY_SCOPES),
    "default": DEFAULT_INTEROPERABILITY_SCOPE,
    "description": (
        "Optional world_config.interoperability_scope. Both scopes require communication, "
        "physics, reality, and identity. The anchored_settlement scope, also used when "
        "the field is omitted, additionally requires economy."
    ),
}

SCHEMAS: Dict[str, Dict[str, Any]] = {
    "physics": PHYSICS_SCHEMA,
    "reality": REALITY_SCHEMA,
    "identity": IDENTITY_SCHEMA,
    "communication": COMMUNICATION_SCHEMA,
    "economy": ECONOMY_SCHEMA,
    "interoperability_scope": INTEROPERABILITY_SCOPE_SCHEMA,
}


class ProtocolValidator(MandatoryInteroperability):
    """按宪法第九条校验申报范围。"""

    def validate(self, world_config: Dict) -> Tuple[bool, List[str]]:
        """返回申请范围是否通过与失败维度列表。"""
        dimensions = self.validate_dict(world_config)
        failures = [dimension for dimension, passed in dimensions.items() if not passed]
        return not failures, failures

    def validate_dict(self, world_config: Dict) -> Dict[str, bool]:
        """返回申请范围内各维度的布尔结果。"""
        return self.validate_dimensions(world_config)

    def validate_reality_detail(self, world_config: Dict) -> Dict[str, bool]:
        """
        R1–R5 逐条判据结果，供审计报告定位具体未通过的判据。

        与 validate_dict()["reality"] 的分工：后者是全通过布尔，
        前者是逐条布尔——审计需要知道「哪一条」不通过，而不只是「不通过」。
        """
        return self.physics_baseline.reality_compliant(world_config.get("physics", {}))


__all__ = ["SCHEMAS", "ProtocolValidator",
           "PHYSICS_SCHEMA", "REALITY_SCHEMA", "IDENTITY_SCHEMA",
           "COMMUNICATION_SCHEMA", "ECONOMY_SCHEMA", "INTEROPERABILITY_SCOPE_SCHEMA"]
