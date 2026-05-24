"""
动态扰动算子 Δ (Delta Perturbator)

基于太一万有理论，引入自适应差分隐私：
  根据查询者意图和权限动态注入最小必要噪声，
  模拟"真实的我"的动态性，使外部观测者无法构建静态模型。

理论依据：
  真实的"我"本身是动态的——我们的记忆在变化，认知在演化。
  Δ算子不是在"真实的我"上加噪声，而是让"真实的我"在每次观测中
  自然地呈现不同的面向。这比静态噪声更安全，因为它消除了
  "去噪还原真实"的可能性。

核心机制：
  1. Laplace机制：对数值型数据注入Laplace分布噪声
  2. 高斯机制：对数值型数据注入高斯分布噪声
  3. 隐私预算（ε）跟踪与消耗管理
  4. 根据κ值动态调整噪声强度
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


def laplace_noise(scale: float) -> float:
    """生成Laplace分布噪声

    Laplace(b) 的概率密度为 f(x) = (1/2b) * exp(-|x|/b)
    其中 b = Δf / ε（灵敏度/隐私预算）

    Args:
        scale: Laplace分布的尺度参数b

    Returns:
        Laplace噪声值
    """
    u = random.uniform(-0.5, 0.5)
    if u == 0:
        return 0.0
    return -scale * math.copysign(1, u) * math.log(1 - 2 * abs(u))


def gaussian_noise(scale: float) -> float:
    """生成高斯分布噪声

    使用Box-Muller变换生成标准正态分布噪声，然后缩放。

    Args:
        scale: 标准差σ

    Returns:
        高斯噪声值
    """
    u1 = random.uniform(0, 1)
    u2 = random.uniform(0, 1)
    if u1 == 0:
        u1 = 1e-10
    z = math.sqrt(-2.0 * math.log(u1)) * math.cos(2 * math.pi * u2)
    return scale * z


@dataclass
class PerturbResult:
    """动态扰动结果

    Attributes:
        original: 原始数据
        perturbed: 扰动后数据
        noise_type: 噪声类型（laplace/gaussian）
        epsilon: 使用的隐私预算ε
        delta: δ参数（高斯机制使用）
        noise_scale: 噪声尺度参数
        kappa_at_time: 扰动时的边界耦合系数κ
        noise_level: 实际注入的噪声强度
        budget_remaining: 剩余隐私预算
        perturb_time_ms: 扰动耗时（毫秒）
    """

    original: Any
    perturbed: Any
    noise_type: str
    epsilon: float
    delta: float
    noise_scale: float
    kappa_at_time: float
    noise_level: float
    budget_remaining: float
    perturb_time_ms: float


class DeltaPerturbator:
    """动态扰动算子 Δ

    引入自适应差分隐私，根据查询者意图和权限动态注入最小必要噪声。
    支持Laplace和高斯两种噪声机制，以及隐私预算跟踪。

    核心公式：
      - Laplace机制: noise_scale = sensitivity / ε
      - 高斯机制: noise_scale = sensitivity * sqrt(2 * ln(1.25/δ)) / ε
      - κ动态调整: effective_ε = ε * κ（κ越大，有效ε越大，噪声越小）

    Attributes:
        total_epsilon: 总隐私预算
        consumed_epsilon: 已消耗的隐私预算
        sensitivity: 数据灵敏度（默认1.0）
        default_noise_type: 默认噪声类型
        delta: δ参数（高斯机制使用）
        history: 扰动历史记录
    """

    def __init__(
        self,
        total_epsilon: float = 10.0,
        sensitivity: float = 1.0,
        default_noise_type: str = "laplace",
        delta: float = 1e-5,
    ) -> None:
        """初始化Δ扰动算子

        Args:
            total_epsilon: 总隐私预算，越大表示允许更多隐私泄露
            sensitivity: 数据灵敏度Δf，即查询函数的最大变化量
            default_noise_type: 默认噪声类型，"laplace"或"gaussian"
            delta: δ参数，高斯机制的失败概率参数
        """
        self.total_epsilon: float = max(0.01, total_epsilon)
        self.consumed_epsilon: float = 0.0
        self.sensitivity: float = max(0.001, sensitivity)
        self.default_noise_type: str = default_noise_type if default_noise_type in ("laplace", "gaussian") else "laplace"
        self.delta: float = max(1e-10, delta)
        self.history: List[Dict[str, Any]] = []

    def compute_noise_scale(
        self,
        epsilon: float,
        kappa: float = 0.5,
        noise_type: Optional[str] = None,
    ) -> float:
        """计算噪声尺度

        根据隐私预算、边界耦合系数κ和噪声类型计算噪声尺度。
        κ动态调整：effective_ε = ε * (1 - κ + 0.1)
          - κ→0（完全孤立）：有效ε很小，噪声很大
          - κ→1（完全透明）：有效ε很大，噪声很小

        Args:
            epsilon: 隐私预算ε
            kappa: 边界耦合系数κ
            noise_type: 噪声类型

        Returns:
            噪声尺度参数
        """
        n_type = noise_type or self.default_noise_type
        # κ动态调整有效隐私预算
        # κ→0：有效ε → 0.1*ε（大噪声，强保护）
        # κ→1：有效ε → ε（小噪声，弱保护，因为信息本身已经在流动）
        effective_epsilon = epsilon * (0.1 + 0.9 * kappa)
        effective_epsilon = max(0.01, effective_epsilon)

        if n_type == "gaussian":
            # 高斯机制: σ = Δf * sqrt(2 * ln(1.25/δ)) / ε
            scale = self.sensitivity * math.sqrt(2 * math.log(1.25 / self.delta)) / effective_epsilon
        else:
            # Laplace机制: b = Δf / ε
            scale = self.sensitivity / effective_epsilon

        return scale

    def perturb_numeric(
        self,
        value: float,
        epsilon: float = 1.0,
        kappa: float = 0.5,
        noise_type: Optional[str] = None,
    ) -> PerturbResult:
        """对数值型数据进行动态扰动

        Args:
            value: 原始数值
            epsilon: 本次查询消耗的隐私预算
            kappa: 边界耦合系数κ
            noise_type: 噪声类型，None则使用默认类型

        Returns:
            PerturbResult 扰动结果

        Raises:
            ValueError: 隐私预算不足时
        """
        start_time = time.time()
        n_type = noise_type or self.default_noise_type

        # 检查隐私预算
        if self.consumed_epsilon + epsilon > self.total_epsilon:
            raise ValueError(
                f"隐私预算不足：已消耗{self.consumed_epsilon:.4f}/{self.total_epsilon:.4f}，"
                f"本次需要{epsilon:.4f}"
            )

        # 计算噪声尺度
        scale = self.compute_noise_scale(epsilon, kappa, n_type)

        # 生成噪声
        if n_type == "gaussian":
            noise = gaussian_noise(scale)
        else:
            noise = laplace_noise(scale)

        perturbed_value = value + noise
        noise_level = abs(noise)

        # 消耗隐私预算
        self.consumed_epsilon += epsilon

        elapsed_ms = (time.time() - start_time) * 1000

        result = PerturbResult(
            original=round(value, 6),
            perturbed=round(perturbed_value, 6),
            noise_type=n_type,
            epsilon=epsilon,
            delta=self.delta,
            noise_scale=round(scale, 6),
            kappa_at_time=round(kappa, 4),
            noise_level=round(noise_level, 6),
            budget_remaining=round(self.total_epsilon - self.consumed_epsilon, 6),
            perturb_time_ms=round(elapsed_ms, 2),
        )

        # 记录历史
        self.history.append({
            "timestamp": time.time(),
            "original": result.original,
            "perturbed": result.perturbed,
            "noise_type": n_type,
            "epsilon": epsilon,
            "kappa": kappa,
            "noise_scale": scale,
            "noise_level": noise_level,
        })

        return result

    def perturb_text(
        self,
        text: str,
        epsilon: float = 1.0,
        kappa: float = 0.5,
        noise_type: Optional[str] = None,
    ) -> PerturbResult:
        """对文本型数据进行动态扰动

        对文本中的数值型片段（如统计值、测量值）注入噪声，
        非数值部分保持不变。

        Args:
            text: 原始文本
            epsilon: 隐私预算
            kappa: 边界耦合系数κ
            noise_type: 噪声类型

        Returns:
            PerturbResult 扰动结果
        """
        import re

        start_time = time.time()
        n_type = noise_type or self.default_noise_type

        # 检查隐私预算
        if self.consumed_epsilon + epsilon > self.total_epsilon:
            raise ValueError(
                f"隐私预算不足：已消耗{self.consumed_epsilon:.4f}/{self.total_epsilon:.4f}"
            )

        # 计算噪声尺度
        scale = self.compute_noise_scale(epsilon, kappa, n_type)

        # 对文本中的数值进行扰动
        perturbed_text = text
        total_noise_level = 0.0
        num_perturbed = 0

        def replace_number(match: Any) -> str:
            nonlocal total_noise_level, num_perturbed
            try:
                value = float(match.group())
                if n_type == "gaussian":
                    noise = gaussian_noise(scale)
                else:
                    noise = laplace_noise(scale)
                perturbed = value + noise
                total_noise_level += abs(noise)
                num_perturbed += 1
                # 保持小数位数
                if "." in match.group():
                    decimals = len(match.group().split(".")[1])
                    return f"{perturbed:.{decimals}f}"
                return str(round(perturbed))
            except ValueError:
                return match.group()

        # 匹配浮点数和整数
        perturbed_text = re.sub(r'-?\d+\.?\d*', replace_number, perturbed_text)

        avg_noise = total_noise_level / max(1, num_perturbed)

        # 消耗隐私预算
        self.consumed_epsilon += epsilon

        elapsed_ms = (time.time() - start_time) * 1000

        result = PerturbResult(
            original=text,
            perturbed=perturbed_text,
            noise_type=n_type,
            epsilon=epsilon,
            delta=self.delta,
            noise_scale=round(scale, 6),
            kappa_at_time=round(kappa, 4),
            noise_level=round(avg_noise, 6),
            budget_remaining=round(self.total_epsilon - self.consumed_epsilon, 6),
            perturb_time_ms=round(elapsed_ms, 2),
        )

        self.history.append({
            "timestamp": time.time(),
            "type": "text",
            "original_length": len(text),
            "perturbed_length": len(perturbed_text),
            "noise_type": n_type,
            "epsilon": epsilon,
            "kappa": kappa,
            "noise_scale": scale,
            "avg_noise_level": avg_noise,
            "num_perturbed": num_perturbed,
        })

        return result

    def get_budget_status(self) -> Dict[str, Any]:
        """获取隐私预算状态

        Returns:
            包含预算使用详情的字典
        """
        return {
            "total_epsilon": self.total_epsilon,
            "consumed_epsilon": round(self.consumed_epsilon, 6),
            "remaining_epsilon": round(self.total_epsilon - self.consumed_epsilon, 6),
            "consumption_ratio": round(self.consumed_epsilon / max(0.01, self.total_epsilon), 4),
            "sensitivity": self.sensitivity,
            "default_noise_type": self.default_noise_type,
            "delta": self.delta,
            "history_count": len(self.history),
        }

    def reset_budget(self, total_epsilon: Optional[float] = None) -> None:
        """重置隐私预算

        Args:
            total_epsilon: 新的总预算，None则保持不变
        """
        if total_epsilon is not None:
            self.total_epsilon = max(0.01, total_epsilon)
        self.consumed_epsilon = 0.0
        self.history.clear()
