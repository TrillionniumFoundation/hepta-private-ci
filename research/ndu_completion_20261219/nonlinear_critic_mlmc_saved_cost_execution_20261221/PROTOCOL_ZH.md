# 保存 MLMC 后处理的冻结准备与唯一执行外层

SOURCE ONLY。当前只编写和静态检查四件源；没有运行冻结生成器、导入 Owner、聚合、构造新 atoms 或启动进程。三件后处理科学源保持原样。

## 固定范围

复用 `OWNER_BINDING.json` 指向的原 ownership.py，7343 B、SHA256 a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372。不复制修改其逻辑。它核 Linux x86_64/glibc、实际 SIGCHLD handler/SA_NOCLDWAIT、单线程、同 PID namespace、初始 ECHILD，并为本 wrapper 启用子收割。运行时只能在精确字节与运行环境门之后加载它。

`freeze_identity.py` 仅导入标准库，读取固定源、既有 run、退出文件、原 runtime 的字节身份。它不导入 comparator 或 Owner，不解析 atoms/cases 数值。原 60 份标准库身份完整保留，加入当前标准库导入闭包（包括 ctypes / platform）；解释器仍为已固定 CPython 3.12.16、-I -S -B。此处不宣称完整 OS 或共享库闭包。

## 身份准备阶段（待独立授权）

使用同一固定解释器以 `-I -S -B freeze_identity.py`，参数为 `--source`（三件 comparator 源）、`--parent-source`（原五源+freeze）、`--saved-run`、`--saved-execution` 和新 `--output`（准备回执目录）。目录与文件仅创建，不覆盖。

准备者写科学 SOURCE_FREEZE，schema `hepta.mlmc-saved-cost.freeze.v1`；写本目录 SOURCE_FREEZE，schema `hepta.mlmc-saved-cost.execution-freeze.v1`，绑定四件外层源、科学 freeze、原 Owner、runtime 及 60/5 秒界限。首末 SHA 一致才内部通过；实际退出还需外部工具回执。失败保留部分冻结文件和失败回执，不自动重试。

准备阶段前科学目录恰为三件，外层恰为四件；准备后各自只增加 SOURCE_FREEZE。所有 CANDIDATE 清单、静态审阅与发布收据放外部目录，避免污染精确目录门。

## 发布和执行阶段（须后续另行授权）

先发布三科学源、四执行源和两个 freeze。真实发布收据 schema 为 `hepta.mlmc-saved-cost.publication.v1`，字段必须包括 publication、remote_content_and_git_blobs_verified=true、science（三件身份）、execution（四件身份）、scientific_freeze 与 execution_freeze；内容/Git blob 真正回读相等后才可创建收据。

再以固定解释器 `-I -S -B run_once.py`，提供 `--source --parent-source --saved-run --saved-execution --output` 和 `--freeze-sha256 --execution-freeze-sha256 --publication --publication-receipt --publication-receipt-sha256`。所有路径绝对且与新 output 不重叠；外部管理应设 120 秒总界限，保存真实工具退出及 streams。不并行启动第二份后处理、不重试失败。

外层生成一个 16 字节元数据 nonce，唯一 child 结果目录为 `aggregation-<nonce>`。nonce 不进入估计器，也不是 level/sample RNG。比较器由固定 Python 直接以 -I -S -B 运行，不使用 runpy 或 sys.path 前插。它只读取保存数据，不创建科学子进程。

前置身份/日志完成须在 30 秒内；唯一 child 等待 60 秒。清理在持有未 reap leader 时最多向已证明所属进程组发一次 SIGKILL，继续最多 5 秒观察 terminal，再实际 Popen.wait/waitpid 并与 WNOWAIT 的 exit/signal 一致性核对，最后取得 ECHILD。脱组活后代、ECHILD 过早、超时、实际非零或任何不完整清理均不能通过；不向未知 PID 发信号。

Owner 事件回调将 I/O 错误锁存在内存而不阻断 cleanup，前置错误阻止 launch，末尾 close/flush 错误同样否决。真实 child wait=0、零额外后代的最终 ECHILD、完整七件 child 输出清单、十五行结果和首末固定输入身份全部成立，wrapper 才返回预期 0。不把内部 RESULT 或 SystemExit 代替外部真实 OS 终态。

完整 stdout/stderr、OWNERSHIP.jsonl、nonce/argv/START、RESULT 和逐成员 MANIFEST 保留。失败不删除原件，不更改科学源、输入、费用口径或比较选择。wrapper 的计时仅描述这次保存数据处理；不能解释为任何模型或估计器的推理 latency。

实际执行之前，须由 root 审阅、冻结、发布并单独授权。当前候选无执行结果。
