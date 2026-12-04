# Hepta 数值候选接入 Chain：执行语义、版本身份与采用边界

状态：**源码与数学可行性审查；没有实现生产桥，没有修改共识、经济、发行、奖励或授权者。** 本轮只执行了一次自编的有限有理数/编码核验，6 组、0.0005475 秒；没有运行 Rust、项目测试、模型或第三方实验。本文所说的新 profile 都是待审实现方案。

## 1. 结论与最小可实施方向

当前材料必须分成两类：

1. `CellHeadArtifactV1` 是 canonical JSON 的 **Q24 仿射头**。真实 ActionOnly 训练路径产生这种完整头；它包含动作行、value 行、uncertainty 行、弃权阈值及 generation/encoder 绑定。
2. `MemoryCellArtifactV1` 是 **HMCELL3 二进制、Q12 int16 两层 hard-tanh 网络**。它有不同的输入量化、隐藏激活、输出 bit 解释和 `NeuronModelPort` 输出适配。不能把前一类训练 completion 叫作后一类完整模型注册。[H1–H7, W1–W4]

Chain 也有相互独立的执行/验收家族：有状态 `pon-cell-stateful-native-int257-v1`、ILM2/ILM3 原生模型演化，以及 PFT f64 readout。它们并不因为都使用向量、权重和 digest 就兼容。[C1–C8]

**最小有语义的第一片，是在 Chain 已有本地 adoption owner 下增加一个独立的 Hepta Q24 typed loader/readout profile，并真正连接实际完成候选的显式交付 caller 与已选中版本的消费 caller。** 保留原 Cell JSON/数值/动作解释；用已有 `observe_candidate → decide → with_selected_manifest_guard` 的 SQLite 版本控制；新 profile 使用独立、明确批准的 anchor/owner namespace。它可以完成本地保存、选择、恢复及受控执行，不自动获得链上贡献、评分、发布或报酬资格。[C9–C13]

**现有 int257 consensus admission 不能在“不改共识 profile”的条件下接收一般 Q24/HMCELL3 候选。** 真正让这些候选获得原生效用 claim，需要新的、明确授权的验收家族及实际父/候选/control evaluator。把新 bytes 或标签塞入 ILF3、PFT contract 或既有 proof 字段都不能完成这一点。本报告没有把该缺口包装成漏洞，也没有把本地 lease 当链上许可。[C1–C5]

## 2. 精确来源与本次覆盖

| 部分 | 固定身份 | 本次使用方式 |
|---|---|---|
| Hepta 原数值/codec | commit `113391e5bb2a6e11f70c9f3fd8f470ab622f3acc`，Neuron tree `5086f880351f43359b0e18888112e884d6a67ba4` | 复用已恢复的完整 165-file 索引，逐项核本次 9 个实体的 Git blob；不把其他候选覆盖叫作此 commit |
| Hepta B+C1+C2 实际 caller 候选 | combined manifest `b2f15e6c1ad5bf5bf79f5d3cff206a2cab0db55a728ab261b937c8f710128707` | 4 个实际源逐 SHA/blob 核；此组合是独立源码候选，不能借原 Neuron PASS 宣称 worker/native 已合格 |
| Chain 已审 caller 家族 | local HEAD `7f582fad85d708526a0eb406c35de3378f39e8be`，tree `c8efb89d81be2ddd04ad6d6f586ebc33e5b00d9f`，唯一父 `efe83d0bc7b0d75c222760a248e23dec3e00f2b2` | 复用 43-file 精确索引；本次重核选中的 13 个实体，逐项标注全文/选段/原测试名覆盖 |
| 新补 5 个 Chain codec/loader 源 | `PARENT_FILE_PINS.json` 的固定 efe GitHub 返回 blob，与完整 h 实体重算 blob 全相等 | 这 5 路径均不在已保全的精确 6-path candidate delta；原恢复 receipt 和后续原 source-before/source-after 共同支撑继承到 7f58 的结论 |

