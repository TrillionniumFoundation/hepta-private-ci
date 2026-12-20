# Hepta 全局 NDU 多模态输出组合：审计与实际结果

**2026-12-20 合并后入口：** 请先阅读
[当前研究状态](CURRENT_RESEARCH_STATUS_20261220_ZH.md)。
resource-control 和 adaptive-generation 两条后续线已经正常合并，旧 online
与 offline 评分已复现，真实 Qwen 引导、递归理论、HIA 及新 CPU 检查均纳入当前入口。
以下记录保留各自发生时的基线与结果；旧“未评分”“尚未验证”和冻结候选状态不能
覆盖后续已发布成果。

2026-12-19（America/New_York）。主线审计固定于45f4d808197b04a6a68ba4b2ac3d6f0c80944573，候选分支为research/ndu-completion-control-20261219-ec2b，[PR #8660](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8660)。

## 当前接续状态（2026-12-19）

当前合并候选为 [PR #8660](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8660)，固定于 `aa7b639acd3b3708f004fc6ee0c9791af3797a39`，使必需 CI 可以在同一版本上完成。后续研究发布在 `research/ndu-resource-control-20261219-ec2b`；不以追加研究提交反复取消该 CI。下文早期批次记录保留其发生时的范围。

### 已完成并有原件的实现与实验

- completion owner 已接上同步 model worker、真实异步 App Server 驱动和原生 CLI。最终语义候选通过同源 CLI 构建和 **166/166 包测试，0 skipped**；scoped fix、fmt、实际 Bazel lock update 均通过。机械修改逐文件审阅，22 个发布文件的 Git blob 身份全部核对。必需 GitHub CI 仍 queued/pending，尚未通过。
- 12 个强凸读出臂及 3 个对照的原始文本均为 0/8 精确匹配；NDU 在 6 组配对中仅 2 组提高解码后联合 CE。独立环境重跑有 71/960 文件出现 1 个数值单位的差异；固定原始 dual 后重建全部 960 个原始载荷身份，7,800 项评分及汇总复核通过。已知输入边界投影保留全部缺失数值坐标；文本仅 centered-direct-MSE 达到 1/8，全部 NDU 臂仍为 0/8。全部臂保留。
- Colab 历史第二轮实际完成 T4 上 **32 次生成**，调用合计 15.898104 秒，任务 64.094911 秒，原件完整且 runtime 已释放。历史 8 条评估上全部策略为 0/8 精确恢复，refine 未改善质量。第一轮权重文件写入失败的原件也继续保留。[完整历史结果](continuation_runtime/generative_text_pilot_v2/RESULTS_ZH.md)。
- 独立 **96 条 caption** 按下载前协议选出 12 位新参与者，train/calibration/sealed_test 各 32 条、参与者互斥。固定 Qwen3-0.6B 已在 Colab 完成 **192 次 initial/refine 调用**：调用合计 69.325237 秒、任务 118.462799 秒；192 个独立调用身份和原始响应全部核对并归档，runtime 已释放。封存 test 质量仍未评分。
- 七维条件指数矩 critic 已按冻结菜单实际拟合 **36 个候选**、选择 12 个族，并固定 **23 个策略 × 32 条测试决策**。全部候选与校准比较保留；训练源码在实际拟合前冻结。主策略固定为 `ndu/known_projected/eta_1_256`，校准选择 λ=1。原始权重及全部决策见 [完整归档回执](generative_controller/actual_retention_v1/LIBRARY_RECEIPT.json)。
- 新鲜在线比较已在 Colab 实际完成 **128 次调用**，共 96 个策略运行：主 NDU、always-initial、always-refine 各 32 条，三者都重新生成 initial；仅 always-refine 又调用 32 次 refine。调用合计 52.266401 秒，任务 101.753131 秒，所有调用/响应/成本原件已归档，runtime 已释放。主 NDU 和 always-initial 都为 32 次 initial、261 输出 token，不能据此宣称 NDU 有调用量或 token 优势；冷启动也不能当作策略时延收益。[原始执行](continuation_runtime/generative_online_v1)。

### 本轮理论推进

- 有限时域生成/精修/停止控制给出全局熵 NDU、critic 一致误差界及完整账本。64 项功能检查、12 类账本拒绝、256 个有限模型及 6,912 个完整策略枚举已核对。
- [语义桥接推导](continuation_theory/NDU_SEMANTIC_BRIDGE_ZH.md)区分原始 NDU 的偏好形成与当前固定风险参数模块，并给出完整策略改进的成本加权占用恒等式。64 个精确模型、4,096 个完整策略及 192 个单时点替换核对通过；错误地用旧策略边际之和替代新策略占用会产生反例。
- [已拟合 gate 的全域分析](generative_controller/GATE_DOMAIN_PROOF_ZH.md)证明其理想实数版本在整个声明特征盒中都选择停止，最大动作优势为 −0.005260619644827749。4096/8192 定点映射也严格停止，最大部分和 15,757,312。该结论描述这一个已拟合 gate；不意味着未知真实最优策略总应停止，也不替代 HIA 实际机器执行。
- [Merton 资源控制推导](continuation_theory/MERTON_RESOURCE_CONTROL_ZH.md)写出预算机会成本、风险和曲率项。完整 simplex 上的线性时间分配给出切换规则；同时缩放通道且 Q 正定时才得到 Q 度量投影的内部组合解。独立审阅通过，**33 个四通道正定模型、2,112 个精确 gap 恒等式**与独立 SLSQP 比较全部通过。全局价值误差界明确要求对应真实模型的全域残差与比较条件。

### 正在闭合的下一组缺口

严格 ASCII 生成器已完成有限状态、token 字节、终止和 tokenizer admission 的实现与阶段验证；实际 tokenizer/processor gate 及 constrained96 生成尚未执行。新的 `raw7` 与 `uncertainty10` 比较、完整 post-warper 有限支持及二进制64规范统计已在 `4cc7effc228c30db9fc5c4b1a67898d7ba214248` 和 `f8ee7c8915b87f12746ac9ebc7249dd4b133ad73` 冻结。其全部生成输出、权重和测试决策固定后，才开启共用 sealed test 评分。四位 test 参与者的结果将分别报告，不把 32 条 caption 当作 32 位独立参与者。

HIA 已有两部分同一小型质量核的编译及完成评估回执；本地独立复核覆盖第一部分 256 个 native 输入。四个精确原始读取仍为 `HIA_OPERATION_UNKNOWN`，完整测量与费用账本尚未回收，不改写为通过或完全未执行。全模态自然语义、真实 encoder/decoder 参数更新及完整产品 CI 仍是独立验收项。

原件索引现包含 8 个完整归档：读出、投影、原生门禁、独立队列、历史 V2、独立96生成、critic 与测试决策、新鲜在线执行。[当前原件索引](continuation_runtime/CURRENT_ORIGINAL_RETENTION.json)与[当前执行状态](continuation_runtime/CURRENT_RUNTIME_STATUS.json)记录每项精确身份与边界。原始失败、未改善结果和历史范围都保留。

## 一、最初审计批次的判断与交付（保留当时范围）

**这个思想可以形成训练与推理框架：encoder建立初始信息状态，各模态生成器形成受控联合过程，NDU评价整项任务的continuation value，控制器选择生成、修订、分配与停止。** Merton提供动态组合控制的方法；实际生成动态、任务完成、跨模态关系和预算消耗需要重新建模。

本轮完成完整Git树盘点、40模块映射和关键调用链审计，修复模块归属，实现完成可行性solver、owner和进程协议，完成185项原生测试，并实际运行两个事前冻结实验。证据支持有限控制与费用优化，尚未证明自然四模态语义生成优势。

| 范围 | 实际核对 |
|---|---|
| 主线全树 | 12,595文件，176,183,843 blob字节；239个Cargo.toml |
| Hepta源码 | hepta*下1,498个Rust文件；40个规范模块 |
| 注册归属 | 53个发现的Hepta Cargo包，原51归属，本分支修到53/53；strict registry aligned，已有四项测试通过 |
| 完成状态 | 新solver支持多个未完成中间态、未来更便宜的合法输出、罕见死路与不可行返回 |
| owner/协议 | 新Incomplete/Emittable状态、负continuation、失败无副作用、真实CHOOSE_COMPLETION入口 |
| 原生验证 | 固定c00e737b的185项全部通过、0 skipped；fix无差异、fmt仅机械换行，Cargo.lock未改 |
| HIA | 实际Core admission和直接shared native emission；native后续验证仍UNKNOWN，未执行workload |

这是完整清单、模块、关键文件全文和完整相关块的审计；不声称12,595文件的每行均人工阅读。完整docs检查受浅历史的cleanup-base祖先条件阻塞；未绕过。整仓GitHub CI在查询时仍排队。

真实产品缺口仍存在：worker虽有driver推理路径，新completion solver尚未接入；agentd虽有NDU评价适配，invocation provider只找到定义、未找到安装调用，默认runner/provider为空。有限库、状态机及协议测试通过，不等于标准主进程已完成端到端生成。

详见[REPOSITORY_AUDIT_ZH.md](REPOSITORY_AUDIT_ZH.md)和[native_protocol_validation](native_protocol_validation/README.md)。

## 二、理论和实现结构

初态应包含可见输入编码、任务、预算、输入存在掩码、请求输出掩码和真实生成器的随机初值：

\[
S_0=(E_\phi(I),J,B_0,M_{\rm in},M_{\rm req},\xi_0).
\]

训练参考答案不进入推理初态。执行状态继续保存模态latent、输出与提交状态、资源、记忆、版本、时间位置与必要belief。两个互斥答案的输入若具有相同可见初态，之后也没有区分信息，任何策略平均错误率至少1/2；增加head训练不能恢复永久丢失的信息。

依据真实生成器选择ODE、扩散或跳跃联合过程。文本token、完成和失败可作为离散事件；音频、图像、视频可用连续latent流或其离散实现。给定初始噪声的条件ODE不自动含有每步Brownian噪声；时间分配与幅度控制也有不同协方差。

固定任务偏好后，递归效用满足

\[
-dY_t=g_J(t,S_{t-},a_t,Y_t,Z_t,K_t)dt
-Z_t^\top dW_t-\sum_jK_{t,j}d\widetilde N_t^{a,j},
\qquad Y_\tau=G_J(\tau,S_\tau).
\]

在适定、比较、可用信息及动态规划条件下，继续/停止控制为

\[
\max\{G_{\rm stop}-V,\ \partial_tV+\sup_a[
\mathcal L^aV+g_J(t,s,a,V,\sigma^{a\top}DV,\Delta V)]\}=0.
\]

无合法输出时不能成功停止；失败、弃权、截止和预算不可行分别结算。Z是innovation敏感度，不是全部网络权重的梯度。只有实际动作结构与曲率条件成立时，局部控制才化为凹QP；不存在由Merton类比自动得到的全网络闭式权重。

已完成的条件推导包括：互补性使即时贪心停止错失0.15收益；Poisson跳跃使均值减半方差选错、真实熵效用为负；有限递归一致误差给出策略损失≤2D₀+η；严格逐模态门可拒绝全局效用提升7/40的合法候选；固定模型和独立未来查询下，训练净收益=NΔCE−Ctrain。

完整方程、证明、适用条件及原生代码语义保留在[THEORY_ZH.md](THEORY_ZH.md)与[TASK_FLOORS_AND_STATE_ZH.md](TASK_FLOORS_AND_STATE_ZH.md)。平均拟合误差不等于一致误差，有限数值区间不等于总体统计保证。

## 三、两个事前冻结的实际实验

同一bank、8 train/8 eval、固定初始化及codec。历史真实encoder产生4×768向量，经四个adapter压成16维公共状态；训练adapter/flow/policy/head共827,123参数，未更新foundation encoder或调用预训练decoder。

任务是受损四模态重建，输出最多63个UTF-8 bytes、32×32 RGB、1秒16kHz PCM、四帧32×32视频。每上下文73路径、dyadic总质量1024；八上下文合8192。固定内容测度μ均匀覆盖路径，不使用policy counts。指标是byte编辑距离/MSE，联合质量为sum(q)/8+min(q)/2，fee是固定逻辑费用。区间约束有限law的数值误差，不是总体置信区间。

S32源冻结于17c28d0dfea78ba8ad9a327ebbb569a525043a19：每提案32个缓存head监督步＋1个原NDU步。candidate持续学习，hold仅保持selected，不再重置candidate。

纯监督源在查看S32科学结果前冻结于6c429d1bea22302e8fff67c7bb746d171682f005。前32步源操作逐字相同；最后改为固定μ的完整soft-state直接监督，保留adapter→输出→feedback→flow梯度。115个policy参数不参与目标，实际checkpoint字节保持初始值。gated选择仍使用共同CE＋content门。

两者匹配名义32＋1更新，未匹配精确FLOPs；总运行含4臂和2臂，不能用总时长比较算法速度。

### 3.1 选择与评估

ΔCE为最终selected相对initial的有限评估law严格下界；pure gated的模型完全未变，真实差为0。

| 臂 | commit/proposal | 评估ΔCE | 最终代表文本 |
|---|---:|---:|---|
| S32 joint gated | 1/4 | +0.0508268876 | 全部p |
| S32 joint ungated | 4/4 | +0.0508369735 | 全部p |
| S32 static gated | 1/4 | +0.0508268876 | 全部p |
| S32 factorized gated | 1/4 | +0.0508269111 | 全部p |
| pure gated | 0/4 | 0，模型未变 | 保持初始输出 |
| pure ungated | 4/4 | +0.0400881857 | 全部p |

S32的16/16 CE门通过；三个gated臂仅第一轮通过content门，后续文本μ增量精确为0。pure的8/8 CE门通过、0/8 content门通过，首轮训练音频μ变化约−4.72×10⁻¹⁰，违反冻结规则。没有事后放宽门。

factorized相对joint有约2.33×10⁻⁸的保守正CE差；joint与static在原误差预算下无法区分。最后一对的Q32点差和直接未量化reward的极小CE差甚至符号相反，不能取末位优势宣称方法优胜。

### 3.2 实际文本完全等价于常数p

Root逐byte核对S32的32个代表文本均为p（0x70）；四臂全部最终评估树608条文本payload记录也匹配同一SHA。对于非空参考文本T，

\[
q(p,T)=\begin{cases}1/|T|,&p\text{出现在}T,\\0,&\text{否则}.\end{cases}
\]

独立编辑距离实现与解析式一致，评估均值精确为5686783/88682880≈0.06412492467542777，等于记录的全部文本增益。pure ungated的152条文本记录和8个代表文本同样如此。这是观察输出后的诊断，不伪装成事前注册基线。

独立审阅从实际bytes解码并重评分全部192个代表媒体，均匹配原记录。代表图片与视频的RGB样本只取127或128，接近恒灰。S32代表音频样本范围−216…216，pure ungated为−223…230，均为16-bit PCM。有效格式和高MSE评分不足以证明语义生成成功。

全部S32臂的held-out音频μ变化为负：joint gated约−8.12×10⁻¹¹，joint ungated约−1.36×10⁻⁹；pure ungated约−6.315×10⁻⁸。不能称四模态评估质量全部提高。

### 3.3 NDU与纯监督的差别主要在哪里

对末轮对应ungated臂，按完整八上下文dyadic law精确复算：

| 量 | S32 joint ungated | pure ungated | S32−pure |
|---|---:|---:|---:|
| E[联合质量] | 0.394351306994 | 0.394350753225 | +0.000000553769 |
| E[逻辑fee] | 0.250000000000 | 0.260986328125 | −0.010986328125 |
| E[净收益] | 0.144351306994 | 0.133364425100 | +0.010986881894 |
| E[refine深度] | 1.31250000 | 1.47265625 | −0.16015625 |

该线性E[quality−fee]差的99.9949597248%对应fee减少。**这只分解两个末轮有限law的期望净收益，不是全部S32改善的归因、非线性CE的因果分解或训练加速。**

实际policy更具体：S32最终全部eval节点均为[3,3,3,3,4]/16；pure ungated均为[4,3,3,3,3]/16，最后一项是STOP。各臂在已枚举公开历史中各自使用相同整数配置，尚未展示随输入或反馈变化的离散组合控制。节省费用在任务完成后是正当目标；当前仍缺语义完成证据。

这不意味着连续actor数值完全相同。S32 joint ungated的72个最终节点有27种不同的已记录连续概率向量，STOP概率跨度约0.002111；它们被16份额的合法菜单量化压到同一个整数配置。量化器先给每个合法动作保留1份，再分配剩余份额；均匀初始化的余数平局偏向低编号动作。该离散化影响应在下一轮预先固定精度和基线后检验，不能把当前微小连续变化当作已执行的动态分配。

### 3.4 执行与原件

| 实测口径 | S32四臂 | pure两臂 |
|---|---:|---:|
| scientific job | 1a28d9691c8-774e-7ff5 | 1a28da8dbc5-774e-80cf |
| parent发布前wall | 560.780057s | 209.438968s |
| parent汇总CPU | 333.423060s | 203.500480s |
| reaped child CPU | 330.760108s | 201.719105s |
| child peak RSS | 625,455,104B | 571,998,208B |
| 缓存head更新 | 512 | 256 |
| 最后NDU / 全监督步 | 16 / 0 | 0 / 8 |
| 实际head / decode | 18,048 / 18,048 | 9,024 / 9,024 |
| 非checkpoint原件回收 | 473/473 | 241/241 |
| 远端checkpoint，已hash | 17 | 9 |

两次均succeeded/exit0/parent passed，源和输入后核、candidate/selected双链通过，无科学重试，600s/1GiB/1CPU边界未改。Colab/Kaggle当前可用路由及固定私有输入条件未满足执行要求，使用可核对的desktop runtime，不称作云实验。

Root重新逐byte核对两个archive全部714成员。独立审阅执行194,866项检查、0项不一致，重算336棵树、24,528个叶子、42个原CE区间，以及192个实际代表媒体。全prefix原始媒体未全部保存，所以全树部分重算的是记录算术，不能称所有prefix均从bytes重评分。17/9个大checkpoint未全部下载，其hash及远端位置保留。

从Library新鲜取回三份归档后的完整离线replay已实际通过：194,866项检查、0失败，审计JSON、中文审阅和hash清单均逐字节相同；34个冻结源和原科学结果文件保持不变。回执见scientific_results/replay_validation。

完整非checkpoint原件与40个复算目标已保存Library；Git保存小原件、全清单、脚本与复算结果，详见[scientific_results/BUNDLE_INDEX.json](scientific_results/BUNDLE_INDEX.json)。

## 四、训练、推理与下一阶段实现

训练先建立条件联合生成能力，随后拟合固定任务效用的continuation critic与actor；外部任务指标保持固定。推理冻结selected模型及偏好语义，反复读取状态、形成合法动作、求解/近似continuation、执行操作并更新真实预算与输出。可以将较慢求解器蒸馏为小actor，其误差仍需实际评估。

| 顺序 | 具体工作 | 可验收结果 |
|---|---|---|
| 任务语义 | 预定模态质量下界、动作/对象/时间/同步事实；常数、错配音轨、换物、乱序负对照 | 独立任务成功率、矛盾及误报/漏报，输出不能自行删掉必答字段 |
| 信息与生成 | 分开input/output mask，核验encoder和16维压缩；接入有效decoder或联合生成模型 | 新输入上的条件生成，信息碰撞/额外历史探针可证伪 |
| 联合continuation | 记录状态、动作、duration、成本、失败、输出的联合law；critic预测固定外部效用 | 互补、tail risk、停止通过已知模型参照；真实law误差可量化 |
| 产品接线 | worker→completion→solver→owner→fresh feedback→交付，补invocation provider | 实际模型产物和下一任务加载，覆盖版本、失败恢复与回滚 |
| 方法优势 | 新参与者/任务、多seed、同总预算监督/static/greedy/router/NDU对照 | 语义质量、成功率、净效用及实际资源的联合改善 |
| HIA | 恢复原native验证观察，执行边界workload，再测控制、搬运和模型总耗时 | 同输入、同精度的真实执行与性能证据 |

全局NDU不要求每轮每个模态都严格提高。下一轮可预先定义任务下界及风险约束，再在其可行集内最大化全局效用；当前冻结试验不改门。推理无法看到的语义答案只能用于独立评价，在线控制使用可观察结构与经校准的估计，不能假装预知正确性。

真实CPU/GPU、内存、能耗和用户延迟要按固定任务价格进入成本，训练投入在未来查询中摊销。本轮fee仅为10/64、15/64、19/64的逻辑模型，未统一计入训练、缓存、模型复制、checkpoint哈希及调度成本，所以尚未解真实端到端成本最优问题。

联合生成flow、值梯度对齐、在线RL和encoder条件重建已有正式研究基础。较有价值的新贡献是任务完成约束、跨模态依赖、全局递归效用和真实执行成本的一致闭环。相关Merton、Duffie–Epstein、Flow Matching、Transfusion、OmniFlow、Value Gradient Guidance、Flow-GRPO、Reconstruction Alignment正式来源与范围见[PUBLISHED_WORK_AND_TASK_SCOPE_ZH.md](PUBLISHED_WORK_AND_TASK_SCOPE_ZH.md)。

## 五、HIA作用和当前状态

实际HIA Core核接受完成/请求mask、budget、spent、refine/emit cost，返回允许动作位；先比较再减法，避免u64预算加法溢出。5个无环块、20操作已获Core admission并经hia-direct生成Linux x86-64 shared artifact，未使用LLVM/外部汇编器、使用linker。

native artifact SHA为68ef3e9df9d4bb8eb4ccc66afca31baeadae74de5667ba2694788bb43f431164。后续原始encoding/refinement job的留存目录缺失，最终重复观察仍不能取得终态，故为UNKNOWN。18个边界workload已保留、未执行，无adopt/rollback/selected变更。控制核可以减少对应开销，但本轮未证明全模型训练、浮点/张量/GPU能力或总时延优势。见[hia_guard](hia_guard/README.md)。

已闭合的具体工程缺口包括模块归属、未完成状态可行性、负continuation处理、owner/TSV入口、原生验证和候选反复重置。科学诊断定位了常数文本、近恒灰画面、门与全局目标冲突、离散policy未随历史变化和费用贡献。

仍然开放：四模态语义生成、状态充分性、真实联合律、产品接线、独立自然总体优势、HIA native终态与性能、受保护主线整仓CI。本轮未达连续20小时，没有把实验时长冒充持续研究，也未创建按小时续研任务。

复算入口：

- [review_constant_text_baseline.py](review_constant_text_baseline.py)与[constant_text_baseline_review.json](constant_text_baseline_review.json)：常数p与全部最终文本增益。
- [review_paired_costs.py](review_paired_costs.py)与[paired_cost_review.json](paired_cost_review.json)：有理数成本分解与70位Decimal交叉核对；Decimal点值不宣称向外舍入界。
- [scientific_results](scientific_results/)：原始verification、parent/child、源回读、collection manifest、独立全数据审阅与Library位置。
- [native_protocol_validation](native_protocol_validation/README.md)与[hia_guard](hia_guard/README.md)：Rust与HIA不同范围的实际证据。
