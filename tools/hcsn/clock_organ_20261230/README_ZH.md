# 无任务族标签的双时钟 HCSN 组合器：固定协议结果与失败记录

本模块将两个已经发布的微型 HCSN 细胞组成一个只读取观测的在线组合器。完整恢复运行得到 768 个 episode、49,152 个观测事件和 99,906 次真实核心调用。HCSN 混合的平均下一观测 log-loss 为 0.58394021，终端潜在状态判断为 640/768；固定快细胞分别为 0.58560267、628/768。未知参数 Bayes 混合取得更低的 0.57427513 和 644/768。这里支持的是一个有限二元序列合同下的组合实验，不能据此宣布通用 foundation model、全模态器官或持久 RSI 已完成。

## 1. 先发布协议，再执行；保留存储失败

预注册固定在 [8085f98a61193c461fbe61a5786c77d794d374f8](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8085f98a61193c461fbe61a5786c77d794d374f8/tools/hcsn/clock_organ_20261230)。该提交包含模型、评价器、协议、两份数学说明和运行前机械审阅。固定 fast/slow NPZ 来自 [7df9370e0c632f2ddf4288cd02ab5cccf7231c2b](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7df9370e0c632f2ddf4288cd02ab5cccf7231c2b/tools/hcsn/evidence_cell_20261230/results)，本模块没有改动其中任何权重。

首次运行于 2026-12-31 03:05:51.879455 UTC 开始，在写入 EPISODES_s20.jsonl 时因磁盘空间耗尽退出 1。保存了 664 条完整 JSON 行、41,728 个完整行中的观测，以及第 665 条的一段 52,030 字节残行。完整行证明 84,784 次调用；残行中的完整 terminal 对象另证明 66 次。故首失败的调用下界为 84,850；为不把缓冲写入时序猜成精确计数，保守上界记为 84,916。首次运行没有最终 QUALIFICATION，也没有冷启动消费。

首次 execution 日志本身在 4,096 字节处截断，第一行可解析，第二行保留了 exit_code=1、elapsed_seconds=87.88281163600004 等前缀，但没有把它修复成一条伪完整收据。原 STDERR 的 575 字节和空 STDOUT 都独立保存。原始失败字节迁移到有充足空间的 tmpfs 前，逐文件 SHA 已核对。

随后按同一协议、源码、权重、种子进行一次明确标为 **recovery_rerun_after_first_run_ENOSPC** 的完整恢复重跑。它不是原首次运行的继续执行，也没有被当作一个新的独立统计样本。恢复 UTC 为 2026-12-31 03:12:14.714452 至 03:13:56.270961（纽约时间为 2026-12-30 22:12 至 22:13）；exec session=8817，子进程 PID=6，wrapper PID=5，耗时 101.558656554 秒。PID 属于该执行工具的进程命名空间。恢复 exit=0、STDERR 为空；17 个运行前源码及权重文件的前后 SHA 完全一致。

20 个首次运行完整场景文件与恢复对应文件逐字节相同；第 21 个首次文件的全部 1,540,096 字节，包括截断尾，也与恢复文件前缀相同。归档复用这 20 个相同 gzip，截断文件另存。详情见 [FAILURE_INVENTORY.json](results/FAILURE_INVENTORY.json)、[RECOVERY_PREFIX_CHECK.json](results/RECOVERY_PREFIX_CHECK.json) 和 [INDEX.json](results/INDEX.json)。两次执行的调用数合计保守区间是 184,756–184,822，不能将重复前缀当成新增样本。

## 2. 组合器实际接收和维护什么

模型接口只接收每步 numeric32 观测：第 0 维为 ±1 的带噪符号，另外 31 维为干扰。评价器持有的任务族、种子、长度、真实可靠率、翻转率、潜在标签和未来切换时间不传给预测器。每次先用旧状态输出下一观测概率并锁定 pending，再接收该观测、解析更新在线权重并推进两套独立 core state。两细胞始终保留自己的 core_id、boundary、ready、theta 状态；组合权重不回写 core。

