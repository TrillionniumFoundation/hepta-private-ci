# Hepta 全模态生成与动态 NDU 输出组合：仓库审计

日期：2026-12-08。主分支基线：`494689d10dde0883f9140b9ed6c42f1c97833fac`；
tree：`33e293f02f9cceb339ffeb8aea77832d1cd924f5`。

## 1. 判断与任务边界

用户提出的方向在数学和实现上可行：把多模态输入编码为条件上下文和
生成过程初态，再对共享 Hepta 状态、各模态生成状态、偏好、剩余资源、
交付承诺和停止决策做递归随机控制。它需要一个真正的联合生成模型、
明确的 NDU profile 和可检验的外部任务效用。金融 Merton 模型的闭式
持仓比例只适用于特殊结构，不能直接当作所有生成过程的最优配比。

仓库已经超过纯概念阶段，存在真实四模态生成、训练、动态策略、原生
owner 与实际成本记录。另一方面，已有完整实验不支持把当前动态策略
宣称为胜过强固定调度，原 temporal 训练存在一个已定位的数值失败；
本轮修复的新独立 cohort 已通过完整资格并进入正式训练。
本轮工作的重点是恢复实际进度、修复具体阻塞、推进正确的数学接口，
而不是重复已经做过的 toy Bellman 表或只安排定时续研。

本次没有创建小时级自动任务，也没有把一个长时间计算进程称为持续
研究。各项执行的真实耗时、来源、失败和未证明的结论分别记录。

## 2. 审计覆盖与真实主分支状态

全量目录和字节核对覆盖当前基线的 11,575 个 tracked blobs，合计
122,456,598 字节；本地字节对应的 Git blob 全部一致。398 个 Python
文件均可由 Python 3.12.16 解析。全仓含 6,567 个 Rust 文件，调用边界
验证器实际扫描其中 6,411 个并通过既有闭集规则。远端共枚举 7,468 个
分支，用名称、研究报告和实际执行目录定位本课题的关键研究线。

这不是对全部 7,468 分支逐行审计的声称，也不把路径/语法检查等同于
11,575 个文件的完整语义证明。40 个模块的身份、source binding、
implementation map 和 readiness 轴均已覆盖；NDU、Neuron、学习、
生成、控制、真实 caller、执行与留存路径进行了针对本目标的深入审查。

本轮实际执行的仓库检查：

| 检查 | 结果 | 能证明的范围 |
| --- | --- | --- |
| development docs verifier | 通过 | 40 模块、205 contracts、67 数据域、91 work packages 等文档约束 |
| algorithm docs verifier | 通过 | 6 份算法规范和论文/source lock 约束 |
| implementation maps verifier | 通过 | 40 个 source 导航映射及其身份规则 |
| readiness verifier | 通过 | 7 lanes、3 tracks、31 protocols 等预编码登记约束 |
| NDU legacy caller policy | 通过 | 未引入被禁止的旧 evaluator 调用 |
| caller closed-set verifier | 通过 | 既有 Rust 调用边界的静态闭集检查 |
| 5 组相关 Python 语义测试 | 37/37 通过 | 文档、状态、调用边界、verification profile 的行为 |
| 全 tracked Python AST | 398/398 通过 | 语法可解析，不是依赖或执行资格 |

首次 Python 语义测试调用缺少该组测试要求的 `PYTHONPATH=scripts`，
产生一个 import error；保留原日志，按仓内 import 布局执行后 37 项通过。
当前本地环境没有 Rust toolchain；本轮没有冒充重跑全部 Rust suite。

### 主分支现有 CI 不能被报成全绿

按同一主分支 SHA 取回 127 个 GitHub check records：57 success、
28 failure、32 skipped、10 cancelled。check 数不是独立 bug 数。
[blocking-ci](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/47012369188)
和 [postmerge-ci](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/47012368659)
均为 failure。已实际阅读的日志包含：

