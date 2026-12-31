# 有限基准总体的联合 NDU：完整枚举、缺失区间与前瞻评价

版本：V1。状态：SOURCE_ONLY。本文给出数学命题和新的评价合同，不改变旧 21-capture bank、旧 10/15 计划、任何已执行结果或原生求解器接口；未运行模型、求根、统计计算或媒体解码。

## 1. 对象、证据和结论边界

固定有限索引集 \(\mathcal D=\{1,\ldots,N\}\)，预先固定权重 \(w_i\geq0,\sum_iw_i=1\)，以及只依赖已观察过去输入的 cell 映射 \(c(i)\)。固定模型/参数、代码、数值环境、RNG 合同、评分规则、计划目录、费用、合法动作与可行预算。给每个索引和合法计划 \(a\) 定义成对收益 \(G_{ia}\in[-D_0,0]\)，其中 \(D_0>0\)。同一行必须来自同一 capture、同一窗口和同一冻结模型世代；四个视频误差不得从不同 capture 拼接。

令 \(I\) 按**人为声明的有限分布** \(w\) 随机取索引。完整枚举后，\(G_{Ia}\) 的概率律由所有行和权重精确定义。这不需要这些 capture 是 IID 样本：序列间相关、同一制作者或采集过程相关都不妨碍有限加权和的定义。但该对象不自动等于自然总体分布、不等于给定完整过去 \(X\) 的真实未来条件律，也不证明所有未来部署请求受其控制。

现有证据仅支持新候选总体的元数据身份：官方 Test-Dev 2017 split 文本列出 30 个名字；已取得的 metadata receipt 记录与旧 50 个名字交集为空，0 JPEG、0 解码、0 模型调用 [S10–S13]。“名字不同”不是独立性或无内容重叠证明。本文声明索引按该 split 文本顺序，\(w_i=1/30\)，每 capture 固定 window_start=0，过去帧 0–3、未来帧 4–7；像素、逐源使用条款、准备资格和新的实际输出均尚待单独执行门。

来源 README 的 Credits 与 Terms 使用不同许可表述，且要求查看 SOURCES.md；本文不作“全部图像 CC BY 4.0”的许可结论 [S12]。不能因某行下载、来源资格或评分失败而把其删除并重新归一化，亦不能改用另一窗口补足漂亮的样本数。

### 1.1 当前 15 计划的收益对象

计划 \(a=(m,k)\)，\(m\in\{\mathrm{absent,learned,copy}\}\)，\(k=0,\ldots,4\)。沿原评分合同 [S01,S06,S07]：

\[
G_{i,(m,k)}
=-\tfrac12 L^{\mathrm{image}}_{i,m}
-\tfrac18\left(\sum_{j=1}^{k}L^{\mathrm{video}}_{ij}+4-k\right).
\]

这里 absent 图像的损失 1 是计划语义；learned 使用实际原 decoder 重建的 frame 3 图像损失；copy 的损失 0 只有在实际复制输出与已授权 frame 3 目标及接收端读出合同确已核验时成立。视频前缀指对应未来帧 4–7 的同一条因果生成轨迹。每项合法损失在 \([0,1]\) 时 \(D_0=1\)。

**计划内缺省输出**与**本应观察而未观察的值**不同：前者可按已冻结 missing_loss=1 计分；后者必须保留未知/有效区间。一个 NaN、越界输出、丢失 PT、未确认完成的动作或不存在的评分，不能靠填 0、裁剪或更换 capture 变成合法观测。若失败收益也要进入完整部署效用，须在执行前定义其终态收益和全部费用；否则只给部分、条件性结论。

当前损失以冻结 scorer 产生的 binary64 字记录。把这些字解释为精确 dyadic 数，再使用明确的有理权重，能精确定义**记录分数的有限总体目标**；这不证明它与理想实数像素 MSE 没有舍入差。native 的向下 \(10^{-10}\) utility 量化是另一层目标身份，必须单独记录；不能把量化值、记录分数和理想实数评分混称一个精确值。

## 2. 完整枚举的 cell 律与矩

对 cell \(c\)，记 \(W_c=\sum_{i:c(i)=c}w_i\)。仅当 \(W_c>0\) 时定义
\(p_{i|c}=w_i/W_c\)，索引范围为 \(c(i)=c\)。于是

\[
\mu_{ca}=\sum_{i:c(i)=c}p_{i|c}G_{ia},\qquad
s_{ca}=\sum_{i:c(i)=c}p_{i|c}G_{ia}^2,\qquad
v_{ca}=s_{ca}-\mu_{ca}^2.
\]