三个 HCSN 专家为 fast、slow、uniform；uniform 的概率为 0.5。其他两个专家用预注册的 β=4、δ=0.01 将上一时刻的读出 margin 映射成有界概率，再用观测的 Bernoulli 似然更新 log 权重。该映射是手写选择，不等于经过训练的概率校准。EWMA 对照使用相同映射和更新规则，但标量单位不同，因此不能把校准差异全部解释为记忆结构优劣。未知参数 Bayes 对照只有 12 个预设 p/h 假设，不接收真实场景元数据。

零向量终端 query 不生成新潜在转换，也不更新 gate/HMM 似然。HCSN 两核各推进一步，EWMA 做对应零输入衰减；Bayes 保持上一后验。终端 HCSN 混合使用固定的原始 margin 加权规则，它是启发式潜在分类分数，不能把观测 log-loss 定理直接用于这个分数。所有二分类零分都固定预测 -1。

两个已发布细胞每个只有 520 个 F32 参数槽（212 core、308 readout），是定制二元证据积累程序。PRED、CTRL、ACT 的三对读出是同一判断的重复角色投影；其余 22 个读出槽为零。这不是三个独立任务，更不是视觉、语音、电脑操作能力。gate/HMM 更新属于当前 episode 的在线状态变化，本轮没有新增持久参数编辑。

## 3. 固定面板与全部主结果

24 个场景每个 16 个独立种子镜像对，共 384 对、768 episode。前 18 个场景为 p∈{0.65,0.8,0.95}、hazard∈{0,0.03125,0.125} 与 N∈{32,96} 的笛卡尔积；另外 6 个覆盖强制翻转、翻转率改变、观测可靠率改变。镜像对共享噪声而符号相反，因此统计单位是对，不能声称有 768 个独立样本。全部种子和生成顺序在 [PROTOCOL_ZH.md](PROTOCOL_ZH.md) 固定。

总样本分箱校准误差方面，HCSN mix 为 0.04368616424，反而高于 fast 的 0.01029377207；不能声称全面校准改善。均匀预测的该分箱指标为零而准确率只有 50%，它也不是条件校准或潜在真值推断的充分证明。

总体 log-loss、Brier 和下一观测准确率按 49,152 个 observed events 加权；终端准确率按 768 episode 加权。下表数值直接来自 [QUALIFICATION.json](results/QUALIFICATION.json)，不筛除失败场景或改用事后指标。

| 方法 | 平均 log-loss ↓ | 平均 Brier ↓ | 下一观测正确 / 49,152 | 终端正确 / 768 | 终端准确率 |
|---|---:|---:|---:|---:|---:|
| hcsn_fast | 0.58560267 | 0.19972571 | 34242 | 628 | 81.7708% |
| hcsn_slow | 0.62483506 | 0.21750928 | 32454 | 558 | 72.6562% |
| hcsn_equal | 0.61414338 | 0.21160395 | 34236 | 626 | 81.5104% |
| hcsn_mix | 0.58394021 | 0.19917332 | 34428 | 640 | 83.3333% |
| ewma_fast | 0.69295946 | 0.22190867 | 34282 | 636 | 82.8125% |
| ewma_slow | 0.63080600 | 0.21880453 | 32366 | 558 | 72.6562% |
| ewma_equal | 0.58987094 | 0.20136218 | 34192 | 632 | 82.2917% |
| ewma_mix | 0.60708121 | 0.20469973 | 33760 | 606 | 78.9062% |
| unknown_bayes | 0.57427513 | 0.19532907 | 34484 | 644 | 83.8542% |
| last | 1.18424584 | 0.30865574 | 32952 | 604 | 78.6458% |
| majority | 0.72237436 | 0.24418694 | 31332 | 498 | 64.8438% |
| uniform | 0.69314718 | 0.25000000 | 24576 | 384 | 50.0000% |

HCSN 混合相对 fast 的总体 log-loss 改善约 0.00166245/观测，但它同时常驻两个细胞，并执行两次 core 推进；这里没有测出公平的延时/能耗收益。Bayes 的主指标与终端准确率仍优于该混合。固定 EWMA equal 的 log-loss 也优于会更新权重的 EWMA mix，说明增加一个在线 gate 不保证本面板上收益。

### 分层与退步

