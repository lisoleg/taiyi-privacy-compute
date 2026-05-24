"""
ICE复合体模型 - 信息-意识-能量结构

ICE（Information-Consciousness-Energy）复合体是太一万有理论中承载"我"的基本单元。
在隐私计算语境下，ICE复合体建模为：
  - I（信息维度）：数据本身的语义内容
  - C（意识维度）：数据主体对自身数据的认知与控制意愿
  - E（能量维度）：维护数据边界所需的计算资源

关键公式：
  - ICE总能量: E_ice = α*I + β*C + γ*E
  - 自指条件: I ⊂ Desc(ICE)，即信息包含对自身的描述
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ICEComposite:
    """ICE复合体：信息-意识-能量结构

    承载"我"的基本单元，用于建模隐私数据主体。
    信息维度度量数据语义丰富度，意识维度度量主体控制力，
    能量维度度量边界维护成本。

    Attributes:
        id: ICE复合体唯一标识
        information: 信息维度值，范围[0,1]，度量语义丰富度
        consciousness: 意识维度值，范围[0,1]，度量主体控制力
        energy: 能量维度值，范围[0,1]，度量边界维护资源
        alpha: 信息维度权重系数
        beta: 意识维度权重系数
        gamma: 能量维度权重系数
        self_description: 自指描述——ICE对自身的描述
        history: 历史自我描述快照列表
        created_at: 创建时间戳
        updated_at: 更新时间戳
    """

    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    information: float = 0.5
    consciousness: float = 0.5
    energy: float = 0.5
    alpha: float = 0.4
    beta: float = 0.3
    gamma: float = 0.3
    self_description: str = ""
    history: List[Dict[str, Any]] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def __post_init__(self) -> None:
        """初始化后验证参数范围"""
        self.information = max(0.0, min(1.0, self.information))
        self.consciousness = max(0.0, min(1.0, self.consciousness))
        self.energy = max(0.0, min(1.0, self.energy))
        # 归一化权重
        total = self.alpha + self.beta + self.gamma
        if total > 0:
            self.alpha /= total
            self.beta /= total
            self.gamma /= total
        if not self.self_description:
            self.self_description = self._generate_self_description()

    def _generate_self_description(self) -> str:
        """生成自指描述：ICE对自身状态的描述

        自指条件 I ⊂ Desc(ICE) 要求信息包含对自身的描述。
        这里我们用ICE三维度值编码为字符串作为自指描述。

        Returns:
            自指描述字符串
        """
        return f"ICE[{self.id}](I={self.information:.3f},C={self.consciousness:.3f},E={self.energy:.3f})"

    def total_energy(self) -> float:
        """计算ICE总能量

        E_ice = α*I + β*C + γ*E

        Returns:
            加权总能量值，范围[0,1]
        """
        return self.alpha * self.information + self.beta * self.consciousness + self.gamma * self.energy

    def update_self_description(self) -> None:
        """更新自指描述并记录历史

        每次更新前，将当前自指描述保存到历史快照中，
        以便后续计算自指完整性Σ。
        """
        self.history.append({
            "self_description": self.self_description,
            "information": self.information,
            "consciousness": self.consciousness,
            "energy": self.energy,
            "timestamp": time.time(),
        })
        self.self_description = self._generate_self_description()
        self.updated_at = time.time()

    def self_reference_delta(self) -> float:
        """计算自指描述的变化量

        δ(自我描述) = |当前描述 - 历史描述|

        基于信息维度值的变化来量化自指漂移。

        Returns:
            自指描述变化量，范围[0,1]
        """
        if not self.history:
            return 0.0
        last = self.history[-1]
        delta_i = abs(self.information - last["information"])
        delta_c = abs(self.consciousness - last["consciousness"])
        delta_e = abs(self.energy - last["energy"])
        # 加权变化量
        return self.alpha * delta_i + self.beta * delta_c + self.gamma * delta_e

    def compute_self_integrity(self) -> float:
        """计算自指完整性 Σ

        Σ = 1 - |δ(自我描述) - δ(历史自我描述)|

        Σ→1: 自指完整，"我"保持连续性
        Σ→0: 自指破裂，"我"在信息意义上死亡

        Returns:
            自指完整性值，范围[0,1]
        """
        current_delta = self.self_reference_delta()
        if len(self.history) < 2:
            # 不足两次历史记录时，直接用当前变化量
            return max(0.0, 1.0 - current_delta)

        # 计算前一次的变化量
        prev = self.history[-2]
        prev_prev = self.history[-3] if len(self.history) >= 3 else prev
        prev_delta_i = abs(prev["information"] - prev_prev["information"])
        prev_delta_c = abs(prev["consciousness"] - prev_prev["consciousness"])
        prev_delta_e = abs(prev["energy"] - prev_prev["energy"])
        prev_delta = self.alpha * prev_delta_i + self.beta * prev_delta_c + self.gamma * prev_delta_e

        # Σ = 1 - |δ_current - δ_prev|
        sigma = 1.0 - abs(current_delta - prev_delta)
        return max(0.0, min(1.0, sigma))

    def to_dict(self) -> Dict[str, Any]:
        """将ICE复合体序列化为字典

        Returns:
            包含所有属性的字典
        """
        return {
            "id": self.id,
            "information": round(self.information, 4),
            "consciousness": round(self.consciousness, 4),
            "energy": round(self.energy, 4),
            "alpha": round(self.alpha, 4),
            "beta": round(self.beta, 4),
            "gamma": round(self.gamma, 4),
            "total_energy": round(self.total_energy(), 4),
            "self_description": self.self_description,
            "self_integrity": round(self.compute_self_integrity(), 4),
            "history_count": len(self.history),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> ICEComposite:
        """从字典反序列化创建ICE复合体

        Args:
            data: 包含ICE属性的字典

        Returns:
            ICEComposite实例
        """
        ice = cls(
            id=data.get("id", str(uuid.uuid4())[:8]),
            information=data.get("information", 0.5),
            consciousness=data.get("consciousness", 0.5),
            energy=data.get("energy", 0.5),
            alpha=data.get("alpha", 0.4),
            beta=data.get("beta", 0.3),
            gamma=data.get("gamma", 0.3),
        )
        ice.self_description = data.get("self_description", ice._generate_self_description())
        ice.history = data.get("history", [])
        ice.created_at = data.get("created_at", time.time())
        ice.updated_at = data.get("updated_at", time.time())
        return ice
