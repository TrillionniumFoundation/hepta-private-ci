# 0.1B 事件 HCSNStem：本地会话保存与跨进程续算

**新增的严格字节续算测试通过。** 实际 100,824,092 参数消费者处理前 3 个事件后保存 b/ready，在另一个新 Python 进程重新验证并加载全部权重、恢复状态，再处理余下 4 个事件。与同一 Pocket4 主机、同一 CPU profile、同一逐事件调用形状的不中断执行相比，后缀 hidden、七个 head 输出、终端 b 和 ready 的 dtype、shape 与 C-order 原始字节全部相同，最大绝对差均为 0。

本证据补充了此前 frozen v1 仅验证默认初态冷加载的范围。原 constructor、consumer、qualifier 及关联 10 个 SHA256 身份均未改变。新 snapshot 模块 session_state_v1.py 不超过 250 行；续算验收使用 session_replay_v1_1.py 和独立 protocol v1.1。

## 实际结果

总回执：[v1_1/execution.json](v1_1/execution.json)；阶段原件：[baseline](v1_1/baseline.json)、[prefix](v1_1/prefix.json)、[resume](v1_1/resume.json)；[完整单元测试日志](v1_1/unit_tests.stderr)为 11/11 通过。

| 项目 | 实际结果 |
|---|---|
| 参数及数据类型 | 100,824,092，CPU F32 |
| 三个独立消费者进程 PID | 2723312 / 2723408 / 2723495 |
| 输入 | PCG64 seed 2026122703，F32 [1,7,32]，[-0.8,0.8] |
| 快照状态 | b 与 ready 各 F32 [24,1,1024] |
| 游标及代次 | next_event_index=3，generation=7 |
| head 身份 | 显式 null，未编辑基座 |
| 精确原始字节比较 | hidden、七 heads、b、ready 共 10 类全部通过 |
| 身份拒绝 | model、consumer、head、generation、session、encoder、preprocess、projection、profile、cursor 全部通过 |
| 禁止覆盖 | 拒绝覆盖，原快照 SHA256 不变 |
| 执行方式 | python_optimize_flag=0；GPU 可见性为空；无梯度及 optimizer steps |

成功任务为 `1a2b8aafa15-49c7-776`。快照 198,326 字节，SHA256 为 `3330ae933d365cef64f71ce1388385b93017e3f8f596d08c4cb2e37d4463a54e`。完整远端路径、原始数组和两版本的回执见 [ARTIFACT_INDEX.json](ARTIFACT_INDEX.json)。

## 实测成本与版本修正

| v1.1 阶段 | 外部墙钟秒 | 子进程 CPU 秒 | peak RSS，十进制 GB |
|---|---:|---:|---:|
| 11 项单元测试 | 0.618039 | 6.123570 | 未单列 |
| 不间断基线 | 3.881237 | 10.215541 | 1.208660 |
| 前缀及快照 | 3.473011 | 9.921033 | 1.209176 |
| 新进程恢复 | 3.171482 | 10.038535 | 1.209360 |

v1.1 编排墙钟为 11.144958 秒，子进程 CPU 合计 36.298679 秒，包含子进程启动、导入、权重完整校验、前向、比较与写入。编排进程最初导入和远端 supervisor 开销未包含；CPU 是聚合线程时间，可以大于墙钟。

原 v1 运行已完成且保留，墙钟 12.598255 秒、子进程 CPU 33.748575 秒。独立复核随后发现：np.array_equal 将 +0/-0 视为相等，不能单独证明逐位相同；assert 可在优化模式下禁用。故保留 v1 原始源码及回执，在新 v1.1 中使用 dtype/shape/原始字节比较，补充 signed-zero 反例与 dtype 反例，改为显式异常，禁止优化模式，再运行相同输入和权重。没有调整数据、阈值或模型。

两次成功运行累计编排墙钟 23.743213 秒，子进程 CPU 70.047254 秒，不将初次结果成本隐藏。两版本的 baseline/prefix/resumed NPZ 及状态快照 SHA256 也一致。早先一次启动误用了源码根目录，导入 consumer 前失败，无模型加载或前向；失败 job `1a2b8a63318-49c7-6ee` 的 stderr 保留，随后仅修正 cwd。这次启动失败未计入成功运行内部计时，索引明确记录。

## 快照合同

单文件 NPZ 仅允许 b、ready、metadata 三个成员。保存先写同目录临时文件并 fsync，以不可覆盖的原子 hard link 发布，再 fsync 父目录。读取禁止 symlink，拒绝异常文件大小、重复或未知 ZIP/JSON 成员、错误 NPY 编码、错误 dtype/shape、非有限或超出 [0,1] 的状态，以及 payload SHA256 不一致。

metadata 绑定 base manifest 和 consumer SHA、head patch 身份或 null、generation、session ID、encoder/preprocess/projection ID、所声明的完整数值 profile、state shape 与事件游标。由新 consumer 的已验证加载回执构造 expected binding，声明字段差异均拒绝。

## 证明范围

这是同一 Pocket4 主机、CPU、未编辑 0.1B、有限事件序列的研究本地 continuation。profile 记录 Python/NumPy/Torch、F32、扫描方式、线程数、TF32、MKLDNN 和确定性设置；x86_64:cpu 不是完整硬件指纹，因此不主张跨机器自动准入或跨设备逐位复现。

调用者必须根据真实加载及已安装 head 的回执提供可信 expected binding；身份标签和完整性哈希不是 owner 授权，也不能自行识别其他代码对内存权重的任意修改。generation 仅检查与预期值相等，没有分布式单调性、fencing、并发 owner、生产 route cutover 或存储故障恢复承诺。encoder/preprocess/projection ID 表示本次数值 fixture 的显式合同，不代表 HIA 语义编码已完成。

未测试编辑后 head 的成功续算、0.5B/1B 重启、GPU 状态恢复、跨 profile 迁移或长期会话。持久化 b/ready 与事件游标不证明语义记忆、真实 Cell 任务质量、校准、NDU 收益或通用 foundation 能力。

相对链接按仓库发布路径解析；远端绝对位置见索引。