这是有限分布的总体矩，方差分母就是总权重；不使用样本方差的 \(n-1\) 校正，不附加 Hoeffding/IID 置信措辞。完整配对向量还定义任意两个计划或视频分量的交叉矩，不能用独立边际相乘代替实际同 capture 配对。

若 cell 质量为零，则该条件律 **undefined/unavailable**，不是均值 0、方差 0。若过去尚未取得导致 cell 也未知，不能以 cell=0 代填；在成员归属确定前，只能保留全总体区间，或另行推导包含未知 cell 归属的集合界。

输出矩与效用都绑定 \((\mathcal D,w,c,\theta,\mathrm{RNG},\mathrm{score},a)\) 的版本。更换其中一项须重新建立身份、矩与费用；更新 SHA 本身不能使旧输出变成新世代观测。

## 3. 缺失观测的严格区间

本节对任一固定计划、任一非空 cell 或全总体成立。简记归一化权重为 \(p_i\)。假定每行有**真实有效**的区间
\(-D_0\leq\ell_i\leq G_i\leq u_i\leq0\)。已观察行可取 singleton；完全未知但已证明收益支持的行可取 \([-D_0,0]\)。若连该支持或失败收益都未建立，不能凭模型名称授予这个区间。

定义

\[
m_L=\sum_i p_i\ell_i,\quad m_U=\sum_i p_i u_i,\qquad
s_L=\sum_i p_i u_i^2,\quad s_U=\sum_i p_i\ell_i^2.
\]

则同时有

\[
\mu\in[m_L,m_U],\qquad
v\in[v_L,v_U],\quad
v_L=\max(0,s_L-m_L^2),\quad
v_U=\min(D_0^2/4,s_U-m_U^2).
\tag{1}
\]

**证明。** 线性加权给出均值界。负半轴上平方反序，故二阶矩在 \([s_L,s_U]\)。又 \(m_L\leq\mu\leq m_U\leq0\)，所以
\(m_U^2\leq\mu^2\leq m_L^2\)。由 \(v=E[G^2]-\mu^2\) 得两条差界。最后令 \(X=-G\in[0,D_0]\)，有 \(E[X^2]\leq D_0E[X]\)，故
\(v\leq E[X](D_0-E[X])\leq D_0^2/4\)，且 \(v\geq0\)。证毕。

这些是保守包围，不声称 \((m_L,v_U)\) 或 \((m_U,v_L)\) 可由同一组缺失值实现。只要区间非空且包含真实 \(G_i\)，必有 \(0\leq v_L\leq v\leq v_U\)；若计算产出相反关系，应判区间/数值/身份错误，不应强行交换上下界。所有 singleton 时 (1) 恢复真实有限矩。个别 \(p_i=0\) 无影响，但不得以“未成功”为理由把原正权重改成 0。

负域是公式的必要前提。例如任意符号区间内平方不再反序；此时必须先给出正确的逐项平方上下界，不能继续使用 \(s_L=\sum p_i u_i^2\)。本候选限定负收益域，不实现该扩展。

若原始分量损失只有 \([a_{ij},b_{ij}]\subset[0,1]\)，可沿固定非正线性评分得到每个计划的收益区间。被计划有意省略的输出使用固定损失 1；被计划要求却未成功观测的分量保持其有效区间。这一做法保留所有原权重和所有缺失原因。

## 4. 风险时间尺度与八层加 setup 的值界

为避免把费用或风险移到别的时钟，本节固定八个 generation 槽 \(j=0,\ldots,7\)，然后一个共同 setup 变换。记每层

\[
h_j(x)=x+\Delta_j\{\rho_jx+\lambda_j\log\cosh x\},\qquad g_j=h_j^{-1},
\]