| 分层 | HCSN fast log-loss | HCSN mix log-loss | EWMA mix log-loss | Bayes log-loss | fast 终端 | mix 终端 | Bayes 终端 |
|---|---:|---:|---:|---:|---:|---:|---:|
| N_32 | 0.598346 | 0.604330 | 0.616923 | 0.594256 | 320/384 | 322/384 | 322/384 |
| N_96 | 0.581355 | 0.577143 | 0.603801 | 0.567615 | 308/384 | 318/384 | 322/384 |
| stationary | 0.580165 | 0.575061 | 0.585067 | 0.561325 | 478/576 | 494/576 | 492/576 |
| forced_switch | 0.583946 | 0.597387 | 0.671786 | 0.592697 | 60/64 | 60/64 | 60/64 |
| hazard_shift | 0.649863 | 0.649489 | 0.695070 | 0.651778 | 44/64 | 38/64 | 40/64 |
| reliability_shift | 0.571936 | 0.584856 | 0.652512 | 0.594899 | 46/64 | 48/64 | 52/64 |

独立重算另保留一个明确的事后描述：如果先求每个镜像对的每观测损失，再对 384 对等权平均，fast 为 0.5898504980279512，mix 为 0.5907369734469216，方向反转。这个等对权重目标不能替换预注册的观测加权主指标，但表明总体小幅收益依赖评价权重，不能扩展为普遍优势。

N=32 时，HCSN mix 的观测 log-loss 高于固定 fast；总体较好不能掩盖这一退步。hazard_shift 的终端判断中，mix 为 38/64，fast 为 44/64，而只取最后观测的 last 为 52/64。强制翻转时 slow 仅 34/64。没有据这些结果重新选择 β、δ、时间常数、种子或专家先验。

终端逐例转移同时记录修复与破坏：

| 比较 | 原对且新对 | 原错且新错 | 原对变错（损失） | 原错变对（修复） |
|---|---:|---:|---:|---:|
| equal_to_mix | 602 | 104 | 24 | 38 |
| ewma_mix_to_hcsn_mix | 586 | 108 | 20 | 54 |
| fast_to_mix | 596 | 96 | 32 | 44 |
| fast_to_slow | 488 | 70 | 140 | 70 |

fast→mix 的净增 12 个正确来自 44 个修复和 32 个损失；它不是逐例无损替换。每个场景 16 对样本只支持该有限面板的结果，未给出自然任务分布上的统计泛化保证。逐场景、逐对结果和全部观测预测记录都保留，没有将 aggregate 的改进包装成每个场景的改进。

## 4. 定理、数值核对与持久化边界

理想实数下，三个观测预测专家的序列混合累计 log-loss 不超过最优单一专家加 log(3)，12 个 HMM 假设的相应界为 log(12)。其对象是观察到的符号序列，不是隐藏标签准确率、任务完成效用或模型规模。实际本次浮点最大 episode regret 分别为：

| 混合 | 最大 episode regret | 最大混合恒等式绝对残差 |
|---|---:|---:|
| hcsn | 1.098612288617964 | 7.1054274e-14 |
| ewma | 1.098612288667219 | 8.5265128e-14 |
| unknown_bayes | 2.481686280876644 | 6.3948846e-14 |

这只是本次 N=32/96 面板上的有限数值核对，不是向外舍入证明。运行前独立 2,304 步 gate-only 控制曾出现约 −1.73e−10 的恒等式残差，保留在机械审阅中，没有把门槛事后调宽。本面板没有新增 HIA gate 原生执行测试；旧细胞的原生核证据不能自动扩展到组合器。

恢复面板 main 的 99,840 次 core 调用与新进程 cold 的 66 次分开计数。cold 输入含 32 次观测加 query；结果中包括两 core 的完整 b/ready/theta、cursor/time、gate/HMM log 权重与全部数值记录。新进程从初态重放后的规范化结果 SHA 同为 `ab6f84ce3f82893aaec2dc77e56a9354ea4f673b3f021de1813e103e8da83506`。这证明该包能冷加载并重放，不是中途 checkpoint 恢复。本模块尚未提供跨进程持久 owner、真实设备权限、外部任务反馈或持续自编辑采用合同。

## 5. 运行身份与数据入口

