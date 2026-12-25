# 最低成本的可检验余项与后继修复接口

本文件配套 TRUST_REGION_ZH.md；所有数值处理或新模型实验仍须 Root 另行冻结、审阅与派发。这里不运行保存值运算，不建立新 owner，不把现有成功资格移植到未执行的新代码。

## 1. 当前实际结果与所需最小补证

Root 的已闭合纯内点诊断表明：7103/k2、8207/k3、9301/k2 的固定 ε root/quality/MAC 通过，pixel 失败。Root 展示的 pixel 支持值分别约 1.368365200353234e−8、3.298776116192908e−9、1.177494581740662e−8，最大输入为 153、304、153。三份完整 DIAGNOSTIC 的 pin 已由实际 manifest 提供；本稿不重新读取/计算其大向量，亦不将展示小数当作精确有理数。

| 已有证据 | 可以直接支持的判断 | 仍缺的上界或观测 |
| --- | --- | --- |
| actual s、2048 行的保存包围、p/p4 | 当前字值的参考可行性及正预测 | 真实参考桥和整段余项 |
| 两端 exact cheap 向量、moment 区间 | 本点固定 ε 支持/比值与有限差残差 | 其他步或方向的统一上界 |
| 原 MAC paired 非负逐行量化界的均值 | 用 1023/512 系数提升到 Wε | pixel 的界，不能借用 MAC |
| 原图与有限叶输出范围 | 本节独立 pixel q+ 界 | 浮点概率/评分到光滑参考的误差 |
| 原 E96_COST_EXTENSION 的 W、actor 系数 | 选定锚定 MAC 函数的代数曲率界 | 实际机器桥；其他指标的导数匹配 |
| 完整原字及形成规则 | 单次 RN/inward 的实际误差 | 新方向的形成结果，未形成不可预填 |
| 根实际增益及逐输入负项 | 冻结训练域的 ex ante 结果 | 人群、未见输入、共享全网络的改进 |

目前不应先重复求 LP：固定方向已有 24 个合格字值，其中 14 个实际端点未测。Root 的新 robust-first-feasible 后继可以先用这些未测槽检验有限窗口。若仍无成功，再由新证据决定方向修复；这不使用 USPS 选方向或半径。

## 2. 一个独立于 MAC 的 pixel 整数路径量化界

本引理直接对应已完整读过的 exact_law.reference_node/history_law 和 endpoint_law，以及原 score_row 的 0≤pixel_error≤1 检查。它比较同一次机器返回的 F64 权重经精确归一化得到的 P* 与实际整数 q+；不比较理想实数 softmax 与机器概率，也不比较两个端点的输出图像。

设一个节点有 K 个正概率，Q=2^52，精确归一化 p_i>0，Σp_i=1。原 reserve-one 构造为 c_i=1+b_i−b_{i−1}，b_i=ceil((Q−K)P_i−1/2)（按原边界裁剪），P_i=Σ_{a≤i}p_a。令 e_i=b_i−(Q−K)P_i。端点 e_0=e_K=0，中间 |e_i|≤1/2；原零概率项可删去而不改变正项的累计序列。因此

\[
c_i-Qp_i=(1-Kp_i)+(e_i-e_{i-1}),\quad
\sum_i|1-Kp_i|\le2(K-1),\quad
\sum_i|e_i-e_{i-1}|\le K-1.
\]

故每节点 TV(P*,q+)≤3(K−1)/(2Q)。K=1 时两律完全相同。此证明使用返回 F64 的精确有理归一化与整数 ceil，不增加任何“浮点 CDF 近似误差”。

原完整 320 叶树最长合法路径的正支持宽度上界为 (10,3,10,2) 或 (10,3,2,10)，较短 STOP 路径可补吸收节点。逐节点最大耦合直到第一次分歧，给出

\[
\operatorname{TV}(P^*_{\rm path},Q^+_{\rm path})
\le\max_{\rm legal\ path}\sum_{\rm nodes}\frac{3(K-1)}{2Q}
\le\frac{63}{2Q}. \tag{A}
\]

该结论允许不同节点拥有不同概率和合法零项；只要求两律使用同一端点完整树、节点支持和条件化历史。它不需要假设两个端点的输出图像相同。

每端 pixel payoff f_b∈[0,1]，故 |E_{Q_b}f_b−E_{P^*_b}f_b|≤63/(2Q)。即使 f_0≠f_1，三角不等式仍给每个输入的配对增量误差

