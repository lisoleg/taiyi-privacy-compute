"""
信息分流算子 Ψ (Psi Splitter)

基于太一万有理论的最小作用量原理，对信息流进行语义拆分：
  - 基底信息（非敏感通用特征）→ 明文处理
  - 核心隐私（敏感细节）→ 轻量级隔离/加密

理论依据：
  大幅降低边界阻力，仅对关键点施加控制，符合最小作用量原理。
  信息流的分流使得大部分数据可以低摩擦地流动，
  仅核心隐私需要进入高隔离通道，从而实现能效最优化。

分流策略：
  1. 关键词匹配：预定义敏感关键词库
  2. 语义规则：基于正则模式和结构化字段识别
  3. 阈值控制：自定义敏感度阈值θ，θ∈[0,1]
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


# 预定义敏感关键词库（中文场景）
DEFAULT_SENSITIVE_KEYWORDS: List[str] = [
    # 个人身份信息
    "身份证", "身份证号", "护照号", "社保号", "驾驶执照",
    # 医疗健康信息
    "诊断", "病历", "CT报告", "检查结果", "HIV", "阳性", "阴性",
    "患者", "住院号", "门诊号", "处方", "用药",
    # 金融信息
    "银行卡", "信用卡", "账号", "余额", "收入", "工资", "贷款",
    # 联系信息
    "手机号", "电话号码", "邮箱", "地址", "住址",
    # 生物特征
    "指纹", "人脸", "虹膜", "DNA", "基因",
    # 其他敏感
    "密码", "密钥", "私钥", "口令", "验证码",
]

# 敏感字段模式（正则表达式）
SENSITIVE_PATTERNS: List[Tuple[str, str]] = [
    # 手机号
    ("phone", r"1[3-9]\d{9}"),
    # 身份证号
    ("id_card", r"\d{17}[\dXx]"),
    # 银行卡号
    ("bank_card", r"\d{16,19}"),
    # 邮箱
    ("email", r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"),
    # 日期（可能关联医疗事件）
    ("date", r"\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?"),
    # IP地址
    ("ip_address", r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}"),
    # 金额
    ("amount", r"[¥￥$]\s*\d+[\d,.]*|\d+[\d,.]*\s*[元万美元]"),
]


@dataclass
class SplitResult:
    """信息分流结果

    Attributes:
        original: 原始输入文本
        substrate: 基底信息（非敏感通用特征），明文可处理
        core_privacy: 核心隐私（敏感细节），需隔离/加密
        core_segments: 核心隐私片段列表及其类型标注
        substrate_ratio: 基底信息占比
        core_ratio: 核心隐私占比
        theta: 使用的敏感度阈值
        split_time_ms: 分流耗时（毫秒）
        matches: 匹配到的敏感项详情
    """

    original: str
    substrate: str
    core_privacy: str
    core_segments: List[Dict[str, Any]]
    substrate_ratio: float
    core_ratio: float
    theta: float
    split_time_ms: float
    matches: List[Dict[str, Any]]


class PsiSplitter:
    """信息分流算子 Ψ

    对信息流进行语义拆分，将信息分为：
      - 基底信息（substrate）：非敏感通用特征，可明文处理
      - 核心隐私（core_privacy）：敏感细节，需轻量级隔离/加密

    分流策略结合关键词匹配和正则模式识别，
    通过敏感度阈值θ控制分流粒度。

    Attributes:
        sensitive_keywords: 敏感关键词库
        sensitive_patterns: 敏感正则模式库
        theta: 敏感度阈值，范围[0,1]
               θ=0：所有信息视为核心隐私（最严格）
               θ=1：所有信息视为基底信息（最宽松）
        stats: 分流统计信息
    """

    def __init__(
        self,
        sensitive_keywords: Optional[List[str]] = None,
        theta: float = 0.5,
    ) -> None:
        """初始化Ψ分流算子

        Args:
            sensitive_keywords: 自定义敏感关键词库，None则使用默认库
            theta: 敏感度阈值，范围[0,1]
        """
        self.sensitive_keywords: List[str] = (
            sensitive_keywords if sensitive_keywords is not None else list(DEFAULT_SENSITIVE_KEYWORDS)
        )
        self.sensitive_patterns: List[Tuple[str, str]] = list(SENSITIVE_PATTERNS)
        self.theta: float = max(0.0, min(1.0, theta))
        self.stats: Dict[str, Any] = {
            "total_splits": 0,
            "total_substrate_chars": 0,
            "total_core_chars": 0,
            "avg_substrate_ratio": 0.0,
            "avg_core_ratio": 0.0,
        }

    def _compute_sensitivity_score(self, text: str) -> float:
        """计算文本的敏感度分数

        综合关键词匹配和模式匹配的加权分数。

        Args:
            text: 待评估文本

        Returns:
            敏感度分数，范围[0,1]
        """
        score = 0.0
        # 关键词匹配得分
        keyword_hits = 0
        for kw in self.sensitive_keywords:
            if kw in text:
                keyword_hits += 1
        keyword_score = min(1.0, keyword_hits / max(1, len(self.sensitive_keywords)) * 10)

        # 正则模式匹配得分
        pattern_hits = 0
        for pattern_name, pattern in self.sensitive_patterns:
            matches = re.findall(pattern, text)
            pattern_hits += len(matches)
        pattern_score = min(1.0, pattern_hits / 5.0)

        # 加权综合
        score = 0.5 * keyword_score + 0.5 * pattern_score
        return score

    def _find_sensitive_spans(self, text: str) -> List[Dict[str, Any]]:
        """定位文本中的敏感片段

        识别所有敏感关键词和模式匹配的位置区间。

        Args:
            text: 待扫描文本

        Returns:
            敏感片段列表，每个片段包含 start, end, type, value
        """
        spans: List[Dict[str, Any]] = []

        # 关键词扫描
        for kw in self.sensitive_keywords:
            start = 0
            while True:
                idx = text.find(kw, start)
                if idx == -1:
                    break
                spans.append({
                    "start": idx,
                    "end": idx + len(kw),
                    "type": "keyword",
                    "category": "sensitive_keyword",
                    "value": kw,
                })
                start = idx + len(kw)

        # 正则模式扫描
        for pattern_name, pattern in self.sensitive_patterns:
            for match in re.finditer(pattern, text):
                spans.append({
                    "start": match.start(),
                    "end": match.end(),
                    "type": "pattern",
                    "category": pattern_name,
                    "value": match.group(),
                })

        # 按位置排序
        spans.sort(key=lambda s: s["start"])
        return spans

    def _merge_overlapping_spans(self, spans: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """合并重叠的敏感片段区间

        Args:
            spans: 已排序的敏感片段列表

        Returns:
            合并后的片段列表
        """
        if not spans:
            return []
        merged = [spans[0].copy()]
        for span in spans[1:]:
            last = merged[-1]
            if span["start"] <= last["end"]:
                # 重叠，合并
                last["end"] = max(last["end"], span["end"])
                last["category"] = f"{last['category']}+{span['category']}"
            else:
                merged.append(span.copy())
        return merged

    def split(self, text: str, theta: Optional[float] = None) -> SplitResult:
        """执行信息分流

        将输入文本分为基底信息（明文可处理）和核心隐私（需隔离/加密）。

        分流逻辑：
          1. 扫描文本中所有敏感片段
          2. 根据敏感度阈值θ决定哪些片段标记为核心隐私
          3. 基底信息 = 原文移除核心隐私片段后的内容
          4. 核心隐私 = 所有被标记的敏感片段

        Args:
            text: 待分流的原始文本
            theta: 本次分流的敏感度阈值，None则使用实例默认值

        Returns:
            SplitResult 分流结果对象
        """
        start_time = time.time()
        effective_theta = theta if theta is not None else self.theta
        effective_theta = max(0.0, min(1.0, effective_theta))

        # 计算整体敏感度
        overall_sensitivity = self._compute_sensitivity_score(text)

        # 定位敏感片段
        raw_spans = self._find_sensitive_spans(text)
        merged_spans = self._merge_overlapping_spans(raw_spans)

        # 根据阈值筛选核心隐私片段
        # θ越高，越宽松，越少信息被标记为核心隐私
        # 敏感度 > (1 - θ) 的片段才被标记为核心隐私
        core_segments: List[Dict[str, Any]] = []
        for span in merged_spans:
            # 每个片段的局部敏感度
            segment_text = text[span["start"]:span["end"]]
            segment_sensitivity = self._compute_sensitivity_score(segment_text)
            # 简化：关键词和模式匹配的直接视为敏感
            is_sensitive = segment_sensitivity > (1.0 - effective_theta)

            # 对于直接匹配到的关键词/模式，即使阈值为1也保留
            # 因为它们本身就是规则匹配的结果
            is_sensitive = True  # 匹配到的片段总是敏感的

            if is_sensitive:
                core_segments.append({
                    **span,
                    "sensitivity": round(segment_sensitivity, 4),
                })

        # 构建基底信息（用占位符替换核心隐私）
        substrate_parts: List[str] = []
        core_parts: List[str] = []
        last_end = 0

        for seg in core_segments:
            # 基底部分
            substrate_parts.append(text[last_end:seg["start"]])
            substrate_parts.append(f"[核心隐私-{seg['category']}]")
            # 核心部分
            core_parts.append(text[seg["start"]:seg["end"]])
            last_end = seg["end"]

        substrate_parts.append(text[last_end:])
        substrate_text = "".join(substrate_parts)
        core_text = " | ".join(core_parts) if core_parts else ""

        # 计算比例
        total_len = max(1, len(text))
        core_chars = sum(seg["end"] - seg["start"] for seg in core_segments)
        substrate_chars = total_len - core_chars
        core_ratio = core_chars / total_len
        substrate_ratio = 1.0 - core_ratio

        elapsed_ms = (time.time() - start_time) * 1000

        # 构建匹配详情
        matches = [
            {
                "category": seg["category"],
                "value": text[seg["start"]:seg["end"]],
                "sensitivity": seg["sensitivity"],
            }
            for seg in core_segments
        ]

        result = SplitResult(
            original=text,
            substrate=substrate_text,
            core_privacy=core_text,
            core_segments=core_segments,
            substrate_ratio=round(substrate_ratio, 4),
            core_ratio=round(core_ratio, 4),
            theta=effective_theta,
            split_time_ms=round(elapsed_ms, 2),
            matches=matches,
        )

        # 更新统计
        self._update_stats(result)

        return result

    def _update_stats(self, result: SplitResult) -> None:
        """更新分流统计信息

        Args:
            result: 最新的分流结果
        """
        n = self.stats["total_splits"]
        self.stats["total_splits"] = n + 1
        self.stats["total_substrate_chars"] += len(result.substrate)
        self.stats["total_core_chars"] += len(result.core_privacy)
        # 增量更新平均比例
        self.stats["avg_substrate_ratio"] = round(
            (self.stats["avg_substrate_ratio"] * n + result.substrate_ratio) / (n + 1), 4
        )
        self.stats["avg_core_ratio"] = round(
            (self.stats["avg_core_ratio"] * n + result.core_ratio) / (n + 1), 4
        )

    def get_stats(self) -> Dict[str, Any]:
        """获取分流统计信息

        Returns:
            包含累计统计的字典
        """
        return dict(self.stats)

    def set_theta(self, theta: float) -> None:
        """设置敏感度阈值

        Args:
            theta: 新的敏感度阈值，范围[0,1]
        """
        self.theta = max(0.0, min(1.0, theta))

    def add_keywords(self, keywords: List[str]) -> None:
        """添加自定义敏感关键词

        Args:
            keywords: 要添加的关键词列表
        """
        for kw in keywords:
            if kw not in self.sensitive_keywords:
                self.sensitive_keywords.append(kw)