新 5 源的 GitHub 调用只取首行与 metadata，**不算全文读取**；全文来自先前 h 对实际 recovered-v2 文件的读取。本轮新开的只读 Git Merkle job `1a241dc4b6d-e37d-a830` 仍是 `launch_unknown`，原 ID 的 status 返回私有 job 目录不存在；没有另起替身，也不把它写为通过。此前对未发布的 7f58 做 GitHub GET 的 404 保留。[E1]

`SOURCE_INDEX.json` 收录 **31 个源文件、598,629 字节**，每个包含完整实体 SHA/Git blob、来源、准确语义阅读范围。它不是 31 个文件全部逐行重审、更不是全仓库审查。本轮没有重读 4GB Chain body。原 42,560 tracked files 的完整 source-before/source-after 是已有、保全的原门禁记录，不能算本次新运行。[E1–E3]

## 3. 五种数值对象的实际差异

| 对象 | 数值与布局 | 模型/输出边界 | 原入口的身份要求 |
|---|---|---|---|
| Hepta `CellHeadV1` | signed i64 Q24；action/value/uncertainty 行优先；bias 单独向量；i128 完整 dot 后向零截断 | 输入宽 ≤4096，动作行 ≤16，参数/输入/输出绝对值 ≤8Q；uncertainty 非负；可能 abstain | head digest 包含 cell、generation、encoder、形状及全部参数；batch 必须匹配 generation/encoder/cell |
| Hepta HMCELL3 | int16 LE；第一矩阵 `(d+1)×h`、第二 `(h+1)×bits`，C 顺序，bias 最后一行；Q12 floor-half-up、hard-tanh | d≤512、h≤1024、bits≤32；输出为逐 bit `logit≥0`，不是动作 argmax | 完整 HMC header/参数数/长度、manifest/config tuple、Q12 profile、weights/head digest |
| Chain ILM2/ILM3 | 五个 `3×257` i16 矩阵：base/router/三个 expert delta；系数 −32767..32767；header scale1024 | 路由选 slot，base+该 expert；固定三类 argmax；ILM3另有非空三位 enable mask | ILF2/ILF3 tag、family、实际 branch parent、完整 candidate、round、normalized update；ILM3 revision16 独立门 |
| Chain stateful int257 | 三类/257维，但还含 recurrent state、冻结路由及其自己的训练/采样协议 | 原 native input profile、state 与 task operation 都必须保留 | 不能用“同 257 维”把它等同于 ILM3 evaluator |
| Chain PFT | dimension-major `weight[k*m+col]`；每乘积普通 binary64 RN，33-limb 精确累加，最终一次 RNE | d≤1024、m≤32、rows≤256；输出 f64矩阵，没有 Cell uncertainty/abstain/动作解释 | 固定 PFT family、numeric profile、contract/head/batch material、feature/source/row identities；本地 selected-owner gate 另加 |

因此，改 magic、改 family 名称、换一个 SHA，或把公共 expected/actual 都设成同值，并不是桥接。PFT 源码明确把这些 descriptors 定义为比较标签，而不是来源认证。[C6–C8]

## 4. Q24 到 PFT：一般反例与可证明的窄域

### 4.1 原 Cell 运算及布局映射

令 `Q=2^24`、`M=8Q=2^27`。某一行的原运算是

\[
N=bQ+\sum_{i=1}^{d}w_i t_i,\qquad s=\operatorname{trunc}_0(N/Q).
\]

`CellHeadV1::evaluate` 在完整 i128 累加后才除 Q，逐行拒绝 `|s|>M`；uncertainty 行还拒绝 `s<0`，并用 `uncertainty > threshold` 决定 abstain。输出是完整动作 logits，不在此函数内选择 argmax。[H2]

若只讨论同一已固定数值函数，浮点矩阵可以按如下方式构造：features 为 `[t_1/Q,…,t_d/Q,1]`；PFT 第 i 行、输出 j 列取 `w[j*d+i]/Q`，末行取 `bias[j]/Q`。需要转置原 action-major 布局并显式添加 bias。64维、k个动作时，PFT形状是 **65×(k+2)**，保留 value/uncertainty 两行；不能只发送训练过的 k 行。

