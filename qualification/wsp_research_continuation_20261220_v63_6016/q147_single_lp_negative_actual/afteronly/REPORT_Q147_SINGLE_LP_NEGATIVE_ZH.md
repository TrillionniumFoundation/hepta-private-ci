# 六个原根恢复目标的 Q147 单次 LP：完整负结果与边界审计

## 结论

本次首次实际 LP 返回了一个数值可行的最优状态，随后唯一的 147 坐标 RN32 存储候选被精确验收拒绝。新目标共有 5,086 条比较，其中 8 条弱不等式失败；原有 46,686 项后验另有 262 项旧比较和 255 项新增比较失败。原 P196 的 R4 及向内 F32 外盒均通过，原 F64 B49 和全部非 Q 字段保持不变。

这三件事必须分开记录：数值求解器报告成功、存储候选的数学门拒绝、整个科学进程在结束时的运行环境检查失败。最后一个失败来自审计器对 /proc/self/maps 的路径处理，不能把它改写成完整执行通过，也不需要为修复收尾而重跑已经完成的 LP、舍入或后验。

此次只实际调用了一次 LP，并只生成一个隔离候选。没有新的隐藏层计算、Actor、完整 forward、B 点积、native head、DP、训练或 NDU 评价。坏候选没有部署资格；本结果也不是整个 F32 参数域不可行的证明。

## 1. 研究合同与执行链

固定输入是已保存的 1,569 个联合可达状态，其中 6 个状态采用预先指定的 R3 恢复动作，其余 1,563 个状态保持 E6 动作。可变参数仅为 continuation 动作 1、2、3 的三行各 48 个权重和一个偏置，共 147 个 Q 参数。终止通道 0、4、5、原 F64 B49、body 及其余字段都固定。

求解使用原 P196 中心的外盒，按原半宽分别取 ceil_F32(lower) 与 floor_F32(upper)。没有把 COMMON 历史含 reserve 的内盒冒称原外盒。LP 在 147 个 Q 参数之外增加 τ，最大化 τ：

- 对 first-legal 规则要求严格胜出的新比较，加入共同 τ。
- 对弱比较仅要求非负，没有存储舍入 reserve。
- 原 46,686 门未放进此次 LP 硬约束，而是在唯一存储末点上完整检查。
- 固定一次 highs-ds，primal 与 dual tolerance 均为 1e-9，最多 1,000 iterations、20 秒 solver 时间。
- 唯一返回的有限向量先原字保存，再对 147 个 Q 坐标各做一次 RN32；没有 clip、邻点修补、另选末点或第二次求解。

两个观察到的科学子进程及一个独立依赖诊断按先后永久保留：

| 阶段 | 原终态 | 实际范围 |
|---|---|---|
| V1 | exit 2 | runtime_before_model_inputs 遇到缺列的 charset_normalizer 来源；模型输入绑定、LP、候选与后验均未开始 |
| 显式 import 来源诊断 | exit 0 | 正常导入既有 NumPy/SciPy/linprog/threadpoolctl，读取实际模块来源；0 模型输入、0 solver |
| V2 | exit 2 | 一次 LP、唯一 RN32 候选、全部新比较及原 46,686 后验均完成；ending_runtime_and_source 的 /proc/self/maps 审计失败 |

V2 只在依赖清单中加入诊断实际观察到的 16 个 charset_normalizer 文件，合计 723,806 字节；原文件没有内容变化。科学 helper 保持原字，父、子身份采用明确 V2 key。诊断没有安装依赖或放开任意来源路径。

## 2. 原始求解返回与唯一候选

HiGHS 原返回为 status 0、success=true，信息为 “Optimization terminated successfully. (HiGHS Status 7: Optimal)”，iterations=275、crossover=0。

保存的 τ 为：

    7.442748499641993e-05
    exact F64 = 10474737303 / 140737488355328
    little-endian word = 0000b874be82133f

