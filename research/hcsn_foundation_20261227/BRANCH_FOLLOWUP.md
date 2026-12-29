# HCSN 相关未合并分支补充审计与架构纠正

日期：2026-12-27，America/New_York。此文件是本次 `foundation_20261227` 默认分支审计的必要补充；涉及全仓最优架构和既有三档模型的结论，应同时阅读本文件。只读检查了下列固定 GitHub 对象，没有切换、合并或改写这些研究分支，没有下载或重新执行其 GB 权重。

## 1. 结论先行

**`research/hcsn-rsi-stem-20261227-49878` 已经实现比本次四标量稠密参数场更完整的 Hepta 事件／状态共享基座。它应当成为新基座的优先复用架构。** 该分支存在真实的 100,780,041、503,599,113、996,582,409 参数 HCSNStem，领域输入投影、逐层 drive/time/gate/out 密集矩阵、两状态 renewal 扫描、完整 latent、typed 读出、状态恢复、候选编辑和回放回滚，以及实际完整模型容器与独立冻结评价。因此不能声称“全仓没有 0.1B/0.5B/1B HCSN stem”“只有四标量相位控制器可作为共享基座”或“本次首次完成这些规模”。[架构源码][rsi-model]、[参数清单][rsi-config]、[完整制品索引][rsi-artifacts]、[评价原件][rsi-eval]直接支持上述纠正。

这项架构纠正不等于已证明通用能力或全局最优。既有分支的主体编辑采用真实数据、显式局部导数、有限差分和 ridge 求解，并在 GPU 执行历史训练；它不满足本次用户“由知识直接填写权重、GPU 只测试”的构造限制。可以复用其事件架构、状态方程和接口，另建**明确标识的 CPU 解析赋权变体**；不能把历史训练成绩转移给新赋权模型。所有新赋权系数、有效路径、生成自由度、任务效益和设备使用必须独立验收。[训练器][rsi-trainer]、[编辑解释][rsi-edit-review]

**质量上的直接结论是：已有容量、接口和实际权重证据比我们最初看到的更丰富，但已有负结果仍然限制 foundation 宣称。** 首轮三档模型都未胜过当前观测 persistence；新增量头的已编辑主体与同尺寸初始化主体结果几乎相同。100M worker 模型有真实未来观测离线评分，但不是在线决策、校准或全局 NDU 验证。缺失的长期记忆、语义前端、十一角色监督、跨任务保持和改进器学习仍应明确保留。[首轮评价][rsi-eval]、[100M 增量][rsi-residual100]、[500M 增量][rsi-residual500]、[未来 worker 原件][rsi-worker-prospective]

## 2. 固定范围、当前分支头与读取限制

本轮比较基线为主仓 `beab161a409ec0c621d016065c632a7af905cae3`。以下头来自当前 branch API，随后所有文件均按完整 commit SHA 读取。不能把本轮三分支的直接审阅冒称 5,922 个远端引用全部历史文件已逐行审阅或全部实验已重跑。

| 分支 | 固定 head | head 时间（纽约） | 相对固定 main 的比较 |
|---|---|---|---|
| `research/hcsn-rsi-stem-20261227-49878` | `143a05e75e0c2bc3bb2b7d23196316dff5968eb0` | 2026-12-27 09:42:12 | diverged，ahead 44 / behind 11 |
| `research/hcsn-paired-renewal-20261225-bb0f` | `26cec04b62cdc4e0b3fc9ac36dfd188e67f01d82` | 2026-12-26 01:56:51 | diverged，ahead 244 / behind 115 |
| `research/hcsn-independent-audit-20261225-eff61133` | `a35a68359871462c6526982ac76f621de8af5f38` | 2026-12-25 22:12:23 | diverged，ahead 150 / behind 115 |

[RSI head][rsi-commit]、[paired head][paired-commit]、[independent head][ind-commit]。三个 compare API 都恰好返回 300 条文件记录，`too_large` 为 null；**这不能证明差异完整**。本次把比较清单当导航，另按已验证目录和具体路径读源码、制品索引、协议及结果。`BRANCH_FOLLOWUP_INVENTORY.json` 保留读取对象的 commit／Git blob 与 API 范围；没有把 compare 的 300 条上限转换成“分支只有 300 份变化”。