这种数学构造没有使 PFT 原 loader 接受新家族，也没有证明 feature bytes 来自真实输入。

### 4.2 “每个 Q24 标量可精确表示”不够

一般 Cell 允许 `|t_i|≤M`。取合法的三维行：

\[
w=[M-1,-(M-2),1],\qquad t=[M-1,M,Q-1],\quad b=0.
\]

原整数分子是

\[
(M-1)^2-M(M-2)+(Q-1)=Q,
\]

所以原输出为 **1 tick**。第一乘积整数 `(M-1)^2` 位于 binary64 ulp=2 的区间，且恰在 midpoint；ties-to-even 舍去 1。其他两项精确，因此 PFT“先舍入乘积、后精确求和”的分子变成 `Q−1`；再按 Cell 向零截断只能得到 **0 tick**。原输出在界内，问题不是 overflow。[H2, C7, A1]

这三个输入都满足通用 Cell 上界，**但不属于当前 C1 `[0,Q]` projection**。它是拒绝通用 Q24→f64 等价声明的反例，不是现有 C1 caller 的生产漏洞。

### 4.3 当前 64维词法域的精确条件

对 `d=64`、`|w_i|,|b|≤M`、`0≤t_i≤Q`，每个整数产品 `w_i t_i` 以及 bias 分子 `bQ` 的绝对值都 ≤`2^51`。除以 `Q²=2^48` 是二的幂缩放，所以每个乘积均可由 binary64 精确表示。实际 C1 driver 明确检查 64维与 `[0,Q]`；这项证明不依赖其他 63 坐标恰为 512/65536 的倍数。[W3–W4]

**64项之和仍可能超过 53 位。** 含 bias 的绝对分子上界是 `65·2^51<2^58`，不能声称整个域的和全都精确。这里必须同时使用两个真实条件：

1. PFT 的 `predict_checked` 将每个已舍入 product 放进 **33-limb 精确正/负累加器**，由 `rounded_difference` 最后一次 RNE；它不是普通迭代 f64 dot。若改成普通加法、BLAS reduction、FMA 或未审定 fast-math，本证明不适用。
2. 新 profile 必须保留原 Cell 的最终 tick、range、uncertainty 与 abstain 语义；PFT 现有返回值本身没有这些门。[C7, H2]

令 `B=(M+1)Q=2^51+2^24`。由于 N 是整数，原输出 range 接受的充要条件是

\[
|\operatorname{trunc}_0(N/Q)|\le M\quad\Longleftrightarrow\quad |N|<B.
\]

在接受域内 `|N|<B<2^52`，所以 `N/Q²` 本身精确可表示；PFT 最终 RNE 不改它，乘 Q 的二幂缩放也精确，向零转回整数得到原 tick。

对拒绝域，不要求大 N 精确。RNE 是单调的，且 `±B/Q²` 可精确表示，所以 `N≥B` 蕴含 `RN(N/Q²)≥B/Q²`，转回 tick 后仍至少 `M+1`；负侧同理。于是大和不会被舍入回原接受域。该有限输入域没有 binary64 overflow/normal-underflow；转换后 tick 的最大量级也远低于 i64 上界。

最后逐行应用原 range 门、uncertainty 非负、原 threshold，并把整数 0 规范化，便保留完整数值输出与拒绝条件。两个零 tick 对应的浮点微小分数可能有大小差异，**不能在截断前新增 argmax**。检查脚本中 `[w_1,w_2]=[1,2]、t=1` 两个 Cell logits 都是 0，而未截断浮点第二项较大；该例只说明下游若增加 first-max，会改变接口，不把 argmax 冒称 CellHead 自带行为。[A1]

### 4.4 可以复用的只是数值内核，不是旧 PFT 合同

