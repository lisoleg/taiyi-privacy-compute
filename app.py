"""
太乙AGI隐私计算原型系统 - Flask主应用

基于《论边界算子的演化与优化：基于太一万有理论（T-ToE）的隐私计算范式革命》
实现Ψ-Δ-TEE混合架构隐私计算系统

API端点：
  POST /api/v1/psi/split        # 信息分流
  POST /api/v1/delta/perturb    # 动态扰动
  POST /api/v1/tee/execute      # TEE飞地执行
  POST /api/v1/hybrid/process   # 混合架构处理
  POST /api/v1/fhe/process      # FHE基准处理
  GET  /api/v1/boundary/status  # 边界动力学状态
  GET  /api/v1/boundary/history # 边界动力学历史
  POST /api/v1/benchmark/run    # 运行能效对比实验
  GET  /api/v1/benchmark/result # 获取对比实验结果
"""

from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, Optional

from flask import Flask, jsonify, request, send_from_directory

from core import BoundaryDynamics, DeltaPerturbator, FHEBaseline, HybridOrchestrator, ICEComposite, PsiSplitter, TeeEnclave

# ========== Flask应用初始化 ==========
app = Flask(
    __name__,
    static_folder=os.path.join(os.path.dirname(__file__), "static"),
    static_url_path="/static",
)

# ========== 全局组件实例 ==========
orchestrator = HybridOrchestrator()
benchmark_result: Optional[Dict[str, Any]] = None


# ========== 辅助函数 ==========
def _success(data: Any = None, message: str = "success") -> Dict[str, Any]:
    """构造成功响应"""
    return {"status": "ok", "message": message, "data": data, "timestamp": time.time()}


def _error(message: str, code: int = 400) -> tuple:
    """构造错误响应"""
    return jsonify({"status": "error", "message": message, "timestamp": time.time()}), code


# ========== 页面路由 ==========
@app.route("/")
def index():
    """主页：可视化面板"""
    return send_from_directory(app.static_folder, "index.html")


# ========== Ψ信息分流 API ==========
@app.route("/api/v1/psi/split", methods=["POST"])
def psi_split():
    """信息分流API

    请求体：
      {
        "text": "待分流的文本",
        "theta": 0.5  // 可选，敏感度阈值
      }
    """
    try:
        body = request.get_json(force=True)
        text = body.get("text", "")
        theta = body.get("theta", None)

        if not text:
            return _error("text字段不能为空")

        result = orchestrator.psi.split(text, theta=theta)

        return jsonify(_success({
            "original": result.original,
            "substrate": result.substrate,
            "core_privacy": result.core_privacy,
            "core_segments": result.core_segments,
            "substrate_ratio": result.substrate_ratio,
            "core_ratio": result.core_ratio,
            "theta": result.theta,
            "split_time_ms": result.split_time_ms,
            "matches": result.matches,
            "stats": orchestrator.psi.get_stats(),
        }))
    except Exception as e:
        return _error(f"分流处理异常: {str(e)}", 500)


# ========== Δ动态扰动 API ==========
@app.route("/api/v1/delta/perturb", methods=["POST"])
def delta_perturb():
    """动态扰动API

    请求体：
      {
        "data": "待扰动的数据（文本或数值）",
        "data_type": "text|numeric",  // 默认"text"
        "epsilon": 1.0,               // 隐私预算
        "kappa": 0.5,                 // 边界耦合系数
        "noise_type": "laplace|gaussian"  // 噪声类型
      }
    """
    try:
        body = request.get_json(force=True)
        data = body.get("data", "")
        data_type = body.get("data_type", "text")
        epsilon = float(body.get("epsilon", 1.0))
        kappa = float(body.get("kappa", 0.5))
        noise_type = body.get("noise_type", None)

        if not data and data != 0:
            return _error("data字段不能为空")

        if data_type == "numeric":
            value = float(data)
            result = orchestrator.delta.perturb_numeric(
                value=value,
                epsilon=epsilon,
                kappa=kappa,
                noise_type=noise_type,
            )
        else:
            result = orchestrator.delta.perturb_text(
                text=str(data),
                epsilon=epsilon,
                kappa=kappa,
                noise_type=noise_type,
            )

        return jsonify(_success({
            "original": result.original,
            "perturbed": result.perturbed,
            "noise_type": result.noise_type,
            "epsilon": result.epsilon,
            "delta": result.delta,
            "noise_scale": result.noise_scale,
            "kappa_at_time": result.kappa_at_time,
            "noise_level": result.noise_level,
            "budget_remaining": result.budget_remaining,
            "perturb_time_ms": result.perturb_time_ms,
            "budget_status": orchestrator.delta.get_budget_status(),
        }))
    except ValueError as e:
        return _error(str(e))
    except Exception as e:
        return _error(f"扰动处理异常: {str(e)}", 500)