RSI 最新提交主要新增／更新有限锚点编辑候选、独立数值审阅、连续时间信用文献审阅与 worker evaluator 资格。三档主体和多数运行结果来自该 head 的祖先，不能只看最新提交的改动文件就漏掉已存在的模型。paired 最新提交新增三个 strong-Wolfe LBFGS 拟合与 WSP M20 复算；independent 最新提交归档目标算子批量化的全部配对结果、成本和失败状态。

既有 RSI 报告自己的历史覆盖为 41 个可访问仓库、5,915 个主仓 head、247 个 HCSN 分支名、35 份需求源码；paired 第九次历史清点为 5,905 heads 和 15,266 份去重相关源码／文档。这些数字是对应原研究快照的**作者记录**，不是本次重新枚举得到的统计，也不能与当前 5,922 引用相加。[RSI 总报告][rsi-report]、[paired 第九次核查][paired-ninth]

## 3. 真实 HCSNStem 架构与执行合同

### 3.1 参数布局及动态状态

源码入口是 `tools/hcsn/rsi_stem_20261227/config.py` 与 `model.py`。`HCSNStem(config, device=None, dtype=None)` 的输入为 `[B,T,input_dim]`，可显式传入逐层 `(boundary[B,D], ready[B,D])` 状态。返回完整 `[B,T,D]` hidden、每层末状态和各角色 raw heads。语言 wrapper 是另一个可选类，不是三档当前事件模型所用目标。[源码][rsi-model]

| 组成 | 真实张量形状 | 用途 |
|---|---|---|
| 输入适配 | `[D,input_dim]` 和 `[D]` bias | 编码合法事件／领域前端输出 |
| 每层 drive | `[D,D]` 和 `[D]` | 决定 Call/Put/hit 通道 |
| 每层 time | `[D,D]` 和 `[D]` | 有界内部持有时间 |
| 每层 gate | `[D,D]` 和 `[D]` | 调节边界状态的输出 |
| 每层 out | `[D,D]` 和 `[D]` | 把状态混合回残差表示 |
| 角色 head | `[head_dim,D]` 和 `[head_dim]` | 有独立任务语义的线性 raw 输出 |

`CORE_PRESETS` 为 24×1024、30×2048、38×2560。当前报价模型 `input_dim=8`，drive=4、prediction=4、value=1，因此真实参数数如第 4 节表。每层均参与前向；源码没有未使用 padding。这个计算图结论不说明每个系数都已获得独立语义知识，也不证明大尺寸必要。[参数公式][rsi-config]

每通道状态由 `a_dot=0.5(1-a)-a f`、`b_dot=0.75((3c+9p+4af)/16-b)` 推进。为获得仿射且可结合的区间流，当前层速率只由当前层输入决定，在持有区间冻结，**显式移除了同层旧边界对当前速率的反馈**。这不是原始 QVI、一般 Brownian first-passage 或移动边界三状态 RK4 的无损改写。两个状态的同输入局部收缩不等于多层残差网络或闭环 RSI 全局收缩。长期初态信息会衰减，MemoryRead 仍需可寻址、带撤销和来源的外部机制。[源码][rsi-model]、[架构族审阅][rsi-families]

源码在 FP64 输入时使用 FP64 动态状态，否则 FP32；既有大模型主矩阵为 BF16，特定后续 head 升为 FP32。`renewal_scan` 的顺序版本是 O(T) 工作，便携并行版本是 O(T log T) 工作／O(log T) 深度，不能冒称已有融合线性工作 GPU 核。[源码][rsi-model]

### 3.2 Hepta 共享 latent、输入和代际

完整 shared latent 端口保留 1024／2048／2560 维，落在现有 shared encoder 的 1..4096 Q24、±8 契约中。legacy `CellRepresentation` 的 drive/prediction 各受 256 维上限约束，不能因此把完整共享表示静默裁成四维。一次合法事件可向 1..4096 个唯一 cell ID 共享一个不可变 latent 元组；cell ID 不构成 owner 身份证明。[完整 latent 接口][rsi-latent]