其中 \(\Delta_j>0,\rho_j>\lambda_j\geq0\)。因此
\(h'_j(x)=1+\Delta_j(\rho_j+\lambda_j\tanh x)>0\)，逆存在且严格递增。setup 使用独立记号 \(h_s,g_s\)，须声明与 generation 的参数/时钟关系。

末层风险变换为

\[
\psi_j(v)=\beta_j\Delta_j\{\sqrt{1+v/\Delta_j}-1\},\qquad
\Phi_j(\mu,v)=\mu-\psi_j(v),\qquad\beta_j\geq0.
\tag{2}
\]

\(\Delta_j\) 不能省略。固定 paired terminal law 只在第 7 槽揭示一次；前七层后继确定，不因层数而再次加入同一终端方差。当前代码实际固定 \(\Delta=1,\rho=.02,\lambda=.005,\beta=.1,M=4,R=1/32\)，并使用参数 binary64 身份 [S04,S07]；理论符号不授权改变它们。

令 \(k_{ja}\geq0\) 是放在该层 RHS 的**已换算费用**，有有效上下界 \(k^L_{ja}\leq k_{ja}\leq k^U_{ja}\)。若源中字段是费率而步长不是 1，应先按合同乘 \(\Delta_j\)，不能直接复用 ticks 语义。费用在本定理中是该条件律下确定的标量；费用区间表示未知的确定数，不默认费用与收益独立。

由 (1) 和 (2) 的均值增、方差减关系：

\[
z^L_{7a}=m_{La}-\psi_7(v_{Ua})-k^U_{7a},\qquad
z^U_{7a}=m_{Ua}-\psi_7(v_{La})-k^L_{7a}.
\]

令 \(L_{7a}=g_7(z^L_{7a}),U_{7a}=g_7(z^U_{7a})\)，再逆序传播

\[
L_{ja}=g_j(L_{j+1,a}-k^U_{ja}),\quad
U_{ja}=g_j(U_{j+1,a}-k^L_{ja}),\quad j=6,\ldots,0.
\tag{3}
\]

若 setup 费用满足 \(s^L_a\leq s_a\leq s^U_a\)，完整值界为

\[
L_a=g_s(L_{0a}-s^U_a),\qquad
U_a=g_s(U_{0a}-s^L_a).
\tag{4}
\]

**证明。** \(\partial\Phi/\partial\mu=1\)，\(\partial\Phi/\partial v=-\beta/(2\sqrt{1+v/\Delta})\leq0\)。矩形虽可能不可达，仍包住实际 \(\Phi\)。减费用取相反端点，随后每个 \(g_j\) 递增；逐层归纳及 setup 的同一论证给出 \(L_a\leq J_a\leq U_a\)。证毕。

这里是 **8 次 generation inverse + 1 次 setup inverse**；terminal atom 本身不另算一层。cleanup/close 已按原合同加入末槽时，不再另扣一次。原预扣 reservation 与实际物理消费分列；费用同一项目不得重复扣，也不得因选 copy 抹掉此前已付编码/规划费。

### 4.1 合法闭盒与数值实现

上述实数逆在全线存在，不意味着现有有限 \(M\) native 接受任意区间端点。执行前必须证明真实终值、每层真实继续值、费用和 profile 位于同一合法闭盒及核合同。若调用原需要 atom 单调性的算法，还须满足其 \(\beta M\leq1\) 等条件；(1)–(4) 的矩形包围本身只需要本节明确的偏导方向，不代替该核的资格。

一个常用充分闭盒条件是：terminal atoms 在 \([-M,0]\)，\(\beta M\leq1\)，每层 RHS 成本 \(k\leq R\Delta\)，且 \(R\leq\rho M-\lambda\log\cosh M\)。此时在盒内
\(\partial\Phi/\partial G_i=p_i[1-\beta(G_i-\mu)/\sqrt{1+v/\Delta}]\geq p_i(1-\beta M)\geq0\)，故 atom-risk 的坐标单调性给 \(-M\leq\Phi\leq0\)，从而 \(h(-M)\leq\Phi-k\leq h(0)\)。它必须适用于 setup 在内的实际层；未知费用不能自动视为满足该式。

保守矩形端点可能超出 \(h_j([-M,0])\)，即便真实点在盒内。只有先建立真实闭盒，才可将 RHS 包围与 \(h_j([-M,0])\) 作有证明的交集，再求逆；空交集应报失败。不能将超域端点送入核后伪造区间，不能把不可达的端点组合伪装成原始 atom law。

精确数学包围与计算机向外舍入是两项证据。包括 \(p_i\)、平方/求和、减法、平方根、\(\log\cosh\)、逆、交集与 max 的每一步，都须精确有理处理或有依据的 outward interval。普通最近舍入、100 位数值接近、抽样测试通过均不能单独证明式 (1)–(4) 的计算机版本。若尚无证据，保留 mathematical_bound 与 numerical_enclosure_verified=false，不发布伪精确的 full-value bound。

### 4.2 未知或随机费用

原成功 native 的工作单位 \(W\)、失败 \(W=\mathrm{null}\)、host wall time、实际物理工作和 owner reservation 是不同观测。只在明确价格合同下把工作单位变成 setup 费；未计量的失败工作不能写 0。若有独立可核的有限工作上限，可形成费用区间；没有有限上限则不能给有限完整值/遗憾包围，仍可分开报告 generation 内容部分。

若费用本身随随机索引、失败事件或新信息变化，(3)–(4) 的“同一个确定标量费用”条件不成立。需把费用与收益的联合分支及揭示时点纳入新的、已冻结递推；不能将 \(E[k]\) 直接移出非线性风险/逆函数，也不能额外制造 setup 时钟。全体路径成功的条件报告不得冒充覆盖所有失败的部署效用。

## 5. 有限目录的 robust regret

令 \(\mathcal A\) 为在**同一信息、同一 owner 当前预算、同一合法动作/存储和 pending/frontier 合同**下共同可行的有限目录，至多 15 项。假定所有 \(a\in\mathcal A\) 同时已有完整值有效包围。对任意实际合法选择 \(\hat a\in\mathcal A\)：

\[
0\leq \max_{a\in\mathcal A}J_a-J_{\hat a}
\leq \max_{a\in\mathcal A}U_a-L_{\hat a}.
\tag{5}
\]

证明只用每个 \(J_a\leq U_a\) 及 \(J_{\hat a}\geq L_{\hat a}\)，不需要 IID。若选择时确有这些界、该计算已合法付费，则取最大 \(L_a\) 可最小化右端对选择项的依赖；本文未实现这种在线控制器。

若不同 capture 有不同可行集 \(\mathcal A_i\)，不得只对成功/有利行保留一个计划，再称它在统一总体上可行。须固定共同可行集，或明确比较合法映射 \(i\mapsto a_i\) 的策略类和信息结构。后验看过未来的 \(i\mapsto\arg\max_a G_{ia}\) 与只看过去 cell 的策略具有不同信息；其值只能作为另标明的 hindsight oracle。

输出和在线选择封存以后算出的 census 最优是后验诊断。它不能回写旧选择或充当原在线 controller 的输入，也不能免去它本身的 host/native/owner 开销。使用统一已付 setup 成本作 15 个 counterfactual 比较，必须标为该共同成本模型；不代表 15 条计划均真实执行过。省去未求的计划也不能伪造其 native 区间或令未知 \(W=0\)。

## 6. cell 汇总需要联合律，不能平均非线性效用

若事先冻结一个 cell 策略 \(a(c)\)，定义全总体 \(G_i=G_{i,a(c(i))}\)。完整联合律的矩满足

\[
\mu=\sum_c W_c\mu_c,\qquad
v=\sum_c W_c v_c+\sum_cW_c(\mu_c-\mu)^2.
\tag{6}
\]

证明：分别对 \(G\) 和 \(G^2\) 分组，再展开平方。第二项是 cell 间变化；直接平均 cell 方差会漏掉它。若使用同 profile、同一确定费用链和“在 cell 揭示前”的全局目标，应以该联合律进入 (2)–(4)，一般不是 \(\sum_cW_cJ_c\)。

符号反例：两个等权 cell，各自收益确定为 0 和 \(-D_0\)，取 \(\lambda=0,\beta>0\)、相同费用。每个 cell 方差为 0，但总体方差为 \(D_0^2/4>0\)，全局末层多出严格正风险扣减，不能等于两个 cell 效用的平均。即便风险为零，非线性 \(g\) 也可能破坏交换。

若在线已观察 cell 后才决策，条件 NDU 本来就是另一个信息时点的对象。平均这些条件效用可作为单独定义的报告指标，但不能称为同一全局 NDU。cell 相关费用和后继分支同样必须纳入联合合同。

特别是 frame 3 图像在完整过去 \(X\) 下已知。它在随机 capture 索引上变化，不意味着对该具体请求具有未来条件风险。本文“有限基准总体联合律”所包含的是索引不确定性；不得将它改称已识别的 \(P(\mathrm{future}\mid X)\)。

## 7. 旧 proxy、旧 paired census、新 paired census

已冻结旧 CellLaw 将 learned 图像损失替换为 cell 内均值点值，显式报告 estimated_image_risk_variance=0；四个视频误差保持同 capture 联合变化 [S02]。新完整 paired census 若使用每个 capture 的实际 learned 图像损失，目标映射发生变化。因此转移诊断至少分三份身份：

| 对象 | 图像项 | 视频项 | 合法解释 |
|---|---|---|---|
| 旧 deployed proxy | 旧 cell 均值点值 | 旧 paired 四误差 | 原在线经验模型 |
| 旧 paired census | 旧逐 capture 实际图像损失 | 原同 capture 四误差 | 旧有限数据的另一完整配对目标 |
| 新 paired census | 新逐 capture 实际图像损失/区间 | 新同 capture 四误差/区间 | 新有限总体评价目标 |

对相同计划、相同 cell 定义和相同归一化/量化约定，分别报告矩差，并有纯代数分解：

\[
\mu_{\rm new,paired}-\mu_{\rm old,proxy}
=(\mu_{\rm new,paired}-\mu_{\rm old,paired})
+(\mu_{\rm old,paired}-\mu_{\rm old,proxy}),
\]

方差亦可按相同加减法分解。第一项是两个有限总体间的事后差；第二项是同旧数据上目标映射的差。它们不是因果归因，也不是自然总体泛化界。copy/absent 图像常数时该图像映射差消失，但数据/模型/费用身份仍须相同。

旧 query 的 capture self-exclusion 与不支持 cell 的拒绝规则必须保留。新名字与旧名字不重叠只排除这份名单层面的同 ID，并不证明采集独立。旧单原子 cell 的经验方差为 0 也不能证明真实未来确定。cell 在某一总体为零质量时，其跨总体条件矩差为 unavailable，不能以 0 补齐。

全 census 能给这些**有限对象的**精确矩差或缺失区间差；没有自然分布假设时，不能将其升级为 B07 真实条件核的独立校准界。

## 8. 反例和不可省略的条件

1. **成功筛选改变总体。** 两个等权索引收益分别 \(-D_0,0\)，若第一行失败后删除，所得均值 0 不等于预先总体均值 \(-D_0/2\)。缺失项必须留权重和区间。
2. **配对被边际重组改变风险。** 两个分量具有相同边际损失时，同向与反向配对的加权和方差仍可不同；把四视频边际独立抽样或跨 capture 拼接不保留原联合 NDU。
3. **看过评分才选计划。** 对每行事后取最佳计划可超过所有过去可测策略；这是 hindsight oracle，并非已封存在线 policy 获得同等价值。
4. **费用未知不等于免费。** 内容输出相同而额外 setup 费 \(q>0\)，严格递增逆函数使净值变小；用 0 代替未记录的失败费用可以翻转比较。
5. **不共同可行。** copy 的内容得分为 0 不代表额外 3136 输出字节、retained bytes、owner 操作或 pending 条件必然可承受；跨不同可行集不能直接应用 (5) 或支配结论。
6. **cell 均值替换了图像随机变量。** 从旧 proxy 换到 paired image 会改变方差/协方差，即便数据和模型完全没变；这不是数据转移本身。

## 9. 实现前的边界与交付状态

现有 validator 固定 21 条 train bank，copy_graph 每组至多 5 计划、支持数至多 21、每层至多 128 [S01,S07]。新的 30 索引总体不授予放宽这些门；某个 cell 支持数超过 21 时，旧 ABI 就不可直接接收。新 census 只需有限加权矩的数学定义，实际 evaluator、outward 证明、分组/工作计费和资格必须另冻。不能通过更换 schema/SHA 或把计数隐藏在别处绕门。

本包交付的是定理、完整固定索引/权重、前瞻封存协议与来源 pins。没有新像素、完整 \(G_{ia}\)、已执行新选择、数值根或实际 regret。模型/旧 policy 已有身份可复用，但新数据/输出与全部预算仍须在真正执行前核验。所有旧不利质量结果、15 计划原实际和失败成本 NULL 保持原样。

## 10. 来源索引

完整路径、字节与 SHA256 见 SOURCE_PINS_V1.json。S01 原 return_contract；S02 旧 conditional_law；S03 旧 conditional_values；S04 原 portfolio_catalog；S05 Copy15 core candidate；S06 copy_catalog；S07 copy_graph；S08 copy_selector；S09 既有 compute-choice V2；S10 新 metadata receipt；S11 官方 split 文本；S12 archive README；S13 central-directory index（本包仅身份核验，不读取媒体）；S14 既有自然条件标定理论（作为不同假设对象）；S15 既有旧数据审计；S16 既有旧数据证据汇总；S17 Copy15 实际结果的 ROOT 已审范围。正文所有新证明均为本次纸面推导，独立 peer 的两条公式核对也只属纸面审阅。