\[
|\Delta{\rm pixel}_{Q^+}-\Delta{\rm pixel}_{P^*}|
\le\frac{63}{Q}.
\]

任意输入概率权重（特别是 Wε）保持该界。若保存的精确 q+ pixel 支持 S_Q 满足 S_Q>63/2^52，则

\[
S_{P^*}\ge S_Q-63/2^{52}>0. \tag{B}
\]

因此整数路径归一化本身不能解释全部失败；即便去掉该量化，使用同一机器叶值和精确归一化 F64 权重的 P* 仍失败。这不是对光滑参考 f 或理想评分的结论。

最低成本的实际比较只需 Root 已解析的三个 S_Q：若 S_Q=N/D、D>0，核 N·2^52>63D。无需解压 512 行、exp/log、模型、AD 或 LP。本稿未执行这三个乘法比较；Root 展示值明显大于该界只是读数背景，精确比较字段保持待核，不先填 true。

更紧的结构也成立：在两端完整 upstream 路由与原叶语义保持时，I-stop 和 I→IT_j 使用同一 I 图像；actor2 和 pit 分流在 pixel 的完整叶和中精确抵消。TI 的图像另计。不能将 pixel 失败解释为“多走 I→IT”；quality 的 token 正确率可能随这些分流改变，不能照搬该抵消。

## 3. 可由现有权重给出的光滑锚定曲率界

已有 E96_COST_EXTENSION.json 明确保存 output_weight W（64×32）与固定 actor image 系数 a；三个原文件的准确 pin 由 SOURCE_BINDINGS 列出。这里只读取过其 producer 源和完整原 manifest，未新解码这些大文件。它们定义的锚定 MAC 延拓与 integer q+ 真实导数有意分开。

对方向 v=(d,u)∈R^{64}×R^{32}，沿 τv 固定 W、a、非负 upstream w。hidden 采用原 tanh 锚定延拓（h=±1 为常值），output 采用原 sigmoid 锚定延拓（端点 0/1 为常值）。定义
D_j=|d_j|+Σ_l|W_{jl}||u_l|，H_j=2Σ_l|W_{jl}|u_l²，
S_1=Σ_j|a_j|D_j，S_2=Σ_j|a_j|(D_j²+H_j)。
逐层求导给出整个线段上的

\[
|Y'_j|\le D_j/4,\quad
|Y''_j|\le(D_j^2+H_j)/4,\quad
|\pi''|\le S_1^2/64+S_2/16. \tag{C}
\]

故锚定成本 C(τ)=C_const+3200Σ_prefix wπ(τ) 的 Taylor 余项满足

\[
|C(\tau)-C(0)-\tau C'(0)|
\le1600\tau^2\sum_{\rm prefix}w
\left(S_1^2/64+S_2/16\right). \tag{D}
\]

这是余项 R_MAC 的界，不是总 MAC 的界。若不同输入/前缀的 D、H、S 不同，须逐项使用相应 w；不得用未说明的平均代替统一上界。现有 W/a 固定时也可用 ||v||∞≤1 的 D_j≤1+Σ|W_{jl}|、H_j≤2Σ|W_{jl}| 给较粗统一界。

对真实目标像素 t_j∈[0,1] 和固定非负评分权重 β_j（Σβ_j=1），光滑 pixel 函数 e=Σβ_j(Y_j−t_j)² 满足

\[
|e''|\le\sum_j\beta_j\left(5D_j^2/8+H_j/2\right). \tag{E}
\]

