# actual_attribution_method_v1 独立数学与源码审阅

## 结论

**ADMIT_CONDITIONAL_SOURCE_ONLY。** 完整解释、三角分解、D1–D4 及 132 行 `codec_shift_bound.py` 在已声明域内未发现确定数学或源码阻断，不要求修改冻结包。此结论允许保留本解释及继续实现新候选；不构成新 helper 的实际有理资格、真实输入来源准入、资源外层或生成实验成功。

输入固定为 `ndu_theory/actual_attribution_method_v1/SOURCE_MANIFEST.json`，3911 B / `3fc6fd5a0c32557e39cc2190b1a11f956db283d741c6413e9094281360d06fd6`。主文 24881 B / `72e7f038b2bbfc83f4ce241c1a7894a5294fcfdcc9ce6c1789a5e2a3ca4df788`；新 helper 6891 B / `a7ad0fc3b6fefad84290f7829cd912ac8eae1d467efe6a2bbc348911dd7223f5`。

本轮全文读主文、NEXT_SOURCE_PLAN、helper、作者元数据检查程序、原评分/codec/终端接口、原三角核心、根保存区间后处理及 FULL94 结构不变文稿。既有合并 METHOD 保持原 `f0e5eb3d…` 身份，重新核读其 C0、共享参数、抽样及共享 law 抵消部分；另全文读原 `gc_cells`、`gc_objective`、strict `math_cells` 和 `evaluate` 以核费用、raw mass 与拓扑。精确路径、字节及阅读范围见 `READ_SCOPE.json`。

独立元数据核验完成 239 项：28 payload 的完整 manifest、29 成员交付 ZIP 的完整 CRC/EOF/原字、8 个 Python 的 AST，以及实际归因 request/start/status/logs/receipt/五列保存字段一致性。没有运行作者检查器、helper、`interval_split.analyse`、根后处理、任何 reader、模型、codec、native、目标或区间函数；没有计算新的 bound 或重算保存分数。旧三个角的大归档没有再次读取，其根准入信任边界仍明确保留。

## 1. 三角分解与实际解释

令三个**同一字实数定义**的角为 `v0=V(s0,q0)`、`vh=V(s1,q0)`、`v1=V(s1,q1)`。保存实际 F32 位移与保存条件梯度词的精确点积为 d，两个实际 F64 输出词的精确差为 Δ64。原 `interval_split.analyse` 定义

\[
A=v_1-v_h,\qquad B=v_h-v_0-d,\qquad
C=\Delta_{64}-(v_1-v_0).
\]

逐项相加给出 `d+A+B+C=Δ64`。原函数使用区间减法的交叉端点，重复角点造成的相关性损失只会放宽区间，不会破坏包含。恒等式包含本身不能替代角点与来源正确性的证明；主文对此没有过度声明。

`B` 同时可能包含有限非线性变化和保存伴随相对所选实数函数的差额，不能直接叫 Hessian/曲率。`C` 是两个端点实现与实数定义差额之差，不能直接叫一个统一 IEEE 误差界。`A` 随先换控制、后换硬表的次序定义；混合角不声称可由实际 generator 产生。原 core 和解释均保持这些范围。

原后处理对 `[l,u]` 使用 `minabs=max(0,l,−u)`、`maxabs=max(|l|,|u|)`，故 `minabs(A)>maxabs(B)+maxabs(C)` 确实足以证明 A 对 B/C 合计的绝对主导。Decimal 只用于显示，未参与符号判定。这是源码手核；本轮仅比对保存字段，没有重新执行这些算术。

主文表格与已保存 `INTERPRETATION.original.json` 的显示/符号一致：H_I 的 A 严格负且主导，但固定硬表步 `d+B` 已严格负；不能称正控制收益被反转。H_V 的固定硬表步也负，正 A 使总差为正。J 的主要增量仍是约 `2.02806e−5` 的 d，而非约 `1.07e−8` 的 A。H_T 的端点词差为零没有被外推为邻域平坦。原 Jpriority `[true,false,true,true]` 与 `HOLD_ENDPOINT_COMPARISON` 保持原字。

## 2. D1：数值模态评分单位及有限差界