已有 `SharedLatentSession`、`CheckpointLatentRuntime` 支持 source frontier、scope、generation、时钟、deadline、schema、checkpoint/source/normalization/execution profile 绑定，成功后提交状态，失败则回滚。raw profile 拒绝超 ±8；tanh profile 是另一个显式编码身份。实际 100M GPU 资格记录 BF16 streaming 与整段 hidden 最大差 **0.013671875**，所以 chunk、scan、dtype、设备和版本必须绑定，不能由接口资格宣称跨 profile 逐位一致。[接口及数值记录][rsi-latent]

实际第一阶段数据协议是 `[N,24,8]` 事件，前三项角色的 mask 分离；prediction 标签必须等于真实下一观测，末事件无下一步标签，value 只在末事件，行动 side/known 不能泄漏进此前事件。归一化只用 TRAIN，active 标签必须有限，分区必须互斥。它提供一种真实领域任务合同，不是任意 semantic token 或通用多模态训练集。[预处理源码][rsi-data]

没有训练的 action、uncertainty、confidence 输出保持缺失，decision 为 typed abstain。模型不能从 raw score 自行取得执行权限。十一种 role 与七个 family 是不同轴；前者包括 Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication。现有 4096 latent 宽度不代表旧精确统计后端的 64-feature 上限已消失。[需求审计][rsi-requirements]

## 4. 实际权重、历史编辑与质量证据

### 4.1 三档权重已存在，18 个容器不等于 18 个独立基座

`MODEL_ARTIFACT_INDEX.json` 列出 **18 个实际完整模型容器**，包括 best/last、同初始主体对照、不同角色派生模型和共享 bundle。best/last 可以来自同一训练轨迹，不能加总成独立成功模型数；索引明确其当前生成只复制原始运行／物化回执，没有重新加载并重哈希 GB 权重。本次也没有重新哈希远端大文件。[索引原件][rsi-artifacts]

| 模型 | 真实参数 | 最后累计 attempted / accepted | last 相对初始化的净改变元素 | 已选 best64 容器字节 |
|---|---:|---:|---:|---:|
| 0.1B all | 100,780,041 | 64 / 46 | 42,867,251 | 202,437,985 |
| 0.5B all | 503,599,113 | 128 / 110 | 314,457,142 | 1,008,803,969 |
| 1B all | 996,582,409 | 192 / 156 | 500,835,016 | 1,995,173,121 |

上述 last128/192 改变量不能当作 selected64 父模型改变量。100M 后续 residual 使用 last64（`dd205c966124e7262e07ac11529d6969df2bf59f2a5c02edc64e6563b70507fa`），冻结首轮 test 使用 best64（`8c99dbeab0fc35124d0d1f592c484f526757f190a68385c42d28245ad0e11c81`）；索引没有证明两个容器的全部张量相等，本审计也不补写该等价。[运行索引][rsi-runs]、[制品索引][rsi-artifacts]

存储 host 是 `pocket4`，根路径 `/home/alex/hcsn_stem49878/`。权重分布在 `runs/`、`prediction_residual_results/`、`worker_cost_phase_v1/`、`shared_stem_bundle_v1/`。已记录的历史解释器是 `/home/alex/.local/share/heptatrader/laya-runtime/venvs/20261021-rocm714-torch213-transformers5202/bin/python`；真实未来 worker 评分 profile 为 Python 3.14.4、Torch 2.13.0+rocm7.14.0、AMD Radeon 890M Graphics、CPU threads=2。历史路径和版本不代表当前远端 lease／连接已可用。[需求来源][rsi-requirements]、[实际 profile][rsi-worker-prospective]

历史训练器无 autograd、跨块 BP 或 BPTT，但有显式 CE/MSE 局部导数、条件一步敏感度、有限差分、分列 ridge 和完整前向接受。这是有数据的局部目标学习，不能重命名为“纯知识直接填权重”或“没有训练”。计数还需分开实际存储元素、尝试列、接受更新列、净变化、重复变化、来自数据的学习和规则生成自由度。[训练器][rsi-trainer]、[审阅][rsi-edit-review]

