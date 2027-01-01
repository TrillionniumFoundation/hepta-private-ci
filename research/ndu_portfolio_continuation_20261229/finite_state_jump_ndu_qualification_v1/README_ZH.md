# 有限状态跳跃 NDU：108 例原始资格与普通 Colab 执行

本包保存一次冻结的纯标准库 Decimal 资格：108 个预声明案例全部通过，原离散阶段封存后才导入参考求解。ROOT 又对原记录完成 4,218 项只读身份、计数和数值一致性检查，没有重跑科学。全部 65 个原公开归档成员按字节保留。

阅读入口：[原资格总表](actual_colab_v1/public_review/results/QUALIFICATION.json)、[原数值比较](actual_colab_v1/public_review/results/NUMERICAL_COMPARISONS.json)、[ROOT 实际发布门](reviews/root_finite_jump_actual_review_v1/ROOT_ACTUAL_PUBLICATION_GATE_V1.json)。原计算的 roundoff_bound 为 null；通过固定观测门不等于已建立浮点或 Decimal 舍入误差证明。

## 固定问题与完整计数

八个固定有限模型各有 N = 2、4、8、16、32、64 六档网格，共 48 个全局比较。另有 8 个探针案例（80 对检查）、16 个完整二状态二层 Markov 策略、12 个一致误差案例、18 个拒绝和 6 个语义见证，合计仍为 108，不能把独立复核次数加成科学案例数。

实际保存的工作计数为 3,725 次 backup、2,553 次非线性反演、1,172 次闭式反演、12,906 次根迭代、24,584 次 flow evaluation、24,576 个参考步。六个参考 Euler 流各 4,096 步，另两个模型使用闭式 Decimal 参考。没有模型、native ELF、训练更新或私有数据输入。

原两状态两层问题完整枚举 16 个 Markov 策略，记录的 attaining policy mask 为 10。18 个拒绝的前后工作计数保持相同。这些结果针对固定给定模型，不识别真实 HCSN 生成元，也不证明完整多模态任务或全网络最优性。

## 数值观察与误差范围

Decimal 精度为 96，ROUND_HALF_EVEN，FloatOperation 被捕获。所有 48 个原比较通过；最大已存方程残差为 8.16752315082829838028892677E-71，低于原声明的 1E-70 残差门。

下表只格式化 N64 的原字符串供阅读。完整位数、各 N 的原值、每个目标界和参考截断界保存在原文件；[N64_OBSERVATION_V1.json](readout/N64_OBSERVATION_V1.json) 是只读字段投影，未求根或重算参考。

| 模型 | N64 原观测误差 | 参考截断界 | 精确算术目标界 | N32/N64 观测比 |
|---|---:|---:|---:|---:|
| decay_bias | 1.427746e-3 | 0.000000e+0 | 1.497884e-2 | 1.987196 |
| scalar_nonlinear | 1.005173e-3 | 8.044118e-5 | 1.550126e-2 | 1.977506 |
| two_state_linear | 2.595368e-3 | 0.000000e+0 | 5.299010e-2 | 2.017958 |
| two_state_control | 1.338120e-3 | 7.564186e-4 | 7.288209e-2 | 2.085603 |
| two_state_risk | 3.633430e-3 | 4.543530e-3 | 3.778617e-1 | 2.009693 |
| three_state_control_risk | 2.694455e-3 | 1.292170e-3 | 1.149207e-1 | 2.029092 |
| risk_boundary | 2.458095e-3 | 1.043661e-3 | 9.129089e-2 | 2.028306 |
| three_state_zero_rates | 1.644880e-3 | 8.044118e-5 | 1.550126e-2 | 1.977591 |

表中的“精确算术目标界”和 Euler 参考截断界来自已审数学推导；这次实现采用有限精度 Decimal。原比较门把两个界与固定观测余量 1E-55 相加，但该余量不是已证明的累计舍入上界。尤其 two_state_risk 的参考截断界大于观测差，不能把该观测差单独当成精确流误差。原 refinement ratio 仅记录，不作为必须接近 2 的验收门；表中所有 N64 行与 N2 至 N32 全部原行一起保留。

资格输入域使用更保守的 R <= (rho - lambda) M。原理论允许的 R <= rho M - lambda log(cosh M) 范围更宽，本次八模型资格不能被解释为遍历了整个理论域。完整方程、条件和有限状态/有限动作前提见冻结的[理论 V2](actual_colab_v1/public_review/science/basis/FINITE_STATE_JUMP_NDU_THEOREM_V2_ZH.md)及[参考 Euler 界](actual_colab_v1/public_review/science/REFERENCE_EULER_BOUND_V1_ZH.md)。

## 保留的反例和语义边界