原 `neural_media_codecs.quality` 对 numeric 使用 `1−Σ(u−t)²/(N S²)`：image/video 的 S=255，audio 的 S=65535。audio head 的 32767 缩放是生成实现的一部分，不是评分分母。原 decoder 的 PCM16 值域是 `[-32768,32767]`，新 helper 对此使用完整跨度，N 分别为 3072、16000、12288，与原源一致。

平方差有因式分解 `(v−t)²−(u−t)²=(v−u)(v+u−2t)`。在固定合法目标区间 `[L,U]`，最后一个仿射因子的绝对最大值在端点取得；逐项三角不等式给出 D1。两个合法评分均在 `[0,1]`，故与 1 取最小是合法收紧。它不是对真实评分裁剪，也不读取目标来选择最坏位置。

`modality_bound` 只在真实解码词发生变化的位置累加同一表达式，返回 Fraction，并拒绝非整数/布尔值、越界值、错误尺寸、非 canonical mask、可见位置变化。相同 decoded 端点返回零界；这不证明中间参数路径的输出恒定。非法 decoder 返回产生零分的旧 fallback 不在此 helper 的域内，调用方必须保留 `valid=True` 原件。

## 3. D2：是 UTF-8 字节编辑距离

原 `decode(0,raw)` 先做 strict UTF-8 验证，随后返回 `tuple(raw)`；`quality` 在这个**字节 tuple** 上做 Levenshtein，分母是 `max(1,len(values),len(target_values))`。因此此处 n 是解码 payload 的字节数，不是 Unicode 字符数或视觉字形数。

两端点长度相同 n 时，针对同一个目标的两个分母是相同 D，且 `D≥max(1,n)`。编辑距离的反三角不等式给 `|d(v,t)−d(u,t)|≤d(u,v)`；等长序列用逐位置替换即得 `d(u,v)≤Hamming(u,v)`，所以 D2 的 Hamming/`max(1,n)` 界有效，即使目标字节长度未知。n=0 时两个端点相同，返回零亦有效。

新 `_words` 要求等长、≤63 字节、所有字节合法且 UTF-8 有效，mask 坐标按这个 decoded tuple 解释。原 decoder 的“64 位置内 EOS”准入通过输出长度≤63实现；本 helper 不另解析原 token/EOS，必须从真实已准入 decoder 原件继承其 valid 状态。文本长度变化不能用这个接口，原文已明确拒绝。

非阻断文案建议：后续版本可在 D2 公式旁直接写“n 为字节数”；现包已由输入类型、原 codec 和范围约定唯一确定单位，无需为此改冻源。

## 4. D3：joint 并非四模态简单平均

原 `joint_quality` 是 `Σq/8+min(q)/2`。对两质量向量，和项之差至多 `Σe/8`，最小值之差至多 `max(e)`，因而 D3 正确。`bundle_bounds` 原样实现 `sum(e)/8+max(e)/2`，顺序为 `(joint,T,I,A,V)`。由于各 e 在 `[0,1]`，joint 界也在 `[0,1]`；没有把旧 smooth surrogate 的 softmin 或其它平均函数混入。

## 5. D4：固定控制的共同域 C0 界

把权重规范化、increment span、a、κ、A 和所有费用固定，设两个净 child 表相差至多 E。凸均值差至多 E，`z=(u+−u−)/d` 的差至多 `2E/d`。全实轴上 `|(tanh²)'|≤2`，故 RHS 之差至多 `(1+4|A|/d)E`。

对 `F(y)=ay+κy³`，a>0、κ≥0 给全实轴 `F'≥a` 且 F 严格单调、值域为实数。因此两次实际根都属于同一个全局逆分支，逆函数差至多 RHS 差/a，得到 D4。这个论证不使用单点 Jacobian，也不需要 child partial 全部非负。它仍只是**固定系数及固定权重**的扰动界，不能用来宣称改变 s 时同样非扩张或拥有 Bellman 最优性。

原 strict `math_cells.c0` 明确把 raw weights 归一，使用保存 increment 的实际 span，并区分 `rn64_one_plus_rho` 与 `exact_one_plus_rho`。新函数要求调用方传入显式 Fraction a；它没有推断、重算或混合这两个定义。原合法 native event 的 interior 条件仍由来源准入继承，不能借 helper 的抽象凸权重条件扩大 native wire 域。

### 5.1 CE 与费用的传播