这只是数值求解器的状态，不是独立精确 KKT 或最优性证明。原 warning 也保留：threads 与 random_seed 被 SciPy 作为未识别选项原样传给 HiGHS；没有把 warning 删除。

唯一候选的完整 checkpoint gzip 为 162,026 字节，SHA256：

    99086217f382533758b3bb193ac61a02af25c1b7788ea78d4b925460c80c9845

Q147 F32、其精确 F64 lift 和完整 196 头部的 SHA 分别为：

    0b701925a70735baa0f9b7595b717b4cefc81be44bb318d23f9706c4d05a867e
    1f3dfc6af344ae7b7a2f9d1230b925292beed37aa1653d34f70bcbed47c20164
    428deeb998100dfff28055912ff8e5c4e6ae81e6cd00175d449c69fd93277e58

实际完成 147 次 RN32、147 个实际 F32→F64 提升原字检查、196 个保存头部读回检查和 49 个 B 原字检查。B49 的量化次数是 0。计数器 candidate_RN32_calls=0 属于外盒 helper 的局部字段；真正的候选计数 candidate_RN32_coordinates_completed=147，不能据前者声称没有进行候选舍入。

## 3. 八条新比较失败

共有 2,506 条 strict 和 2,580 条 weak 比较；存储后验完成 219,912 项精确乘积及累加。8 条失败全部为 weak，且原 solver 保存的对应 inequality residual 都是 F64 +0。

下表的松弛量直接来自已完成后验保存的 lhs 与 rhs；after-only 只做了这 8 次保存标量相减，没有重新计算任何 H·Q：

| 比较行 | 世界 | 状态 | 目标与对手 | 存储后精确松弛的十进制显示 |
|---:|---|---:|---|---:|
| 340 | old33_10_train_09 | 3 | action 1 ≥ action 2 | −7.5025850687556325e-9 |
| 2326 | exposed128_iid_23 | 229 | action 3 ≥ action 5 | −5.1064139969055498e-10 |
| 2497 | exposed128_iid_26 | 0 | action 1 ≥ action 2 | −1.6302813874299172e-9 |
| 2722 | exposed128_iid_31 | 20 | action 1 ≥ action 2 | −2.4102511356381577e-9 |
| 3147 | exposed128_iid_41 | 27 | action 1 ≥ action 2 | −4.4069220500680961e-9 |
| 3743 | exposed128_iid_46 | 457 | action 1 ≥ action 3 | −9.7882256506023691e-9 |
| 4060 | exposed128_iid_55 | 116 | action 1 ≥ action 2 | −5.5193402304795283e-9 |
| 5032 | exposed128_ood_61 | 18 | action 1 ≥ action 2 | −1.4047682137170308e-9 |

只有 iid_31:20 与 iid_55:116 是六个新恢复目标，其余六项属于 E6 行为保留。第 2326 行含 49 项；其余七行各含 98 项。完整精确分数、对应源码行身份、strict/weak、原 solver residual 和保存原件 pins 在 SAVED_RESULT_AND_EIGHT_FAILED_ROWS.json。

这些结果足以定位“没有为弱比较预留 RN32 余量”的薄弱环节。它们不足以把全部负松弛精确归因于 RN32：本次没有重新计算原浮点末点的 exact-real 行值，因此原求解容差、浮点约束装配及存储舍入各自占比尚未分解。不能凭 solver residual=0 就宣称舍入前精确等式成立。

## 4. 原 46,686 项后验与几何

原后验覆盖：

| 部分 | 项数 | 处理 |
|---|---:|---|
| 原旧比较 | 19,959 | 8,865 活动行重新精确计算；11,094 固定常量行按非 Q 原字身份复用 |
| 原新增比较 | 10,322 | 4,300 活动行重新精确计算；6,022 固定常量行按同一门复用 |
| 固定 B trust | 16,404 | 保留全部原谓词及来源，要求 B49 与非 Q 身份一致 |
| 原 196 头部 R4 | 1 | 在唯一存储末点精确检查 |
| 合计 | 46,686 | 完整覆盖 |

