# 固定端点的异步最小范数提升与精确可行修复

状态：纯数学待审稿。只读已审异步物理下界与其独立 peer；0 数组、0 模型、0 求解器、0 新旧资格、0 云派发。本文不更改已冻结科学协议，也不重放旧 472 项证据。使用标准正交投影、弱对偶和有限维线性代数，不主张基础数学新颖性。

依据是 `ASYNC_PHYSICAL_BOUND_V1_ZH.md`，5696 B，SHA256 `ec6fc8e3378d09c616f01783de4bfc7bea2eaea4e039b5c954175875cbce0185`；完整阅读其独立 peer，5442 B，SHA `af2c8279638b97a8cc671e4043bebe125353c8c8f270c13899c2fff581241bb8`。原件快照与身份随本包保存。

## 1. 问题、可达性与两种正则的区别

固定有限维实数对象
\[
 p,x\in\mathbb R^d,\quad K\in\mathbb R^{d\times m},\quad b\in\mathbb R^m,
 \qquad \min_{K^\top x=b}J(x)=\tfrac12\|x-p\|_2^2.                 \tag{1}
\]
本稿只含这些仿射等式；通用稿中的可选球约束不在 (1) 内。这里物理目标的强凸参数为 \(\mu=1\)。此前用于选择概率目标的 \(\lambda_{\rm prob}=0\) 属于另一目标，不能拿它替换此处的 \(\mu\)，也不能把本次固定端点提升称为重新优化概率目标。

记 \(q=b-K^\top p\)、\(G=K^\top K\succeq0\)。因 \(\ker G=\ker K\)，有 \(\operatorname{range}G=\operatorname{range}K^\top\)。故 (1) 可行当且仅当 \(q\in\operatorname{range}G\)。这必须精确检验，F64 小残差不证明可达。若可行，选任意精确解 \(G\ell_*=q\)，则
\[
 x_*=p+K\ell_*=p+KG^\dagger q                              \tag{2}
\]
是唯一最小值点。证明：任意可行 \(x\) 有 \(K^\top(x-x_*)=0\)，而 \(x_*-p\in\operatorname{range}K\)，二者正交；因此
\[
 J(x)=\tfrac12q^\top G^\dagger q+\tfrac12\|x-x_*\|^2.       \tag{3}
\]
解 \(\ell_*\) 可以不唯一，但其物理提升 \(K\ell_*\) 唯一。若 \(G=0\)，则 \(K=0\)：只有 \(b=0\) 可行，此时 \(x_*=p\)，无需任何逆。

固定 body 的多行 head 可写成 \(XK=B\)、\(J(X)=\|X-P\|_F^2/2\)，其中 \(X,P\in\mathbb R^{k\times d}\)。逐行应用 (1) 即可共用同一 \(G\)。例如把保护特征与目标特征拼成 K，并使 B 的对应列分别保存父响应与固定端点，便得到同一保护提升问题；输入、特征、目标 D 和物理坐标必须已有共同来源。本文没有读取这些真实数组，不假定当前实例满秩。

## 2. 专门化下界消去 x，并保留全部交叉项

取共同精确对偶向量 \(\ell\)，对应通用稿的 \(\nu=-\ell\)。因为 \(\nabla J(x)=x-p\)、\(\mu=1\)、等式容差为零，通用下界精确化简成
\[
 L(\ell)=q^\top\ell-\tfrac12\ell^\top G\ell\le J(x_*).      \tag{4}
\]
直接展开也可证明：\(J(x)-\ell^\top(K^\top x-b)\) 对全空间 x 配方后的最小值就是 (4)。该下界不需要试探 x 可行，不需要 G 可逆；得到距离和 primal gap 时仍须使用真实可行候选。

若 \(\bar x\) 精确可行，则
\[
 J(\bar x)-L(\ell)=\tfrac12\|\bar x-p-K\ell\|^2,\qquad
 \|\bar x-x_*\|^2\le2[J(\bar x)-L(\ell)].                   \tag{5}
\]
此外 \(J(x_*)-L(\ell)=\|K(\ell-\ell_*)\|^2/2\)；其 range(K) 误差与 (3) 的 nullspace 误差正交。

### 消除错误本地平方和，需要正确的物理分片轴

