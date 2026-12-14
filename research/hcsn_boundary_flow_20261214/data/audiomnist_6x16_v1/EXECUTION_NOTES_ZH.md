# 官方 CPU 执行入口：只准备，未启动新训练

## 已确认的环境

本轮已通过 HeptaRuntime 官方 `h_process_start` 实际运行 ROG CPU FP64 轨迹核验和多项冻结训练。已有解释器为 `$REMOTE_HOME/.venvs/rocm10/bin/python`；实际版本是 Python 3.14.4、NumPy 2.5.2、Torch 2.13.0+rocm10.0.0。GPU build 为 HIP，使用 `device=cpu` 时执行 CPU Tensor 程序。依赖来源和执行身份见 `../../results/confined_flow_crosscheck.cpu.v1.json` 及既有 CPU 训练回执。

三个已缓存 NPZ 只需 NumPy 读取，新的 Torch encoder 不需要为声学前端另装 SciPy。已有系统 Python 的 NumPy/SciPy 是首次事件连续参考所用环境，不应混称为这里的 Torch venv。此次准备没有安装包、远端上传数据或执行训练。

## 时限合同

当前可调用 `h_process_start` schema 提供可选 `timeout_seconds`，说明远端 supervisor 到期终止进程组；公开 schema **没有给出数值上限**。600 秒外限已在本轮多个官方 CPU 任务实际接受。没有查得“ROG 所有任务最多只能 600 秒”的合同，也没有据此宣称任意更大时限必定可用。

先前 `hepta-compute` provider 路由的 1–43200 秒限制属于该 CLI 的 Colab/Kaggle 输入合同，不能移作 ROG `h_process_start` 的上限。这里不通过启动长任务试探上限。使用已实际接受的每个 seed/model 外限 600 秒可避免假定未核实的长任务能力；内部退出/检查点预算应留出结果封存时间，并在 frozen payload 中明确。

## 已具备的串行通路

每个 seed/model 单独冻结源码、数据 SHA、参数、步数、request ID 和新输出目录。先核原字节，以 create-only 上传独立输入/源文件，再取回远端 SHA；实际 argv 以最终冻结脚本 CLI 为准。三个 NPZ 各自小于 `h_binary_write` 的 1 MiB 单次上限。将三份数据全部 base64 内联进源码可能超过该写入上限，因此可把固定输入分开上传一次并在每次启动前检查 SHA。

官方执行使用 `host=rog`、明确现有解释器、`cpu_quota_percent=100`、`memory_max_bytes=2147483648`、`timeout_seconds=600`；设置 `OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=NUMEXPR_NUM_THREADS=VECLIB_MAXIMUM_THREADS=1`，程序同时设置 Torch 数值线程。只使用明确 CPU 路径，不添加已失败的 `HIP_VISIBLE_DEVICES=-1`。

各任务使用稳定 idempotency key，仅执行一次；依次完成官方 wait/status、完整结果/progress/receipt 收集和哈希核对，再启动下一项。未知启动结果按同身份协调，读取恢复不触发重新训练。不同 arm/seed 的科学失败、预算不足和异常全部保留，不改门限重命名重试。

此处是已有官方能力的执行准备，不是新 encoder 已完成的证据；四种模型、三组种子和完整 128 步的可完成性仍须由冻结实验实际验证。