`pft_native_loader_v1::model_bytes` 强制这些原字段：`pft-online-statistics-v1`、`hcsn-pft-readout-research-v1`、`float64`、`sum-f64-canonical-batch-id`、`augmented-psd-rtol-1e-10-v1`、正 regularizer，以及真实 contract/head_material/batches。`check_head` 还核 revision/count/严格排序 batch IDs。Hepta completion 没有自动满足这些 PFT 训练声明。[C6]

若以后复用该 exact-sum 算法，需要新的独立 loader/runtime identity 和原 profile 不变的内部实现分层。新声明必须明确“原 Q24 头派生的数值表示”，不能虚构 PFT batches、parent training contract 或训练统计。**更小且更稳妥的第一片，是直接保留原 Q24 i128 readout**；上面的窄域证明只说明另一种实现可行，不是必须先做 f64 转换，更不是速度收益证明。

## 5. int257 不能作为通用中间格式

`IntegerModelV2` 的 ILM2/ILM3 codec 固定五个 `3×257` 矩阵、i16 范围、family、header scale1024 和版本。ILM3还保留 mask；ILF3 限最多三个 target、每个 rank≤2、总 rank≤3。`derive` 在原 branch parent 上真实计算 BA 并生成完整 successor；一个任意 dense Q24 动作头并不一定可由这些 bounded integer factors 表达。[C1–C3]

`model_evidence_v3::correct` 的实际运算是：对固定 integer task features 计算 router，按 mask 取首个最大 slot，计算 base+expert 三个 logits，再按首个最大值分类。这里没有把 scale1024 当 Q24 除法执行；对 argmax 同时乘正数可能保持顺序，但不保持 Cell 的数值、ties、range、value、uncertainty 或 abstain。task features 必须恰为257个 −8..8整数且最后一位8，标签只有0/1/2。[C4]

存在很窄的数值嵌入子域，例如 `t_i=(Q/8)x_i`、`w_i=8c_i`、`b=8c_b`，且 c 落在原 i16 范围时：

\[
\operatorname{trunc}_0\{(bQ+\sum w_it_i)/Q\}
=8c_b+\sum c_i x_i.
\]

三动作、空余维补零、固定 router/expert 的某些配置可以数值表示这个特例。一次 own 检查验证了一个固定三行例子；它没有建立协议接通。[A1]

当前有序 UTF-8 的一个 byte 坐标可以是 `Q/256`，不在 `Q/8` 格点；一般训练权重也不是固定共同尺度的整数倍，动作数和解释也不同。更一般的编码需要新的 extractor、布局、解释与验证；不能把它叫作原 int257 profile。HMC 的 −32768 权重还被 ILM codec 显式禁止。两边 shape、量化与 activation 不能靠同一 tensor digest 掩盖。

## 6. HMCELL3 需要独立完整执行 profile

实际 HMCELL3 头长24字节：magic `HMCELL3\0`、u16版本1、d/h/bits、u32 Q12=4096、u32 parameter count，后接全部 int16LE。完整 count/长度和尺寸先验核对。输入 C-order 第一层与第二层都把 bias 放最后一行。[H1]

对 port 接收的 Q24 特征，先执行

\[
x_{12}=\lfloor(t_{24}+2048)/4096\rfloor.
\]

第一层先精确 i64 dot，再执行 `clip(floor((acc+2048)/4096),−4096,4096)`；这是 half-up/floor 语义，不是向零截断，也不是 ties-to-even。第二层做精确 i64 dot，各 bit 用 `logit≥0`，little bit order。port 又对 drive 逐项夹到 ±8Q24、补齐 `max(bits,5)`，temporal prediction 明确全0。把 artifact 的 bit 值、port 的 clipped drives、Cell 的 ordered actions 视作同一种输出是不准确的。[H1]

第一层 dot 的绝对上界为 `513·4096·32768=68,853,694,464<2^37`；第二层为 `1025·4096·32768=137,573,171,200<2^38`，确实可在 i64 中保持原算术。这里没有“没有 i128 就完全无法表达”的障碍，但必须执行原两层和中间量化。