实际使用缓存后的 8,727 个精确 Q 点积，共 427,623 项。原旧比较失败 262 项，原新增比较失败 255 项，总计 517 项。两组最小精确松弛的十进制显示约为 −0.36798129283385977 与 −0.43688824812406402；完整分数及全部失败索引保存在 EXACT_ORIGINAL46686_RESULT.json。

这批行为约束未进入本次 LP，因此新目标 LP 的成功不能预示它们通过。其失败幅度也不能简单归入上述 8 条弱边界的微小存储误差。

原外盒全部 147 个坐标通过，原完整 196 头部的参数距离平方为：

    14910090308775094775807264020558483639641
    / 1361129467683753853853498429727072845824
    ≈ 10.954204330134537 ≤ 16

几何通过不能替代动作比较、原 Actor 的 BLAS 语义或价值验收。

## 5. 原旧门是否在定义上锁死六个新目标

先做了受限、可复核的局部矛盾审计，未运行新优化。

六个目标是已曝光 128 IID 组中的 iid_17:251、iid_26:117、iid_31:20、iid_41:8、iid_55:116、iid_63:30。原 case 身份文件把旧合同支持分成 old33 和 fresh5_exposed16，共 49 个世界。这六个新世界的完整保存 world SHA 与原 49 件均不同；不把相似状态编号或相似名称当同一世界。

随后比较六个目标的全部 H48 F64 字与旧 COMMON 8,202+4,448 个 H49 组，唯一规范化是将正负零视为同一实数，bias 必须为精确 +1。全部六个目标均没有完整相同的特征行，所以这次没有取得可以直接相加的反向旧行，也没有作任何 RHS 相加。实际字节审计检查了 12,650 个旧 H49 行；38,483 个有理数仅跳读结构 header，匹配 RHS 的 Fraction 解码次数为 0。

这项结论仅为“没有发现这种直接局部矛盾”。它不证明联合可行，不排除不同特征行通过共享 147 参数造成的全局矛盾，也不建立跨平台近似特征相等。报告没有用 0 匹配冒充数学相容性。

旧门必须按真实意义分类：

- R4 与固定 B trust 是参数域条件；运行环境资格另有独立检查。
- 固定终止比较只可在全部非 Q 字段一致时复用。
- 旧普通行为行让固定的 safe witness 胜过 unsafe 动作，不能任意改成另一个 safe witness。
- 16 条旧 selected target/path 行、后续 5 个 forced key 的 all-legal 比较实质约束行为与路径。
- 历史 proposal 的 GUARD/RN reserve 是额外数值收紧；当前原 46,686 后验使用原 margin 和原 RHS，并没有把历史 reserve 当作原行为要求。

因此，为新六点删除旧行为行会改变研究合同，不能称为去除数值保护。当前全部旧门继续保留。

## 6. 完整失败、实际成本与保全

V2 原 RESULT 的 body 状态是 SOLE_STORED_CANDIDATE_REJECTED；scientific_completed=false。父层 overall_passed=false，full_scientific_manifest_verified=false，但 collection_complete=true、ending_source_readback_passed=true，timeout=false、unknown_launch_outcome=false。父层保存到失败前缀与全部实际后验，再归档，未自动重试。

ending_runtime_and_source 的 PermissionError 与 denied_events 原文都保留。byte-only 收集审查后来核验了 185 个 archive 成员、143 个 work 文件、全部 CRC/原字及 OUTPUT_INDEX 中的长度和 SHA；这不改写父层原资格字段。完整可恢复与执行资格通过是不同事实。

