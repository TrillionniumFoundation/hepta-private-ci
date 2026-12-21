# 物理路径 floor V1：阶段 2 外层启动失败记录

两台真实 owner 的第二阶段各执行一次并成功，所有输入、请求、上一步回执和残差文件绑定通过。协调器尚未进入科学求解就以 exit 1 结束；此时第三阶段已停止。

## 实际错误与责任

执行代理错误地以 `/usr/bin/python3` 启动协调器包装器；包装器使用 `sys.executable` 进入冻结的 `run_local_stage.py`，因此沿用系统解释器。阶段 1 使用的正确解释器为 `/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-runtime-recovery-v1/venv/bin/python`。冻结源和参数没有修改，已安装精确环境没有损坏。

原始 stderr 在 `run_local_stage.py:15` 报 `ModuleNotFoundError: No module named 'threadpoolctl'`。这是操作启动错误，不是 K 的秩、概率 floor、KKT 或保护门数值拒绝；本记录不对这些尚未执行的门作结论。

## 不可改写的终态

- 协调器 job `1a296cf78f1-d253-2375`：failed、exit 1、非 timeout、权威 terminal 已确认。
- `PHASE2_CONTROLLER.json`、`PHASE2_CONTROLLER_STARTED.json`、`PULLBACK.json`、`PULLBACK.npz` 均由独立只读 file_info 确认不存在；没有伪造或补齐。
- 到本记录冻结时：operator_launch_failures=1，scientific_coordinator_executions_before_correction=0；未纠正调度，未启动阶段 3 owner，未中央替代，未改阈值或源，未安装或 forward 模型。
- 已执行四个真实 owner 工作项（两阶段各两台）。后续若经 root 发布并授权纠正解释器启动，必须另存正确 argv、回执、stable id 和输出；保留本次失败，不能称全部操作尝试仅一次。

## 证据和成本范围

本目录保留 owner 请求/结果/残差/开始标记/日志、运输回执、协调器实际 argv、stdout/stderr、权威进程状态、文件不存在观察和分项成本。所有原件仅复制，未改写。工具延迟与 worker 算术墙钟分别报告，不由毫秒的本地矩阵运算推断端到端训练速度。

`COORDINATOR_INPUTS.npz` 仍固定保留在 ROG，12,340,029 字节，SHA256 `728399eb1bdd0ebf8546680a73c4fdebdd8bde00cfa3b89501b3ff76849484f5`；尚未 Git 归档，本索引不构成完整离线数据包。