一个38字节、1输入/2隐藏/1bit的合法 HMC 模型，第一层 input 权重 `[8192,−8192]`、bias `[4096,4096]`，第二层 `[4096,4096]`、bias `−4096`，在 `x12=−4096,0,4096` 给出 logits `−Q24,+Q24,−Q24` 和 bits `0,1,0`。单个一维仿射阈值无法同时做到两端负、中间正。因此一般 HMC 不能被一个 affine PFT readout替代。[A1]

把真实隐藏激活作为 PFT 输入可以只表达第二层，但第一层仍须真实执行并绑定完整 HMC artifact/输入/量化 profile；接收对端自报 hidden values 不证明该执行。最大 h=1024 时加 bias 需要1025维，也超过 PFT 原1024维上限，不能裁去最后一行。该 profile 应独立实现，不能静默限制或改造已承诺的 HMC 全域。

本次所审 B/C2 实际训练调用链没有生成 HMCELL3；其 producer/注册/选择接线还需要另外的真实 caller 证据。这里仅对已存在 `MemoryCellModelPortV1` 的 codec 和执行数学给出结论，不宣称全仓没有其他 HMC writer。

## 7. 真实 candidate、评价、adoption 与结算目前在哪里

### 7.1 Hepta 的已存在结束点

`prepare_finite_training_material` 只选同 capture owner 的私有 pre-send inputs 和当前 Replay handles；training/retention 都非空、合计≤32。它构建完整 parent、数值 binding、监督语义、data、plan；当前 profile 的 generation 与动作顺序不能由对端另填。[W1]

`NativeFiniteTrainingExecutorV1::start` 把同一原 journal 交 blocking task，`journal.admit(...).run()` 前后通过原 owner 做 source/model-update 当前读取。`CellHeadTrainingJournalV1` 先持久化完整 admission，再拟合并持久化 completion；冷读恢复原结果，不重新发 permit 或重拟合。成功 Candidate 对应完整 canonical dense artifact；completion 校验 generation、parent、mask、冻结的 value/uncertainty/threshold、实际 changed 参数及全部绑定，且 `AuthorityPosture::DENY_ALL`。原 completion 校验只允许 Candidate 携带 artifact；NoUpdate 或失败携带 artifact 会被拒绝。这是原数据一致性门，不是来源签发或不可伪造性证明。[H5–H7, W1–W2]

这是真实本地训练事务边界。它不证明教师标签正确、不证明独立任务收益，也不签发 export、serving、Chain contribution 或 adoption 许可。`read_source_use` 的当前 Replay 读取和本地 `ModelUpdate` lease也不是链上数据 owner/签名角色。

### 7.2 Chain ILM3 的实际闭环已存在，不能忽略

`pon_executor` tag24 实际 decode ILF3 → `model_evolution_v5::admit` → `model_evidence_v3::admit` → public-evaluation freeze/pin。后者重新加载实际 parent/candidate 和4个 controls，用原 task/window算分；reveal不能用训练方自报分数替代。release 时再次重算/比较 evidence、原 public evaluation adoption条件与 current parent，满足原门才更新 branch `model:current`。报酬额度/来源配额仍走原 release/claim事务。[C1, C4–C5]

但其接受对象仍是 ILM3 而不是新 Cell。这条闭环是新家族设计可参考的真实模式，不是可直接复用的授权结果。原 scope 自称有限公开回溯或明确 owner-pinned task window；不能转述为普遍独立效用，也不能把既有 development profile 的 false 资格位改成 true。

### 7.3 本地 adoption 与执行门可复用，但不是链上签发器

`CellAdoptionOwnerV1::observe_candidate` 保存完整版本和外部 evidence references；同候选多个 observation不会改变 selected。`decide` 用 expected snapshot/CAS提交明确本地选择，same request/same bytes返回旧receipt；它明确不认证 review hash对应的评价。`with_selected_manifest_guard` 在原 SQLite writer reservation 中从实际 catalog读取完整 selected manifest，保持原 lease、execution-boundary 和 snapshot检查。[C9–C11]

