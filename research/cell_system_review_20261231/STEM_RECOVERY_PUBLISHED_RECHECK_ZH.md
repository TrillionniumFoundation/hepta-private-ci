# Stem 恢复材料：独立只读核验

## 结论与范围

固定截止为 `22a62c087c762fca659cab72eca42a950763a31f`。新公开材料关闭了此前缺少原材料的一部分审计缺口，**没有把任务质量失败变成成功，也没有增加独立任务样本或证明自主 RSI**。

本次逐 Git blob、SHA256 核对当前提交的 35 个文件，以及历史提交 `589c5815f21d8612d0dcc931cd27a98addd58649` 的 102 个依赖；读取三份 gzip 的完整 JSONL 和两个 NPZ 的原始 F32 字节。标准库保存记录检查共 38 项，全部通过。模型 forward、HIA 编译/调用、随机数生成、训练、provider 调用均为 **0**。检查程序为 `recheck_saved_stem_recovery.py`，机读结果为 `STEM_RECOVERY_PUBLISHED_RECHECK.json`。

| 材料 | 原结果与本次确认范围 | 不能据此声称 |
|---|---|---|
| semantic parameter compiler | 原 6 个接受、18 个预定拒绝、6 次 F32 roundtrip；保存目标预算和位模式一致 | 数据驱动训练、无限域证明或通用模型能力 |
| numeric belief recovery | 原 1,536 条记录重汇总一致；两个原质量门均失败；新增独立样本 0 | 新 holdout 胜利、生产采用、优于 unknown_bayes |
| native recovery | 原公开结果报告 95 次 owned native 调用；源码和实际模型字节相符 | 本次重验机器码执行、继承旧 438 次资格、Agentd 全链接线 |
| nonnegative posterior R5 | 保存观察仍 unknown；取消意图已记录，未证停止与释放 | 成功、数学不可行、实际执行 0 次 LP 或取消完成 |

## 1. 质量门与逐族回退

每族 256 条记录实际是 **128 个镜像对**。差值为相对原指定 baseline `hcsn_fast` 的百分点；本次没有改变 baseline、候选或门槛。

| 任务族 | HCSN fast 正确数 | numeric_base 正确数 / Δpp | numeric_h25 正确数 / Δpp |
|---|---:|---:|---:|
| static_iid | 186 | 244 / +22.65625 | 244 / +22.65625 |
| markov_iid | 210 | 198 / −4.6875 | 198 / −4.6875 |
| forced_iid | 240 | 236 / −1.5625 | 238 / −0.78125 |
| static_long_shift | 166 | 234 / +26.5625 | 238 / +28.125 |
| markov_high_hazard | 204 | 200 / −1.5625 | 194 / −3.90625 |
| double_switch | 246 | 250 / +1.5625 | 250 / +1.5625 |

原门要求静态族至少提升 5pp，其他族不得低于 −2pp。base 在 markov_iid 失败；h25 在 markov_iid 和 markov_high_hazard 失败。本次按原规则 `score > 0 ⇒ +1，否则 −1` 重算全部 102 个 actor×family 计数，没有舍弃 tie、失败或回退。

base/h25 合计都为 1,362/1,536，HCSN fast 为 1,252/1,536。总数不能覆盖 protocol 声明的逐族失败。h25 相对 base 修复 8 条、回退 8 条：forced_iid 修复 2，static_long_shift 修复 4，高 hazard 修复 2、回退 8，总净收益 0。

base 与 unknown_bayes 的 1,536 个决定逐条相同；保存分数最大差为 `0.00006363488923910587`。这是有限面板上的决定一致，不是分数 bit identity，也不是优于原 Bayesian baseline。

INPUTS、BASELINES、EPISODES 解压后分别为 264,408 B、689,935 B、1,155,095 B，全部 SHA256 匹配原绑定。输入符合固定 seed schedule，768 个底层 seed 各有正负镜像，6 族各 128 对。此次恢复新增独立样本为 0；256 条镜像记录不是 256 个独立样本。原历史 raw files 已丢失，18 个历史正确数只是与保留的原工具输出引用一致，恢复记录不能冒充找回的历史原件。

## 2. 实际权重变化及状态合同

两个 NPZ 都有 168 个 F32 参数、672 B 数值 payload。标准库解析 NPY header/字节后，model identity、artifact SHA256、raw F32 SHA256 均与 protocol/native 记录相同。