- Bazel 远端执行镜像拉取返回 HTTP 401；这是执行基础设施障碍，不能
  据此推断 NDU 数学或模型错误。
- Linux remote shard 1 记录 5,113 tests、5,085 passed、28 failed，涉及
  code-mode、MCP、hooks、queue 等集成路径。
- Windows shard 1 记录 4,840 tests、4,839 passed、1 timed out；还有
  进程留存提示。ARM archive job 收到 runner shutdown signal。

这些故障需要各自的源码或执行环境修复和精确版本复验。本轮研究分支
不通过改 CI 规则、关闭测试或放宽认证来掩盖它们。

## 3. 现有能力与缺口必须按版本分开

| 研究/实现 | 已有证据 | 实际边界 |
| --- | --- | --- |
| main `hepta-ndu` | deterministic evaluator、偏好求解、递归效用、条件 covariance/Z regression primitives、真实只读 caller | 不是已训练且生产激活的一般 FBSDE solver |
| main `modality_portfolio` | supplied action values、预算、refinement/emit handshake、真实执行 acknowledgment | 它自己不求 Bellman、不执行神经核 |
| main stem/shared encoder | 已编码特征的 Q24 projector、mask、一次共享调用和多 cell 复用 | 不等于已训练的原始文本/声音/图像/视频 encoder |
| main PenDigits HCSN | 24-cell、8-step、raw coordinates 至 logits、实际 loader/terminal runtime | 有限数字识别任务，不能迁移成大模型质量证明 |
| joint generation v2 | 真实 encoder/core/decoder、actor/critic、四文件输出、cost ledger、原生 owner 调用 | 大部分整体机制/成本/observer gate 没有通过 |
| generation v4 | 持久 Hepta 状态、实际 codecs、有限 entropic planner、独立训练目标、Python/native parity | 单粒子 native profile 的风险参数不起作用；有限 lookahead、合成 critic、STOP 仍有限 |
| sampled joint/kernel line | 真正 first-hit/reset 抽样，离散事件 score、survivor transport、post-codec LR/CV | interval-end reset 约定，不是自动满足连续时间 semigroup 的过程 |
| 26+2 population line | full-law finite-volume dynamics、8-cell BPTT、原生 FP32 核和有限 closed-loop bounds | 与四状态 mean/sample 核不是同一种模型；有限误差界不是开放任务收益 |
| frozen-feature head/WSP line | exact moment aggregation、signed cold load、受限 affine edit | 不求解一般非线性 encoder/core/decoder 的全局训练 |

仓内 `STATUS` 的 `D0/N0`、work package 的 `planned`、文档 `closed`、
`candidate_implemented`、生产 caller 和 activation 是不同轴。
[utility.ndu 状态说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/docs/modules/utility.ndu/STATUS.md)
明确禁止把其中一个轴替代另一个。既不能说“没有源码”，也不能说
“文档 closed 所以模型、学习和生产全部完成”。

## 4. 恢复到的完整科学结果

### 4.1 旧 joint v2 研究已经做过大量真实执行