`CellModelUpdateBoundaryV1` 固定环境、family/base/tokenizer/layout/runtime、loader、roots、path/role/依赖图；候选只可改变明确允许的 Base/Adapter/Router payload。新 profile需要独立批准的 anchor与新namespace，不能以一次候选改变旧边界。[C12]

`CellResidentVersionV1::with_selected` 还保留实际 model+environment resident上下文、原deadline/cancellation和selection gate。`predict_selected_pft` 及resident版本已把真实selected manifest、完整candidate SHA、原PFTprofile和每次输入读取相连；cache不能缓存许可，拒绝清空cache。[C6–C8, C13]

这些结构是最有价值的复用点。不过其公开 comparison pins 和 callback不是原 host 的当前withdrawal/FinalUse权限。新消费 caller必须继续持有其真实执行owner，不能用 `|| true` 或历史training receipt代替。

## 8. 最小桥接 profile 与事务接线提案

### 8.1 第一片：Q24 本地选择与执行，完整闭合两端 caller

建议先限定实际64维、固定有序UTF8 recipe（或另一个单独的ByteClass64 recipe）、原ActionOnly完整头。两个recipe不得混成一个可接受集合；实际selected配置选定一个。

**生产端入口**放在显式调用原 training handle 的 owner：仅在原 `Finished` 且完整 `Candidate` completion已持久化/冷readback可核时，交付同一原 canonical head与完整 admission/context引用。未知写/AdmittedUnknown禁止作为成功候选；NoUpdate不伪造成新successor。不从对端JSON反造live Replay/ModelUpdate权限，不隐式触发新teacher或训练。

**版本材料**至少保持：完整head bytes、实际parent完整版本、固定feature程序/数值解释、动作ID顺序、uncertainty/abstain解释、完整loader/runtime/environment、原generation对应关系。原artifact SHA、head semantic digest、本地TCV1 commitment和新的数值语义标识分列，不能互相替代。source/training receipts只是来源证据引用，是否允许传输这些材料由原owner另行决定。

**接收与评价入口**必须从独立固定的配置获取上述profile和实际current parent，重新decode所有字节、重算数值/动作解释；对真实同一input set分别执行candidate、incumbent与声明controls。任务来源、label、selection/window和成本语义在评价前固定；不得把作者给的最终score当输入。在没有独立任务来源/效用合同时，只能称该数据范围内的动作拟合/回放结果。

**durable selection入口**直接调用已有 `observe_candidate` 和显式 `decide`，保持原CAS与request identity；记录可引用评价材料，但不把引用当授权。新Q24消费模块必须在已有selected-manifest回调内读取实际选中bytes并执行，不接受caller同名文件替代。实际host的当前source/withdrawal/model use/FinalUse仍在effect边界检查；当前不允许就拒绝，不能因为历史training曾获批而复活。

`trnm-cell-adoption` 已有实际 `init/status/observe/decide/retain-proposal/verify-selected` 命令，因此保存/选择端不需要再造一个无人调用的JSONissuer。缺的是新数值profile的安全loader及**真实exec caller**，以及Hepta完成候选与此明确operator操作之间的交付。实施验收必须同时覆盖这两端；只新增trait/codec不算完成。

### 8.2 不能跨两个数据库假称原子

Hepta journal admission/completion、Chain adoption catalog/decision、链上branch state是不同owner/事务域。没有已审证据表明它们存在跨库原子commit。最小接线应保留稳定operation/request ID、完整候选内容和原source cut，以明确阶段重试：训练已完成 → 已观察候选 → 显式选择已commit/ACK可能未知 → exactrequest读回 → current use。

在 adoption `COMMIT` 后 ACK丢失，应按原request对账，不重新选择/发行新贡献；在训练侧 unknown，不因adoption无记录就重拟合。历史成功不能在撤回后当current use；一处后续门拒绝也不能反写另一个owner的历史receipt。若需要持久交付outbox，必须挂在实际持有完成结果的owner并明确单库原子边界；本文没有凭空声称已存在这种outbox。