其推导是 2(Y')²+2(Y−t)Y''；所有 I/TI 叶均须有相应合法参考，完整 upstream 固定权重再折叠。式(E)不证明现有保存的 pixel AD 行恰是这个新锚定函数的导数。须核完整导数匹配，或单列 δ 的上界；当前只保存 I hidden 的成本锚点不能假称已经提供所有 TI hidden。

这类代数界的优势是可以先从固定权重取范数，不必新增 AD。但它们仅界所选光滑参考；浮点矩阵乘法/激活/评分/概率归一化的 paired B* 仍须另证。当前已有 RN-even 标量 helper 或局部机器证明，不等于完整 Torch/libm 图的前向误差证明。

## 4. 上界来源与最小成本顺序

第一层：使用已认证的输出范围和路径量化解析界，消去可证明很小的 Bq；同时保留实际完整输入支持。现有 MAC mean b 与式(9)以及 pixel 式(A)–(B)都是该层，无新梯度。

第二层：若原固定权重、输出锚点及所需参考中间量齐全，计算式(C)–(E)的保守范数和直接导数匹配。若缺 TI hidden、完整 g 或其他中间量，明确列出缺项；可选择较粗全域导数界，但不能伪造锚点。对同一 f，baseline 偏差不必为零，重要的是其增量。

第三层：用能证明正确外包的图级实数区间/舍入模型给 paired B*。完整图中每个激活实现、矩阵归约顺序、概率裁剪/归一化、finite check 都要纳入；没有完整实现/误差规范时状态仍 unknown。若做新的有限端点来反驳包络，它只提供下界或点值，不自动成为整段上界。有限采样加已证明导数界才可能覆盖间隙。

第零项实际优先是当前已经形成而未评的 14 槽：它可以直接产生新鲁棒接受或有限拒绝，不必等待未知全段 B* 才推进科学。成功是直接端点证据；它不自动验证式(C)–(E)及 B* 的全部假设。

## 5. 保守上界计算的数值接口

以后若实现余项计算，必须先冻结 input pins、单位、方向/半径域、输出的 bound provenance 和资源帽。输出应逐指标/顶点区分 derivative_error、taylor_remainder、F64_reference_bridge、qplus_quantization、saved_interval_loss、word_rounding，或明确哪个联合包络覆盖了哪些项。若一项联合包络已经覆盖 a·e 或 q+，不得再次扣费。

可使用已有 160-bit 有向 dyadic 网格，把非负上界的每次乘/除/加都向上投影，避免把许多异分母 Fraction 连续相加到原字典失败的规模。原始输入仍逐项核 bit cap，临时有理输入和整数乘积仍须注册并有明确上界；仅说“最终是 dyadic”不保证中间位数有界。实际未知/超帽输出 incomplete，不输出零界。

一个最小输出记录应含：seed/ID 域与96顺序、模型/source/runtime/奖励/概率律 pins、所用名义或 actual s、半径域、每个非负 bound 的值或 unknown、适用的全段/端点量词、算术费用与首个失败。这不是新增通用 owner：可作为现有来源/Work/保存接口的有限纯数据函数，冻结后另审。不改变现有 32768 cap，也不复跑已失败的 exact dictionary。

## 6. 方向恢复与九门后继的接线要求

在全部余项尚未认证时，可以用已观察 pixel 残差提议更大 pixel 参考 reserve，但必须标为 heuristic proposal；不得称该残差就是通用 B。提案仍保留所有 quality/MAC/root 行，以免修 pixel 又破坏已经通过的指标。不能只加当前最大输入的单行就宣称覆盖全部 512 顶点。

如使用 z(α) 的既有 grid_repair，须一次冻结每个 seed 的方向选择合同，再沿原八个 ρ_k 形成候选。若 α 因 k 而变，已经是新候选族，必须显式命名/预算，不可冒原一条射线的八槽。选 α 时的参考目标是原 uniform g；形成后须复核 actual p、2048 行和原 p/4。未知 B 时它是可证伪提案，不是保证有限步可行的定理实例。

Root 当前新 robust-first-feasible 实现保持原 staged_root 的 mean cheap→CE 顺序，在同512行收集 exact cheap 差及原160-grid moments，调用原 saved_error_math.robust。它不新增鲁棒 cheap 提前跳 CE，因此原 CE 求值图与 cache 顺序可逐字保持；新增收集/有理 robust 计算仍计费。旧十槽不重算模型/CE，最多14新槽，外部三个 k0 origin 单独绑定。

旧 trial 的 source/runtime/完整 arrays/原 summary/新 diagnostic 必须能够对接同一字值，不能只拿 accepted 布尔。新接受要求原五门和固定 ε 四门均 true；旧 cheap false 时保留 CE/robust root 的 unknown，同时九门合取已确定 false。均值门不能代替鲁棒门；只要一项无法认证且无已知拒绝，候选状态就未决而非接受。

实际模型计算量、区间/有理工作、旧 origin 读取和新增试验费用分别计量。物理每请求期望 MAC 的变化不自动抵消求解/验证费用；utility、quality、latency 与 MAC 也不能未经预声明换算直接相减。