### 4.2 首轮冻结 TEST 的负结果

评价器核对 checkpoint SHA／bytes、训练源、dataset、normalization、step、配置、实际参数数和同 seed 初始权重；对预选 checkpoint 评价完整 test，没有做新的训练或基于 test 重选。[评价器源码][rsi-evaluator]、[协议][rsi-protocol]

| 方法 | TEST Prediction 标准化 MSE | 原单位 MSE（bp²） | Value MSE（USD²，只有 9 个终值） |
|---|---:|---:|---:|
| 100M all | 0.8129912180 | 2.6352837542 | 213.1648102 |
| 500M all | 0.6680747258 | 2.0964999282 | 295.9889818 |
| 1B all | 0.7215040383 | 2.2881528290 | 154.7618691 |
| 100M head-only | 0.7385967896 | 2.3827253948 | 159.4335300 |
| 当前观测 persistence／终值训练均值 | 0.1341048732 | 0.4390249885 | 133.1431019 |

来源是 1261 个 test 窗口的完整结果；prediction 有 116,012 个有标签分量，value 仅 9 个。500M/1B drive 另有 32/15 个 Q24 越界，persistence prediction 有 169 个范围越界，因此数值质量比较与部署可接受性也须分开。三档参数增长没有呈现单调预测改进，100M 只改 head 在这次 test 比 all 更好；全部结果保留。[原始 JSON][rsi-eval]

### 4.3 增量头进展与主体贡献

新阶段保留未裁剪当前原始观测，预测未知增量；零头严格等于 persistence。两种主体使用相同的训练时间块选择流程，但父归一化和主体跨折固定，存在历史曝光，所以是有条件的回顾性读出试验。

| DEV 方法 | 标准化 MSE | 原单位 MSE（bp²） | 标准化 MAE |
|---|---:|---:|---:|
| persistence | 0.014598458050 | 0.034267031024 | 0.069185809612 |
| 原 input8 线性增量 | 0.014309711722 | 0.034118859478 | 0.070048171735 |
| 100M initial body + residual | 0.013694584571 | 0.034065622232 | 0.073460572912 |
| 100M edited body + residual | 0.013685464579 | 0.034051865640 | 0.073439624446 |
| 500M initial body + residual | 0.014058635498 | 0.034022384315 | 0.070903538715 |
| 500M edited body + residual | 0.014059841716 | 0.034022210496 | 0.070903779834 |

100M 相对 persistence 的标准化 MSE 改善约 6.254%，原单位 MSE 只改善约 0.628%，MAE 更差；相对初始化主体的差别极小。500M 已编辑主体标准化 MSE 反而略差，原单位 MSE 略好。不能把相对旧绝对水平头的巨大改进全部归因于 HCSN 主体，因为旁路、目标、精度和训练覆盖同时改变。[100M 完整说明][rsi-residual100]、[500M 完整说明][rsi-residual500]

100M 改变 4100 个 Prediction 头元素，其余 198 张量值／dtype 保持；500M 改变 8196 元素，其余 246 张量保持。两者完整 135 DEV 窗口 GPU 数值重载已完成。1B all 也有真实完整 residual 模型，但 all/init 的完整成对 135 窗口验收仍缺；initial 首段只确认 TRAIN 1728/5269，第二段状态未知。不能把 1B 已物化提升为三尺度成对闭合。[制品索引][rsi-artifacts]

### 4.4 Worker、共享 bundle 与尚未执行的资格

实际 100M worker 模型在未来采集后做离线重放：214 条总记录、207 条主评分记录，主 cohort 中 HCSN log-MSE=2.19509699、metadata=2.23480049；Brier=0.06296897 对 0.06302547；binary log loss=0.24683083 对 0.24312634，方向混合。新组 cohort 的 Brier 也略差。报告明确 `online_prediction=false`、`prelaunch_decision=false`、`calibration_claim=false`、`semantic_task_success_or_utility_claim=false`。5.8977 秒是该 evaluator 记录的执行段，不能补成全实验端到端成本或 NDU 净收益。[实际评分][rsi-worker-prospective]