### 8.3 第二片才是新的 Chain claim family

若目标包括Chain原生验收/信用/经济效果，需要独立设计并授权：新wire/profile/family的实际decoder、bounded evaluator、parent/current加载规则、candidate canonical identity、任务与control选择、source identity、replay/dedup/撤回语义、分支重组及已有public-evaluation/settlement接线。

这些不能通过本次局部loader变更取得。当前“不得修改经济/共识/奖励”的范围下，第一片必须继续拒绝把新Q24/HMC候选当ILF2/ILF3或原PFT claim。已有NoGain服务费合同是不同通道；它也不能因新profile数学等价就自动接收新执行证明。

## 9. Normalized update identity 应继承什么

现有 ILM3 `derive` 用 `network/parameters/family/parent_ref/parent_artifact/round/完整candidate encode` 生成 normalized update，排除作者和factor basis；`admit` 同一update重算完整model后拒绝重复。contribution身份另含sender等上下文。它已经能阻止不同factor/author别名把同一父/轮次下相同完整候选重复算作新的function update。[C1]

新Q24家族应借用**这一拆分原则**，不能直接复用旧domain/tag。需要同时保留：

- **byte artifact identity**：精确canonical JSON、generation、encoder、head digest；证明所读完整bytes。
- **execution semantic context**：固定feature profile/implementation、layout、truncation/range、action顺序、value/uncertainty/abstain、runtime及实际parent/control/window。
- **normalized numerical successor**：在以上固定上下文内重新计算的全部参数/阈值/图；不能靠改request/author/外层serialization获得新update。
- **operation/contribution identity**：原owner/request/round/网络等作用域，负责幂等与对应事务，不等于新的有用工作。

原head digest含generation，source recipe/binding也可能含generation；不得仅凭参数数值相同就删除这些字段并宣布旧/新语义相同。相反，新family应该从实际parent推导唯一合法successor generation，保留完整context，并单独做“相同参数/冻结输出/相同固定解释”的noop判断。当前completion已拒绝changed参数为空；这不替代跨attempt/跨作者的Chain级dedup。

同一参数在不同input/extractor、动作顺序、parent或评估window下可能不是同一claim；语义归一化不能擅自跨这些域。较复杂的函数等价（如未触发的参数变化）也不由简单完整bytes去重证明。HMC同样只可在独立HMC完整结构/量化域内定义自己的normalized identity。

## 10. 可审的实现/验证门

本报告没有执行下列项目门；它们是之后若授权实现必须覆盖的实际测试计划。

| 门 | 有意义的负控/正控 |
|---|---|
| 原codec与域分离 | canonical Cell JSON正例；HMC/ILM/PFT互换、改profile但保持错误完整body必须拒绝；旧profile断言不删除 |
| Q24数值refinement | 本文一般域1→0反例必须被窄profile的input域挡住；`±(B−1)`接受、`±B`拒绝；负小数到整数0、uncertainty负值及threshold边界；原head输出逐项一致 |
| 真正runtime绑定 | 只变普通迭代dot实现/loader identity不得继承exact-sum资格；新profile不能声称与原PFT训练统计同源 |
| 完整解释 | transpose/bias行错误、交换action IDs、丢value/uncertainty、旧generation batch、错误input recipe全部拒绝 |
| 原actual owner链 | 真实完成候选→完整观察→显式CAS选择→selected消费；观察本身不选择；选择成功仍缺current use时拒绝 |
| 故障/恢复 | 复用已有本地adoption lost-ACK、stale snapshot、recovery-floor、同owner并发writer控制；不能只测新serializerroundtrip |
| 唯一性 | 同context/parent/window的同候选不同author/request不能算新utility；noop generation不能绕过；跨window不擅自套同旧key |
| 评价 | 真正重算父/候选/control，改变自报score无效；缺独立任务/labels来源明确不是效用证明 |
| 旧路径 | `model_evolution_v5` 的 alias/noop/cross-profile、真实successorparent和externalwindow原测试保留；新local片不得扩大旧tag接受集合 |

