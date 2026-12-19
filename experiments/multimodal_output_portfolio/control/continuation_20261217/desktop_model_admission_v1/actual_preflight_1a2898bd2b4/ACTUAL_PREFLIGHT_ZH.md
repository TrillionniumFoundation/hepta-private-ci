# Desktop 完整模型准备：实际只读预检

2026-12-18 14:30 UTC 更新。新业务通过正常 H `process_start` 执行，原 job 为 `1a2898bd2b4-774e-596a`，实际 succeeded/exit 0；完整 stdout 24,094 B、stderr 0 B 已接收。完整模型输入、模型加载和 encoder 接受仍为 false。

本目录保存 source-bearing 原请求、正常 start/status/read 原文、完整原输出及独立字节接收核对。`READ_0000` 与 `READ_16384` 的 hex、文本和游标重新拼接后均与 stdout 原件一致，SHA256 为 `1954acbb909478fe5095b572e3107fda2734692f6c55a0698add41eaae9db7dc`。原生时间与指纹没有经浮点 JSON 重写。

第一次 status 观察发生 SSH deadline；随后在同一 host/job 正常读取日志和状态成功。没有重提交、换 key、修改 SSH 或远端配置。首次传输失败另存，不改写成首次观察成功。

## 实际可用事实

| 项目 | 本次原观察 | 对下一步的意义 |
| --- | --- | --- |
| 解释器 | 已有任务环境的 CPython 3.12.3，真实可启动 | 可作为新独立环境准备的正常入口；旧环境保持原样 |
| 进程限额 | RLIMIT_FSIZE、AS、CPU 均为 soft/hard `(-1,-1)` | 本次 desktop 进程没有继承 Colab 的 32 MiB 文件增长门；新模型任务仍需自己的明确资源预算 |
| 预检控制组 | memory.max 268,435,456 B；cpu.max `100000 100000` | 本次 256 MiB/单 CPU 配额实际出现；它只覆盖预检，不是完整模型额度 |
| 磁盘 | 任务父目录对用户可用 64,414,990,336 B | 当前容量足以讨论 1,525,810,627 B 固定资产；没有预留磁盘或执行写探针 |
| 依赖 | torch 2.14.1+cpu、torchvision 0.29.2+cpu、numpy 2.4.6、Pillow 13.0.0 | Transformers、tokenizers、safetensors、huggingface-hub 和 av 尚未安装；元数据不等于 ABI 或模型支持 |
| GPU 查询 | RTX 4060，driver 580.178.04，8,188 MiB total、898 MiB used、6,908 MiB free、41% utilization | 仅一次 nvidia-smi 元数据；没有预留设备、CUDA context 或模型执行 |
| 实际观测成本 | wall 0.16773617174476385 秒；self CPU 0.210690 秒；已回收子进程 CPU 0.044193 秒 | self 与子进程 peak RSS 均为 22,003,712 B，两个峰值不相加 |

可见 cgroup v2 祖先被逐级观察到挂载边界；本次 leaf 之外读到的 memory.max 为 max。根部不适用文件与下层缺失的 cpuset 文件仍保留原 FileNotFound，不把逐项缺失当无限资源证明。观测不是同时的原子快照，也不证明完整宿主层级或未来资源可用量。

## 本轮关闭与下一步

已关闭“正常 desktop 一般进程入口与实际文件限额未知”这一窄准备项。当前有可工作的正常入口、足够的当时磁盘空间和可读的实际限额，因此可以准备独立的新模型业务，无须虚构 hepta-compute 的 desktop provider，也无需改动 Colab 的既有输入门。

下一步在新的任务目录固定依赖、公开模型 revision、15 件原资产身份及新的时间/内存/CPU/输出预算，再经正常 H 执行完整四输入模型。不能把本次元数据观察当作已经读取完整权重、CUDA 支持、自然任务收益或 NDU 最优性。

准备阶段 source/protocol/DELIVERY 的 `PREPARED_NOT_EXECUTED` 保留为当时记录；本目录才是随后实际执行与接收的证据。当前 normal Colab 的只读模型输入 capability 仍未部署，Kaggle 普通认证仍有先前原失败；desktop 新业务是独立的已配置一般进程路线。