100M/500M 已有真正只存一份 blocks、带两个领域前端／头的 shared bundle；不同领域输入仍各自前向，状态不可混用。1B bundle 尚未物化，缺合格的 worker 1B transfer；500M initial 和 1B initial worker 尚未开始。历史六臂 TEST evaluator 已做 56 项 tiny/合成 CPU 资格，但真实六臂最终 artifact 身份冻结与全量 26,712 条评分还未执行。资格通过不等于科学目标完成。[索引][rsi-artifacts]、[六臂执行前审阅][rsi-worker-pretest]

## 5. 最新编辑候选：可复用的窄合同

RSI head 增加固定特征的旧锚点保持候选：`H0[d,n0]`、`H1[d,n1]`、`R[m,n1]` 返回 `delta[m,d]`；硬约束需一致，ridge 有明确正则和输出单位，bias 只能显式作为末行一坐标。实现保留原始 FP64 锚点最终门，不只检查投影子空间；数值秩截断与符号精确可行性明确区分。返回候选只读矩阵，不写真实 checkpoint。[候选源码][rsi-anchor-source]、[合同][rsi-anchor]

作者 11 组合成资格和独立 5 例分别通过；后者使用独立堆叠线性系统／KKT，最小正则放大舍入误差时正确拒绝。没有读取真实数据／test／大模型权重，没有把该编辑器接入主体训练；它可用于新直接赋权变体的有限线性头保持，但不能提供缺失的深层目标、全旧任务保证或通用知识。[作者原件][rsi-anchor-q]、[独立原件][rsi-anchor-peer-q]、[独立解释][rsi-anchor-peer]

## 6. 两个 12 月 25 日分支新增的约束

### 6.1 Paired renewal：时序编码与局部逆写已有大量证据

该分支并非空白研究计划。固定合同、重报价双边界、群体相位、重复 reset、两率反演、原生 HIA、CPU/GPU 数值核查、真实 HAR/SHD/CREMA-D 和小字符模型均有代码与记录。主体并非与 RSI affine renewal 相同的系统；不能混借理论或 checkpoint。[主说明][paired-readme]、[后续导航][paired-active]

可用的直接编辑结果依赖可观测且可达的中间轨迹。已记录 HAR 固定 HCSN BP=89.96%、单块 Transformer=91.67%；直接类别码全层写入=80.85%、类别方向=85.34%。后续真实报价 HAR 直接写入=89.65% 对同形 BP=89.64%，但内部反馈直接法只到 87.00%，未达验证门槛。SHD 时钟、时间池化和角色监督能改变名次；没有统一任务／成本的“金融曲线必胜”结论。这些是原分支实测记录，本轮没有重跑数据。[记录入口][paired-readme]、[后续结果][paired-active]

最新 head 的 `renewal_lbfgs.py` 显式调用 `torch.optim.LBFGS` 和 `y.backward()`，是强 BP 对照，不能算新的无梯度直接填权重。三个 seed 的拟合墙钟约 8.852/8.017/7.167 秒，最终匹配报价 loss 为 1.896e-9/1.187e-9/2.277e-9，每组 192 外层；保存了权重摘要及目标摘要。它证明局部受控拟合可作强对照，没有附带通用 stem 或真实未来任务成功的证据。[源码][paired-lbfgs-source]、[结果][paired-lbfgs]

第九次 WSP 复算还发现只改继续动作头不能在固定终止头的约束下表达所有目标策略；七个单步效用改进相加也明显高估联合效果。新 stem 编辑必须先检查可达性，再在完整状态轨迹／动作集合上重放。[边界与联合效用][paired-ninth]

### 6.2 Independent audit：局部保持、概率几何和全成本已有反例

该分支以真实语音固定特征编辑、概率目标几何、严格输出语义和对照成本审计为主，不是另一个三档共享 foundation。最新 `batch_targets` 保留原成对和／差的 simplex wedge 集合，批量化投影、线性 oracle 和可行性检查；源码 `worker_batch.py` 只替换目标集合实现，不改变冻结外层算法或预算。[批量域源码][ind-domain]、[执行适配][ind-worker]

