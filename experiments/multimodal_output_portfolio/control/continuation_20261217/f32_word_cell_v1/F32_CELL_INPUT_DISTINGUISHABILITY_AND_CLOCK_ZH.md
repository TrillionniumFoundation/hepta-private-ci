# F32 原词接入 Cell：有限输入可区分性与实际时钟边界
## 0. 目的与精确源
本文证明新接线实际提供的有限输入性质，不重证一般 NDU 充分状态定理。
它不把接口维数、摘要一致或源码审阅当作训练、自然任务价值或全局最优证据。
全部是源码/数学结论；没有执行候选、解析 AST、导入模型、采样、测试或启动 H。
第 1 层舍入与本接线分账；typed16/F32-tanh 研究模型、新 numeric20 及本布局并不等价。
[S1] 新 f32_word_cell.rs：f7ce561a45552df8f075f8ecb0a55ed13b734f96，302 行。
[S2] f32_word_stem.rs：d17d1b8b9fd56cafa92a47bb0c7244530103f4ed。
[S3] multimodal_stem.rs：624e4fcbd86d3d0b6604015db547d0a416b3afa9。
[S4] cell.rs：2ed26e46ec0628a227982d1a57d6879074138361。
[S5] cell_binding.rs：669e52b01affd89b954d8ed099f8b097cf8ea488。
[S6] cell_inference.rs：6a3eca4f35dfe570c514836b5faf94dbc6fb665a。
[S7] cell_types.rs：712fe850d16abeea3dc859827e0082bf3343c780。
[S8] cell_journal.rs：2807a61ca0345820f3ff1f3a43f1812129d2d4e7。
[S9] inference_control.rs：4a18bed8ebb8299de2e23001f89924a14a6ecf03。
[S2]–[S9] 取自 e23b6bf48499702960fa1cb75beec870cd175b85；[S1] 的最终合同是 81daac9649a1604e06d01987f39d16ba8ae5ba29。
## 1. 固定语义域
固定具体 profile：四个实际 Q24 projector、三个字节容量、完整有序 candidate IDs；同时固定实际 CellDefinition。
令 Q=2^24、q=Q⁻¹、候选数 K、三个容量 L₁,L₂,L₃。
[S1] 要求 1≤K≤256、ID 无重复、0≤Lᵢ≤1536，且
\[
d=20+9+K+\sum_{i=1}^3(2+\lceil L_i/3\rceil)
 =35+K+\sum_i\lceil L_i/3\rceil\le512. \tag{1}
\]
profile 不带默认 projector、已训练 head 或自动校准；调用者须提供被真实 host 接受的相应 bundle。
输入时钟为 u64 的 t₀、D，另有 b₀；bind 要求 t₀>0、D>t₀、b₀=D−t₀，差使用 checked_sub。
b₀ 仅是此观测时点的期限余量，不定义为 tokens、内存、CPU 额度或后续媒体动作总预算。
三个 optional 字段是 decoder/context/generated_prefix 原 bytes；其应用含义、来源与当前性须由真实 owner 冻结。
字段名、非零摘要、固定长度本身不能认证这些语义。
## 2. 精确可逆的辅助输入
### 命题 1：u64 拆分没有浮点损失
定义 E₆₄(v)=(v≫48,(v≫24) mod 2^24,v mod 2^24)，作为三个 Q24 raw 整数。
首项在 [0,2^16−1]，其余在 [0,Q−1]，均在原 ±8Q 输入范围内；有精确逆式
\[
v=2^{48}E_{64}(v)_0+2^{24}E_{64}(v)_1+E_{64}(v)_2. \tag{2}
\]
证明：三段是互不重叠的高16/中24/低24位，按位重组即可；全程未转 F32/F64。
三个时间字段逐一编码，所以 v>2^53 时也不会发生先转 F64 的相邻整数合并。
head 实际读到这些 raw words 乘 q 后的坐标，而不是三个以微秒为单位的浮点数。
### 命题 2：有界 optional bytes 无截断合并
对 cap=L，B 为 None 或 Some(b₀…bₙ₋₁)，n≤L，编码包含 presence∈{0,Q}、原长度 n 和 ceil(L/3) 个补零三字节大端整数。
每组三字节值在 [0,Q−1]；长度≤1536。所有辅助数值均处于原输入范围。
presence=0 确定 None；presence=Q 确定 Some，再拆开各 24-bit 组并取前 n 个字节。
所以该编码在给定域上单射，区分 None、Some(empty)、Some([0]) 及不同个数的尾零。
L=0 仍保两个标签值，None 与 Some(empty) 不合并；非空字段拒绝。
此证明不允许把过长真实 prefix 改成 hash、截断或缺失；源码直接拒绝超 cap。
### 命题 3：完整辅助块在固定 profile 下单射
有序 mask m∈{0,1}^K 映为 Qm，每个 allowed 位都可逆；candidate ID/order 由固定 profile/template/definition 逐项绑定。
拼接命题 1–2：两个被接受的 feature vector 相等，当且仅当前 20 个 stem 输出相同，且三个时间值、完整 mask、三个 optional 字段分别相同。
证明：每块边界由固定 profile 唯一确定，逐块使用逆式即可。b₀ 一致性门进一步缩小合法域。
这不说不同输入导致不同决策；后续全零 head 就会把所有输入映为同一输出。
## 3. 两次舍入与缺模态的独立误差账
[S2] 对有限原 IEEE F32 word、|x|≤8 精确解释为二进制有理数，再令 n=round_even(Qx)。
超范围、NaN、Inf 拒绝，无 clamp；被接受坐标满足
\[
|\widehat x-x|=|n/Q-x|\le q/2. \tag{3}
\]
这是相对原 F32 word 的误差，不是相对未观察语义、未量化理想 encoder 或模型参数的误差。
对一个 present 模态，[S3] 某行的存储整数参数为 A_i、B，w_i=A_i/Q，b=B/Q：
\[
\widehat y=q\,\operatorname{trunc}_0
 \left((BQ+\sum_i A_i n_i)/Q\right). \tag{4}
\]
只在 checked i128 乘加、i64 转换和输出范围门全部成功的域讨论；失败域不生成近似值。
向零整数除法的实值误差严格小于 q，因此相对同一组存储参数，
\[
|\widehat y-(b+\sum_iw_ix_i)|
 <q+\tfrac q2\sum_i|w_i|. \tag{5}
\]
证明：用 (3) 界仿射作用于 x̂ 与 x 的差，再加最后一次向零截断；bias 按现有整数参数精确进入。
若另比较理想 w*,b*，还须加 |b−b*|+Σ|w_i−w_i*|·|x_i|；本接线未提供该额外参数误差。
每个输出行分别用其行范数；取行最大值可得向量 ∞ 范数界。辅助块本来就是整数 raw words，其编码误差为零。
missing 模态的四输出为零，不加该模态 bias，另有值 Q 的 missing 位；present 位为零。[S2–S3]
所以 present-zero 与 missing 在输入向量内可区分，即使四个仿射输出也恰好为零。
这是 host 正确分类 present/missing 的条件命题；forward 未知、失败或未收件不能改标 missing。
### 反例 1：精确辅助编码不消除量化别名
把一个 present word 从 +0 换成最小正 subnormal 2⁻¹⁴⁹，其他 words/辅助状态相同。
两者均量化为整数 0，任意相同冻结 projector 都输出同一数值向量。
私有对象仍保不同原字；原词身份进入 observation/request 绑定，但仅依赖 feature vector 与固定 checkpoint 的 head 无从区分。
这个反例针对数值 head 通道，不说整个保原字对象不可区分，也不证明该差别在实际任务中造成价值损失。
Raw/Unit 标签和 producer 声明也保在对象中；同数值 feature 不自动把这些原始事实提供给数值 head。
digest 绑定需要通常的抗碰撞假设；它不是有限域数学单射证明，更不是 producer 签名。
## 4. 同一向量实际被哪个函数消费
### 命题 4：固定 profile 的数值结果进入现有 owner 请求
在 [S1] 的私有 bound 对象与通过原检查的 CellDefinition 下，control 收到的 feature words 逐项等于 bound.feature_vector_q24。
证明沿真实代码：
1. bind 从私有 stem 复制实际 20 个输出，再追加上述整数块；保存 template/state/profile 副本，没有外部可替换向量参数。
2. check_definition 核 encoder/schema/dimension/generation 和完整 candidate IDs/order。
3. BoundEncoder 核 scope/frontier/encoder/observation 后返回同值 vector、完整 consumed length、truncated=0。
4. [S4] 再核 definition、snapshot/current frontier、维数/范围及完整合法 mask，把 vector 复制到 prepared.model_request。
5. [S5] operation_digest 绑定 definition、scope、原 observation、checkpoint 与完整 vector digest，不是仅绑定一个 caller label。
6. [S6] 的 feature view 借用这个 prepared vector；[S9] 默认 owned fallback 仅逐项复制，不重新量化。
7. [S6] 在联系 control 前持久 admit 同一 model request；只读恢复重新绑定后要求与已 admit 的完整 request 相等。
这是对 wrapper 与原调用链的值相等命题，不证明任意外部 control 真实执行了所声明的模型。
actual runtime tuple/receipt 验证、host 接受的模型束与 control 来源仍走原 owner 合同。
原 checkpoint 没并入这里的 neural feature，却仍由原 sparse transition 消费并进入 operation 身份。[S4–S5]
所以仅看当前 feature 无法概括整个控制器状态；同 feature 配不同 checkpoint 可有不同 sparse 输出。
objective/NDU/frontier 等原身份也仍在 request/owner 检查中，不能把辅助字段编码当作这些身份的替代品。
## 5. 准备时刻余量不等于永久可行预算
设各次 clock 来自同一真实单调 epoch，journal 重开/迁移保持该 epoch，control 实现原派发前 lease/deadline 检查。
这是条件；FnMut()->u64 类型不能自行认证时钟。伪时钟不因整数编码精确而变真实。
### 命题 5：原 live admission 的有限保证
对新 operation，[S4] fresh prepare 要求 t₀≤now<D；[S6] admission 再核 t₀≤t_admit<D。
admission 先持久化，再采样 t_dispatch，要求
\[
0\le t_{\rm dispatch}-t_{\rm admit}
 \le{\rm max\_queue\_age},\qquad t_{\rm dispatch}<D. \tag{6}
\]
通过才联系 control；等候后失败保 pending，不自动派发或重训。
control 自身仍须核内部队列与 Circuit/lease 当前约束；数值 request 不自动授予该权限。
成功 receipt 的 control queue 与 host admission wait 作 checked 相加；入口前的 caller queue 不在此测量区间。
b₀ 始终是 D−t₀，feature 不刷新，但 (6) 核后来真实时钟，所以准备时预算不被当作永久通行证。
恢复不以“当前等待多久”替代原 queue；原 queue 缺测时 recover 拒绝。[S6]
### 命题 6：晚到决定与重放语义
在 decide 或 proposal.settle_at 的采样时点 now≥D 时，原流程选合法 Abstain，保原已观察 latency/queue。[S4,S7]
已提交 operation 的 enter 返回原 receipt、不重派发；旧 receipt 不是新效果执行许可。
pending 的 recover 只读原 request，核 snapshot/完整请求相等，不 execute；晚到可以形成保实际成本的 Abstain 结算。
journal commit 在 persist 前用传入 now settle，持久化后仍用同一 now。[S8]
故它不证明 fsync/ACK 返回时仍未到 D；真正 effect owner 须在效果发生前重新准入。
### 反例 2：期限未过仍可能没有后续动作预算
取 t₀=100、D=200、b₀=100，dispatch=160、decide=175、commit 采样=180，其余门通过。
冻结 feature 仍含 100，commit 时真实余量却只剩 20；再需 80 微秒的媒体动作无法据此保证按时完成。
本例不声称本代码会执行该媒体效果：输出仍 DENY_ALL，效果执行没有在此实现。
随预算变化的 mask 不能在等待后继续当作当前合法集；执行者须重新检查或使用已证明的保守动作耗时上界。
也不能静默改已有 admitted operation 的 mask/feature；它会改变语义身份，应拒绝或按原 owner 生命周期另建合法请求。
## 6. 需额外证据的局部分数误差界
假设等待期间其它状态不变、合法候选集 A 不变，真实分数 s_a(t,b) 对时间/余量统一满足
\[
|s_a(t,b)-s_a(t',b')|\le L_t|t-t'|+L_b|b-b'|,\quad a\in A.
\]
若 0≤δ=t−t₀<b₀，当前 b=b₀−δ，冻结与当前分数差最多 (L_t+L_b)δ。
再假设估计分数有 |ŝ_a−s_a(t₀,b₀)|≤e，选择 ŝ 的全局最大候选 â，则
\[
\max_{a\in A}s_a(t,b)-s_{\hat a}(t,b)
 \le2\{e+(L_t+L_b)\delta\}. \tag{7}
\]
证明：在当前真实最大动作与 â 两端加减估计分数；中间的估计最大化差非正。
若当前唯一动作 gap 大于右侧，则两最大化动作相同；相等或 ties 不保证唯一性。
若具体 head 对 numeric feature 为 L_f-Lipschitz，可把 (5) 的明确向量误差乘 L_f 计入 e；L_f 与有效域须另证。
实现没有测得 e、L_t、L_b、L_f，也未证明原 sparse activation 选择等于一般 NDU 的全局分数 argmax。
mask 跳变、prefix/decoder 改变或仅获局部驻点时，前提不成立；连续误差界不能消除可行性断点。
(7) 是额外可落实的验收条件，不是本候选实测收益或整个闭环的 NDU regret。
## 7. 非末态与失败成本
control 可在花费资源后 Err，或给 Failed/Cancelled/Indeterminate receipt；[S9] 依原规则映成模型错误。
[S6] 在处理 native result 前写 host queue；该持久写失败可先返回 owner Err，不承诺同时外露 native Err。
新 wrapper 只保原 Cell pipeline 返回值，没有新增完整失败 worker receipt 仓库，也不能以错误类型推成本为零。
实际 control owner 须更早保存完整原 receipt/错误及成本；unknown 保 unknown，缺测不补零。
私有 F32/state 对象不是 durable 原媒体仓库；admission 保存完整 feature request 与绑定，恢复仍需 fact owner 提供原输入。
此前 encoder/量化/组包成本没有自动计入 model latency；若闭环目标收费，须按目标合同与实际账本另行接入。
只读恢复不能成为新的训练、推理或 effect 授权；这些边界不因辅助状态单射而消失。
## 8. 单射不等于合适的学习几何
v=2^24−1 与 v+1 的 E₆₄ 分别为 (0,0,Q−1) 与 (0,1,0)。
微秒差只有 1，但 limbs 解释为 Q24 实数后，其 ∞ 距离为 1−q：进位造成大坐标跳变。
原字可精确恢复，不推出时间邻近在 head 输入中以 1/Q 平滑变化。
(7) 的微秒 Lipschitz 常数须针对实际语义/真实 head 证明，不能直接用输入权重范数代替。
仅用一个 F64 时间数可能更平滑，却会合并大于 2^53 的某些相邻 u64；本设计选择有限精确性并暴露训练尺度义务。
两个向量不同也不保证动作不同；mask、剩余时间、prefix 须在真实 head 训练/验证目标中有对应作用。
## 9. 贴近实现的验收条件
区分源码可核性质与尚需生产数据/owner 接线的条件，没有新增重复算术运行计划。
| 问题 | 精确条件或可读证据 | 不能据此推出 |
|---|---|---|
| 同输入被消费 | bound→prepared→control 全 words 相等；第一 fixture 比全向量 | 媒体 producer 已认证 |
| 布局接受 | encoder/schema/dimension/generation、完整 IDs、原 bundle/tuple | 旧16/20 head 可直接复用 |
| 状态保留 | originals、bytes 长度/presence、无截断、超界拒绝 | 长 prefix 已合法压缩 |
| 合法 mask | 全候选及合法 Abstain，全部 allowed 位进入 feature | 等待后物理动作集不变 |
| 时钟/队列 | 真实一致 epoch，admit/dispatch 重采样，queue 不补零 | 持久化后永久有效 |
| 重放/恢复 | 同 request/snapshot，pending 不重派发，原 journal/witness | 原 receipt 给予新效果权 |
| 非末态成本 | control owner 保原失败/未知，Cell 不清 pending | 新 wrapper 有完整失败账 |
| 数值误差 | 原 F32 与实际 Q24 projector 的 (3)–(5) | 语义/价值误差已实测 |
| 决策充分 | 另证共同合法域和联合 reward/state/innovation/cost/STOP 算子 | 辅助状态单射就是全局最优 |
新五 fixture 源 d9f46f38dccd78bffe7b373dfddd95df846bba09：真实 journal 重开、原字/状态、deadline/mask/cap、profile/frontier 拒绝。
它们使用原 owner/witness 和明确确定性 control fixture，尚未执行；fixture 的 20 微秒不是真实模型测量。
必须冻结整个 profile 与 definition，不只一个向量 SHA；同 bytes 类型仍可具有不同单位、epoch 或 decoder 含义。
原生成链、观察时点、编码参数、head/calibration、效果预算与共同创新须接到真实 host 合同。
此前本阶段仅闭合有限数值输入通道，没有完成自然多模态学习或一般递归 NDU 的全局优化。
## 10. 自检与非执行声明
(1) 的常数是 20+9+6=35；三个 u64 共九 limb，全 mask 未省略。
(4) 含 bias_raw·Q 再除 Q；误差相对存储参数，没有多算 bias 舍入。
(6) 是 admission 后采样；(7) 另需同动作集/其余状态/全局 argmax。
反例 1 仅是 feature-only 别名；反例 2 否定后续效果预算自动成立。
没有新样本、模型调用、测试通过声明、上界实测或失败结果改写。
