"""
TEE可信执行环境模拟器 (TEE Enclave Simulator)

模拟硬件级隔离的"飞地"执行环境：
  - 在低维物理空间构建高维安全子空间
  - 能效比（η）最高，因为硬件隔离的计算开销远低于密码学隔离

理论依据：
  TEE在物理层面创建了一个"高维安全子空间"——
  从外部观测者的视角，飞地内部是不可观测的（类似量子力学的测量问题），
  但从飞地内部，数据是明文可处理的，无需密码学开销。

核心功能：
  1. 进程隔离模拟（安全上下文切换）
  2. 入口/出口数据检查
  3. 飞地内计算不可被外部观测
  4. 度量报告（attestation）生成
"""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional


@dataclass
class AttestationReport:
    """TEE度量报告

    类似于Intel SGX的attestation机制，
    证明飞地内的计算环境和结果的可信性。

    Attributes:
        enclave_id: 飞地唯一标识
        measurement_hash: 飞地初始状态度量哈希
        computation_hash: 计算结果哈希
        timestamp: 度量时间戳
        status: 度量状态（valid/invalid/compromised）
        entry_data_hash: 入口数据哈希
        exit_data_hash: 出口数据哈希
        computation_time_ms: 计算耗时
        nonce: 随机挑战数
        signature: 模拟签名
    """

    enclave_id: str
    measurement_hash: str
    computation_hash: str
    timestamp: float
    status: str = "valid"
    entry_data_hash: str = ""
    exit_data_hash: str = ""
    computation_time_ms: float = 0.0
    nonce: str = ""
    signature: str = ""


@dataclass
class EnclaveLog:
    """飞地安全日志条目

    Attributes:
        timestamp: 日志时间戳
        event: 事件类型
        detail: 事件详情
        severity: 严重程度（info/warning/error）
    """

    timestamp: float
    event: str
    detail: str
    severity: str = "info"