实际 CPU 环境为 Python 3.12.16、NumPy 2.3.5、x86_64；OpenBLAS/OMP/MKL 均设单线程。未运行 GPU、梯度优化或外部 LLM。运行前及运行后 SHA 见 [RECOVERY_EXECUTION.jsonl](results/RECOVERY_EXECUTION.jsonl)。

| 细胞 | model_id | core_id | NPZ SHA256 |
|---|---|---|---|
| fast | `b2e5bdf69d22b41e42096befbd30e651df3a7a994190ab19d62104f39ba90c25` | `63d66a84c3724647b62e382c83ce8bc7ed467259c2f16c5d328505e33bf151f1` | `2a6eb28a552bd271ba29e3ef900fb633ddc42a9fa2ccd104740c776025f66187` |
| slow | `6129d400e269cbb75e6289c7be4d20db1777003d4fe2cf886b71164d842d49f6` | `27ea00cc4cde9967e4d70606f488df66cc25a24dbfe1b415b754bd99640d1003` | `7ddbc98a68bbb62259c8e8c4e1810e382b0ef2b9505729e82855ed96b580d316` |

共同 runtime_id 为 `2ac2d077c6faab3a94c1a9724e9db7ed2f0501d6200e196984524bbb378b5ed0`。

面板 numeric 输入身份为 `6ca3558023fa22b6e237fc5a816a894b8609e6f546b56a3f92b7583da137290c`；最终 QUALIFICATION 原字节 SHA256 为 `6d6741713338d28c44cb52f0f2f5078dbad5c6c32458b22933abad529f1481bc`。

`results/` 共 38 文件、21,514,040 字节：24 个恢复场景 gzip、1 个首失败截断场景 gzip、全部 stdout/stderr/execution、cold 输入与回执、失败清点和字节前缀核对、索引及最终汇总。每个恢复 gzip 解压后为 32 行；INDEX 对每一个首失败逻辑路径保留原字节 SHA 和归档映射，未用完整恢复行替换截断原件。归档脚本 [archive_results.py](archive_results.py) 只做字节压缩、解析和校验，不导入模型、不增加 forward。

后验独立核对已通过，见 [POST_RUN_REVIEW_ZH.md](POST_RUN_REVIEW_ZH.md)、[independent_record_review.py](independent_record_review.py) 与 [INDEPENDENT_RECORD_REVIEW.json](INDEPENDENT_RECORD_REVIEW.json)。独立复核没有新增模型调用或新评价样本。 概率与全部分层的独立重算脚本、收据以原字节发布为 [independent_probability_review.py](independent_probability_review.py) 和 [independent_probability_review.json](independent_probability_review.json)；原审阅所记 audit_notes 路径与这两个发布副本的 SHA 完全相同。RSI_ACCEPTANCE_ZH.md 等后续推导属于运行后分析，不能列为已预注册的运行前输入，也不是新模型或新能力证据。MANIFEST 对本交付文件统一列出 SHA，并排除其自身哈希以避免循环身份。

## 6. 复现命令

从仓库根目录、在具备该发布源码与固定两 NPZ 的环境中执行到一个尚不存在且空间足够的新目录：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 -m tools.hcsn.clock_organ_20261230.qualify --run --protocol-commit 8085f98a61193c461fbe61a5786c77d794d374f8 --output-directory /tmp/hcsn-clock-reproduction
```

这会新执行 99,906 次 core 调用，不能把其结果替换本次原始记录。只验证已有数据时，应读取 gzip/JSON 并使用独立记录核对脚本，而不是再跑模型。归档重现需把两个保留的原始目录作为 `archive_results.py --failed ... --recovery ... --destination <新目录>` 的输入；该操作不会修补首次截断文件。

仅从固定汇总重画结果图，无模型调用：

```bash
python3 tools/hcsn/clock_organ_20261230/plot_results.py --output /tmp/hcsn_clock_results.png
```

当前可采用的结论是：固定小型 HCSN 的不同时间尺度可以在不接收族标签的条件下，用可审计的前序预测似然进行在线组合；它在这组面板取得有限的总体收益和明确的局部损失。是否成为可持久升级的 Hepta 器官，仍须分别完成持久状态事务、真实任务效用、资源成本、独立采用规则和部署接入验证。