原已有测试入口包括 `native_refuses_forged_parent_hash_basis_alias_noop_and_cross_profile`、`actual_joint_router_expert_then_base_and_mask_adopt_from_real_successor_parent`、`pinned_new_text_windows_select_frozen_roots_and_replay_actual_parent_controls_at_activation`；本地owner有`lost_reply_reconciles_the_original_request_and_precommit_cut_rolls_back`、`selected_callback_excludes_cooperating_writer_without_wait_or_deadlock`、`execution_boundary_changes_and_unselected_versions_never_enter_consumer`；Hepta有`binding_generation_cell_and_width_fences_fail_closed`和`exact_integer_bits_and_negative_half_rounding`。这里列出真实原测试定义，不宣称本轮执行过它们。

## 11. 结果边界与文件索引

本次新实质结果是：区分两个Hepta artifact家族；定位原PFT统计合同不能复用；给出通用Q24浮点反例和**依赖exact-sum实现及原输出拒绝门**的64维窄域证明；给出HMC合法非仿射bit反例；指出已有本地adoption事务可复用，而原Chain原生claim不兼容。没有发现/宣称既有生产消费者可被这些新材料绕过。没有时间收益、LLM能力或经济安全实测结论。

### 精确源引用

全部绝对本地路径、Git blob/SHA/完整字节大小与阅读范围见 `SOURCE_INDEX.json`。下列别名只缩短正文引用，不替代该索引。

| 别名 | 实际源 |
|---|---|
| H1 | Hepta113391 `codex-rs/hepta-neuron/src/memory_model.rs`（codec76–191、manifest221–263、port278–358） |
| H2 | 同 `cell_head.rs`（evaluate147–220、canonicaldigest269起） |
| H3 | 同 `cell_head_artifact.rs` |
| H4 | 同 `cell_action_head.rs`（binding/spec/recipe及原owner） |
| H5 | 同 `cell_head_update_action.rs` |
| H6 | 同 `cell_head_training.rs`（admit95起、run167起） |
| H7 | 同 `cell_head_training_completion.rs`（完整decode/validate/frozenrows） |
| W1–W4 | C2组合 `native_cell_training.rs`、`native_cell_training_owner.rs`、`native_cell_input.rs`、`native_ordered_input.rs` |
| C1 | Chain `trillionnium/crates/trnm-mvcc-fee/src/model_evolution_v5.rs` |
| C2 | 同 `integer_factor_candidate_v2.rs` |
| C3 | `trillionnium/crates/trnm-protocol/src/integer_evolution_v3.rs`、`integer_factor_v2.rs` |
| C4 | `trillionnium/crates/trnm-mvcc-fee/src/model_evidence_v3.rs`（correct303–345、record382–444、admit452–505、adoption521–559） |
| C5 | 同 `pon_executor.rs`（tag23/24的2014–2105、release2250–2431） |
| C6 | `trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1.rs` |
| C7 | 同 `pft_readout_f64_v1.rs`（predict_checked215起、rounded_difference316起） |
| C8 | 同 `pft_selected_readout_v1.rs` |
| C9–C13 | `trillionnium/crates/trnm-data-availability/src/cell/adoption/{store,types}.rs`、`src/bin/trnm-cell-adoption.rs`、`src/cell/adoption_boundary.rs`、`src/cell/residency/version.rs` |
| E1 | `ACQUISITION_V1.json`、`PARENT_FILE_PINS.json`、`OBJECT_READ_LAUNCH_UNKNOWN.json` |
| E2 | 已保全 `chain-python-gates-complete-restored-v2/files/recovery/RECEIPT.json` 的exact6-path/rawcommit身份 |
| E3 | 同证据根原 `01-source-before/source-before.json`、`06-source-after/source-after.json` |
| A1 | 自编 `check_bridge_arithmetic.py` 与一次 `ARITHMETIC_CHECK_RESULT.json`；6个有限检查组，不是全输入机器证明 |