固定 log-law 和 η 时，normalized CE 的 payoff 梯度是非负、和为1的 tilted 权重，因此对最大范数为 1-Lipschitz。raw CE 与它只差固定 `−logΣexp(ell)/η`，有相同 payoff 界。这里必须固定 ell：不能据此删掉实际 actor/log-mass 变化的贡献。

与原 `gc_objective`、strict `_row` 一致：共同 terminal fee 在两个 child 内扣，C0 inverse 后再扣 current/dynamic；Stop 单独扣原 static fee，critic 在 action CE 后扣。全部费用在此次两硬表对比中相同，故差分中不再额外加入它们；这不授权把共同费挪出 inverse。H 是不含现金或 C0 的 normalized gross CE。

有限两行 N2 每行只有 Stop 和四个双 child C0：J 行界取 Stop 与四个 `L0·max(e−,e+)` 的最大值，context 再取两行最大；H 取整棵树相应模态叶界最大。`fixed_control_root_bounds` 正好要求 2×9×5 个界与 2×4 个系数记录，逐项与该拓扑相符，不是任意深度树的实现。

### 5.2 保证对象

D4 只界定 `V(s1,q1)−V(s1,q0)`，没有界定控制变化，也没有给 generator/codec/native/libm 的 IEEE 误差包络。`L_ctrl−E_root` 是声明实数步的条件下界；只有另有有效的两个端点实现差界，才能再推实际词步下界。H_I 本次 `L_ctrl<0`，无方向的内容界不能把旧 HOLD 改为 ACCEPT。

## 6. 参数链、94 支持和后继实验边界

主文 G2 的 payoff/log-law/η 全微分与原 CE 定义一致。只有每个强制输出及其效用对待训练参数结构性固定，payoff 项才为零；不能仅因使用 likelihood-ratio 记号便删除实际 W 改变 atom 的路径。raw CE 的 mass 项仍单列，state-dependent ψ 的 state 链仍返回一次。切口全微分与生成 DAG 固定父输入的局部参数导数没有重新混加；input/initial 与两行 shared W bars 求和、raw/output carry 均保留原范围。

完整 94 支持解决 top2 支持截断，不保证单叶非平坦或共享参数有信号。原合并 METHOD 的互补 47/47 两叶例：相同 η 和 shared law，等权根 normalized CE 的指数和固定为 `(1+exp(−η))/2`，因此严格正的祖先权重仍允许共享参数总梯度抵消。该纯解析合成反例没有被写成当前 FULL94 actual。结构不变文稿只覆盖第一 selected text slot 的94 bias，不覆盖 shared-W 的数值内容通道。

新下一步计划明确保持旧目标/价格/owner，并区分原实际 F64 端点门与新 word-real 区间门。四 H floor 是该臂事先规定的规范约束，不能事后删掉；若另立 J-only 臂，需明确新 profile。两个半径的 chord 仅为未执行的有限探索，不是已有 global-J 迭代实现；不能把当前计划的来源条件写成未来代码已经做到。

后继最多两 proposal 的全局 J 迭代源仍需独立全文审：每次接受后下一轮的 owner、实际 primal、完整同点 seeds/tickets 必须一起前移；拒绝时保持原 owner；所有真实新端点完整验收、费用与原件均保留；四 H 只能按预声明角色处理。此处没有批准该尚未冻结的新实现。

## 7. 资源与实际状态

helper 只用标准库 Fraction 和整数，输入/输出 Fraction 明确4096-bit上限、固定最大向量维数、最多18 bundle及8 C0记录；上限 1,131,228 个两端点 decoded 整数的计数正确。中间整数乘加可短暂超过输入位数，最终 Fraction 上限会拒绝，不会输出截断证书；文稿没有把该上限当作 RSS 或墙时保证。

真实 input/valid/packet/mask/target identity、归一 law、系数定义和费用来源均属未实现的 caller join。完整文件读回、durable prefix、绝对截止和有限算术资格也仍是后继外层责任，原文明确标为 pending；本 peer 没有凭 AST 代填这些通过项。

实际归因 normal 只承接已有 job `1a2bee58d97-49c7-dca8` 的完整成功。它不是新 bound 运行，也不是新生成训练。作者包内的未来 status、旧 HOLD、原源与实际失败未改。本次审阅没有 source 修改、H 调用、Git tree/commit/ref 操作或任何科学函数执行。
