# Task B：真实 owner 配对采集与独立冷读回协议

## 科学问题

原始图像任务为当前图像重建；新 Task B 将所有候选的图像目标统一为 future frame 4，将视频目标统一为 future frames 4–7。保留原图像解码器参数作为固定候选，明确它尚未按新未来目标训练。输入只有已观测 frames 0–3。此次采集不读取 FUTURE 数据、不拟合 NDU、没有模型训练或原生求解调用。

训练集固定为原 policy manifest 顺序的 21 个 capture。每个 capture 只采集 full learned 与 full persistence 两个完整计划，随后基于当前成员分离与前缀命题构造 27 种候选计划的配对损失。不同 capture 不混配。

## 冻结与执行环境

SOURCE_FREEZE 包含全部 original 源码与原合同、candidate 15 模块、本轮独立驱动、16 个原 policy 输入、已实际完成的 past-only CONTEXT、已观测 ROG 数值环境身份及本协议。原输入、原模型、原 owner 语义均保留。每个阶段在前后完整核验这些文件。

优先资源已实际发现：当前 Colab prepare 流程未完成且释放状态未知，现有 Kaggle 三账号均认证失败。本轮使用独立 ROG 请求和已成功探测的 Python 3.12.3 / Torch 2.9.1+cpu / NumPy 2.3.5。原 Colab 状态不因 ROG 结果被改写。

指定 venv 为 /home/qian-qi/ndu-r399-torch291-282018-v1/.venv/bin/python；验证解释器、11 个发行包 RECORD、Torch 构建配置、单线程设置。每个 H 单元 CPUQuota=100%、MemoryMax=2 GiB；程序核对真实 cgroup 和单 CPU affinity。AS=16 GiB 为地址空间上界，与实际内存限制分别记录。

外部 staging 仅做 create-only 字节复制、ZIP 路径及身份检查，不导入科学源码。源目录和结果目录分离。H 的稳定 idempotency key 用于未知调用的精确对账；科学失败不得换 key 自动重跑同一意图。

## 四个顺序阶段

1. qualification：第一个 capture 的 full learned 与 full persistence 真实采集；另做收费后的错误 raw 输入拒绝控制，以及用于独立恢复的 active persistence checkpoint。CPU 180/185 秒、程序墙钟 900 秒、H 950 秒。
2. qualification cold readback：新进程复制 active checkpoint 后恢复，确认四成员 epoch 增长、无新 raw/神经调用，再完成余下动作；另外只读两个已经关闭的真实采集 owner，逐项核验原 committed outbox 与输出字节。原关闭 owner 不执行 restore。CPU 180/185 秒、墙钟 900 秒、H 950 秒。
3. train_remainder：只有前两阶段实际成功且同一源码身份才继续余下 20 个 capture。复用首个已完成 pair；不重新计算。CPU 540/545 秒、程序墙钟 3600 秒、H 3650 秒。
4. remainder cold readback：新进程只读余下 40 个已关闭 owner，执行与首 pair 相同的输出认证。CPU 180/185 秒、墙钟 900 秒、H 950 秒。

每个阶段使用新的 create-only 输出目录、单独 RESULT、前后源码/输入身份、真实资源和 CPU/墙钟记录。中途失败保全已完成行、原异常、剩余未知工作及完整 owner；不宣称失败处未计数的计算为零。

本版本在首次科学执行之前将墙钟与 CPU 上界分开：原部署 45 秒时限只落下 49 个完整文件；独立补齐剩余 160 个文件实测墙钟 85.225668 秒、CPU 0.129792 秒。原始超时与补齐记录均保留。上述较长墙钟只容纳当前主机的同步 I/O 等待，CPU、单核/内存、42 条轨迹、210 次神经调用、样本和目标读取范围均不增加。旧 080588f8 源包只部署过，未执行采集；新完整 source generation 不沿用旧值。

## 真实 owner 与配对行的证据

每条训练轨迹按原 JointOwner 执行 setup、付费计划、8 个 slot、cleanup 和 close，留下 12 个原 committed batch。每项输出先从真实 committed outbox 读回并核验类型，再序列化为 float32 字节。关闭时核模型参数、预算、动作数和全部状态。

独立进程随后将 capture report、12 行 trace、原 SQLite owner、5 项原 outbox emission、52,288 输出字节全部交叉核验。确认原数据库与输入记录读前读后不变，所有成员停止、没有 pending、所有输出仍未 acknowledged。回执分别记录 collector/readback source generation、原模型 generation、全部 Binding、batch、预算与输出身份。

正确性资格控制单独保存。错误 raw 控制在收费之后修改一个输入字，必须被原绑定校验拒绝；神经调用为零，失败票据保持收费，重放被拒绝。active cold 控制已完成 8 次 owner 操作和 15,424 输出字节后保存；恢复额外 12 次操作和 36,864 字节，不能增加 raw 或神经调用。

所有 42 条真实轨迹和独立回执完整保全之后，终端评分器才能开始。终端评分器先验证全部 42 组并缓存输出，随后打开一次被单独固定身份的 train.FUTURE.u8。第 42 组无效时也必须保持 future 读取为零。终端评分是另一个冻结版本和另一个唯一执行意图。

## 计算账及结论边界

训练总预算为 210 次神经调用、52,631,040 dense MAC、9,996 events、2,196,096 输出字节、924 次 owner 操作。qualification 的错误 raw 控制另计 5 次 owner 操作；active cold 准备另计 8 次，随后恢复另计 12 次。模型载入、输入准备、序列化、哈希、持久化和冷恢复的实测时间分别保存；persistence 不宣称零 CPU 成本。

这一执行闭合的是固定真实解码器的共享 future 目标数据采集和执行可核验性。新数据上的收益、全局 NDU 选择、严格样本外表现、文本与声音加入、HIA 原生数值执行以及 foundation model 训练仍需各自的后续推导和真实结果。