class TeeEnclave:
    """TEE可信执行环境模拟器

    模拟硬件级隔离的飞地执行环境。
    飞地内的计算对外部不可观测，但结果经过度量报告验证可信。

    Attributes:
        enclave_id: 飞地唯一标识
        is_active: 飞地是否处于活动状态
        entry_rules: 入口数据检查规则
        exit_rules: 出口数据检查规则
        logs: 安全日志
        computation_count: 已执行的计算次数
        total_compute_time_ms: 累计计算耗时
    """

    def __init__(
        self,
        enclave_id: Optional[str] = None,
        entry_rules: Optional[List[str]] = None,
        exit_rules: Optional[List[str]] = None,
    ) -> None:
        """初始化TEE飞地

        Args:
            enclave_id: 飞地ID，None则自动生成
            entry_rules: 入口数据检查规则名称列表
            exit_rules: 出口数据检查规则名称列表
        """
        self.enclave_id: str = enclave_id or f"enclave-{str(uuid.uuid4())[:8]}"
        self.is_active: bool = False
        self.entry_rules: List[str] = entry_rules or ["no_raw_export", "type_check", "size_limit"]
        self.exit_rules: List[str] = exit_rules or ["no_sensitive_leak", "result_validation", "format_check"]
        self.logs: List[EnclaveLog] = []
        self.computation_count: int = 0
        self.total_compute_time_ms: float = 0.0
        self._measurement_hash: str = ""
        self._internal_state: Dict[str, Any] = {}
        self._generate_measurement()

    def _generate_measurement(self) -> None:
        """生成飞地初始度量哈希

        度量哈希类似SGX的MRENCLAVE，记录飞地的初始配置。
        """
        config = json.dumps({
            "enclave_id": self.enclave_id,
            "entry_rules": sorted(self.entry_rules),
            "exit_rules": sorted(self.exit_rules),
            "init_time": time.time(),
        }, sort_keys=True)
        self._measurement_hash = hashlib.sha256(config.encode()).hexdigest()
        self._log("init", f"飞地初始化完成，度量哈希: {self._measurement_hash[:16]}...")

    def _log(self, event: str, detail: str, severity: str = "info") -> None:
        """记录安全日志

        Args:
            event: 事件类型
            detail: 事件详情
            severity: 严重程度
        """
        self.logs.append(EnclaveLog(
            timestamp=time.time(),
            event=event,
            detail=detail,
            severity=severity,
        ))

    def _hash_data(self, data: Any) -> str:
        """计算数据哈希

        Args:
            data: 待哈希的数据

        Returns:
            SHA-256哈希值的前32位
        """
        if isinstance(data, (dict, list)):
            content = json.dumps(data, sort_keys=True, ensure_ascii=False)
        else:
            content = str(data)
        return hashlib.sha256(content.encode()).hexdigest()

    def _check_entry(self, data: Any) -> bool:
        """执行入口数据检查

        检查规则：
          - no_raw_export: 不允许原始数据直接导出标记
          - type_check: 数据类型验证
          - size_limit: 数据大小限制（模拟10MB上限）

        Args:
            data: 待检查的入口数据

        Returns:
            检查是否通过
        """
        # type_check
        if data is None:
            self._log("entry_check", "入口数据为None", "error")
            return False

        # size_limit（对序列化后大小做检查）
        try:
            serialized = json.dumps(data, ensure_ascii=False) if isinstance(data, (dict, list)) else str(data)
            if len(serialized) > 10 * 1024 * 1024:  # 10MB
                self._log("entry_check", f"入口数据过大: {len(serialized)} bytes", "error")
                return False
        except (TypeError, ValueError):
            self._log("entry_check", "入口数据序列化失败", "error")
            return False

        # no_raw_export
        if isinstance(data, dict) and data.get("_raw_export") is True:
            self._log("entry_check", "入口数据包含raw_export标记，拒绝", "warning")
            return False

        self._log("entry_check", "入口数据检查通过")
        return True

    def _check_exit(self, result: Any) -> bool:
        """执行出口数据检查

        检查规则：
          - no_sensitive_leak: 不允许泄露敏感字段
          - result_validation: 结果合法性验证
          - format_check: 输出格式验证

        Args:
            result: 待检查的出口结果

        Returns:
            检查是否通过
        """
        # result_validation
        if result is None:
            self._log("exit_check", "出口结果为None，可能计算异常", "warning")
            return True  # 允许返回None

        # no_sensitive_leak
        result_str = json.dumps(result, ensure_ascii=False) if isinstance(result, (dict, list)) else str(result)
        sensitive_markers = ["_raw_export", "_internal_state", "_private_key", "_secret"]
        for marker in sensitive_markers:
            if marker in result_str:
                self._log("exit_check", f"出口结果包含敏感标记: {marker}", "error")
                return False

        # format_check
        if isinstance(result, dict) and "error" in result and result["error"] is not None:
            self._log("exit_check", f"出口结果包含错误: {result['error']}", "warning")

        self._log("exit_check", "出口数据检查通过")
        return True

    def activate(self) -> Dict[str, Any]:
        """激活飞地

        Returns:
            激活结果
        """
        if self.is_active:
            self._log("activate", "飞地已处于活动状态", "warning")
            return {"status": "already_active", "enclave_id": self.enclave_id}

        self.is_active = True
        self._log("activate", "飞地已激活")
        return {
            "status": "activated",
            "enclave_id": self.enclave_id,
            "measurement_hash": self._measurement_hash[:32],
        }

    def deactivate(self) -> Dict[str, Any]:
        """停用飞地

        停用后清除内部状态，防止信息残留。

        Returns:
            停用结果
        """
        if not self.is_active:
            self._log("deactivate", "飞地未处于活动状态", "warning")
            return {"status": "already_inactive", "enclave_id": self.enclave_id}

        # 清除内部状态
        self._internal_state.clear()
        self.is_active = False
        self._log("deactivate", "飞地已停用，内部状态已清除")
        return {
            "status": "deactivated",
            "enclave_id": self.enclave_id,
        }

    def execute(
        self,
        data: Any,
        computation: Optional[str] = None,
        computation_fn: Optional[Callable] = None,
    ) -> Dict[str, Any]:
        """在飞地内执行计算

        模拟TEE飞地内的安全计算过程：
          1. 入口数据检查
          2. 上下文切换（进入飞地）
          3. 执行计算（对外不可观测）
          4. 上下文切换（退出飞地）
          5. 出口数据检查
          6. 生成度量报告

        Args:
            data: 输入数据
            computation: 预定义计算类型名称
                - "hash": 计算数据哈希
                - "aggregate": 数值聚合（求和/均值）
                - "filter": 过滤敏感字段
                - "transform": 数据变换
            computation_fn: 自定义计算函数，优先于预定义计算

        Returns:
            包含计算结果和度量报告的字典
        """
        if not self.is_active:
            self.activate()

        start_time = time.time()
        entry_hash = self._hash_data(data)

        # 步骤1：入口数据检查
        if not self._check_entry(data):
            return {
                "status": "entry_denied",
                "enclave_id": self.enclave_id,
                "error": "入口数据检查未通过",
            }

        self._log("context_switch", "进入飞地上下文")

        # 步骤2-3：在飞地内执行计算（对外不可观测）
        try:
            if computation_fn is not None:
                result = computation_fn(data)
            else:
                result = self._execute_preset(data, computation or "hash")
        except Exception as e:
            self._log("computation", f"计算异常: {str(e)}", "error")
            result = {"error": str(e)}

        compute_time_ms = (time.time() - start_time) * 1000
        self.computation_count += 1
        self.total_compute_time_ms += compute_time_ms

        self._log("context_switch", "退出飞地上下文")

        # 步骤4：出口数据检查
        if not self._check_exit(result):
            self._log("computation", "出口数据检查未通过，结果被拦截", "error")
            return {
                "status": "exit_denied",
                "enclave_id": self.enclave_id,
                "error": "出口数据检查未通过",
            }

        # 步骤5：生成度量报告
        exit_hash = self._hash_data(result)
        report = self._generate_attestation(entry_hash, exit_hash, compute_time_ms)

        self._log("computation", f"计算完成，耗时{compute_time_ms:.2f}ms")

        return {
            "status": "success",
            "enclave_id": self.enclave_id,
            "result": result,
            "attestation": {
                "enclave_id": report.enclave_id,
                "measurement_hash": report.measurement_hash[:32],
                "computation_hash": report.computation_hash[:32],
                "timestamp": report.timestamp,
                "status": report.status,
                "entry_data_hash": report.entry_data_hash[:32],
                "exit_data_hash": report.exit_data_hash[:32],
                "computation_time_ms": round(report.computation_time_ms, 2),
                "nonce": report.nonce,
                "signature": report.signature[:32],
            },
            "compute_time_ms": round(compute_time_ms, 2),
        }

    def _execute_preset(self, data: Any, computation: str) -> Any:
        """执行预定义计算类型

        Args:
            data: 输入数据
            computation: 计算类型名称

        Returns:
            计算结果
        """
        if computation == "hash":
            return {"hash": self._hash_data(data)}

        elif computation == "aggregate":
            if isinstance(data, dict) and "values" in data:
                values = data["values"]
                if isinstance(values, list) and all(isinstance(v, (int, float)) for v in values):
                    return {
                        "sum": sum(values),
                        "mean": sum(values) / len(values),
                        "count": len(values),
                        "min": min(values),
                        "max": max(values),
                    }
            return {"error": "aggregate计算需要包含数值列表的'values'字段"}

        elif computation == "filter":
            if isinstance(data, dict):
                # 过滤以_开头的内部字段
                filtered = {k: v for k, v in data.items() if not k.startswith("_")}
                # 过滤已知敏感字段
                sensitive_fields = {"password", "secret", "token", "private_key", "ssn"}
                filtered = {k: v for k, v in filtered.items() if k.lower() not in sensitive_fields}
                return filtered
            return data

        elif computation == "transform":
            if isinstance(data, dict):
                # 对数值字段进行归一化
                result = {}
                for k, v in data.items():
                    if isinstance(v, (int, float)):
                        result[k] = round(v / max(1, abs(v)), 4) if v != 0 else 0.0
                    else:
                        result[k] = v
                return result
            return data

        else:
            return {"hash": self._hash_data(data), "note": f"未知计算类型'{computation}'，使用默认hash"}

    def _generate_attestation(
        self,
        entry_hash: str,
        exit_hash: str,
        compute_time_ms: float,
    ) -> AttestationReport:
        """生成度量报告

        Args:
            entry_hash: 入口数据哈希
            exit_hash: 出口数据哈希
            compute_time_ms: 计算耗时

        Returns:
            AttestationReport度量报告
        """
        nonce = str(uuid.uuid4())[:16]
        computation_hash = hashlib.sha256(
            f"{self._measurement_hash}:{entry_hash}:{exit_hash}:{nonce}".encode()
        ).hexdigest()

        # 模拟签名（实际TEE中由硬件密钥签名）
        sign_data = f"{self.enclave_id}:{computation_hash}:{nonce}:{time.time()}"
        signature = hashlib.sha256(sign_data.encode()).hexdigest()

        return AttestationReport(
            enclave_id=self.enclave_id,
            measurement_hash=self._measurement_hash,
            computation_hash=computation_hash,
            timestamp=time.time(),
            status="valid",
            entry_data_hash=entry_hash,
            exit_data_hash=exit_hash,
            computation_time_ms=compute_time_ms,
            nonce=nonce,
            signature=signature,
        )

    def get_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        """获取安全日志

        Args:
            limit: 返回的最大日志条数

        Returns:
            日志条目列表
        """
        logs = self.logs[-limit:] if limit > 0 else self.logs
        return [
            {
                "timestamp": log.timestamp,
                "event": log.event,
                "detail": log.detail,
                "severity": log.severity,
            }
            for log in logs
        ]

    def get_status(self) -> Dict[str, Any]:
        """获取飞地状态

        Returns:
            包含飞地状态的字典
        """
        return {
            "enclave_id": self.enclave_id,
            "is_active": self.is_active,
            "measurement_hash": self._measurement_hash[:32],
            "entry_rules": self.entry_rules,
            "exit_rules": self.exit_rules,
            "computation_count": self.computation_count,
            "total_compute_time_ms": round(self.total_compute_time_ms, 2),
            "avg_compute_time_ms": round(
                self.total_compute_time_ms / max(1, self.computation_count), 2
            ),
            "log_count": len(self.logs),
        }