将真实物理坐标不重不漏分成 S 个块，令 \(x=(x_s)_s\)、\(p=(p_s)_s\)，K 按同一行分片为 \((K_s)_s\)。此时
\[
 G=\sum_sK_s^\top K_s,\quad
 L(\ell)=\ell^\top b-\sum_s\left[\ell^\top K_s^\top p_s+
                    \tfrac12\|K_s\ell\|^2\right],           \tag{6}
\]
且 (5) 的平方恰好等于 \(\sum_s\|\bar x_s-p_s-K_s\ell\|^2\)。这里局部向量嵌入的是互不相交的物理坐标，因此正交相加；不是删去了共享坐标上的交叉项。所有块必须使用同一个 \(\ell\)；各自的陈旧 \(\ell_s\) 不能直接代入 (6) 后冒称 (4)。

若采用约束列分片 \(K=[K_1\ K_2\ \cdots]\)，则 \(K_i\ell_i\) 一般同处完整物理空间。其全局平方含 \(\ell_i^\top K_i^\top K_j\ell_j\)；不能改成局部平方之和。原通用稿的样本分片、当前物理行分片、约束列分片是不同接口。重叠参数所有权、同一物理权重上的多个 basis 增量，也不能冒充正交物理分块；必须合并后平方，或显式保留相应 Gram 交叉块。

因此可实施的修补是明确 `axis=physical_parameter_coordinates`、坐标覆盖、共同 basis/parent/K/b/metric 版本和共同 \(\ell\)，然后按 (6) 聚合；不是在旧的共享坐标局部平方代码中删除一个因子。

## 3. 任意近似候选的精确修复及其范数

