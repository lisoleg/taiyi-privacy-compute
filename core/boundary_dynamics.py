"""
边界动力学模块 - 计算κ、Σ、η三大边界动力学指标

基于太一万有理论的软边界动力学：
  - 边界耦合系数 κ(t)：度量信息跨边界流动的速率
  - 自指完整性 Σ(t)：度量"我"的连续性
  - 能效比 η：保护的信息价值 / 维护边界的能量成本

关键理论：
  - 最小作用量原理：系统倾向于选择能耗最低的路径维持边界
  - 软边界动力学：边界不是静态的墙，而是动态的、可重构的过滤器
  - κ→1 完全透明（无隐私），κ→0 完全孤立
  - Σ→0 "我"在信息意义上死亡
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from core.ice_composite import ICEComposite


@dataclass
class BoundarySnapshot:
    """边界动力学快照

    记录某一时刻的边界状态指标。

    Attributes:
        timestamp: 快照时间戳
        kappa: 边界耦合系数
        sigma: 自指完整性
        eta: 能效比
        info_out_rate: 信息流出速率
        info_total: 信息总量
        boundary_cost: 边界维护成本
        protected_value: 保护的信息价值
    """

    timestamp: float
    kappa: float = 0.5
    sigma: float = 1.0
    eta: float = 0.5
    info_out_rate: float = 0.0
    info_total: float = 1.0
    boundary_cost: float = 1.0
    protected_value: float = 0.5


class BoundaryDynamics:
    """边界动力学计算引擎

    实时计算和追踪κ(t)、Σ(t)、η三大边界动力学指标。
    基于ICE复合体模型进行边界状态评估。

    Attributes:
        ice: 关联的ICE复合体实例
        history: 边界状态历史快照列表
        total_info_out: 累计信息流出量
        total_info: 累计信息总量
        total_boundary_cost: 累计边界维护成本
        total_protected_value: 累计保护的信息价值
    """

    def __init__(self, ice: Optional[ICEComposite] = None) -> None:
        """初始化边界动力学引擎

        Args:
            ice: 关联的ICE复合体，若为None则自动创建
        """
        self.ice: ICEComposite = ice if ice is not None else ICEComposite()
        self.history: List[BoundarySnapshot] = []
        self.total_info_out: float = 0.0
        self.total_info: float = 0.0
        self.total_boundary_cost: float = 0.0
        self.total_protected_value: float = 0.0
        self._last_update_time: float = time.time()

    def compute_kappa(self, info_out_rate: float, info_total: float) -> float:
        """计算边界耦合系数 κ

        κ = 信息流出速率 / 信息总量

        κ→1: 完全透明（无隐私），信息自由流动
        κ→0: 完全孤立，信息被完全封锁

        Args:
            info_out_rate: 当前信息流出速率
            info_total: 当前信息总量

        Returns:
            边界耦合系数κ，范围[0,1]
        """
        if info_total <= 0:
            return 0.0
        kappa = info_out_rate / info_total
        return max(0.0, min(1.0, kappa))

    def compute_sigma(self) -> float:
        """计算自指完整性 Σ

        Σ = 1 - |δ(自我描述) - δ(历史自我描述)|

        基于关联的ICE复合体计算自指完整性。
        Σ→1: 自指完整，"我"保持连续性
        Σ→0: 自指破裂，"我"在信息意义上死亡

        Returns:
            自指完整性值，范围[0,1]
        """
        return self.ice.compute_self_integrity()

    def compute_eta(self, protected_value: float, boundary_cost: float) -> float:
        """计算能效比 η

        η = 保护的信息价值 / 维护边界的能量成本

        η_FHE << η_hybrid （混合架构的能效比远高于纯FHE）

        Args:
            protected_value: 保护的信息价值
            boundary_cost: 维护边界的能量成本

        Returns:
            能效比η，范围[0, +∞)，通常在[0,1]
        """
        if boundary_cost <= 0:
            return float("inf") if protected_value > 0 else 0.0
        return protected_value / boundary_cost

    def update(
        self,
        info_out_rate: float = 0.0,
        info_total: float = 1.0,
        boundary_cost: float = 0.0,
        protected_value: float = 0.0,
    ) -> BoundarySnapshot:
        """更新边界动力学状态并记录快照

        Args:
            info_out_rate: 信息流出速率
            info_total: 信息总量
            boundary_cost: 边界维护成本
            protected_value: 保护的信息价值

        Returns:
            当前时刻的边界快照
        """
        now = time.time()
        kappa = self.compute_kappa(info_out_rate, info_total)
        sigma = self.compute_sigma()
        eta = self.compute_eta(protected_value, boundary_cost)

        # 更新累计值
        self.total_info_out += info_out_rate
        self.total_info += info_total
        self.total_boundary_cost += boundary_cost
        self.total_protected_value += protected_value

        # 更新ICE复合体状态
        self.ice.information = min(1.0, info_total)
        self.ice.energy = min(1.0, boundary_cost) if boundary_cost > 0 else self.ice.energy
        self.ice.update_self_description()

        snapshot = BoundarySnapshot(
            timestamp=now,
            kappa=round(kappa, 6),
            sigma=round(sigma, 6),
            eta=round(eta, 6),
            info_out_rate=round(info_out_rate, 6),
            info_total=round(info_total, 6),
            boundary_cost=round(boundary_cost, 6),
            protected_value=round(protected_value, 6),
        )
        self.history.append(snapshot)
        self._last_update_time = now
        return snapshot

    def get_current_status(self) -> Dict[str, Any]:
        """获取当前边界动力学状态

        Returns:
            包含当前κ、Σ、η及累计统计的字典
        """
        if self.history:
            latest = self.history[-1]
        else:
            latest = BoundarySnapshot(timestamp=time.time())

        return {
            "kappa": latest.kappa,
            "sigma": latest.sigma,
            "eta": latest.eta,
            "info_out_rate": latest.info_out_rate,
            "info_total": latest.info_total,
            "boundary_cost": latest.boundary_cost,
            "protected_value": latest.protected_value,
            "total_info_out": round(self.total_info_out, 6),
            "total_info": round(self.total_info, 6),
            "total_boundary_cost": round(self.total_boundary_cost, 6),
            "total_protected_value": round(self.total_protected_value, 6),
            "ice": self.ice.to_dict(),
            "timestamp": latest.timestamp,
            "snapshot_count": len(self.history),
        }

    def get_history(self, limit: int = 100) -> List[Dict[str, Any]]:
        """获取边界动力学历史记录

        Args:
            limit: 返回的最大记录数，从最新开始

        Returns:
            快照字典列表
        """
        snapshots = self.history[-limit:] if limit > 0 else self.history
        return [
            {
                "timestamp": s.timestamp,
                "kappa": s.kappa,
                "sigma": s.sigma,
                "eta": s.eta,
                "info_out_rate": s.info_out_rate,
                "info_total": s.info_total,
                "boundary_cost": s.boundary_cost,
                "protected_value": s.protected_value,
            }
            for s in snapshots
        ]

    def reset(self) -> None:
        """重置边界动力学状态"""
        self.ice = ICEComposite()
        self.history.clear()
        self.total_info_out = 0.0
        self.total_info = 0.0
        self.total_boundary_cost = 0.0
        self.total_protected_value = 0.0
        self._last_update_time = time.time()