# ========== TEE飞地执行 API ==========
@app.route("/api/v1/tee/execute", methods=["POST"])
def tee_execute():
    """TEE飞地执行API

    请求体：
      {
        "data": {...},                          // 输入数据
        "computation": "hash|aggregate|filter|transform"  // 计算类型
      }
    """
    try:
        body = request.get_json(force=True)
        data = body.get("data", {})
        computation = body.get("computation", "filter")

        result = orchestrator.tee.execute(data, computation=computation)

        return jsonify(_success(result))
    except Exception as e:
        return _error(f"TEE执行异常: {str(e)}", 500)


# ========== 混合架构处理 API ==========
@app.route("/api/v1/hybrid/process", methods=["POST"])
def hybrid_process():
    """混合架构处理API

    完整Ψ-Δ-TEE数据流处理。

    请求体：
      {
        "text": "待处理的文本",
        "theta": 0.5,              // Ψ分流阈值
        "epsilon": 1.0,            // Δ扰动隐私预算
        "kappa": 0.3,              // 边界耦合系数
        "tee_computation": "filter" // TEE计算类型
      }
    """
    try:
        body = request.get_json(force=True)
        text = body.get("text", "")
        theta = float(body.get("theta", 0.5))
        epsilon = float(body.get("epsilon", 1.0))
        kappa = float(body.get("kappa", 0.3))
        tee_computation = body.get("tee_computation", "filter")

        if not text:
            return _error("text字段不能为空")

        result = orchestrator.process(
            text=text,
            theta=theta,
            epsilon=epsilon,
            kappa=kappa,
            tee_computation=tee_computation,
        )

        return jsonify(_success({
            "original": result.original,
            "final_output": result.final_output,
            "psi": {
                "substrate": result.psi_result.substrate if result.psi_result else "",
                "core_privacy": result.psi_result.core_privacy if result.psi_result else "",
                "substrate_ratio": result.psi_result.substrate_ratio if result.psi_result else 0,
                "core_ratio": result.psi_result.core_ratio if result.psi_result else 0,
                "matches": result.psi_result.matches if result.psi_result else [],
            },
            "substrate_delta": {
                "perturbed": result.substrate_delta_result.perturbed if result.substrate_delta_result else None,
                "noise_level": result.substrate_delta_result.noise_level if result.substrate_delta_result else 0,
            } if result.substrate_delta_result else None,
            "core_tee": result.core_tee_result,
            "core_delta": {
                "perturbed": result.core_delta_result.perturbed if result.core_delta_result else None,
                "noise_level": result.core_delta_result.noise_level if result.core_delta_result else 0,
            } if result.core_delta_result else None,
            "boundary": {
                "kappa": result.kappa,
                "sigma": result.sigma,
                "eta": result.eta,
            },
            "data_flow": result.data_flow,
            "total_time_ms": result.total_time_ms,
        }))
    except Exception as e:
        return _error(f"混合架构处理异常: {str(e)}", 500)


