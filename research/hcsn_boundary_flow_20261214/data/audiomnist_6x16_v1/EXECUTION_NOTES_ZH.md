# 官方 CPU 执行入口：只准备，未启动新训练

## 已确认的环境

本轮已通过 HeptaRuntime 官方 `h_process_start` 实际运行 ROG CPU FP64 轨迹核验和多项冻结训练。已有解释器为 `$REMOTE_HOME/.venvs/rocm10/bin/python`；实际版本是 Python 3.14.4、NumPy 2.5.2、Torch 2.13.0+rocm10.0.0。GPU build 为 HIP，使用 `device=cpu` 时执行 CPU Tensor 程序。依赖来源和执行身份见 `../../results/confined_flow_crosscheck.cpu.v1.json` 及既有 CPU 训练回执。

三个已缓存 NPZ 只需 NumPy 读取，新的 Torch encoder 不需要为声学前端另装 SciPy。已有系统 Python 的 NumPy/SciPy 是首次事件连续参考所用环境，不应混称为这里的 Torch venv。此次准备没有安装包或执行训练；三份原字节 NPZ、来源清单和 MIT 许可已按下面的独立目录及回执完成远端上传。

## 时限合同

当前可调用 `h_process_start` schema 提供可选 `timeout_seconds`，说明远端 supervisor 到期终止进程组；公开 schema **没有给出数值上限**。600 秒外限已在本轮多个官方 CPU 任务实际接受。没有查得“ROG 所有任务最多只能 600 秒”的合同，也没有据此宣称任意更大时限必定可用。

先前 `hepta-compute` provider 路由的 1–43200 秒限制属于该 CLI 的 Colab/Kaggle 输入合同，不能移作 ROG `h_process_start` 的上限。初次准备时只确认过 600 秒；随后按本任务授权，用创建全新输入目录的即时操作提交 `timeout_seconds=1800`、1 核和 2 GiB 请求，官方 job `1a274f28b80-10ced-1992c` 实际接受并成功退出。进程读回自己的 cgroup 为 `cpu.max=100000 100000`、`memory.max=2147483648`。这证明本次 1800 秒请求获准，不表示任务运行了 1800 秒、已验证到期终止，或存在任意大时限保证。

正式冻结的每个 seed/model 可使用已获准的外限 1800 秒，内部 cooperative budget 为 1680 秒以保留结果封存余量。训练是否能在该预算内完成，仍由正式结果决定，不能以准备操作代替科学运行。完整请求、工具返回、原 stdout 身份及输入读回见 [`audiomnist_data_stage_v1.receipt.json`](../../results/audiomnist_data_stage_v1.receipt.json)。

## 已完成的输入 staging

唯一远端目录为 `$REMOTE_HOME/HeptaRuntimeTasks/hcsn-speech-encoder-20261214-data-c57ca16cbcc4254a/`。目录以任务名和原始 `SOURCE.json` SHA 前缀命名，创建时 `exist_ok=False`，每个文件 `expected_version=absent`，没有复用旧数据缓存。三 NPZ、`SOURCE.json`、`LICENSE.AudioMNIST.txt` 共五个文件的写入返回和独立 `file_info` 读回均逐项匹配原始大小、完整 SHA256 和版本。目录准备/上传没有导入 Torch、执行 teacher/student 或启动训练。

## 已具备的串行通路

每个 seed/model 单独冻结源码、数据 SHA、参数、步数、request ID 和新输出目录。先核原字节，以 create-only 上传独立输入/源文件，再取回远端 SHA；实际 argv 以最终冻结脚本 CLI 为准。三个 NPZ 各自小于 `h_binary_write` 的 1 MiB 单次上限。将三份数据全部 base64 内联进源码可能超过该写入上限，因此可把固定输入分开上传一次并在每次启动前检查 SHA。

官方执行使用 `host=rog`、明确现有解释器、`cpu_quota_percent=100`、`memory_max_bytes=2147483648`、`timeout_seconds=1800`；设置 `OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=NUMEXPR_NUM_THREADS=VECLIB_MAXIMUM_THREADS=1`，程序同时设置 Torch 数值线程。只使用明确 CPU 路径，不添加已失败的 `HIP_VISIBLE_DEVICES=-1`。

各任务使用稳定 idempotency key，仅执行一次；依次完成官方 wait/status、完整结果/progress/receipt 收集和哈希核对，再启动下一项。未知启动结果按同身份协调，读取恢复不触发重新训练。不同 arm/seed 的科学失败、预算不足和异常全部保留，不改门限重命名重试。

此处是已有官方能力的执行准备，不是新 encoder 已完成的证据；四种模型、三组种子和完整 128 步的可完成性仍须由冻结实验实际验证。
