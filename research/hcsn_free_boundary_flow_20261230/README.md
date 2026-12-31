# HCSN 连续自由边界网络：审计、增量推导与实测

日期：2026-12-30。本轮固定审计 `hepta-private-ci@8de88fd39f823b7707b6906dbe7892b8855b20dd` 与 `theta-theory@e4b4c6c98d03f48c19346fd45a35422c6e1a1f6f`；初次发布基线为较新的 `hepta-private-ci@c6638a0f5c1438fca7316b7ab20d50e26e0f0961`，三个复用依赖的 blob 与审计基线一致。随后审查并入 main@0b827fdb5ea2a6873b87e044af68d26e912bcf76 的69个新增文件，再核对至 main@f3fcce7363a40f408711cab88a21170b9c1a1712 的920个新增文件；再审查至 main@7435d71a6b4ddadefcfc86b7418a1c4568552e59 的167个新增文件。再固定审查至 main@cbb73c85bbee1fc699976cb714ede78dcd5d0a9b 的192件新增和3件修改。再固定审查并合入 main@f5b7b54de08d62d6868f820bd35f1e54392d781a 的862件新增。各次固定端点和内容覆盖分别见 [第一次差量](MAIN_ADVANCE_REVIEW.zh.md)、[第二次差量](MAIN_ADVANCE_2_REVIEW.zh.md)、[第三次差量](MAIN_ADVANCE_3_REVIEW.zh.md)、[第四次差量](MAIN_ADVANCE_4_REVIEW.zh.md)与[第五次差量](MAIN_ADVANCE_5_REVIEW.zh.md)。

最后再固定审查 main@`82165fa95b6b703256419d9e8ec070bcde0c8c90`：相对上述 f5b7b54d 为311件新增，旧文件无修改或删除，与本轮381件既有交付没有路径或文件/目录前缀冲突；完整未截断树差量及实际内容覆盖见[第六次差量](MAIN_ADVANCE_6_REVIEW.zh.md)和[逐件清单](MAIN_ADVANCE_6_MANIFEST.json)。同步采用普通双父合并；不把持续推进中的 main 自动视为已审阅。

theta-theory 另固定审读至 `2b18bd0872dbaff354e18c80c4a599be6c37a8e7`：115个提交的比较列表触及300项上限，相关clock子树完全未变；四篇增量全文审读及参数尺度零方向见[最新增量](THETA_LATEST_INCREMENT.zh.md)。

## 1. 结论与本次交付

Rollover 自由边界、股权恢复特征、首达风险、重置和 theta 记忆能够组成有明确状态与训练条件的 HCSN。在固定状态布局、完整向量场对状态与参数连续可微、解在有限观察时域内保持于声明域等条件下，连续状态流可微。本轮已验证的敏感度接口固定 T、N，覆盖外部仿射生成元的单个方向。部分固定特征参数可直接构造或在明确可达条件下反解。当前证据支持它成为可组合动态 neuron/cell 核心；尚未得到超过强 SNN/Transformer 的全模态质量或总训练成本证据。

这次完成股权、记忆、连续输入传播三项数值研究，扩展了区间初态续算和固定网格敏感度；随后读取真实 checkpoint，在原 NDU 目标下执行末层 ridge/GD 对比，并把候选装回完整模型回放。全仓元数据盘点、关键模块内容审阅和 HeptaRuntime Colab CPU 复核均有独立记录。已有的 CTMC、Erlang 恢复、首达重置和原生静态传播直接复用，全部负面结果保留。

| 本轮新增 | 实际产出 | 验证范围 |
|---|---|---|
| 股权 killed-resolvent 等价表达 | [源码](../../tools/hcsn/resolvent_flow_20261230/)、[推导](RESOLVENT_THEORY.zh.md) | A7、Green 积分、接缝、高精度值与导数 |
| Q4 正谱记忆与全时间后验界 | [源码](../../tools/hcsn/theta_variable_projection_20261230/)、[报告](THETA_PFT_REVIEW.zh.md) | 固定 F64 参数对应的精确实核、同状态数对照 |
| 连续仿射时间传播与概率包络 | [源码及证明](../../tools/hcsn/time_ordered_flow_20261230/README.md)、[独立审查](TIME_FLOW_REVIEW.zh.md) | 保守有限生成元、指定初态、时间冻结及数值误差 |
| 区间初态的跨 Plan 续算 | [sequence.py](../../tools/hcsn/time_ordered_flow_20261230/sequence.py)、[证明与独立审查](SEQUENCE_THEORY.zh.md) | 精确 simplex-box、固定外部计划、冷进程恢复 |
| 固定网格参数敏感度 | [sensitivity.py](../../tools/hcsn/time_ordered_flow_20261230/sensitivity.py)、[独立推导与审查](SENSITIVITY_THEORY.zh.md) | 单个参数方向的实数时间误差界及浮点 Fréchet 诊断 |
| 固定网格Torch autograd | [v2源码](../../tools/hcsn/torch_fixed_flow_v2_20261230/)、[实际结果](TORCH_FIXED_FLOW_RESULTS.v2.json) | 原失败保留，676项通过；固定外部速率的CPU一阶图 |
| 有限闭环网络的数学合同 | [全局存在、可微与稳定条件](FINITE_NETWORK_CONTRACT.zh.md)、[独立审查](FINITE_NETWORK_REVIEW.zh.md) | 明确概率状态与记忆；条件性定理，未算作真实闭环运行 |
| 两 cell 完整闭环实例 | [冻结源码与协议](../../tools/hcsn/closed_loop_flow_20261230/)、[独立数学审查](CLOSED_LOOP_THEORY_REVIEW.zh.md) | 固定金融双读出、显式恢复、12 个记忆坐标；单次 Colab 301 项通过，见 [实测](CLOSED_LOOP_RESULTS.zh.md) |
| 连续与离散完整切向误差 | [显式有限时间界](CLOSED_LOOP_TANGENT_ERROR.zh.md) | 独立增广缺陷与混合项推导，覆盖 p/q/W/H；实数界，非浮点包含界 |
| 实际首达、reset 与定长不应期 | [理论](RENEWAL_FREE_BOUNDARY.zh.md)、[源码](../../tools/hcsn/renewal_boundary_20261230/) | 固定窗的有限计数和、完整BP、边界链及单调反解；单次Colab 568项通过，见[实测](RENEWAL_RESULTS.zh.md) |
| 确定时变首达与人口反馈 | [完整理论](NONAUTONOMOUS_RENEWAL.zh.md)、[独立复核](NONAUTONOMOUS_RENEWAL_INDEPENDENT_REVIEW.zh.md) | 两时刻Volterra、有限更新和、期望导数、有限窗滤波反馈；数学结果，未计作数值资格 |
| 仿射时间漂移首达/更新的四参数图 | [冻结源码](../../tools/hcsn/nonautonomous_linear_20261230/)、[独立静审](NONAUTONOMOUS_LINEAR_SOURCE_REVIEW.zh.md)、[执行计划](NONAUTONOMOUS_LINEAR_EXECUTION_PLAN.v1.json) | 单次Colab实测779项通过、20案例、60次BP；连续误差与离散一致性分别报告，见[实测](NONAUTONOMOUS_LINEAR_RESULTS.zh.md) |
| HIA 原生条件位型编辑 | [集成报告](HIA_OPERATOR_INTEGRATION.zh.md)、[24件功能资格包](hia_pair_edit_v1/README.zh.md) | 32 native＋32 VM，64组完整范围长度/SHA与返回码匹配；没有F64算子或checkpoint部署 |
| 真实 HCSN 解码器域诊断 | [统一区间](NDU_DECODER_DOMAIN_DIAGNOSTIC.zh.md)、[目标依赖曲率](NDU_DECODER_TARGET_CURVATURE.zh.md) | 16 件已保存重建、匹配目标、有效 mask 和精确身份 |
| 原目标下的真实末层编辑 | [运行器](../../tools/hcsn/wsp_speech_line_20261230/)、[原始结果](WSP_SPEECH_RESULTS.v1.json) | 冻结 ridge/GD/零/均值比较及完整 checkpoint 回放 |