# ========== FHE基准处理 API ==========
@app.route("/api/v1/fhe/process", methods=["POST"])
def fhe_process():
    """FHE基准处理API

    请求体：
      {
        "data": {...},
        "operation": "aggregate|hash|filter"
      }
    """
    try:
        body = request.get_json(force=True)
        data = body.get("data", {})
        operation = body.get("operation", "aggregate")

        result = orchestrator.fhe.process(data, operation)

        return jsonify(_success({
            "original_size": result.data_size_bytes,
            "result": result.result,
            "security_parameter": result.security_parameter,
            "time_complexity": result.time_complexity,
            "compute_time_ms": result.compute_time_ms,
            "energy_cost": result.energy_cost,
            "ciphertext_expansion": result.ciphertext_expansion,
            "ciphertext_size_bytes": int(result.data_size_bytes * result.ciphertext_expansion),
        }))
    except Exception as e:
        return _error(f"FHE处理异常: {str(e)}", 500)


# ========== 边界动力学状态 API ==========
@app.route("/api/v1/boundary/status", methods=["GET"])
def boundary_status():
    """获取当前边界动力学状态"""
    try:
        status = orchestrator.dynamics.get_current_status()
        return jsonify(_success(status))
    except Exception as e:
        return _error(f"获取边界状态异常: {str(e)}", 500)


# ========== 边界动力学历史 API ==========
@app.route("/api/v1/boundary/history", methods=["GET"])
def boundary_history():
    """获取边界动力学历史记录

    查询参数：
      limit: 返回的最大记录数（默认100）
    """
    try:
        limit = int(request.args.get("limit", 100))
        history = orchestrator.dynamics.get_history(limit=limit)
        return jsonify(_success(history))
    except Exception as e:
        return _error(f"获取边界历史异常: {str(e)}", 500)


# ========== 能效对比实验 API ==========
@app.route("/api/v1/benchmark/run", methods=["POST"])
def benchmark_run():
    """运行能效对比实验

    使用模拟COVID-19 CT报告数据进行FHE vs Ψ-Δ-TEE对比。

    请求体：
      {
        "theta": 0.5,
        "epsilon": 1.0,
        "test_data": [...]  // 可选自定义测试数据
      }
    """
    global benchmark_result
    try:
        body = request.get_json(force=True) if request.is_json else {}
        theta = float(body.get("theta", 0.5))
        epsilon = float(body.get("epsilon", 1.0))
        test_data = body.get("test_data", None)

        # 如果提供了自定义测试数据，转换格式
        if test_data:
            formatted_data = [{"text": item} if isinstance(item, str) else item for item in test_data]
        else:
            formatted_data = None

        benchmark_result = orchestrator.run_benchmark(
            test_data=formatted_data,
            theta=theta,
            epsilon=epsilon,
        )

        return jsonify(_success(benchmark_result))
    except Exception as e:
        return _error(f"对比实验异常: {str(e)}", 500)


# ========== 获取对比实验结果 API ==========
@app.route("/api/v1/benchmark/result", methods=["GET"])
def benchmark_result_api():
    """获取最近的对比实验结果"""
    if benchmark_result is None:
        return jsonify(_success(None, message="尚未运行对比实验"))
    return jsonify(_success(benchmark_result))


# ========== 系统状态 API ==========
@app.route("/api/v1/system/status", methods=["GET"])
def system_status():
    """获取系统整体状态"""
    try:
        return jsonify(_success({
            "orchestrator": orchestrator.get_status(),
            "uptime": time.time(),
        }))
    except Exception as e:
        return _error(f"获取系统状态异常: {str(e)}", 500)


# ========== 启动服务 ==========
if __name__ == "__main__":
    print("=" * 60)
    print("  太乙AGI隐私计算原型系统")
    print("  Ψ-Δ-TEE混合架构 | 基于太一万有理论(T-ToE)")
    print("=" * 60)
    print(f"  访问地址: http://127.0.0.1:5000")
    print(f"  API文档: http://127.0.0.1:5000/api/v1/system/status")
    print("=" * 60)
    app.run(host="0.0.0.0", port=5000, debug=True)