12 次 contemporaneous 配对拟合全部返回，两个实现都只有 2/6 达到预注册 gap；旧版 4 次时间上限，新版 2 次时间上限、2 次 512 外层上限。全进程合计 111.2998 秒降至 82.4725 秒，目标算子 66.8526 秒降至 10.1127 秒。仅两对同精度收敛的全进程速度比可称 3.0718、2.9266；其余不能用预算耗时比冒称同精度加速。[最新结果][ind-summary]、[解释][ind-batch]

query 命中从 2032/3276 增至 3126/3276，但旧任务命中从 4382/7672 降至 3788/7672。受保护有限锚点概率漂移约 3.06e-16 仍不能保证其他旧样本保持。全部权重摘要、12 次状态和日志一致性已在原分支核查；本次只审阅原验收 JSON，没有取得或重新哈希 12 个实际权重数组。[核查原件][ind-verification]

对新基座的要求由这些反例直接产生：报告完整拟合／求解／加载成本，保留 capped/failed 候选；读出物理目标合法不等于模型输出合法；有限锚点保持不等于跨角色保持；标签拟合、前向质量和最终外部效用必须分开。

## 7. 对本次架构选择与 blocker 的具体修订

| 需求／判断 | 现有分支已提供 | 本次继续必须做的事 |
|---|---|---|
| 非 AR/BERT 共享基座 | RSI HCSNStem 事件输入、完整 latent、多角色头、两状态扫描 | 优先复用现有结构，明确直接赋权 variant 与原 trained artifact 不同 |
| 0.1B／0.5B／1B 实物 | 三档完整模型容器、角色衍生和真实净修改数 | 不再把“首次三档存在”作为本次贡献；独立计量新权重身份与功能 |
| 纯 CPU 知识赋权 | 上述 branch 的局部数据学习不满足该约束 | 每个新张量有解析构造、有限值、真实前向路径、生成自由度和实际存储验证；GPU 只用于测试 |
| HCSN 相位动力学 | moving-phase 与 paired 系统有各自作用与理论 | 本次四标量 field/compact prototype 降为数值／控制子算子比较，不能称最优共享语义基座 |
| 完整 latent 与分化 | 1024/2048/2560 Q24 研究桥和 shared bundle | 新系数必须重新验证范围、状态、chunk/profile、恢复和读出单位；继承接口不继承质量 |
| 已知目标的直接编辑 | 有限锚点 FP64 候选及真实局部任务对照 | 在权重实际 dtype 写入后重算保持、可达性、旧任务与新任务；不隐去未知隐藏目标 |
| 表征／学习贡献 | 已有同初始主体、head-only、persistence、metadata 对照 | 保留这些强对照；纯赋权 dense 模型须证明超越 compact/直接公式的外部作用 |
| MEM／长期状态 | 当前 core 收缩，既有原生记忆生命周期 | 加入独立可寻址记忆合同和真实检索／撤销任务；不要把短状态当通用长期记忆 |
| NDU／RSI | 多轴 hard gate、typed abstain；原分支也未完成全局效用 | 单位／direction／outcome／cost／propensity、父后继 model×improver 2×2 和未来任务仍需外部证据 |
| 生产接入 | 研究 typed bridge、原 owner 规范 | native owner admission、journal、canonical startup 和新训练类型规则必须实际接线，不能伪造 BP 回执 |

**推荐更新：** 以现有输入条件化多通道 HCSNStem 为共享事件基座的结构主线，保留领域前端、完整 latent、typed 小头、独立 scope 状态和 generation；把相位控制器、有限锚点编辑与参数场编译作为可插拔子算子。纯解析填写可以创建可运行的初始模型和明确的特定功能，但目前没有证据表明它会自动得到通用语义、规划、信用分配或全部十一角色。最优尺寸和主体是否必要，应由固定任务与完整成本上的实际结果决定。