| 已发生阶段 | 子进程／本体 CPU | 父层归档后 CPU 增量 | 原观察墙钟 |
|---|---:|---:|---:|
| V1 runtime 失败 | wait4 1.653407 s | 0.288421708 s | 父层 1.945592264 s |
| 单次依赖来源诊断 | self 1.281483515 s | 没有同口径 wait4 父层值 | self 1.287244089 s |
| V2 LP 及全部后验、结束失败 | wait4 9.286073 s | 0.594902805 s | 父层 9.816580725 s |

V2 wait4 分解为 user 7.789256 s、system 1.496817 s。worker 自报 CPU 9.115611185 s、wall 9.136246790 s，与 wait4 的边界不同。原父层 initial/final rusage 和归档前后增量全部保留，不用片段计时拼成端到端速度结论。

V2 命名阶段 CPU 包括：运行环境初检 1.633869802 s、输入绑定 0.407939106 s、求解前非 Q 身份 0.055944807 s、COMMON 解码及固定谓词 0.928601868 s、新行构造 0.595877127 s、一次 highs-ds 加原始返回保全 0.911951394 s、唯一 RN32 与存储 0.299995694 s、新比较后验 0.671967674 s、原 46,686 后验 2.243586763 s。0.911951394 s 不是纯 solver 内核时间。运行时字节哈希、解码、存储和失败也计入实际成本。

累计已有两个观察到的科学 worker 进程和一次独立依赖诊断，但 LP 调用仍为 1、候选为 1。after-only 文件关联、字节核验与本报告整理另列，不重置科学计数。

## 7. Library 原件与可复查文件

完整 V1、诊断、V2 准备及实际包均已留存。以下实际大包不在 closeout 中重复创建：

- V1 OUTPUTS.zip，9,307,536 B，SHA d3e4aff3874fe78a1d126042c42191faa95808812bf5fd1df81e6fb2a64d6c9b，Library libfile_fde3_f-66e1dadc557081919cb5765480e67cb1_8da960a3c0b48191a74898256d846263。
- V1 PROCESS_RECEIPT.json，3,008 B，SHA c504bb0eb2af61cb1205a397dc80ec1b42993a2ebf18d2075dc35810f664baa9，Library libfile_fde3_f-9dd85a1af62881919bcad4c3b04dd608_8da960a3c0b48191a74898256d846263。
- 依赖诊断和 V1 byte closeout 包，98,084 B，SHA 67be06ea7a938b5498cb150948364248c20eaa73d3b721ffe1d5ee3d7677ee18，Library libfile_fde3_f-f90a71d7a0288191b93d31d4878fd4e7_8da960a3c0b48191a74898256d846263。
- V2 OUTPUTS.zip，18,502,309 B，SHA a2f39b3e375e4a52c4b7d6a8a4aebda8d00768df968e968581fb83e4269be130，Library libfile_fde3_f-28239a0232488191abd701f3194a6a7e_8da960a3c0b48191a74898256d846263。
- V2 PROCESS_RECEIPT.json，27,538 B，SHA c2f0a2ad3a01a083e636b33d75738681c152c18806ef43e5086a3d290d2d1199，Library libfile_fde3_f-9fe1112fcf78819188d1908cb514fc98_8da960a3c0b48191a74898256d846263。

本目录的 COMPLETE_BYTE_REVIEW.json、SAVED_RESULT_AND_EIGHT_FAILED_ROWS.json、SIX_TARGETS_OLD46686_DIRECT_CONSTRAINT_AUDIT.json 和 SIX_TARGETS_WORLD_SCOPE_AFTERONLY.json 分别给出原字验证、8 行映射、精确同特征反向约束筛查和原世界来源界限。所有 after-only 源码均保留，未导入目标模块或重新计算模型。

下一方法只在另一个 SOURCE_ONLY 合同中讨论：同原外盒和非 Q，旧 13,165 活动行与新 5,086 比较共同进入一次 LP，并对所有受存储影响的行预留可证明的 RN32 误差上界。它尚未求解，不能由本报告的负结果预测成败。