实际变化仅为 transition 的 12 个字：扁平索引 36–39、52–55、68–71，即假设 3、7、11 的四个转移项。prior、emission、readout 未改。这把三个 hazard 从 Q16 值 19661 改成 16384，约从 0.300003 改为 0.25；没有训练发现新表示。

原 belief 时钟为一次 supplied observation，首观察跳过 transition，terminal 不额外推进。参数变化后旧 posterior 不能改名继续使用，需 genesis 或完整历史重放。原结果称 24 个 divided recheck bit identical；EPISODES 没有 divided posterior traces，本次只核调度计数，不能独立重建该 bit-identity 结论。共享全局归一化的数学拆分也不等于独立子细胞 owner。

## 3. Native 恢复证据的准确边界

原公开结果明确区分：

- Q30 qualification：60 次 owned native 调用，包括 18 个拒绝，覆盖 K=1/2/12/64。
- 集成：35 次 owned native 调用，其中 P321 3 次、Q30 forward 32 次。
- 另有 9 个 frozen admission cases，它们不是 owned execution count，不并入 95。

旧 438 次资格与丢失的旧 35 次材料均未继承。Q30 图重新生成、image 身份变化；P321 的历史 source/image 身份单独记录。原 P321 状态为成功/stale 拒绝/逆编辑 0/13/0，逆编辑恢复原 payload 全部字节。base/candidate 的同一 16 观察恢复序列报告整数 reference mismatch 0，F64 最大单分量误差 `3.972885976536583e-8` 低于原 `1e-5` 门，latent sign disagreement 0。该序列复用旧恢复设计，不是新任务泛化。

本次验证了上述分组算术、保存门与来源自洽，逐字节核对全部 13 份 native source。**固定截止的 evidence/native 目录只公布 NATIVE_PUBLIC_RESULT.json；本次未取得原 call log、机器码 image 字节、provider 原始执行日志。** 因此原生运行结论仍引用原公开结果，不把此次 JSON/源码复核冒称新的执行资格，也不以另一内核的 95 次调用关闭本会话其他 HIA 请求的 UNKNOWN。

裸 Q30 核不包含 model hash。wrapper 绑定完整 F32 model、实际 Q16 config 与 runtime source/image identity，原跨模型拒绝在 native 前完成，相关调用数保持 32→32。哈希确定字节身份，不代替签名或真实 owner 来源。

Q30 不与 F64/log-domain 过滤逐字相同；极小分量可消失。原最大 mass deficit 16 个 Q30 单位符合 K=12 的单步上界 2K−1=23，不是无限时间精度保证。无 GPU、训练、生产激活；没有可据以声称端到端加速的测量。

## 4. 成本与完整来源核对

原 belief recovery 总耗时 **300.8749014929999 s**，其中历史 baseline 子进程 **275.27774243300155 s**，后者已经包含在前者内，不能相加。保存记录对应历史 HCSN core 248,832 次、numeric transition 247,680 次；后者含每 64 条一次的 24 个 divided recheck。这些是各源码定义的逻辑调用数，不是所有过滤、算术、I/O 或机器指令次数。

semantic recovery 原耗时为 15.915907359998528 s。native 公开摘要没有完整 elapsed，不能从 95 次调用推测吞吐或加速比。

| 来源范围 | 本次实际核验 |
|---|---|
| numeric belief | 6 源固定 Git blob 与 protocol SHA256 全匹配 |
| native belief | 13 源固定 Git blob、字节数、native manifest SHA256 全匹配 |
| semantic reset/refractory 算子 | 2 源固定 Git blob 与结果 SHA256 全匹配 |
| 历史 baseline payload | 原 589c5815 的 102 文件逐字节匹配：98 Python、2 NPZ、2 HIA |
| protocol 额外 2 Python 项 | 本地空 import marker；原 Git 路径分别返回 404，sidecar 正确披露 |

“全部 100 Python 文件来自原 Git 提交”仍为 false。正确关系是 98 个 Git Python 源加 2 个显式本地空标记，另有 2 NPZ、2 HIA。来源 sidecar 没有为修正描述而改写原 protocol/results。