[语义见证原件](actual_colab_v1/public_review/results/SEMANTIC_WITNESSES.000.jsonl)保留风险项与折扣顺序、未观测混合、非半群等差异；其中非半群差为 1/18。[一致误差原件](actual_colab_v1/public_review/results/COHERENT_ERRORS.000.jsonl)保留逐步 O(delta) 同向偏差产生非零极限的例子。网格变细不能自动消除这种偏差，不能把通过的有限例子写成任意离散化都收敛。

八个固定模型的全部 N64 误差仍非零。参考截断界、保守目标界、原负面见证和拒绝记录均未被删去。没有新增采样、学习模型参数、估计真实条件分布，也没有用此资格替代旧多模态实验的负质量或净值结果。

## 正式执行与资源观察

唯一请求是 ndu-finite-jump-decimal-ca8ebade3ce1-v1，使用 qiqian 的普通公共 Colab 路由。正式 plan、execute、collect 分别留下 H 1a2c6dcf2d0-49c7-21e45、1a2c6de1f5d-49c7-21e83、1a2c6e2f286-49c7-21f74；三者权威退出码均为 0。原 provider 报告 succeeded、stopped=true、submit_count=1；只释放本次自有资源，release phase=released、attempts=1。完整可公开字段和原私有回执身份在[安全生命周期](actual_colab_v1/PUBLIC_LIFECYCLE_V1.json)，私有会话与资源凭证不进入本包。

原环境为 Python 3.13.18 /usr/bin/python3，单个 affinity CPU。科学子进程 AS soft/hard 均为 268,435,456 B，科学文件大小门为 4 MiB；运输 driver 文件大小门为 32 MiB。实际没有建立整树 aggregate memory enforcement 证明，原 aggregate_memory_enforcement_proven=false 保持不变。

科学阶段原记录 51.62576297699991 秒，supervision 51.73031782800001 秒，provider stdout 的 driver 墙钟 52.10914503499998 秒。它们计时范围不同，不能相加或称作同一个完整生命周期耗时。科学树原限额 120 秒、科学内部 110 秒；正式请求的总 timeout 为 300 秒，使用的已装 profile 上限为 600 秒。这不是新的性能比较。

归档前经过原监督器的全后代停止和 ECHILD 门。三种容量分别按原文件集合统计：

| 集合 | 实际字节 | 冻结上限 |
|---|---:|---:|
| worker 科学/运输原工作树，含原件、两个 ZIP 和 manifest | 22,585,513 | 80 MiB |
| 返回用户 artifacts：两个 ZIP 与 manifest | 11,310,549 | 40 MiB |
| 最终 collect：用户 artifacts 加平台 stdout/stderr | 11,311,130 | 64 MiB |

平台 stdout/stderr 实际合计 581 B。32 MiB 是逐 artifact 上限；没有把它称为 aggregate 上限。冻结科学证据总量 24 MiB、单个逻辑文件 3 MiB 的门保持不变。所有 ZIP 原成员的 CRC、SHA256 与公开副本逐字比对见[ARTIFACT_REVIEW_V1.json](actual_colab_v1/ARTIFACT_REVIEW_V1.json)。

原 transport/RUN_RECEIPT.json 是归档前写入，artifact_collection_complete 字段仍为 false。该原件不被回写；后续 delivery_manifest、收取校验及 ROOT 门独立说明实际归档和交付完成，避免把不同时点的事实混在一份被修改的回执里。

## 文件组织、身份与复核范围

[PUBLIC_MEMBER_MAP_V1.json](PUBLIC_MEMBER_MAP_V1.json)逐项映射全部 65 个原 ZIP 成员，原路径、字节数、SHA256 和 Git 目标均保留。科学源以实际包内的一份 science/ 为准，12 个冻结文件及其 freeze 原件齐全。原 PACKET.json 与渲染 source.py 同时保留，作为机械运输原件；其内嵌的同一组 22 个 payload 成员不是额外科学实现，手写逻辑行按唯一源计数。

完整原备份、参考检查点、48 比较、16 策略、18 拒绝、语义见证与源前后身份位于 actual_colab_v1/public_review/。两个 ZIP 继续在 ROG 原始保留位置保存；Git 中保存全部逐字展开成员与原 ZIP 身份，避免重复存入相同大件。平台两日志和 delivery_manifest 作为独立原件保留。

ROOT 在原结果上完成 4,218 项只读检查，核 65 个成员、5 件 collect 原件、3725 条残差、80 对探针、16 个策略及 48 个比较。首次 ROOT metadata 读取器字段假设错误属于只读审计修订，已在[ROOT 实际门](reviews/root_finite_jump_actual_review_v1/ROOT_ACTUAL_PUBLICATION_GATE_V1.json)记录；本次科学没有重跑。

本次出版只复制既有原件、生成身份映射和阅读说明。N64 额外文件仅投影原比较字段，脚本一并保存；没有新求根、参考流、provider 作业或数值阈值修改。清单为 PUBLICATION_MANIFEST_V1.json，全部新目标采用 absent 前置条件，普通 fast-forward 发布后逐文件远端回读。