假设 (1) 可行。对任意有限实向量 y，定义
\[
 r=b-K^\top y,\quad c=KG^\dagger r,\quad \bar x=y+c.          \tag{7}
\]
因为 \(r=q-K^\top(y-p)\in\operatorname{range}G\)，所以 \(K^\top c=r\)，修复后的 \(\bar x\) 精确可行。任意其他修正 c' 满足 \(K^\top c'=r\) 时，\(c'-c\in\ker K^\top\) 而 \(c\in\operatorname{range}K\)，故 c 是唯一最小范数修正，且
\[
 \|c\|^2=r^\top G^\dagger r.
\]
若 \(\operatorname{rank}G>0\)，有已证明的 \(\alpha\le\lambda_{\min}^+(G)\)、\(\alpha>0\)，则 \(\|c\|\le\|r\|/\sqrt\alpha\)。此处最小正特征值界只用于估计大小，精确修复本身不依赖数值特征值求解。rank 0 的兼容情形 r=0、c=0，单独处理。

令 \(P_N=I-KG^\dagger K^\top\)，它是 \(\ker K^\top\) 的正交投影。由 (2)、(7) 得
\[
 \bar x-x_*=P_N(y-p)=P_N(y-x_*),\quad
 J(\bar x)-J(x_*)=\tfrac12\|P_N(y-p)\|^2.                  \tag{8}
\]
因此修复不放大到最优点的距离，但小 residual 本身不证明小优化误差：\(y=x_*+v\)、\(v\in\ker K^\top\) 时 r=0，误差却可任意大。

特别地，若候选严格具有共同对偶提升形式 \(y=p+K\ell\)，则 (7) 给 \(\bar x=x_*\)，不论 \(\ell\) 是如何近似算得的。F64 上执行一次 matrix product 只产生一个近似 proposal，不能凭代码形式认定其存储值满足这个精确等式。必须把它的实际偏差纳入 (8)。精确 residual solve 也不是免费：它本质上仍解同一 Gram 系统，不能借“修复”命名宣称免去了全局线性代数。

### 奇异 Gram 不要求实现 Moore–Penrose 逆

可以对 \(Gz=r\) 做精确值域核验并选一个 RREF free-zero 解，再取 c=Kz；任意两个解的差在 ker G，物理修正相同。或者选 G 的秩 \(r_0\) 个独立列 I：\(K_I\) 满列秩、\(A=G_{II}\succ0\)，且 \(\operatorname{range}K_I=\operatorname{range}K\)。求 \(Az_I=r_I\)，取 \(c=K_Iz_I\)。在完整相容性成立时，这满足全部原约束；仍须核 \(K^\top c=r\)，不能只验证挑出的子约束。

## 4. 陈旧 owner 消息留下的误差及其可核上界

假设各物理块的实际 proposal 为
\(y_s=p_s+K_s\ell_s+e_s\)，其中 e_s 包含数值构造、存储或其他已定量的误差。取一个共同锚 \(\ell\)，令
\[
 d_s=K_s(\ell_s-\ell)+e_s,\qquad y=p+K\ell+d.
\]
精确修复后由 (8) 得
\[
 \bar x-x_*=P_Nd,\quad
 J(\bar x)-J(x_*)=\tfrac12\|P_Nd\|^2
 \le\tfrac12\sum_s(\|K_s\|_{\rm op}\omega_s+\eta_s)^2,      \tag{9}
\]
其中 \(\|\ell_s-\ell\|\le\omega_s\)、\(\|e_s\|\le\eta_s\) 必须真成立。能精确取得 d 时，用 \(\|d\|\) 更紧。不能仅凭时间戳年龄给 omega_s；还需迭代位移界或实际共同锚差。相同 target、K、p 版本是前提。

一个精确代数反例说明“可行”与“最小范数”的区别：\(K=(1,1)^\top,p=0,b=2\)，两个物理 owner 分别用 \(\ell_1=0,\ell_2=2\)，得到 y=(0,2)。其 residual 已为 0，所以修复不改变 y；最优点却是 (1,1)，目标差为 1。没有任何测量噪声，也不能把两个旧对偶向量看成一个共同向量。

如需消掉这一剩余误差，有两条准确表述的路线：重新用同一 \(\ell\) 和同版 K/p 生成精确提升后修复；或再消掉已识别的 \(P_N(y-p)\)，其结果同样是直接构造 x_*。前者要求一个共同版本提交，后者需要额外投影/全局信息；都不是任意乱序消息直接相加即最优。

## 5. 近似或陈旧消息可用于下界，不能代替精确最终残差

令 \(a_s=K_s^\top p_s,G_s=K_s^\top K_s\)，并定义
\(h_s(\ell)=a_s^\top\ell+\ell^\top G_s\ell/2\)。按 (6)，\(L(\ell)=\ell^\top b-\sum_s h_s(\ell)\)。同版固定数据下，旧点 \(\ell_s\) 到共同点 \(\ell\) 的展开是精确的：
\[
 h_s(\ell)=h_s(\ell_s)+(a_s+G_s\ell_s)^\top\Delta_s
                   +\tfrac12\Delta_s^\top G_s\Delta_s,
 \quad\Delta_s=\ell-\ell_s.                                \tag{10}
\]
如果旧值上界为 U_s、旧梯度估计 \(\widehat g_s\) 误差范数至多 eta_s、\(G_s\preceq L_sI\)，则
\[
 h_s(\ell)\le U_s+\widehat g_s^\top\Delta_s+
                   \eta_s\|\Delta_s\|+\tfrac12L_s\|\Delta_s\|^2.
\]
可取 \(L_s\ge\|K_s\|_F^2\)。将这些上界相加并从 \(\ell^\top b\) 的下界扣除，得到合法 L_safe。所有范数、点积与求和需有向包围或精确有理数；误差不明确的普通 F64 值不是上/下界。

亦可使用聚合误差：若 \(\|\widehat q-q\|\le\eta_q\)、\(\|\widehat G-G\|_{op}\le\eta_G\)，则
\[
 L(\ell)\ge\widehat q^\top\ell-\tfrac12\ell^\top\widehat G\ell
                    -\eta_q\|\ell\|-\tfrac12\eta_G\|\ell\|^2. \tag{11}
\]
这些界允许低精度、陈旧但有有效误差记录的消息。遗漏 owner 必须用其完整贡献界代替，不能置零。准确的 source hash 不能证明数值误差界本身正确。

最终精确可行需要真实冻结 K/b 下的 exact residual。若先求近似 z，令 \(\xi=r-Gz\)（精确评价），则 y+Kz 的 residual 正是 xi；再精确解 \(Gt=\xi\)，才能由 y+Kz+Kt 保证零 residual。仅有 \(\|\xi\|\le\varepsilon>0\) 不够。若只收到含未知扰动的 K/b 而没有可验证的真值，不能保证真约束：同一个含噪观测可对应两个不同的标量目标，单个 x 无法同时满足。该情形只能声明误差/slab 保证。

## 6. 存储转换后的 residual、保护裕量和 native 边界

必须区分四个对象：精确实数/有理数解、实际存储的 F64 proposal、实际存储的 F32 rows、native 浮点计算的输出。对后两种存储值，先从原 bits 精确解释其二进制实数值，再计算 residual；不能把 F64 dot 恰好返回零当作等式证明。

即使 K/b 本身可精确存储，也未必存在 F32 可行点：约束 \(3x=1\) 的唯一实数解是 \(1/3\)，任何有限二进制浮点都不能表示。精确有理修复只保证其有理数输出可行，不能承诺 cast 后仍等式可行。本稿不扩展到一般格算法或复杂性问题。

设理想修复结果为 \(\bar x\)，最终存储值为 w，\(e=w-\bar x\)。则
\[
 K^\top w-b=K^\top e,\qquad
 |(K^\top e)_j|\le\sum_a|K_{aj}|\varepsilon_a             \tag{12}
\]
只要逐坐标 \(|e_a|\le\varepsilon_a\)。也有 \(\|K^\top e\|\le\|K\|_{op}\|e\|\)。最强的验收方式是直接对实际 w 的 bits 精确计算全部 \(K^\top w-b\)，分别返回零、非零或有向区间；非零不得裁成零。

若 \(w_a=\operatorname{RN32}(z_a)\) 且输出有限、采用 round-to-nearest-even，则可用 \(|w_a-z_a|\le2^{-24}|z_a|+2^{-150}\)。若 z 是 F64 proposal 而非真实 \(\bar x\)，还须加上已证明的 \(|z_a-\bar x_a|\)，不能省略。也可直接用 \(K^\top w-b=(K^\top z-b)+K^\top(w-z)\)，把 z 的真实 residual 纳入验收。overflow/NaN/Inf 必须拒绝，不能应用有限值误差式。

对于允许误差的保护 slab \(|k_j^\top x-b_j|\le\epsilon_j\)，若写入前有
\[
 |k_j^\top z-b_j|\le\epsilon_j-m_j,\quad
 0\le m_j\le\epsilon_j,\quad
 \sum_a|K_{aj}|\varepsilon_a\le m_j,
\]
则写入后的 w 满足同一 slab，其中 epsilon_a 此处包围 w−z。若验收量是 native 输出差，还须有明确针对该量的额外误差界 \(\eta_j\)，并将最后一门改为 \(\sum_a|K_{aj}|\varepsilon_a+\eta_j\le m_j\)。当保护量是 candidate−parent 的 native 差时，eta_j 必须覆盖两端的计算误差及所采用基准的差别，不能只计 candidate 一端。逐点 observed residual 不自动成为全前缀的统一 eta。

等式 \(\epsilon_j=0\) 不能靠非零舍入上界证明精确可行，只能实际精确验零或有特殊结构证明。若改用 slab，须明确改后的合同；等式最优值与 (3)/(5) 不再自动适用该 slab 的任意可行点。对不可行 w，恒等式是
\[
 J(w)-J(x_*)=\tfrac12\|w-x_*\|^2+\ell_*^\top(K^\top w-b),
\]
故存储值出现比等式最优值更小的范数，并不推翻该最优值，也不证明达到了同一目标。

现有六对整数 LayerNorm 核直接使用实际 stored candidate−parent 的精确差。只要其 checkpoint、三行/outside、LN 语义等独立来源前提成立，其理想 LayerNorm/exact-softmax 包络不要求 proposal 是精确最优解或精确等式可行点。它同时也不提供缺失的全前缀 native eta。

## 7. 可审阅的提交路线与必要成本

建议的后续实现合同是一个明确的最终提交阶段，而不是假定全程异步状态始终可行：

1. 冻结 K/p/b、物理坐标 owner 覆盖、候选实际 y_s bytes、dtype、共同输入版本。exact 值或有效包围须有来源；不把缺失 owner 的贡献置零。
2. 聚合精确 \(r=b-\sum_sK_s^\top y_s\)，独立核 q 的可达性。按第3节求一个精确 Gram 修正，或明确报告位预算/可达性失败。
3. 把同一修正向量及输入/epoch 身份送各 owner，用其固定 K_s 构造局部修正。得到精确有理版本时核全部等式；得到 F32 版本时按第6节从最终 bits 重新核 residual 和约定门。
4. 只有所有必需块完成且共同版本一致，才把该组合声明为提交状态。途中只更新部分块的状态不继承最终可行性。这里是逻辑组合状态的合同，不是已经实现的跨机器原子事务。
5. 已证明可行后，按 (5) 的共同对偶 gap 或 (9) 给优化误差。目标值、范数、native 保持和 LayerNorm 包络分别报告，不相互替代。

设 S 个非空物理块、d 个特征坐标、m 个约束、k 个 head 行。以下是数值项/算术量账本，不是测得网络字节或运行时间：

- 一次固定几何 setup 可由每 owner 发送 \(G_s\) 的 \(m(m+1)/2\) 个有理数，以及需要时 \(K_s^\top p_s\) 的 km 个数；同版 G 可在后续同几何目标中复用。每 owner 必须保留所有相关约束列，不能只发送对角块。
- 一次修复：上传 residual 贡献 Skm 项；向每个 owner 交付同一修正向量 Skm 项；独立验最终 residual 再上传 Skm 项。合计 3Skm 逻辑数值项，未含 source/epoch/确认/错误记录或重传。共同对偶锚若尚未分发另计 Skm；局部目标和 gap 上界各一个总标量时另计 2S。
- 三次 dense 矩阵乘向量/多 RHS pass 的主要乘法量为 3kdm，另有加法、目标和 gap 的额外点积/范数、安装、哈希、I/O、序列化和精确求解。setup Gram 的主要乘法量为 \(d\,m(m+1)/2\)，不含特征本身取得和校验。缓存精确因子可以复用，但其取得、存储和校验不能记成零。
- 朴素 exact elimination 的量级为 \(O(m^3+km^2)\) 次有理算术，秩约简可减少系统规模；每次算术的位成本另计。实际字节由规范整数分子/分母编码决定，不可把一个有理数统一按 8 B 计算。

直接从精确 q 求 x_* 可能比先构造近似 y 再修复更便宜。异步 proposal 的用途可以是提供早期有效下界、增量状态或预估，而是否降低总成本必须另有相同目标、同来源、同验收门的实测。本文没有证明去中心化速度胜利，也没有省去全局一致输入、最终反馈或来源验证成本。

## 8. 有理数据、有限位工作与接口准入

冻结的有限 F32/F64 bits 可精确解释成有理数；这不代表已知有限个输入/答案就能识别历史权重，也不代表 F64 运算自动成为精确有理运算。真实输入的维数、整数位长、编码和所有源字段仍应在未来 adapter 前置核验。

精确求解在有限有理输入上有有限代数路线。例如先清分母使正定独立子系统变成整数矩阵 A，且 \(|A_{ij}|\le2^{H_A}\)。若其阶数为 r_0>0，Hadamard 不等式给
\[
 1\le|\det A|\le r_0^{r_0/2}\,2^{r_0H_A}.
\]
伴随矩阵的每个余子式受相应 \((r_0-1)\) 阶界控制；结合整数 RHS 的显式位长，Cramer 表达式给输出分子/分母的有限上界。r_0=1 的空余子式为 1，rank 0 已另行处理。该输出界不自动约束任意实现全部临时整数；未来 exact elimination 仍需选定算法、bit/work cap，并如实保留超界失败，而不能把上式当作任意 Python Fraction 程序的资源证明。

例如 K 的各项若是有限 F32，可写 \(K=2^{-149}U\)、\(|U_{aj}|<2^{277}\)，于是整数 Gram \(U^\top U\) 的每项绝对值小于 \(d\,2^{554}\)。这给输入位规模，不保证良好条件数、不保证修正小，也不使行列式分母必为 2 的幂。共同 geometry 的精确因子和元数据缓存也有实际容量和传输成本。

当前稿只提出条件明确的纠正路线：正确 ownership 下的 exact Gram/对偶下界；对任意 proposal 的最小范数 residual 修复；陈旧混合留下的 nullspace 误差；cast 后的真实 residual 与保护裕量。现有 typed contract 的维数 cap、已冻结 KL 科学目标/候选、旧模型前向和数组验收均保持原定义；任何新 solver 或新数值预算都须另版审阅，本文没有派发它们。
