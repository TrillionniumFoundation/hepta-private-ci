# 同为 16 NFE 的两种积分器：准备完成，未科学执行

科学源固定为 ROOT 已发布的 63c8b045b4478c9899cd1198a450214af02670c4，六个源文件逐字节不变。协议 SHA256：18500275edb7958ae738df4874fad7d008f6024800cf9df88362f5407fe2a78c。

## 直接可审的完整请求

REQUEST.original.json 是可直接提交给 H process_start 的完整参数。host=desktop，固定 key=ndu-equal-nfe-63c8b045-81f0-v1，外层 660 s、MemoryMax 4 GiB、CPUQuota 100%、nice 15。没有自动重试；未知终态须对同一身份 reconciliation。

原 venv：/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv。
原 prefix：/home/qian-qi/HeptaRuntimeTasks/ndu-shared-prefix-science-764dce2d-root-20261218-v2。
原 FINISH：/home/qian-qi/HeptaRuntimeTasks/ndu-terminal-finish-5a5f5233-81f0-v1。
新 create-only namespace：/home/qian-qi/HeptaRuntimeTasks/ndu-equal-nfe-63c8b045-81f0-v1。

LAUNCH.py 共 93 行 / 5,128 B，Git blob 61d975efa3d329a4558ce670a9aad65ebeef929e。它先核实际 -c launcher 的 blob、stdin SHA、全部六个源 blob、协议 SHA、原隔离 Linux Python 3.12.3 / venv，随后读取实际 cgroup memory.max 和 cpu.max，要求 4 GiB aggregate MemoryMax 与一个 CPU quota 才进入新目录。它保存 SOURCE_BINDING、原源字节，以 -I/-B 维持隔离，通过显式新 source 目录和 runpy 启动原 run_equal.py。

SOURCE_BUNDLE.json 为 62,985 B，SHA256 442fcd3b482e505212ecad3c8689ef1644a6e8ac01bb19989baab0fdaa160091。H 的 stdin 上限是 1 MiB，因此该请求完整容纳，不需外部下载或临时编辑科学源。所有历史目录保持只读；runner 仍执行自己的输入/权重/精度检查、600 s 科学限额和 384 新调用上限。

## 已真实完成的只读检查

READONLY_PREFLIGHT.py 的实际 blob 为 99741c4f4d12ae242edaf97fbe81aa35a01f71f1，H job 1a288d159de-774e-50df；官方 status 确认 succeeded、exit 0、日志完整持久且无截断。stdout 23,379 B 分两页保留，stderr 0。探针限额是 90 s / 1 GiB / CPUQuota 100%，不等于后续科学任务限额。

11:02:32–11:02:37 UTC 的实际探针核 99 次文件身份、96 个不同路径，包含完整 1,315,848,919 B checkpoint SHA256、原 admission、source closure、11 份旧自然特征结果、prefix 和 FINISH 冻结文件。原 venv / Python 3.12.3 和五个 package metadata 版本符合冻结协议。新 namespace 当时不存在；空闲磁盘 57,949,495,296 B，不能视作 reservation。探针没有模型导入、模型调用或实验文件写入；未重新加载 decoder tensors，也未重新 hash 全部第三方 package code。

## 为什么保持同一桌面 CPU 路径

本轮优先实际核了 Colab CPU，ready/eligible 均为 true。然而当前普通 runner 的 inherited RLIMIT_FSIZE 为 32 MiB，即使显式研究 profile 也只到 128 MiB；原样普通文件 MUNI checkpoint 为 1.316 GB，且正常路由没有独立大输入上传/挂载接口。新 Colab 的原 Python / CPU wheels / 路径也未绑定。完整原件和源证据在 B/runtime_recovery_round4/colab_cpu_interface_20261218；没有把资格误报为精确科学准入，没有改 profile/锁/额度、换 CUDA 或放宽科学协议。

## 执行后应实际观察的工作

本请求若获 ROOT 审核并启动，新增 24 条固定路径，Euler8 与 Heun4 每条同为 16 batch NFE，总计 384 新 decoder 调用、3,072 sample NFE、210,788,941,824 已计 Linear MAC。原 12 cohort 的上下文/初始噪声复用；训练步数 0，encoder / CLIP 前向 0。生成完成后再评分，改善不是成功门；退步照常保存。这只是对原八图的探索，不声称新内容泛化、适应策略或全局 NDU 最优性。

当前状态为 prepared，尚无新科学输出；最后的源码打包读取遇执行器 session key 断连，因此直接把已核过的源/请求/原始 H 回执保存为 immutable Git 对象。该传输错误没有启动或重跑模型任务。