三个阶段分别发布为 [#8873](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8873)、[#8874](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8874)、[#8877](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8877)。总报告、完整盘点元数据、云端结果、区间续算及专项工作流随 [整合 PR #8879](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8879) 发布。该 PR 已启用自动合并；GitHub 必需检查与实际合并状态以实时 PR 为准，计算通过不替代仓库门禁。

## 2. 审计究竟覆盖什么

完整固定 main 树含 **35,233 项：30,551 个文件和 4,682 个目录**，Git 元数据文件大小总计 623,107,288 字节。路径筛选命中 4,148 项，实际取得并阅读 53 份关键源码/报告，53/53 Git blob 身份相符；完整翻页取得 259 个 hcsn 分支名。

这属于全仓元数据盘点与 HCSN/PFT/HIA 专项内容审阅。没有把它写成逐行读完全部 30,551 个文件、审查全部分支内容、全仓安全证明或重跑所有历史实验。完整树分为四个 gzip NDJSON，保留路径、mode、type、sha 和 size；去除可由 SHA 重建的重复 API URL。

- [REPOSITORY_AUDIT.zh.md](REPOSITORY_AUDIT.zh.md)：实现地图、历史证据、去重与 blocker。
- [FULL_TREE_MANIFEST.json](audit/FULL_TREE_MANIFEST.json)：35,233 项完整清单分块及哈希。
- [CENSUS_SUMMARY.json](audit/CENSUS_SUMMARY.json)、[REVIEWED_SOURCES.json](audit/REVIEWED_SOURCES.json)、[HCSN_BRANCHES.json](audit/HCSN_BRANCHES.json)：覆盖范围和来源。
- [BASE_DELTA_REVIEW.zh.md](BASE_DELTA_REVIEW.zh.md)：从固定全树快照到发布基线的全部 35 个新增文件审阅，另核对真实解码器源码绑定；原快照计数与这次差量分开记录。
- [MAIN_ADVANCE_2_MANIFEST.json](MAIN_ADVANCE_2_MANIFEST.json)：后续51个提交的920件完整新增清单，由17次未截断的精确树读取取得；与本轮路径零交叉。35件专项内容审阅分为28件全文、6件结构化字段及1件源码区段；不把这些数字写成全仓逐行审计。
- [MAIN_ADVANCE_3_MANIFEST.json](MAIN_ADVANCE_3_MANIFEST.json)：再后续33个提交的167件新增、4,669,524字节完整清单；30件内容审阅含全部26件固定HIA精化文件及另两包四件摘要。与此前127件本轮交付路径零交叉；其余137件只计元数据覆盖。

重要既有结果：R12 完整分布模型已做 8 种子任务比较，收益与成本门没有通过；概率直接读出修复后，Alice 测试 NLL 约 2.995/2.997，仍弱于同池 bigram 的 2.377；PFT R17 的 119 次更新是手工梯度，独立 64 篇留出平均 ΔNLL=+0.01101750、尾部 CVaR ΔNLL=+0.07173769。它们来自已保存的仓库实验，本轮没有重跑或删去这些失败。

后续 main 的 ALTER 复演通过的是固定公开小矩阵，不是真实 Hepta checkpoint 编辑；selector 的四项净优势均为负，另一路 Rust required 原失败仍保留。HIA checked multiply 的旧求解记录中，修复 loader 后前四项达到预期，第五项仍为 UNKNOWN（out of memory）。第三次固定增量提供了同一完整第五差异公式的新有限规则证明：原公式 BDD 为0，保留全64位返回、abort及完整caller数组，终态对应与六项检查通过，固定 Core、object、ELF和320位原始输入域均未更换。因此在既有 Core/x86/ELF模型与caller假设下，这一个固定门的模型层精化已有完成证据。旧 UNKNOWN仍保留，不改写旧求解结果，也不扩展为全HIA/硬件/全网络证明。详见[第二次](MAIN_ADVANCE_2_REVIEW.zh.md)和[第三次专项审查](MAIN_ADVANCE_3_REVIEW.zh.md)。

第三次增量的26件HIA内容全部核对字节身份并按源码/结构审阅；另两包只全文审阅四件摘要与范围文件。它们报告的critic元数据52案及固定图像/语音 E_t+C 接线资格，支持有限接口进展，不是新训练收益或独立泛化。本轮未重跑这些归档，当前CI结果也另行判断。

第四次增量的195条路径和blob全部盘点，与本任务此前202件发布文件零交叉；17件内容核对分为12全文、4结构化JSON与1源码区段，共2,122,736字节，其余178件只计元数据。新理论明确了NDU继续值单调域、包括setup的误差传播、独立校准与已知目标copy基线。B01实际支持当前profile的6次F32前向、4次加载、25拒绝及子进程续算；0次native数值、无历史checkpoint或语义质量结论。[完整审阅](MAIN_ADVANCE_4_REVIEW.zh.md)、[逐件身份](MAIN_ADVANCE_4_MANIFEST.json)

第四次增量中的三份NDU稿件另有[独立数学审阅](MAIN4_NDU_INDEPENDENT_REVIEW.zh.md)：单调域、负值闭盒、N+1层误差和copy条件支配成立。内部每单位时间风险生成元仍可非零；趋零的是固定偏好下零物理耗时的强制边界重置罚项，两者已明确分开。没有重跑旧实验。

第五次增量的300条比较列表已截断，另通过未截断的Git树差分取得完整862件新增、23,588,953字节清单，并重建152个树对象核对身份。18件内容审阅为17全文与1结构化，其余844件只计元数据。固定六个u64入参的HIA准入谓词新增条件性全输入精化；不扩展为借用缓冲区或浮点网络。15方案copy基线资格继续保留全部四项setup后净优势为负、一次已计费失败和恢复初段6次前向。没有把同一开发集改称新测试集。[完整审阅](MAIN_ADVANCE_5_REVIEW.zh.md)、[逐件身份](MAIN_ADVANCE_5_MANIFEST.json)

第六次差量完整覆盖311件新增、17,465,184字节，未改动任何旧路径。新增有限状态跳跃NDU资格支持固定1–3状态模型的数值备份和拒绝行为，其 `roundoff_bound=null`，尚无累计舍入误差证明。Copy retained storage V2支持三个隔离owner及有限位往返，但producer guard、decoder execution与selector采用权限仍未开放，`authority=DENY_ALL`；旧Copy15四项完整净差为负的结论仍保留。此次仅审阅原保存材料，未重跑这些科学资格，也未把其检查数并入本轮新实验计数。详见[第六次审阅](MAIN_ADVANCE_6_REVIEW.zh.md)。

## 3. 本轮数值结果

![数值研究中的收益与成本](figures/summary.png)

图中不同面板属于不同模块与环境，不是同任务架构排名。绘图程序、输入和图件身份见 [figures/source_manifest.json](figures/source_manifest.json)。

### 3.1 股权表达式

复用 R11 的边界和近边界 Taylor，只替换非局部表达。HeptaRuntime ROG 执行中，1,309 个 A7 值/导数对照的最大尺度误差分别为 7.03e-13、1.09e-10；20 个 Green 积分对照约 7.35e-14；32 个 80 位值对照约 1.01e-14，60 个导数方向约 3.19e-13。36 个流动性拼接对照也通过。[原始结果](RESOLVENT_RESULTS.json)

计时必须保留参数依赖：在流动性参数 0、0.01、0.1 上，A7/new 的中位耗时比为 1.395、0.594、1.414。也就是中间一档新表达式慢约 1.68 倍；它不是全域加速结论。独立推导与审查确认了有限期限尾项与接缝处理，有限测试也没有升级成全域 F64 误差证明。

### 3.2 正谱记忆

ROG 的 55 项检查通过。7,003 个独立评价时间点下，Q4 与同状态数几何网格比较如下。

| 状态数 | Q4 采样误差 | 几何采样误差 | Q4 全时间误差上界 |
|---:|---:|---:|---:|
| 41 | 2.108013e-4 | 3.597291e-5 | 4.606644e-4 |
| 71 | 3.867016e-6 | 1.437558e-6 | 6.367006e-6 |
| 109 | 7.086883e-8 | 5.972559e-8 | 3.208611e-7 |
| 201 | 2.377143e-11 | 1.592744e-10 | 本协议未计算 |

前三档几何更准，201 状态 Q4 采样误差约小 6.70 倍。最后一行不是 1e-11 的全时间保证。上界控制存储 F64 系数代表的精确实函数；在线浮点/有限字长前向仍需另计。构造、几何间距搜索、验收与推进成本分别记录。[原始结果](THETA_PROJECTION_RESULTS.json)、[独立审阅](THETA_INDEPENDENT_REVIEW.zh.md)

### 3.3 连续输入传播

对 \(Q(t)=A+(t/T)\Delta\) 的 N 段 midpoint 乘积，新增实数误差界

\[
\|p(T)-\widehat p_N(T)\|_1\le
\min\left\{2,\frac{\|\Delta\|_\infty T}{4N},
\frac{\|[A,\Delta]\|_\infty T^2}{12N^2}
+\frac{\|\Delta^2\|_\infty T^2}{64N^3}\right\}.
\]

可交换族单独识别为零冻结误差。有理数规划选择最小合格 N；整数与有理 uniformization 同时包住量化、逐乘舍入和 Poisson 截断。时间界本身不包含 SciPy `expm` 舍入，严格入口 `enclose` 与浮点诊断入口 `propagate` 明确分开。

本地修订 2 的 **218/218** 检查通过，另有独立 **17 个正控和 3 个拒绝控**。首次 3 个失败源于过窄二态包络与低精度参考的比较；原始结果及对应源码保留，生产 `flow.py` 未变。实际比较改用独立 80 位二态区间真值，没有放宽数值门槛。[v1](TIME_FLOW_RESULTS.local.v1.json)、[v1 源码](time_flow_archive_v1.zip)、[v2](TIME_FLOW_RESULTS.local.v2.json)、[独立结果](TIME_FLOW_INDEPENDENT_CONTROLS.json)

36 条完整轨迹，每条六段 ramp，使用 R12 单内容 8 活动态加 2 恢复态的有限模型。下面是每个情景 12 条轨迹的平均最终 L1 误差；费用比包括规划和传播。

| 情景 | 单次冻结 | 自适应传播 | 自适应/单次冻结总耗时 |
|---|---:|---:|---:|
| 一般 ramp | 0.0232613 | 0.000110945 | 15.16 倍 |
| 较长间隔 | 0.0825083 | 0.0000812886 | 21.33 倍 |
| 反向较快 ramp | 0.0368288 | 0.000144492 | 14.55 倍 |

36/36 都更准确，也都更昂贵。这是数值方法对照，没有学习网络、没有 SNN/Transformer 任务排名，也未证明错误减少会改善真实任务收益。

### 3.4 区间初态的多段续算

上一版 `enclose` 接收精确归一的点分布。新增 `sequence` 接口保留整个初态集合
\(\{p:l\le p\le u,\sum_i p_i=1\}\)，逐段将每个基向量的严格转移包络与该集合组合；用精确贪心线性优化取得逐坐标极值，并以质量一收紧。原有 `flow.py`、单段协议和结果保持冻结。

本地 **94/94** 检查通过，包含 **24 项拒绝控**；另一个审查者完成独立顶点枚举、有理二态参考及冷进程控制。实际资格覆盖如下。

| 状态数 | 外部 Plan 数 | 检查的初态顶点数 | 严格基向量调用数 | 冷进程终态 |
|---:|---:|---:|---:|---|
| 2 | 3 | 2 | 6 | Fraction 端点完全一致 |
| 3 | 3 | 6 | 9 | Fraction 端点完全一致 |
| 5 | 3 | 30 | 15 | Fraction 端点完全一致 |
| 10 | 2 | 252 | 20 | Fraction 端点完全一致 |

本地整套运行约 **11.56 秒**；它解决的是区间传递和恢复正确性，没有测量训练加速。检查点只保存 Law；状态布局、后续 Plan、进度和源码身份由调用者绑定。该外包络可能随段数变宽，并有明确整数、位数与调用预算。它只适用于外部固定计划，状态反馈 Q(p) 通常不满足所需线性性；理论稿给出两态反例。[原始结果](SEQUENCE_RESULTS.local.json)、[完整证明和独立控制](SEQUENCE_THEORY.zh.md)

### 3.5 固定网格的方向敏感度

前向误差小不能替代梯度误差分析。新增接口保持 N、T 和时间网格固定，对外部仿射生成元 Q 及其参数方向 R 计算 Fréchet 导数，并以旧 p 更新切向：\(S_{k+1}=S_kE_k+p_kD_k\)。输入是准确 Fraction 矩阵；同时检查概率初态、零和切向、保守率和双侧参数可行半径。

独立推导给出

\[
\|S(T)-\widehat S(T)\|_1
\le\epsilon_Q\left(\|S_0\|_1+\int_0^T\|R(t)\|_\infty dt\right)+\epsilon_R,
\qquad
\epsilon_Q=\frac{T\|Q_1-Q_0\|_\infty}{4N},\quad
\epsilon_R=\frac{T\|R_1-R_0\|_\infty}{4N}.
\]

这里的 epsilon 是速率缺陷积分；不能把旧传播器的可交换前向零误差代入。实现用端点范数的梯形上界控制 R 的积分。理论稿还给出有明确目标概率下界时的交叉熵方向导数误差连接。

本地 **133/133** 检查通过，含 16 个案例、17 项拒绝控制、独立增广 ODE、90 位两态参考和固定 N 有限差分。两个前向近机器精度的反例仍有约 **0.0328693、0.0430831** 的切向误差。有限差分与 Fréchet 最大 L1 差约 **2.00e-11**。[原始结果](SENSITIVITY_RESULTS.local.json)

理论界只包含实数时间冻结误差；`expm_frechet`、输入转换及乘加的浮点误差未被严格包住。常 Q/R 案例的理论界为零，而数值参考差约 1.44e-15，结果明确保留 `raw_tangent_error_within_time_budget=false`。133 项通过使用预声明、单独记录的 2e-11 数值比较余量，不能改写为严格浮点梯度包络。本节冻结的 NumPy 模块没有 autograd，后续固定网格 Torch 入口单列如下；自适应 N 仍不参与求导。

### 3.6 固定网格 autograd：保留失败并完成两态修复

新增 PyTorch CPU float64 入口，直接保留初态与两端速率 tensor 的计算图，固定 Python 常量 T 与整数 N。验证与物理方向元数据可读取 detached 数值，实际传播使用原始图；不裁剪或重新归一化概率。方向元数据分别报告双侧半径和边界处单侧可行性。

原 v1 的20案例×4方向、41拒绝控制和2e-11诊断阈值在执行前冻结。首次启动因原环境缺少SciPy，在 import 阶段失败，未进入数值案例；随后只向任务隔离目录安装SciPy1.16.3，保留原Torch环境。唯一一次v1数值资格得到 **623项、12项失败**，全部位于两态16步案例：1个前向、4个切向、3个loss方向导数及4个重复loss值检查。原始失败结果、退出码和源码全部保留。[环境失败](TORCH_FIXED_FLOW_ENVIRONMENT_FAILURE.v1.json)、[v1结果](TORCH_FIXED_FLOW_RESULTS.v1.json)、[v1独审](TORCH_FLOW_REVIEW.zh.md)

对该路径分别使用96/128位两态解析乘积，以及prior方向的精确Fraction交错级数包络定位误差。后者严格确认保存的Torch切向L1误差约1.31e-10，超过原2e-11门；同方向SciPy/Fréchet差约1.08e-16。高精度数值微分另覆盖全部八个两态案例，但未被称作严格浮点区间证明。[高精度诊断](TORCH_TWO_STATE_DIAGNOSTIC.json)、[精确prior控制](TORCH_FLOW_PRIOR_EXACT_REVIEW.json)

独立目录v2仅替换两态指数路径。令 A=h q01、B=h q10、z=A+B，采用

\[
P=\begin{pmatrix}e^{-z}+B\phi(z)&A\phi(z)\\B\phi(z)&e^{-z}+A\phi(z)\end{pmatrix},
\qquad\phi(z)=\frac{1-e^{-z}}z,\quad\phi(0)=1.
\]

常规分支用expm1，小量分支用八阶Horner与安全的非活跃分母，保留phi'(0)=-1/2；更高维仍用原torch.matrix_exp。原案例、方向、拒绝集合及2e-11阈值完全不变，另增加11项Decimal80标量值/一阶导数控制。小量分支的理想实数截断界不包含FP64舍入；分支接缝和行质量缺陷虽小，仍明确保留，不将实现写成全域严格C1或严格随机矩阵。

单次v2数值资格 **676/676全部通过**。全20案例最大前向L1差1.65146e-15、最大切向L1差1.87784e-16、最大loss方向导数差2.22045e-16。原失败的两态16步案例，其前向和组合切向差降为2.22045e-16、1.11022e-16。11项phi控制的值/导数最大差为2.61271e-17、3.33875e-15。实际进入并完成30次两态转移、71次native matrix_exp、112次autograd.grad、101次SciPy expm、404次Fréchet；无训练或optimizer更新。资格墙钟1.112739秒、CPU0.904262秒，不作为训练吞吐测量。[v2源码](../../tools/hcsn/torch_fixed_flow_v2_20261230/)、[原始结果](TORCH_FIXED_FLOW_RESULTS.v2.json)、[综合回执](TORCH_FIXED_FLOW_RECEIPT.v2.json)、[结果解释](TORCH_FIXED_FLOW_RESULTS.zh.md)、[独立审查](TORCH_FLOW_V2_REVIEW.zh.md)

闭合的是固定T/N、外部仿射速率、合法精确初态的CPU一阶autograd数值接口。严格binary64初态质量门会拒绝一般softmax或前段浮点输出，未实现任意跨层状态组合；自适应选步、移动边界、一般状态反馈和严格浮点梯度包络仍需另做。专项CPU工作流已改为v2并核对676条完整结果，同时保存失败输出和候选源码身份；本地资格通过与GitHub Actions实际运行状态分开记录。[工作流](../../.github/workflows/hcsn-torch-fixed-flow.yml)

## 4. HeptaRuntime / Colab 跨环境复核

使用原请求 `hcsn-fbd3-flow-20261230-v1` 完成计划、执行、收集与释放，未更换账号重放不确定任务。Colab CPU 执行使用 Python 3.13.18；三个子进程返回码均为零，总计算驱动墙钟 **388.388 秒**。分阶段墙钟约 8.492 秒、112.648 秒和 267.242 秒，分别对应时间流、股权和记忆。

7 个结果文件的字节数和 SHA256 与 HeptaRuntime 清单一致，10 个冻结输入源码的 SHA256 与本地相符。时间流再次通过 218 项，记忆再次通过 55 项及所有预设上界，股权对照全部通过。跨平台通过不意味着每个浮点输出逐位相同；全部原始数值分别保留。

- [云端汇总](cloud/colab/result_summary.json)、[来源清单](cloud/colab/source_manifest.json)、[逐文件核对](cloud/colab/VALIDATION.json)。
- [执行收据](cloud/colab/RECEIPT.json)：计算成功、产物已收集、任务自有运行时已释放；省略账号与会话标识。
- [时间流](cloud/colab/time_flow.json)、[股权](cloud/colab/resolvent.json)、[记忆](cloud/colab/theta/RESULTS.json)及[谱](cloud/colab/theta/SPECTRA.json)。
- [build_bundle.py](cloud/build_bundle.py)：从列明源码生成携带逐文件哈希的可重放任务。ZIP 时间戳可能改变任务文件哈希，逐源码身份才是跨构建比较依据。

此处用的是 CPU；未声称 GPU/NPU 或全模态预训练。Kaggle 预检当时返回 HTTP 错误，实际云端执行走已就绪的 Colab。

区间续算另用独立请求 `hcsn-fbd3-sequence-20261230-v1` 复核四件冻结源码/协议。Colab 的 **94 项检查再次全部通过**，资格耗时 **6.369 秒**，驱动总墙钟 **7.520 秒**。2/3/5/10 状态的最终 Fraction 端点与本地逐项完全一致，四组冷恢复也一致；浮点参考与计时各自保存。3 件原始产物和 4 件输入的 SHA256、字节数均已核对。

第二次执行的本地调用包装器在 60 秒超时；按原请求 inspect 找回原云端成功任务，未重放计算。之后原请求 collect 完成，任务自有 runtime 已释放。完整证据见 [跨段云端结果](cloud/colab_sequence/sequence.json)、[汇总](cloud/colab_sequence/result_summary.json)、[逐件验证](cloud/colab_sequence/VALIDATION.json)及[收据](cloud/colab_sequence/RECEIPT.json)。`build_bundle.py --suite sequence` 可重新打包此四件输入。

第三个请求 `hcsn-fbd3-sensitivity-20261230-v1` 先遇到明确的账号繁忙预检；保持同一请求和源码，在账号就绪后仅提交一次执行。Colab 的 **133 项敏感度检查全部通过**，资格 **0.632 秒**、驱动 **1.645 秒**；4 件源码及 3 件产物逐项核对。16 个案例的准确输入与有理误差预算和本地一致，浮点状态/切向的最大坐标差分别约 1.11e-16、5.55e-17。该跨环境差异只是记录，没有充当严格浮点误差界。原始结果与来源见 [sensitivity.json](cloud/colab_sensitivity/sensitivity.json)、[VALIDATION.json](cloud/colab_sensitivity/VALIDATION.json)及[执行收据](cloud/colab_sensitivity/RECEIPT.json)；该运行时也已释放。

## 5. 神经建模、BP 与直接编辑

完整方案见 [MODELING.zh.md](MODELING.zh.md)：安全距离、恢复与风险读出、吸收通量、重置/年龄结构、移动边界和换钟、有限联合状态、包含记忆的敏感度方程、正速率候选与 HIA 执行条件。

进一步选定了有限概率状态与衰减记忆的完整闭环对象。在受界输入、合法光滑生成元、固定布局和正衰减条件下，已证明全局解存在唯一、概率质量守恒、记忆有显式界，并给出包括全部记忆的参数敏感度与伴随公式；独审补齐了编码器正则性、共同参数邻域、目标函数和隐式边界根分支条件。[完整推导](FINITE_NETWORK_CONTRACT.zh.md)、[独立审查](FINITE_NETWORK_REVIEW.zh.md)

Call 朝更大安全距离驱动，不等于把状态拉回静息点。当 A 随安全距离增加、风险 D 随之减小时，\(m=m_0+k_AA-k_DD+g\) 的状态导数非负，呈现增量正反馈。新增泄漏后，\(\kappa>k_AL_A+k_DL_D\) 给出停止于退出已审区间/触界/reset之前的同噪声收缩条件。有限概率网络还得到一个包含记忆反馈的充分条件 \(M\omega\le-\gamma\omega\)；后续两 cell 实例已对声明参数盒精确核算完整比较矩阵，并单次通过 301 项闭环资格，其范围和实际费用见 [结果](CLOSED_LOOP_RESULTS.zh.md)。

这里定义的是确定性的概率状态网络。若要代表随机 cell 相互驱动后的精确边际律，还需处理跨 cell 相关性；完整联合状态可能随 cell 数乘积增长。单纯的固定布局不能据此保证低成本。

股权的 smooth-pasting 不自动属于触界风险通道；静态边界不是输入编码；违约吸收必须扩展为可重置 neuron；概率流的可微性与单路径跳跃不同。模型稿还给出可选的风险力变换 F(2−F)：在明确的右侧 C1 条件下可跨边界一阶贴合，原始 F 仍用于概率评价；它改变校准并削弱近边界梯度，本轮未将其替换进冻结模块。[独立数学审查](MODELING_INDEPENDENT_REVIEW.zh.md)

固定有限图可使用BP，隐式边界需要非退化根。本轮Torch v2已验证固定外部网格的一阶反向；离散选步规划器本身没有autograd，前向误差界也不是梯度误差界。

新完成的[确定漂移权重编程](CONTINUOUS_DRIFT_WEIGHT_PROGRAMMING.zh.md)已通过[全文独立数学审查](CONTINUOUS_DRIFT_WEIGHT_PROGRAMMING_REVIEW.zh.md)。固定相对reset距离、噪声、不应期与窗口，并把冻结确定时间特征的系数作为权重时，期望计数具有统一有限修改余项 Kφ(1)‖h‖²/σ²。由精确Gram得到最小能量线性响应提案，并给出盒内可行步长与真实标量目标误差减少条件。保护一般非线性读出的梯度，只提供一阶保护；实际写入量还须纳入严格基值、梯度与舍入误差。仿射提案可精确编译为 ΔlogB(t)=−δa·t−δb·t²/(2T)，每次释放须同步保持相对gap。此稿为纯理论，未宣称数值部署或任务收益；严格区间与Q32写入实例另行冻结和执行。

直接赋权具有实际价值。可按公式构造正谱与解析核，利用已识别状态反解控制，在固定特征和可达残差上求保留约束的最小范数更新。最新 WeightCode 报告的安装新计算也值得复用其“保存构造程序、重新适配 checkpoint”的方法，而不是仅保存一个 delta。证据及新旧方法边界见 [THETA_PFT_REVIEW.zh.md](THETA_PFT_REVIEW.zh.md)。

比较时还需区分外部方法的协议。[WeightCode v2](https://arxiv.org/html/2611.25476v2)的主协议排除针对标签导出目标的求解器与迭代标签驱动更新；本轮真实语音ridge是明确的监督拟合，不能计作该严格协议的整套复现。2026年12月的[WSP标准库预印本](https://arxiv.org/html/2612.22773v1)同时报告了工具收益和稀疏化、定位失败等负控；静态代数可执行不等于所有能力可定位。作为另一类方法，[AlphaEdit的官方compute_z.py](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py)包含Adam和loss.backward，不能统称为全过程无梯度。本轮没有重跑这些外部完整benchmark。

已有表示、目标信息、保留子空间、状态迁移和独立回放仍决定编辑是否可行。未知语义能力不能由不可辨识参数反演恢复；“不调用 backward”的手工梯度仍属梯度优化。端到端比较必须纳入特征生成、目标构造、编辑器推理、QR/SVD、候选搜索、回放和部署。

发布基线中的 #8872 另有真实进展：冻结实际 HCSN 上游隐藏状态，只编辑末层 W、b 时，sigmoid 与 tanh 原 MSE 在统一 logits 区间 \(|z|\le\log2\)、\(|z|\le\log2/2\) 内分别凸，可接到符合条件的固定分布 NDU。预算及保护集合与这些 slab 的交集还须非空。该证明未运行真实 checkpoint 可行性诊断或编辑求解；它是保留原目标的受限凸子问题，尚非闭式解、免梯度全模型训练或收益证据。[差量审阅](BASE_DELTA_REVIEW.zh.md)

### 5.1 本轮实际读取保存输出与匹配目标

沿原 source freeze 和 RESULT 找到 ROG 上四个训练臂保存的 16 件最终重建，逐件 SHA/bytes 后用 `weights_only=True` 安全加载。重建共 20,055,024 字节；每件 generation、输入身份、语音 mask、原 MSE 和 continuation 都核对一致。另四件 CURRENT checkpoint 仅在这个诊断阶段做字节身份检查。两个诊断阶段均没有模型前向、训练或权重修改，完整脚本、结果、来源和回执由 [文件清单](NDU_DECODER_DIAGNOSTIC_FILES.json) 固定。

| 对象 | 目标无关充分域 | 配对真实目标后的曲率因子 |
|---|---|---|
| 图像 sigmoid | 34.1837%–35.9634% 坐标在 [1/3,2/3]；八组均 0/64 样本全通过 | 95.0036%–95.7908% 坐标严格正，4.2092%–4.9964% 严格负；无未决 |
| 语音 tanh 有效采样点 | 八组均 100% 在 [-1/3,1/3]，每组 64/64 样本全通过 | 全部严格正；最小因子区间下界约 0.817235 |

第二阶段读取同一已暴露 validation/test 的六件原输入，严格复现 float32 中间归一化再转 float64，target SHA 与旧运行逐件一致。每步基础运算向外 nextafter，给存储数定义的曲率多项式作包含区间；1,056 个 Fraction 精确点交叉核查全部通过。最大区间宽约 5.00e-15。[统一区间原结果](NDU_DECODER_DOMAIN_RESULT.json)、[目标曲率原结果](NDU_DECODER_TARGET_CURVATURE_RESULT.json)

图像仍有负的逐坐标因子，不等于共享权重 Hessian 必有负特征值；语音通过也不等于训练样本或整个编辑预算已经凸。已保存浮点点、实际实数激活、完整参数预算是不同对象。四臂共用同批已暴露开发数据，不能当作四份新确认集。该结果支持优先检查语音固定特征末层的可行编辑域，并为图像寻找更细的参数支持；它本身尚未带来质量增益。

后续并入 main 的精确 dyadic 整数曲率诊断与这里使用的是同一批16件缓存：SHA、bytes、generation及16组正负计数全部逐件一致。这是同数据的独立算术交叉核对，不能重复计为新的开发样本或独立泛化证据；两边原任务和执行费用分别保留。[去重核查](MAIN_ADVANCE_2_REVIEW.zh.md)

### 5.2 真实模型恢复与编辑准备

进一步恢复 original_ndu CURRENT，44 个 image/speech 父参数身份全部匹配。只恢复 speech 模型并保持原 requires_grad 集合，以 torch.no_grad 执行 24 个 batch、192 条语音；validation/test 输出与原保存输出最大差均为 **0**，三个 split 的逐例语音 MSE 差也均为 **0**。最终 Linear 的输入 H 为 64×64，原 W 为 4096×64、b 为 4096，预激活 Z 为 64×4096。训练预激活范围约 [-0.0827740, 0.0948300]。

这次是真实前向准备阶段，没有参数拟合或修改。26 件数值数组导出到私有 NPZ，allow_pickle=False 回读及逐数组摘要核对通过；原始 tensor 和源 checkpoint 不上传到公开研究文件。固定来源、调用数与耗时见 [缓存报告](NDU_SPEECH_FEATURE_CACHE.zh.md)、[运行回执](NDU_SPEECH_FEATURE_EXECUTION.json)及[文件清单](NDU_SPEECH_FEATURE_FILES.json)。

直接 ridge 方向、同支持 GD、零输出和训练坐标均值的比较规则已由 [WSP_SPEECH_EDIT_PROTOCOL.zh.md](WSP_SPEECH_EDIT_PROTOCOL.zh.md) 在拟合前冻结。训练选择只用原 train 的 128 原子 NDU；既有 validation/test 作为已暴露 development 评价。这一准备条目不预先宣告拟合通过、成本优势或泛化。

### 5.3 已执行真实末层编辑及梯度比较

冻结协议之后只执行一次 v1：原父模型的上游 H、原目标和 profile 固定，只修改 speech 最后 W、b。直接臂以 masked SVD 构造方向，再用原 128 原子 NDU 选步；梯度臂最多八步，每步使用完全相同的有效 logit 归一化和 25 点射线。所有训练选择先锁定，再评价已暴露的 validation/test。

| 方法 | train 语音 MSE | validation 语音 MSE | test 语音 MSE |
|---|---:|---:|---:|
| 父 checkpoint | 0.0054465026 | 0.0008973472 | 0.0007522147 |
| 直接 ridge 方向＋原 NDU 选步 | 0.0044845507 | 0.0003950718 | 0.0002508411 |
| 八步 GD，同射线规则 | 0.0048365076 | 0.0003878526 | 0.0002435201 |
| 训练有效计数均值 | 0.0048565209 | 0.0003938542 | 0.0002494867 |
| 零输出 | 0.0049297055 | 0.0003065045 | 0.0001626565 |

两个编辑臂都通过原训练接受门。直接臂的训练 Delta F=0.0002397501753、Delta U=0.0002353630224；GD 分别为 0.0001520206914、0.0001492389165。全部 train/validation/test 有效 logits 都在已声明凸域内。实际直接候选是一次真实监督拟合，不是无训练；它执行 45 个复用的 SVD、4096 个右端求解、25 个 trial、零 backward。GD 执行 8 次 backward 和 200 个 trial。

该次 CPU 测量中，包含本臂拟合、搜索和最终训练重评的时间为直接臂 **0.197219 秒**、GD **1.299571 秒**；预算不同，不能将比值当作等算力或全模型训练加速。GD 的八次实际梯度计算合计约0.039127秒，200个试探点搜索约1.166435秒；该耗时比主要反映搜索和迭代预算，不能归因于 BP 本身。两个候选的262144个W元素和4096个b元素全部变化，不属于稀疏参数编辑。整个比较 runner（四方法、共同载入、开发评价和私有导出）约 **2.293692 秒**，加上已测特征构造和格式导出约 **3.862415 秒**，另有公共结果写入和后续完整模型回放。早先网络传输耗时没有记录，不填零。

开发集最强的是零输出。validation 和 test 各64例中，零输出对父模型、两个编辑臂和训练均值都逐例取得更低 MSE；因此不能把相对父点改善升级为语音语义能力。零输出 MSE 正是原目标的均方能量，train 平均能量分别为 validation/test 的约16.08/30.31倍，提示本固定样本间存在明显能量分布差异。直接臂末层改变量相对父头范数约63.86%，GD约4.30%；训练集更优也不能抹掉前述开发集比较。

两个选中 W/b 又分别装回全新私有完整 checkpoint。独立路径执行 48 个实际 batch、384 次样本前向；全部三个 split 的重建、逐例 MSE 和原 F/U 与候选缓存逐值一致，上游 H 逐位一致、其余42参数 SHA保持一致。直接重新调用原 NDU 的12次根求解也全部一致；原 CURRENT 前后 SHA不变。它们是可重放的研究候选，未部署为生产模型。

完整原始 trial、参数身份、失败与费用字段见 [WSP_SPEECH_RESULTS.v1.json](WSP_SPEECH_RESULTS.v1.json)；[运行回执](WSP_SPEECH_EXECUTION.json)、[静态独审](WSP_SPEECH_INDEPENDENT_REVIEW.zh.md)、[323 项结果重算](WSP_SPEECH_RESULT_REVIEW.json)及[结果解释](WSP_SPEECH_RESULTS.zh.md)区分各层证据。真实完整 checkpoint 的[独立绑定审查](WSP_SPEECH_BINDING_REVIEW.zh.md)、[回放收据](WSP_SPEECH_REPLAY_EXECUTION.json)、[44 件参数身份](WSP_SPEECH_PARAMETER_IDENTITY_AUDIT.json)与[冻结文件清单](WSP_SPEECH_REPLAY_FILES.json)分别保存。

另外推导了一个明确的实数特例：若固定有效特征可达盒内逐坐标最优 logits，逐列伪逆可以同时最小化每条语音的原 MSE，从而全局最大化原训练 F/U；带线性保留条件时使用标准正交的保护零空间。其范围、最小范数性质及有限精度限制见 [WSP_EXACT_SLAB_SOLUTION.zh.md](WSP_EXACT_SLAB_SOLUTION.zh.md)。该命题不改变已冻结 v1，也没有运行第三个拟合臂。

随后只解码冻结的 train_H，以精确整数提升和唯一预声明素数65521检查 X=[H,1] 的实数行秩。高斯与独立 Faddeev–LeVerrier 两法得到同一个非零64阶子式模值5249，确认存储 binary64 X 满行秩；其任意 mask 行子集均满行秩。因此上述命题无附加保护约束时的实数可达性已在本批数据上成立。本次没有读取 targets、拟合、评分或修改参数。[完整推导和结果](WSP_SPEECH_RANK.zh.md)、[原始结果](WSP_SPEECH_RANK_RESULT.json)、[执行收据](WSP_SPEECH_RANK_RECEIPT.json)

满行秩针对已存储数值，不证明舍入前理想网络特征满秩、FP64 求解稳定或留出有效。64×65 的 X 仅留下1维核；对全部64行，两个独立线性保留约束已使可行参数维数不足以任意实现64维响应。保护条件和参数预算仍必须单独验证。

## 6. Blocker 的实际状态

### 闭环增量：两 cell 完整反馈与单次 Colab 资格

此前外部 Q 的固定图资格不覆盖状态反馈。本次另建两个三态概率 cell、两个金融读出和十二个记忆坐标的最小闭环，所有 cell 使用同一旧状态同步推进。完整生成元、输入、初态、W/H 参数盒、40 个拒绝控制与独立 Fréchet 参考先在提交 047602e 中冻结；随后单次 Colab 资格实际得到 301 项、0 失败。全轨迹前向最大误差 3.61e-15，完整状态方向 1.19e-16，损失方向 5.99e-17。十件源码、六件输出及实际版本全部核对一致，runtime 已释放。[实际结果](CLOSED_LOOP_RESULTS.zh.md)[模型与协议](../../tools/hcsn/closed_loop_flow_20261230/README.md)、[执行计划](CLOSED_LOOP_EXECUTION_PLAN.v1.json)

全状态实数推导得到连续收缩率 1/8、理想离散因子 rho(h)=(1+exp(-h/4))/2，以及包含全部记忆和参数作用的方向界。固定常值或指定平滑输入下另给一阶状态冻结误差；离散 BP 与同一离散映射的 Fréchet 比较，不等于连续梯度误差已包住。[独立数学审查](CLOSED_LOOP_THEORY_REVIEW.zh.md)

还推导了这个特定三态生成元的二次多项式解析传播式与重根连续极限，为后续 HIA 实现提供对象；尚未实现或测速。[解析传播式](CLOSED_LOOP_ANALYTIC_PROPAGATOR.zh.md)。固定相对距离和归一化金融读出存在共同 C/P 尺度不变性，参数场反演须先处理这一不可辨识方向。[边界与参数可辨识性](BOUNDARY_IDENTIFIABILITY.zh.md)

本实例固定金融表，不含可训练移动边界，也不把确定性概率耦合解释为相互作用随机 cell 的精确边际。其弱耦合收缩域支持稳态和受迫响应，不证明强耦合多稳态或自发脉冲相变。本次使用 HeptaRuntime Colab CPU；完整反馈案例的跨 cell 影响为非零，零反馈控制中消失，时间细化观测阶为 1.036、1.018。费用及全部原始记录随实际结果发布。

### 非自治增量：时变输入的真实首达与更新

对确定日历漂移μ(t)，新稿先定义依赖出发与命中两个时刻的首达核f(s,t)，再建立保留不应期的更新式 J(t)=f(0,t)+∫₀ᵗ⁻ʳ J(s)f(s+r,t)ds。有限事件上界K=ceil(T/r)使更新算子R满足R^K=0；这与恒漂移的距离可加公式不同。活动位置/年龄分布与初始无事件cohort共同保持质量一，跨窗口不重新reset全部人口。[完整理论](NONAUTONOMOUS_RENEWAL.zh.md)

固定正x、σ、r时，确定μ∈L²[0,T]到期望计数为Fréchet C¹，DM[h]=E[N_T·∫(h/σ)dW^μ]，且|DM[h]|≤K||h||₂/(2σ)。期望事件测度在signed-measure总变差范数中也C¹，导数界K||h||₂/σ。证明给出Gaussian似然的二阶余项，不假定随机原子测度具有TV空间Bochner强可测性；这不是单路径硬触界的BP或已实现低方差梯度算法。

进一步，对k∈C¹、k(0)=0的因果滤波，μ_i=a_i+Σ_jW_ij(k_ij*Ξ_μj)定义了明确的确定人口模型。有限正不应期使短于min r_j的区间至多新增一个事件；局部增益可界为δ^(3/2) max_iΣ_j|W_ij|||k′_ij||∞/σ_j，因而任意有限权重可通过足够短的分段取得有限窗唯一解。a/W参数切向保留以前各段的全部作用。该结果不证明有限随机cell的精确边际闭合，稳定求解器与浮点误差仍需另验。[独立复核](NONAUTONOMOUS_RENEWAL_INDEPENDENT_REVIEW.zh.md)

新稿还给出一般时变反单调性失效的构造：较低漂移因更早触发不应期而错过后续输入，计数1反而小于较高漂移的2；共同保序平滑与足够小的正噪声保留这个严格期望不等式。这是存在性证明，没有数值选定σ，也不能把恒漂移的单调唯一反解推广为一般时变权重的闭式编辑。

仿射μ(t)=a+bt/T的数值接口已按预声明协议在Colab执行一次：779项全部通过，20案例、58拒绝与60次完整BP。Torch与独立离散切向的最大尺度差为1.11e−15；这不是真实连续误差。两族常漂移在N=256时M误差仍为约0.00151/0.00238，且32→64曾变大。非零b族仅作跨网格诊断。完整原结果无损压缩保存，另2570条标准库只读复核通过。[实测与费用](NONAUTONOMOUS_LINEAR_RESULTS.zh.md)、[只读复核](NONAUTONOMOUS_LINEAR_RESULT_REVIEW.zh.md)

零趋势处另推导了连续b切向：首达密度及第n次reset密度具有有限公式，M/F1切向为有限连续积分。日历时间必须包含全部不应期，且b=0的核虽为零，其b导数不能删去。[独立推导](NONAUTONOMOUS_ZERO_SLOPE_TANGENT.zh.md)目前属于新增数学参照，不计入上述已冻结779项的连续对照。

对零趋势处的连续b切向，[独立积分oracle](../../tools/hcsn/zero_slope_oracle_20261230/)已单次执行151项全部通过，818条保存值复核通过。Colab分配未确认（0 kernel提交），Kaggle无ready account；在先发布替代计划后，同一冻结包经HeptaRuntime于ROG CPU完成，原云状态没有被改写为已释放。24次SciPy/16次高精度积分，0旧图重跑/BP，最大数值交叉差7.03e−17。N256旧网格M_b误差约0.00151/0.00185，负漂移F1_b在32→64反增，完整保留。[实测与成本](ZERO_SLOPE_ORACLE_RESULTS.zh.md)、[只读复核](ZERO_SLOPE_ORACLE_RESULT_REVIEW.zh.md)、[原计划](ZERO_SLOPE_ORACLE_EXECUTION_PLAN.v1.json)、[替代计划](ZERO_SLOPE_ORACLE_EXECUTION_PLAN.rog.v1.json)分别记录。另有[累计导数闭式](NONAUTONOMOUS_CUMULATIVE_TANGENT.zh.md)，近零漂移存在相消，未据纸面闭式替换积分路线。

连续与离散误差另有两条独审证明。[显式O(h)界](NONAUTONOMOUS_LINEAR_ERROR_BOUND.zh.md)覆盖整个紧盒、全三角F/J及四参数切向，没有未知导数上确界，但其通用常数在N256仍可大于10^20；这是上界很松，不是实际误差大。[连续残差控制](NONAUTONOMOUS_RESIDUAL_CONTROL.zh.md)改用真实更新核的L1收缩与有限8次事件，使更新逆常数为8和7B0，并证明对齐阶梯重建的全时间更新残差等于矩阵残差。全三角首达残差仍需严格控制；旧矩阵摘要和有限采样不足以补齐这一条件。两份新证明都没有新增科学运行或宣称现有网格取得严格浮点精度。

### HIA 增量：一次实际原生功能资格

本轮公开Core v9/runtime支持整数和字节资源，尚无F64及renewal特殊函数合同；仓库已有Q24 affine native更新仍保留。新增一个16字节独占同步缓冲区原语，只有两个旧u64位型均匹配才写入两个新位型。一次冻结评估使用同一个产物作为两臂，每臂16例，合计32次native和32个VM观察；64组返回码、全范围长度与SHA一致，22次原生拒绝保持完整范围摘要不变。工具返回的是全范围摘要，未返回调用后raw buffer。

新一轮逐字节静态核对发现旧HIA冻结说明的外部返回原型写成u32，实际wrapper返回的是高32位错误加低32位Core结果的u64字。已发布独立[ABI勘误](HIA_RETURN_WORD_ABI_CORRECTION.zh.md)，原冻结包与旧执行结果保持原字节。新绑定保留完整返回字，长度33的wrapper拒绝控制列入单独新资格；旧工作负载没有执行该控制。

已取回并核对13720字节Linux x86-64 ELF；直接后端无C/Rust/LLVM codegen，使用GNU ld链接。两臂同产物得到unchanged，不是速度或优化收益对比。原生内层16次调用合计81801/81928ns含ctypes FFI；外层成本另计且不完整。当前借用profile没有独立普遍native精化，原语也没有并发CAS、崩溃事务或实际checkpoint激活保证。[HIA_OPERATOR_INTEGRATION.zh.md](HIA_OPERATOR_INTEGRATION.zh.md)、[唯一公开清单](hia_pair_edit_v1/MANIFEST.json)

| 工作 | 本轮状态 | 下一项可检查的完成标准 |
|---|---|---|
| 股权非局部等价式和数值接缝 | 已实现并复核 | 全域稳定误差与原生实现另计；不因部分更快替换所有路径 |
| 正谱 Q4 的有限预算验收 | 已实现，三档全时间界通过 | 高精度全时间验收成本、前向舍入、学习后状态迁移 |
| 有限仿射时间输入的传播误差 | 已推导、实现并跨环境复核 | 真实输入到 Q 的误差、非仿射驱动、移动边界和空间极限 |
| 区间初态与固定 Plan 跨段续算 | 已实现，本地与 Colab 各 94 项及独立控制通过 | 一般闭环反馈、相关性保留、更大预算及原生部署 |
| 统一 HCSN 网络合同 | 一般合同完成独审；两个概率 cell 与全部记忆反馈的具体实例 Colab 301 项通过 | 可训练移动边界、强耦合相变、连续空间极限与随机 cell 相关性 |
| 固定外部计划的方向梯度 | 实数敏感度误差已推导，本地与Colab各133项通过；Torch v2固定图676项通过 | 浮点梯度包络、任意状态续接、闭环反馈、移动边界与退化根 |
| 真实解码器凸编辑域 | 同代 H/Z、真实 ridge/GD 拟合、原 NDU 重评与完整模型回放已完成 | 严格浮点目标界、简单基线之外的质量、独立确认数据 |
| 权重编程替代 BP 的普遍优势 | 固定末层无 BP 拟合已实测；零输出仍赢开发集 | 新独立任务中同信息、同支持、同目标的质量与完整费用优势 |
| Cell/全模态基础模型优势 | 未闭合 | 学到的表示、真实任务、强基线、独立留出和扩展规律 |
| HIA 全链执行 | 固定NDU门已有条件性模型精化；本轮两字编辑核32次原生功能观察通过，仍无原生全网络资格 | F64/特殊函数合同、普遍机器精化、完整tensor与激活、真实设备收益 |
| GitHub main 集成 | 由必需检查决定 | CI required 与 Architecture required 成功后实际合并 |

最有信息量的后续实验应使用完整连续输入轨迹划分留出，比较粗冻结/有界传播是否改变动作与收益；内容任务先固定强简单条件均值，让 HX/theta 学动态残差，并用无状态、打乱状态、相同特征 GD 和学习表示的强基线做对照。当前 Alice/Oz 已反复查看，应采用新的冻结留出。

## 7. 重放与文件身份

两 cell 的实际301项结果已完成[独立只读重算](CLOSED_LOOP_RESULT_REVIEW.zh.md)，保存的轨迹、切向、通量与汇总逐项一致。另从增广冻结插值独立推导完整切向的有限时间一阶误差界，保留全部记忆及基状态变化的混合导数项；没有对状态误差界直接求导，也没有把该新解析界加入旧301项的数值计数。[新切向界](CLOSED_LOOP_TANGENT_ERROR.zh.md)

进一步建立常参数 Brownian 首达、固定 reset 和确定不应期的更新成分。第 n 次事件的概率为 F(nx,T−(n−1)r)，有限观察窗下给出精确有限和与光滑期望读出；静态边界通过 log(Vreset/B) 保留六参数链。期望计数对独立漂移严格单调，可以先做标量反解，再在冻结特征可达与保护约束成立时编程权重。当前数值原型只做四个已知漂移的合成反演控制，所有前向费用计数。其568项协议先在提交4f3ffc2c冻结，再单次Colab执行得到568项、0失败、33拒绝控制全部符合预期。前向最大尺度差3.38e−16，五坐标导数最大尺度差3.21e−11，均低于原2e−10门；最大导数差是低噪声案例的σ方向绝对差，并非统一相对精度。四次反演合计228次前向、零BP，资格中的69次BP另计。9件输入、6件输出与实际环境全部核对，runtime已释放。[实际结果](RENEWAL_RESULTS.zh.md)、[执行计划](RENEWAL_EXECUTION_PLAN.v1.json)、[静态审查](RENEWAL_SOURCE_REVIEW.zh.md)分别固定数学、数值和费用范围。

续发结果另完成[698条只读审计断言](RENEWAL_RESULT_REVIEW.zh.md)，没有再运行科学模块。原568项、9件输入、6件输出和全部调用计数一致；保留低噪声σ导数的约1.33e−8相对差、极小尾下溢，以及零漂移反演窄区间不包含生成参数0的事实。它仍是有完整前向成本的浮点反演提案。

专项[工作流](../../.github/workflows/hcsn-torch-fixed-flow.yml)已接入固定图676项、闭环301项、续发568项与非自治779项，并在资格前记录环境、在结果中核对实际加载版本。保留此前12项[静态审查](CI_FEEDBACK_RENEWAL_REVIEW.json)，本次新增19项[静态审查](CI_NONAUTONOMOUS_REVIEW.json)通过；实际CI是独立Python3.12/Torch2.9.1CPU环境，其数值结果必须等待GitHub执行，不能从Colab通过推出。

这条更新模型与前面的三态指数恢复闭环各自有明确状态；完整更新流从零先上升，不能直接当作全时间正衰减谱混合。theta 的半阶关联由临界长期尾另行证明，任意移动边界和跨 cell 未重置记忆需保留增强状态。[完整推导](RENEWAL_FREE_BOUNDARY.zh.md)

从同时包含三个模块的仓库 ref 执行：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m tools.hcsn.resolvent_flow_20261230.verify --output /tmp/hcsn-resolvent-new.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m tools.hcsn.theta_variable_projection_20261230.qualify --output /tmp/hcsn-theta-new
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m tools.hcsn.time_ordered_flow_20261230.qualify --output /tmp/hcsn-flow-new.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m tools.hcsn.time_ordered_flow_20261230.independent_review --output /tmp/hcsn-independent-new.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m tools.hcsn.time_ordered_flow_20261230.qualify_sequence --output /tmp/hcsn-sequence-new.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m tools.hcsn.time_ordered_flow_20261230.qualify_sensitivity --output /tmp/hcsn-sensitivity-new.json
```

固定图autograd使用单独的CPU环境，版本与执行命令见[v2模块README](../../tools/hcsn/torch_fixed_flow_v2_20261230/README.md)：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -B -m tools.hcsn.torch_fixed_flow_v2_20261230.qualify --output /tmp/hcsn-torch-v2-new.json
```

使用尚不存在的输出位置。三模块依赖 NumPy、SciPy、mpmath，无需 PyTorch；环境差异记录在各结果中。专项工作流固定 Python 和依赖版本，保存候选 SHA、结果和失败输出。它提供额外数值检查，不替代仓库现有两个必需门。

本报告只计实际完成的研究、源码和运行，不将检查数、参数规模或数分钟计算兑换成已完成的 20 小时研究或全项目闭合。

## 严格连续响应、实际 Q32 写入与 NDU 推导

[漂移权重程序](../../tools/hcsn/drift_weight_program_20261230/README.md) 在提交 `6621ea7` 冻结后单次 Colab 执行：**316/316 检查通过，6 个提案接受、2 个盒越界拒绝，25 次 HIA 调用完成，6 个写入全部恢复完整原字节**。两个基点的连续累计导数由 Q192 向外有理区间计算，实际 Q32 增量的响应界约为目标幅度的 2.24%–6.88%；新非零 b 点没有重跑前向。12 件输入、6 件输出和9个传输块全部核对，runtime 已释放。详情见 [结果与费用](DRIFT_WEIGHT_PROGRAM_RESULTS.zh.md)、[完整原始结果](cloud/colab_drift_weight/drift_weight.json) 及 [源码独审](DRIFT_WEIGHT_PROGRAM_SOURCE_REVIEW.zh.md)、[资格独审](DRIFT_WEIGHT_PROGRAM_QUALIFICATION_REVIEW.zh.md)。

新长度33控制实际返回 `0x100000000` 且33字节完全不变，确认 [ABI 勘误](HIA_RETURN_WORD_ABI_CORRECTION.zh.md)：外部 wrapper 返回 u64，高32位错误不能被旧u32原型截掉。此次合成记录不涉及真实 checkpoint；它不改变旧32次native/32次VM实验的冻结字节和历史计数。

[原 NDU 的连续漂移编辑](NDU_CONTINUOUS_DRIFT_EDIT.zh.md) 已完成独立数学审查：在固定有界同一 payoff 下，对均值、方差惩罚和隐式效用给出全局一阶/二阶界、最小能量线性响应与真实有限增益门。计数收益可以接现有累计 F/Fa/Fb，但本次316项资格没有执行NDU编辑，也没有把原speech/image收益识别为该固定漂移模型。

新增 [专项 CI](../../.github/workflows/hcsn-drift-weight-program.yml) 固定源码和环境并保留失败；静审通过不等同远端 required checks 成功，实际合并状态以 GitHub 为准。

## 盒内权重编辑与合成 NDU 正增益的后续闭合

新 [盒约束 count/NDU 程序](../../tools/hcsn/boxed_ndu_weight_program_20261230/README.md) 在提交 `e8d4a0ac` 发布冻结源后单次 Colab 执行：**351/351 检查通过，原八个 count 目标及四个合成 NDU 目标全部接受，四个零修改控制与十二个非法输入控制符合预期。49 次原生调用完成，十二次候选写入全部恢复原字节。**原六个成功 count 编辑的参数位型和精确响应界保持一致；原两个越界方向现由完整参数盒内的最小能量解处理，旧拒绝结果仍保留。[完整结果与成本](BOXED_NDU_WEIGHT_PROGRAM_RESULTS.zh.md)

NDU 明确采用测试收益 Y=N_T/8，包含均值、方差和隐式效用的完整导数与曲率。四个真实有限效用增益下界为约 0.00095276、0.00229619、0.00093393、0.00217850；它们来自实际 Q32 参数和严格区间，不是编辑点前向测量，也不是原语音／图像任务质量。新增工作复用了旧事件区间，未重跑 oracle、求积、新非零 b 前向或 BP/GD。资格墙钟约0.1657秒、CPU约0.1511秒，不包含此前基点求解、调度与传输成本。

12件源码、6件输出和13个分块均核对身份，本请求runtime已确认释放。完整原始结果548116字节超过原单件阈值，采用40981字节[无损gzip](cloud/colab_boxed_ndu/boxed_ndu_weight.json.gz)发布，解压逐字节一致，原大小/身份及存储偏差见[记录](cloud/colab_boxed_ndu/VALIDATION.json)。源码、协议和数值门槛未在执行后修改。

新 [有限输入定理](NDU_FINITE_INPUT_DRIFT_EDIT.zh.md) 与 [联合参数场定理](NDU_JOINT_PARAMETER_FIELD_EDIT.zh.md) 已完成独立数学审查。后者在共同联合路径 law 中保留随机二次变差与细胞间相关性，不把各 cell 的独立边际当作完整网络。它给出固定有界 payoff 的有限 NDU 响应界，但尚未提供一般联合期望／有效梯度计算器或原任务训练优势。

[盒约束专项 CI](../../.github/workflows/hcsn-boxed-ndu-program.yml) 固定协议及11个依赖，按观察到的接受数核查291+5A项及1+4A次原生调用。独立静审记录不替代GitHub托管执行和仓库原有必需检查。

后续[保存值独立复核](BOXED_NDU_SAVED_RESULT_REVIEW.zh.md)完成598项、0失败、0异常；没有重跑模型、原生库或资格。它保留原始大小偏差并明确 `fully_conformant=false`，数值与功能证据通过不被扩写为整个原协议完全符合。

## 相关网络的统计验证、theta 换钟与完整费用

以下三项新增推导均完成独立数学审阅；没有新增采样、科学资格或真实 checkpoint 修改。

| 新推导 | 已证明内容 | 明确保留的实现条件 |
|---|---|---|
| [联合路径有限样本增益](NDU_JOINT_FINITE_SAMPLE_GAIN.zh.md)／[独审](NDU_JOINT_FINITE_SAMPLE_GAIN_REVIEW.zh.md) | 随机二次变差下的似然二阶矩、完整双副本方差、有限候选共同失败预算、正负方差变化的风险包络及新批次序贯增益 | 真实联合路径采样、似然数值包含、模拟 law 自身的偏差与方差界、候选预冻结 |
| [theta 时钟与参数场](THETA_CLOCK_PARAMETER_FIELD_EDIT.zh.md)／[独审](THETA_CLOCK_PARAMETER_FIELD_EDIT_REVIEW.zh.md) | 同一正有界因果钟下的漂移/扩散、完整 score/Gram 换元；固定物理窗和固定操作窗各自的 NDU 界 | 保留物理钟与所需历史；停止 payoff 和导数须对同一停止历史可测；没有异步多 cell clock 实现 |
| [编辑与验证费用](NDU_EDIT_VALIDATION_COST.zh.md)／[独审](NDU_EDIT_VALIDATION_COST_REVIEW.md) | 确定费用的精确平移、费用上界的保守门、正负效用界、拒绝/回滚累计费用与随机费用协方差 | 收益单位转换和实际计量、未来随机成本的联合 payoff；不把模型收益当作净收益 |

统计方法使用精确路径似然 L=exp(Z−Q/2)。逐路径能量上界 Q≤e 给 E[L²]≤exp(e)，无需声称给定Q后score为Gaussian。完整网络独立双副本的方差控制包含exp(2e)；有限输入时应使用各条件指数上界的加权和，不能用平均能量的指数代替。大幅编辑可能带来高昂验证成本，新定理没有宣布无BP带来普遍训练优势。序贯概率结论也不等于选择后的条件置信度或全局最优。

换钟 A_t=∫a ds、C=A逆时，保留物理钟后生成元按L/a变化、扩散按Σ/√a变化。同一物理窗口的score和白化Gram保持一致；固定操作窗口则对应有界物理停止时间，必须重新使用覆盖该窗口的能量上界。物理不应期通过age'=1/a推进，操作等待通常随机。时钟本身若随权重显式改变，固定操作窗口的扩散二次变差也可能改变，不能直接沿用纯漂移的换测度编辑。

完整费用的正净增益充分条件是模型F增益下界G大于费用上界。参数回滚不返还已经支付的构造、验证和传输费用；未来路径随机费用还改变方差与协方差。本轮四个合成NDU正增益没有包含一套已校准的收益单位费用转换，因此不被改写为全流程净训练优势。