[PR #4225](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/4225)
及其 [7db3b834 报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7db3b8347080326ded0cba037fc770df76c94a6a/experiments/multimodal_output_portfolio/joint_hepta_20261029/evidence/v2/RESULTS.md)
保留 19,688 条实际注册轨迹、78,752 个交付文件。机制 acceptance 仅
2/8 endpoints 通过；student serving-cost 的优势区间跨零；risk actor
反馈响应 1/32，student 为 21/32。observer 的既定 60% 门槛未通过。
这些是历史执行结果，本轮审计没有把它们冒充新实验。

所以“再做一次有 actor、有媒体文件、有成本账本的原型”已经不构成
足够的新增推进。后续应解决正确的 conditional continuation、实际
控制收益、完整数值定义域和真实观察者，而不是只增加文件数。

### 4.2 最新 media-CV 的 README 落后于真实执行

`research/ndu-media-cv-20261207-456586` 的代码报告仍写部分正式执行
进行中，但原 owner 目录已经保存完整结果。绑定 source manifest
`d78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09`，
protocol `5aa0b2973f22db715c646c8c86bd1017fa6c8ff6f9d8fc4e34a12d32bb8914e4`。

恢复的 registry 含 44 个模型；SELECTION 34,496 requests，TEST 56,320
requests，均保留全量、零过滤、零返回失败。已有独立留存验证记录读取
32/32 TEST archives，核对 225,280 个实际媒体 hash、47,323 core traces，
归档合计 1,235,687,252 字节。本轮取回和检查了科学与留存 receipt，
没有把“取回 receipt”说成重新生成或重新本地下载全部 1.2 GB 数据。

完整比较给出比“资格通过”更严格的结论：

- 新 8 个 CV 动态策略相对各自 SELECTION 选出的固定策略，8/8 点估计
  为负；6/8 nominal 95% source-bootstrap 区间完全低于零。
- 4 个 Hepta 新模型相对 text-RB 训练对照有小幅正区间；但相对
  joint-score 对照，仅 1/8 主指标区间完全为正。
- 相对 anchor-only，3/8 正、4/8 负、1/8 跨零；所有 replicate 02
  的该项差异都为负。

例如 Hepta seed17 的两个 training replicate，dynamic minus selected
fixed 的 service-return CE 差分别约为 -0.0043248 和 -0.0142943；
后者区间为 `[-0.0213356,-0.0070418]`。
这些是条件于既有 source/training replicates 的 nominal 区间，不是
多重比较后的普适结论，也不是对所有 retraining randomness 的保证。

该研究目标是 terminal gamma-2 population CE 加 0.05 supervised anchor，
critic 在本轮冻结；它不是已训练的一般非熵递归 NDU。dynamic 输给强
fixed 的结果说明目前策略仍未闭合，不能由小幅估计器改善掩盖。

### 4.3 Temporal 原试验不是尚未启动，而是 23/24 成功

冻结源来自
[`7047a01f`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7047a01fba128d9ce5b5b3002ea5a397629217e5/experiments/multimodal_output_portfolio/temporal_fitting_20261208)。
source manifest `584493e73331fd028c8a2568abacf56116d66be0b7c68d02f372cb8aae3b6145`；
protocol `9774fdd75a5a1df8a15e49408fe72119c4b66e3283ee54c0cf4fcf0b7fa7e7a5`。

本轮独立复跑 52 项 Torch tests，全部通过，0 skipped，实际 88 个媒体
文件。另恢复到同源原 Colab 成功 receipt；旧实例已经消失，完整 90 MB
归档部分分片缺少缓存。此留存问题保留，不能用 archive hash 替代实际
可取回文件。进一步追溯又找到原 ROG 的完整 5-part qualification 和
全部 40 个 TRAIN chunks 的独立 archive readback。

精确结果为：39 chunks 成功、1 失败；936/960 optimizer updates 完成，
23/24 endpoints 完成。唯一失败为 `hepta-17-32--r2026120801--h3-u24`，
chunk027、update0、case10（source3/subset9）。第三 transition 的一个
node 命中概率 `1.4826076502506268e-17`，float64 survival 舍入为 1，
原 `_terms` 的严格数值内部域检查拒绝了它。

失败前缀、原 exception 和只读诊断均保留；诊断没有做 backward 或
optimizer step。原失败不是正常 continuation 点，不能只重跑这一组后
混入 23 个旧 endpoint 冒充同一完整试验。原 TEST 在完整 registry 之前
被挡住，这是需要保留的正确行为。

39 个成功 chunks 的实际 wall 合计约 1,195.608 秒、CPU 约 1,179.102 秒；
单 chunk 约 26.55–39.64 秒。这些是计算时间，不能把它等同于连续进行
证明、推导、实现、实验和结果分析的研究工作时间。

本轮已把窄域 log-mass 修复按独立新身份整合并冻结到
[`c95cb744`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c95cb7449645d7e4f66545acc7bb8d7d7deccd7c/experiments/multimodal_output_portfolio/temporal_logmass_20261208)。
执行 source manifest 为
`88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433`，
canonical protocol 为
`2fc732f3f0f2fe08a10a7a1aa7ca325eb0c5172d877a3f84adcc3f3d812a5468`。
全部 79 个 candidate 文件在发布后逐一核对 Git blob；原研究目录未改。
分两个可审查阶段导入 283 行原已资格数值核和 602 行完整模型集成改动。

三个 Kaggle 账户的实际环境探针均完成并读回，18 字段数值环境完全一致。
新版本须通过全部 56 项组件检查和四个祖先的完整资格，再执行独立的
24 runs、960 updates；全部 28 个模型通过 registry 后才允许 224 个
TEST shards。云端 submitted、provider running、科学进程成功与完整
归档验收分别记录，不能互相替代。最终实际结果另行绑定；这份源封存
本身没有证明新训练完成。

### 4.4 修复后的实际资格与独立新 cohort

原 Kaggle v2 的祖先 A0 已成功且完整保全：1,141 个文件、89,140,485
索引字节，完整归档 56,630,541 字节。原失败 TRAIN case 的完整图回归
覆盖了那个稀有 log-complement 坐标，全部梯度有限且原参数未改变。
原始三份 receipt 已发布于
[`1e0b24be`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1e0b24bed2e139ee580afc958fcab7a0fb6b6071/experiments/multimodal_output_portfolio/temporal_logmass_20261208/evidence/ancestor-0)。
另外三份原请求仍 UNKNOWN；原键恢复得到的 403 不构成不存在的证明。
A3 的成功科学回执已追回，但完整归档的网络恢复仍单独推进，没有用
成功回执替代完整文件验收，也没有据此重发科学任务。

为继续闭合训练链，另冻结了 **ai395 v3 全新 cohort**：
[`a1f561a8`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a1f561a86bf3aa441070f8d6f541e152f9f77659/experiments/multimodal_output_portfolio/temporal_ai395_20261208)。
它只修订 runtime profile、明确 operational grouping 并加强对 parent
source 的继承约束：原 v2 的 66 份 source 中 64 份逐字节不变，仅两份
计划/契约文件有明确的非数值修改；模型、数值核、数据、种子、目标、
optimizer 和完整 24-run 人口均保持。新 archive、68-member source
manifest 和精确 18 字段环境在执行前已经封存并独立复核。

该 v3 已实际完成 56/56 组件检查、零失败/跳过、四祖先完整资格和
collector；合计 2,072 个实际媒体文件。四祖先的完整失败 case 回归
均通过，hepta17 实际包含一个 rare-log-complement 坐标。新
`QUALIFIED.json` 原件的 SHA-256 为
`5f2ac1292e9b466b13d19748b071819de411aafb4534d23f09348120fa4dfd69`。
所有归档均已逐文件核对精确集合、长度和 hash。正式 24-run、40-chunk
TRAIN 已开始；最终完成、28-model registry、224 TEST shards 和分析
须分别由后续原件证明。本次资格不拼接旧 23 个终点或 Kaggle 资格部件。

## 5. 正确的模型应该是什么

输入 `x` 含可用模态、缺失 mask、时间戳和固定任务 `J`。encoder 输出
条件上下文 `c=E_phi(x,J)`；初始噪声按已声明联合分布采样。完整状态至少为

\[
S_t=(c,h_t,P_t,X_t^{text},X_t^{audio},X_t^{image},X_t^{video},
B_t,\text{clock},\text{prefix},\text{obligations},\text{belief}).
\]

其中 `P` 保留仓内 NDU 的内生偏好含义，`h` 是共享神经动态状态，
`X` 是生成状态；不能把 forward preference 偷换成仅有 output latent。
在没有初始或后续随机创新时，确定性 encoder 和确定性 flow 对固定
输入只给出一个输出；非退化条件生成需要声明其随机来源。
controller 的实际信息过滤必须明确，不能一边让它
知道完整未来 seed，一边再把同一未来随机数当未知 martingale innovation。

控制可以包括共享/分支推进、drift guidance、支持的 jump/token kernel、
观察/验证、交付和 STOP。它控制模型内部的生成过程与资源，不是把
四个外部语言模型的回答做加权平均。输出是带语义与同步关系的 tuple
或 stream，任务效用必须能评价这些关系。

一般模型可写为
\[
dS_t=b_\theta(t,S_t,u_t)dt+\Sigma_\theta(t,S_t,u_t)dW_t+\text{jumps/resets},
\]
\[
dU_t=-f_J(t,S_t,u_t,U_t,Z_t,K_t)dt+Z_t^\top dW_t+\int K_t\,\widetilde N,
\quad U_\tau=G_J(S_\tau,Y_\tau).
\]

在 Markov 充分性、可积性、适用比较定理等条件下，continuation HJB 为
\[
0=V_t+\sup_{u\in\mathcal A(S)}\{\mathcal L^uV+
f_J(t,S,u,V,(\Sigma^u)^\top\nabla V,K^u)\}.
\]
带 STOP 时是 `max{G_J-V, continuation_expression}=0`。
这是给定 dynamics/profile 的最优控制方程，不是神经参数训练的全局
最优性证明。对于当前 interval-end sampled kernel，先做离散或
semi-Markov Bellman 更贴合实际，不能跳过连续极限证明直接套 HJB。

## 6. 本轮新增的数学与真实核证据

### 时钟和组合权重

`ds_m=a_m dt` 对应 `sqrt(a_m)` 噪声缩放。只有完整扩展状态的 drift、
covariance、jump 和整个 recursive driver 对 allocation 仿射时，
simplex 上才存在极点最优；共享物理时间噪声或偏好—输出相关性可以
形成内点最优。详见本目录参考脚本和结果。

本轮解析/网格/Monte Carlo/独立优化器检查包括：错误缩放的效用损失
0.105；明确共享噪声模型的内点优势 0.2772001873；真实二次 Hamiltonian
的 28 个独立优化器对照；忽略交叉 covariance 的损失 0.0596511222。
这些是指定模型的数学结果，不是多模态质量提升。

### 真实 sampled Hepta 不是独立四时钟

现有五种 content action 都推进同一个共享 core，内部 dt 固定为 0.5；
action embedding 改变驱动，选中 slot 以固定系数 0.25 更新。所有
decoder 还读取 shared，因此未选 slot 的输出也可能变化。这样的
离散 action kernel 有效，但不能描述成四个独立时间份额。

仅修改 core 的 dt 会使 `dt=0` 时 shared/slot 仍变化。在真实祖先
hepta17 的一个资格状态上，该 naive probe 的 shared L2 差约 2.84065、
text raw output 最大差约 0.79253。本轮独立 duration-scaled candidate
在 4 个真实祖先、2 个 prefixes、5 条 routes 上得到 40 项 dt=0 恒等
且 RNG 不动，以及 40 项 dt=0.5 原生逐字节等价。

但这仍不闭合连续时间：正 dt 逼近 0 时，`previous_event` 的逐区间
布尔记忆可立即清除，完整 core state 仍有有限跳变；interval-end reset
也不等于 first-hit 后剩余时间继续演化。candidate 是有限 semi-Markov
研究接口，需要独立 profile 和重新训练，不能继承旧质量结果。

### harmonic continuation 的新接口

`HARMONIC_STABILITY.zh-CN.md` 给出精确可达的更紧绝对/TV 界和正值
log 坐标的非扩张。真正应训练 `E[1/V_next|state,action]`；回归
`log(1/V_next)` 再指数化会偷换成不同聚合器。

在真实 scalar first-passage kernel 上，本轮还做了 6 参数的独立积分
梯度对照。一个 threshold 参数仅保留 pathwise 项时约为 +0.05068，
保留 score+pathwise 时约为 -0.009703（抽样标准误约 0.000638），
独立积分对照约 -0.009177。反号说明离散命中项不能省略。
这是局部 kernel/固定正值 critic 的资格，不是 full codec、actor 和
整棵递归图已经取得无偏梯度或收益保证。

原 sampled 实现已经包含 global-H score；上述反号来自专门去掉该项
的消融对照，不是发现旧实现漏项。它约束后续 harmonic 扩展应保留的
梯度结构，不能被改写成一次不存在的旧代码修复。

`HARMONIC_JUMPS.zh-CN.md` 进一步给出有限强度 jump 下的正确 profile：
除了 Brownian 项 `-||Z||²/U`，还需要 `-int K²/(U+K) nu`，其中 K 是
完整效用值跳幅。固定政策、正值有界终值、非负有界 running utility
与折扣下，倒数变换给出有界 Lipschitz BSDE 构造及显式正下界。
这是对既有 Brownian 正值结果的有限强度 Poisson 扩展；first-passage
边界 reset 和可能使效用变负的实际费用需要各自的可行域处理。

### 完整固定终端 harmonic 生成图已通过实际资格

[完整结果和原件](../../experiments/multimodal_output_portfolio/harmonic_root_qualification_20261208/RESULTS.zh-CN.md)
记录了 ai395 独立五任务实际通过：32 个 D 样本、96 个独立归一化
样本、8 个目标重放，共 136 粒子、272 core transitions、544 个真实
媒体文件。全部 1,702 个原件的精确集合/长度/hash 已验证，全部 382
科学 JSON 原件已回传。完整 63×17 文字 law、实际 quantization-cell
score/CV、全图 mixed-law 梯度、20 项 packet 负向准入与独立 K=12
归一化都在同一冻结身份下执行。

这是固定正终值 `G=1+k` 的一阶接口资格，没有 optimizer/正式 TEST，
没有 learned critic/actor 或动态收益结论。有限 K 对应明确的 primitive
及理想系数尾界，不是一般递归 CE 或 binary64 完全无偏的证明。

## 7. 训练与推理的实现次序

训练首先保留正确的条件联合分布监督，使用真实可观察输出的 proper
score/likelihood；然后拟合特定 profile 的 conditional continuation，
把 critic 的校准、支持和版本与 actor/generator 更新分开。对全图取得
经过验证的 pathwise、score 或 adjoint 梯度，离散 hit/reset、tokens、
codec、policy 以及随机 duration 的相关项必须按所选 profile 推导。

推理固定本次选择的参数与目标，encoder 初始化后，每次从完整可见
state 形成合法动作集，比较继续、付费获取信息、交付与 STOP 的价值。
在真实成本计入以后再选择动作，并把实际执行、耗费和交付结果返回
状态。planner 开销本身也是控制成本；总是先付费查询再 fallback
不自动包含零查询成本的固定 baseline。

需要分开评估四个组合：固定训练/固定推理、NDU 训练/固定推理、固定
训练/NDU 推理、NDU 训练/NDU 推理。每种方法保留强固定 schedule、
myopic、恰当的有限 planner、STOP0、同参数 ordinary 核，以及完整
实际成本对照。固定输出义务、输入数据、观察者和模型选择规则；
新方法使用未被本轮 TEST 分析调过的独立确认数据。

## 8. 当前不能宣称关闭的目标

完整自然语言/语音/视觉/视频语义能力、高容量 encoder/decoder、跨模态
同步、开放分布泛化、可信外部 observer、可校准的多步 NDU continuation、
相同实际资源下的稳定动态策略优势、一般非线性训练的全局最优，以及
目标生产运行环境的完整 qualification，仍然是独立问题。

有限数学证明、实际 kernel 梯度、完整小模型实验和原生接口都能逐项
推进其中的具体阻塞，但不能用一个 `all_closed=true` 字段代替尚未
产生的证据。后续执行记录应持续更新到这一证据边界。