原独审与 semantic result 的 publication projection 明示仅改工作区路径前缀并保留原 hash。本次核对实际公开版本，不能把其当前 SHA256 与所声明原私密版本的 hash 混用。protocol 的 before-evaluation 布尔字段也没有额外提供经独立核验的外部不可变时间戳。

## 5. Semantic compiler：有限接受与一项序列化观察

6 案例的 F32 位模式、保存目标误差/预算、9 个 post-load 区间预算、12 个 mean/flux 保存误差界及 18 个预定拒绝计数一致。90 位参考、100 位 interval admission、`1e-65` quadrature 比较来自原实验；本次没有重新执行这些数值计算或证明。

独立发现：`reset_rounded_parameters / mean` 的十进制 `error_upper` 比直接用已序列化区间端点算出的误差小 **4.649912e-111**。本次以精确 Fraction 重算端点对目标的最大偏差，仍远低于原 **6.6e-6** 预算，不改变接受结果。这个展示层差异限制把 JSON 字符串直接当作严格外包上界的说法；它不是模型质量失败，不触发重跑或改门。

从解析概率目标编译参数是有价值的局部机制；0 backprop 不等于获得更强的通用自主学习算法。

## 6. 对 stem 与七族工作的含义

这些结果支持把有限 belief/filter 和可验证参数编辑作为 Memory/Prediction/Learning 组合的候选数值部件，不自动增加新的 cell family，也不取代现有 7 family / 11 role / 17 bindings 的 ownership 与 typed checkpoint。

实际参数变化、实际数值输出变化、实际任务质量改善是三个不同的命题。当前材料支持前两项，原逐族门对第三项给出了失败证据。模型状态必须绑定真实参数与 runtime；“分化”不允许把旧后验直接挂到新模型。Q30 算术、参数编辑、共享归一化的子图分解均未证明持久 CellKernel、普通真实调用消费、完整 delayed outcome credit 或 production adoption。

下一轮质量研究需要另行冻结候选和独立评价协议。这份恢复结果不能事后换 baseline、用选中的消融替换主候选或把旧 seed 计为新样本。本次未启动下一轮实验。

## 7. R5 未知状态保持未知

nonnegative posterior R5 的原科学源为 `a0f26b0d7d3348697b6d3c2f37f0d4451416f6e7`。RECOVERY_OBSERVATIONS_V2 保存观察仍称唯一 dispatch 的科学终态 unknown、LP 次数 null、未获 archive、未证停止/释放。取消意图已写入，但 marker delivery 与 cloud stop 未证；随后原身份观察仍为 RECONCILIATION_REQUIRED。

这些是固定仓库的历史控制记录，本次没有 fresh provider 查询。不能写成 LP 不可行、成功、0 次执行、取消完成或资源已释放，也不能混入此前 R4 的真实阴性科学结果。后续只可恢复原身份，不因缺日志重新派发。

## 固定引用

- [belief RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22a62c087c762fca659cab72eca42a950763a31f/research/hcsn_stem_weight_programming_20261231/evidence/belief-recovery-v2/RESULT.json)、[PROTOCOL](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22a62c087c762fca659cab72eca42a950763a31f/research/hcsn_stem_weight_programming_20261231/evidence/belief-recovery-v2/PROTOCOL.json)、[原独审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22a62c087c762fca659cab72eca42a950763a31f/research/hcsn_stem_weight_programming_20261231/evidence/belief-recovery-v2/INDEPENDENT_REVIEW.json)、[来源 sidecar](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22a62c087c762fca659cab72eca42a950763a31f/research/hcsn_stem_weight_programming_20261231/evidence/belief-recovery-v2/BASELINE_PROVENANCE.json)。
- [native 公布结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22a62c087c762fca659cab72eca42a950763a31f/research/hcsn_stem_weight_programming_20261231/evidence/native/NATIVE_PUBLIC_RESULT.json)、[Q30 ABI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22a62c087c762fca659cab72eca42a950763a31f/tools/hcsn/numeric_belief_native_20261231/BAYES_Q30_ABI_ZH.md)。
- [semantic 保存结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22a62c087c762fca659cab72eca42a950763a31f/tools/hcsn/semantic_weight_compiler_20261231/artifacts/recovery_run02/results.json)。
- [R5 保存观察](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22a62c087c762fca659cab72eca42a950763a31f/tools/hcsn/nonnegative_posterior_edit_20261230_r5/results/RECOVERY_OBSERVATIONS_V2.json)。