本报告纠正早期仅基于默认分支的架构范围，不删除此前四标量模型及独立外部控制任务的负结果，也不把旧实验当新实验。剩余基础性 blocker 是**可验证的跨角色表示和任务效用**；它不能通过更多文件、更多规则生成参数、接口资格或把目标改名而关闭。

## 固定来源

[rsi-commit]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/143a05e75e0c2bc3bb2b7d23196316dff5968eb0
[paired-commit]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/26cec04b62cdc4e0b3fc9ac36dfd188e67f01d82
[ind-commit]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a35a68359871462c6526982ac76f621de8af5f38
[rsi-model]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/model.py
[rsi-config]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/config.py
[rsi-artifacts]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/MODEL_ARTIFACT_INDEX.json
[rsi-eval]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/EVALUATION_RESULTS_v1.json
[rsi-trainer]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/weight_edit_train.py
[rsi-edit-review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/WEIGHT_EDIT_REVIEW_ZH.md
[rsi-report]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/HCSN_Stem_Architecture_Audit_20261227_ZH.md
[rsi-residual100]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/prediction_residual_phase/README_ZH.md
[rsi-residual500]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/prediction_residual_scale_extension/stage_500m_v1/README_ZH.md
[rsi-worker-prospective]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/worker_prospective_evaluation/REPORT_V1.json
[rsi-families]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/ARCHITECTURE_FAMILIES_ZH.md
[rsi-latent]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/SHARED_LATENT_RUNTIME_ZH.md
[rsi-data]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/campaign_data.py
[rsi-requirements]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/audit/STEM_REQUIREMENTS_ZH.md
[rsi-runs]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/RUN_INDEX_stage64_128_192.json
[rsi-evaluator]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/evaluate_frozen_campaign.py
[rsi-protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/EVALUATION_PROTOCOL_v1.json
[rsi-worker-pretest]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/worker_retrospective_evaluation/ROOT_PRETEST_REVIEW_ZH.md
[rsi-anchor-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/anchored_edit_candidate/anchored_edit.py
[rsi-anchor]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/anchored_edit_candidate/README_ZH.md
[rsi-anchor-q]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/anchored_edit_candidate/qualification.json
[rsi-anchor-peer-q]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/anchored_edit_candidate_peer_review/independent_review.json
[rsi-anchor-peer]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/anchored_edit_candidate_peer_review/README_ZH.md
[paired-readme]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26cec04b62cdc4e0b3fc9ac36dfd188e67f01d82/tools/hcsn/paired_renewal_20261225/README.md
[paired-active]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26cec04b62cdc4e0b3fc9ac36dfd188e67f01d82/tools/hcsn/paired_renewal_20261225/active/README.md
[paired-ninth]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26cec04b62cdc4e0b3fc9ac36dfd188e67f01d82/tools/hcsn/paired_renewal_20261225/active/NINTH_ZH.md
[paired-lbfgs-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26cec04b62cdc4e0b3fc9ac36dfd188e67f01d82/tools/hcsn/paired_renewal_20261225/active/renewal_lbfgs.py
[paired-lbfgs]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26cec04b62cdc4e0b3fc9ac36dfd188e67f01d82/tools/hcsn/paired_renewal_20261225/active/renewal_lbfgs.json
[ind-domain]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a35a68359871462c6526982ac76f621de8af5f38/tools/hcsn/strict_output_20261225/proper_logit_edit/matrix_free/batch_targets/batch_domain.py
[ind-worker]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a35a68359871462c6526982ac76f621de8af5f38/tools/hcsn/strict_output_20261225/proper_logit_edit/matrix_free/batch_targets/worker_batch.py
[ind-summary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a35a68359871462c6526982ac76f621de8af5f38/tools/hcsn/strict_output_20261225/proper_logit_edit/matrix_free/batch_targets/SUMMARY.json
[ind-batch]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a35a68359871462c6526982ac76f621de8af5f38/tools/hcsn/strict_output_20261225/proper_logit_edit/matrix_free/batch_targets/README.md
[ind-verification]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a35a68359871462c6526982ac76f621de8af5f38/tools/hcsn/strict_output_20261225/proper_logit_edit/matrix_free/batch_targets/VERIFICATION.json

