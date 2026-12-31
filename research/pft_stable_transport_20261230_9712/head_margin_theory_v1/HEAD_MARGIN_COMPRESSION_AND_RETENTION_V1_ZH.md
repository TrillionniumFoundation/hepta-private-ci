# HEAD_MARGIN_COMPRESSION_AND_RETENTION_V1_ZH

## 1. 目的、范围和执行状态

本文独立推导一个固定输出头编辑方法的数学依据：在 body 固定、只有 k 条输出 logit 行可编辑时，精确压缩全词表 margin 约束；用共同保护子空间构造有限维最小范数 QP 与 Gramian；分别给出条件 softmax KL 保持界和可达更新半径的关系。

这些是标准线性代数、凸二次规划、方差界及 KL 链式法则在指定接口上的应用，不主张新的基础数学发现。不从已知输入/答案识别历史全权重，不把解析约束维度压缩当成实际训练速度证明。

本稿是下一版方法说明，**不修改当前 Pythia V2 科学协议、源、求解器或接受门**。本任务没有读取实际模型权重、LayerNorm 参数、NPZ 或隐藏向量，没有运行优化器、模型、图、测试或云任务。只有官方源码/既有公开配置读取、符号推导、元数据核验及文件保全。

## 2. 固定合同与记号

词表大小 V，隐藏维数 d；对每个固定前缀 x_i，body 给出同一个向量 h_i∈R^d。父输出为 z_i^0=W_0h_i+a_0，bias a_0 固定；无 bias 时取零。这里 h_i 已经是最终送入输出线性层的特征。

选择有序可编辑行集 J，|J|=k≥1；J 的补集非空。P_J 把 k 行嵌回 V 行。编辑为 ΔW=P_JΔW_J，目标 token y_i∈J，要求正 margin γ_i>0。全部 logit 用相同词表、合法选项集合和评分语义比较。为免混淆，决策 margin 记 γ_i，LayerNorm affine scale 另记 g_LN。

核心假设是对同一前缀，父与候选的 body、输入表示及 h_i 完全相同，且 J 外的输出行不变。物理上必须禁止输出头编辑经 tied embedding、tensor/storage alias、参数化 hook 或同步写入改变 body。只写“最后一层编辑”或配置文件写 tie_word_embeddings=false 并不能替代实际 tensor 身份门。

本数学对象首先是**存储系数按实数解释的固定线性映射**。F32/BF16 乘加、量化写入、不同 GEMM 路径和非确定性执行另需误差界或独立 native 接受，不自动服从所有实数等式。

## 3. 全词表 margin 的精确压缩

令
$$
m_i=\max_{j\notin J}z_{ij}^0.
$$
J 的补集非空且有限，故 m_i 存在。记 e_y 为 J 内目标行的标准基向量。完整要求
$$
z_{iy}^0+\Delta w_y^\top h_i
\ \ge\ \gamma_i+z_{ij}^0+\Delta w_j^\top h_i
\quad\text{对每个 }j\ne y
$$
中，J 外 Δw_j=0。因此它**等价于**以下 k 条：

1. 对全部未编辑行的一条：
$$
\Delta w_y^\top h_i\ge
\gamma_i+m_i-z_{iy}^0.
$$
2. 对其余 k−1 条可编辑行，逐条保留：
$$
(\Delta w_y-\Delta w_j)^\top h_i\ge
\gamma_i+z_{ij}^0-z_{iy}^0,\qquad j\in J\setminus\{y\}.
$$

证明：全部未编辑行的不等式成立，当且仅当其中最大的固定右侧成立；其余可编辑行的右侧依赖待求参数，不能用父模型中某一条最大竞争项取代。合并这两部分即覆盖所有 j≠y。反向代入逐条成立，故没有松弛或遗漏。未编辑最大值的 ties 不影响等价，因为只使用其数值。

对 V=50,304、k=3、n=12，完整系统原有 12×50,303=603,636 条成对不等式，压缩后有 12×3=36 条。这是约束数等价，**不是实测运行次数或速度比**。仍要取得父特征/父 logits 并准确扫描每个前缀的全部未编辑合法行来得到 m_i。不能用只含“常见竞争 token”的 top-k 近似替代精确最大值。

边界须显式处理：

- 若 y_i∉J，上述目标行变量和“每前缀 k 条基”结构不成立，须另写合同。
- 若 J 是整个词表，不存在 m_i，只有 k−1 条差分约束，其公共平移方向不受 margin 约束。
- 若某前缀的合法未编辑集合为空，同样不能保留这条外部最大值行。
- 若允许改变 bias，可增加相应变量，但范数/保护/Gramian 都要重定义。
- 若 mask、temperature 或 processors 改变，必须先证明目标评分仍符合本线性合同；这里不默认其成立。
- 在原生浮点中，未改行系数相同也不能独立保证计算输出逐位不变。native max/接受需在其执行合同中复核，或把相应误差计入 margin。

## 4. 精确保护投影与 Kronecker 约束

保护特征 K∈R^(d×p)，要求 ΔW_JK=0。取 N∈R^(d×s) 为 ker(Kᵀ) 的**精确正交基**，即 NᵀN=I_s，s=d−rank(K)。所有精确保护编辑唯一写为
$$
\Delta W_J=UN^\top,\quad U\in\mathbb R^{k\times s}.
$$
Frobenius 范数保持：
$$
\|\Delta W\|_F^2=\|UN^\top\|_F^2=\|U\|_F^2.
$$
行选择 P_J 也是等距嵌入。算子范数同样有 $\|\Delta W\|_{\mathrm{op}}=\|U\|_{\mathrm{op}}$，包括零子空间的自然约定。

令 r_i=Nᵀh_i，u 按 U 的 k 行依次拼接。每条压缩约束 α=(i,a) 的 channel 法线为
$$
d_{i,0}=e_{y_i},\qquad d_{i,j}=e_{y_i}-e_j.
$$
于是
$$
C_\alpha=d_{i,a}^\top\otimes r_i^\top,\qquad Cu\ge b.
$$
b 使用上一节对应右侧，不能把已保护后的 r_i 代入父 logits 而丢失其他固定贡献。

对应 Gramian
$$
S=CC^\top,\qquad
S_{\alpha\beta}
=(d_{i,a}^\top d_{\ell,b})(r_i^\top r_\ell).
$$
因此可以分开计算 channel 内积和投影特征 Gramian，再组合约束矩阵的作用。这没有取消构造/验证 N、读取 h_i、形成 r_i、求 channel/feature 内积或传输统计的成本。

若使用非正交基 B，则 ΔW_J=VBᵀ 的范数是 tr(VBᵀBVᵀ)，不能继续把坐标范数当物理 Frobenius 范数。此时须使用该正定坐标 metric，或先做可信等距变换。数值 SVD 阈值生成的近似 N 也不自动满足精确保护；原 K 残差、存储与执行误差仍须独立核验。

### 4.1 秩与 SPD 的完整条件

对固定 i，集合
$$
\{e_{y_i}\}\cup\{e_{y_i}-e_j:j\ne y_i,\ j\in J\}
$$
是 R^k 的一组基：由 e_j=e_{y_i}−(e_{y_i}−e_j) 可以生成全部标准基，且共有 k 个向量。故每个前缀的 k 条 C 行恰好张成 R^k⊗span{r_i}。全部行的线性空间为
$$
\operatorname{rowspan}(C)
=\mathbb R^k\otimes\operatorname{span}\{r_1,\ldots,r_n\},
$$
从而
$$
\operatorname{rank}(C)
=k\,\operatorname{rank}[r_1\ \cdots\ r_n].
$$

所以本完整压缩系统的 C 满**行**秩，当且仅当 r_1,…,r_n 线性独立；这要求 s≥n。此时 S≻0。列满秩不是这里的替代条件。若删掉某类约束、补集为空或目标不在 J，上述精确秩式须重新证明。

C 满行秩还使任意 b 的系统 Cu=b 有解，因此 Cu≥b 的实数可行性成立；它不保证指定的小范数预算、F32 可表达性或实际模型接受。若 r_i 相关，S 只保证半正定，约束仍可能可行，但不能预设 S 可逆。

## 5. 最小范数 QP、对偶和等式候选

在同一精确保护坐标中定义
$$
\min_u \frac12\|u\|_2^2\quad\text{s.t. }Cu\ge b. \tag{QP}
$$
若可行集非空，它是闭凸多面体；二次目标 coercive，故最优解存在，严格凸性保证 u_* 唯一。即使 C 不满秩，primal 唯一仍成立。

拉格朗日函数为
$$
\mathcal L(u,\lambda)=\tfrac12\|u\|^2+\lambda^\top(b-Cu),
\qquad\lambda\ge0.
$$
对 u 极小化给 u=Cᵀλ，因此对偶为
$$
\max_{\lambda\ge0}\ b^\top\lambda-\tfrac12\lambda^\top S\lambda.
$$
最优点满足
$$
Cu_*\ge b,\quad \lambda_*\ge0,\quad
u_*=C^\top\lambda_*,\quad
\lambda_*\odot(Cu_*-b)=0.
$$
乘子的存在可由最小范数投影的法锥条件和多面体法锥的活跃法线表示得到，不需把未验证的严格可行性暗作假设。C 满行秩时还可直接构造 Cu=b+1 的严格可行点；S≻0 使对偶严格凹，λ_* 也唯一。S 奇异时乘子可能不唯一，不能把某个任意表示称为唯一对偶。

若旧等式候选 u_eq 在**同一个** C、b、保护、范数和实数解释下可行，则
$$
\|u_*\|\le\|u_{\rm eq}\|.
$$
这不能预言严格改善，也不能把普通 F64/F32 等式残差过门直接当作本精确可行域的成员。

满行秩时 u_eq=CᵀS^-1b 可把所有约束恰好取等，但只有在 S^-1b≥0 时，它才直接满足该 QP 的 KKT。小型符号例：C 的两行为 (1,0)、(1,−1)，b=(1,0)。等式解是 (1,1)，QP 解为 (1,0)，范数确实更小。反之 C=I、b 各分量非负时，等式解就是 QP 解。因此本方法依据仅说明存在重新选择的余地，不承诺当前实验将变小或加速。上述例子为手工代数说明，没有运行任何求解器。

若未来用参数分块 Cell，可将 u 按同一坐标布局分块，C=[C_1 … C_L]，S=Σ C_lC_lᵀ，再由共同 λ 恢复 u_l=C_lᵀλ。但这里的 λ 还要满足非负与互补条件；不能直接把当前等式 Gramian/RREF solution 契约当作 QP solution，也不能把多个独立 full-target 最优解相加。

## 6. Softmax KL 的两个全局常数界

对同一个前缀，设父有限 logits z，候选 logits z+v，p=softmax(z)、q=softmax(z+v)，使用自然对数和 temperature 1。有限词表上 p、q 均严格正。令
$$
f(t)=\log\sum_jp_j e^{t v_j}.
$$
则 f(0)=0、f'(0)=E_p v，
$$
D_{\rm KL}(p\|q)=f(1)-f'(0)
=\int_0^1(1-t)f''(t)\,dt.
$$
以倾斜分布 p_t(j)=p_j e^{t v_j-f(t)} 计算，
$$
f''(t)=\operatorname{Var}_{p_t}(v).
$$
令 a=min_j v_j、b=max_j v_j。对 c=(a+b)/2，
$$
\operatorname{Var}_{p_t}(v)
=\min_c E_{p_t}(v-c)^2
\le (b-a)^2/4.
$$
积分得到
$$
\boxed{D_{\rm KL}(p\|q)\le \operatorname{osc}(v)^2/8.}
$$
另有 |v_j−v_l|=|(e_j−e_l)ᵀv|≤√2||v||_2，故
$$
\boxed{D_{\rm KL}(p\|q)\le \|v\|_2^2/4.}
$$

常数与方向均针对 p||q。统一平移 v=c1 时实际 KL=0，osc 界也为 0；二范数界可能较松。该推导不依赖“小扰动”的 Taylor 截断，也不是二阶近似。

它比较的是给定有限 logits 经数学 softmax 定义的完整分布；真实采样器若量化或舍入概率并产生零概率，也须另立分布误差合同。不同 mask、top-k/top-p 截断、repetition penalty 或其他 processors 可能改变支持或非线性评分，不能未经分析直接套原 logits 界。temperature T_temp>0 若为共同固定值，应先把 v 除以 T_temp；不在本合同中默认为 1 以外的值。

## 7. 特征分布、保护与经验结果的边界

对精确固定 body 和线性 head，v=ΔW h。因此对某个**明确给定的**前缀/特征分布 μ，
$$
E_\mu D_{\rm KL}
\le \frac14 E_\mu\|\Delta W h\|^2
=\frac14\operatorname{tr}(\Delta W\Sigma_\mu\Delta W^\top),
\quad
\Sigma_\mu=E_\mu[hh^\top].
$$
这是未中心化二阶矩；用协方差替换会遗漏均值项 μ_hμ_hᵀ。只有二阶矩存在时，上述有限右侧才有意义。进一步可用
$$
E_\mu D_{\rm KL}
\le \tfrac14\|\Sigma_\mu\|_{\rm op}\|\Delta W\|_F^2.
$$

有限样本的 Σ_hat 只给该经验分布下的数学界。没有额外的分布假设、采样设计及估计误差控制，不能将 12 个编辑前缀、32 个保护前缀或任何有限 panel 的平均值称为全部自然语言输入的总体保持界。

精确保护 ΔW K=0 对 span(K) 中的特征给 v=0。保护少数向量不等于保护整个输入空间；是否还能编辑由投影后 r_i 的可达性决定。这里同样不把有限样本结论外推为泛化质量。

## 8. 最终 LayerNorm 的条件全局范数界

考虑精确实数 LayerNorm，固定 affine 参数 g_LN、β_LN，ε_LN>0。对任意有限 x∈R^d，
$$
\mu=\frac1d\sum_jx_j,\quad
\sigma^2=\frac1d\sum_j(x_j-\mu)^2,\quad
\widehat x=\frac{x-\mu1}{\sqrt{\sigma^2+\varepsilon_{\rm LN}}}.
$$
这是使用分母 d 的方差。因
$$
\|\widehat x\|^2=\frac{d\sigma^2}{\sigma^2+\varepsilon_{\rm LN}}\le d,
$$
最终特征 h=g_LN⊙\widehat x+β_LN 满足
$$
\boxed{\|h\|_2\le H:=
\|g_{\rm LN}\|_\infty\sqrt d+\|\beta_{\rm LN}\|_2.}
$$
这一条件界对所有有限输入 x 成立，无需从有限前缀采样估计 H。它仍然需要固定实际 affine 参数；不能把初始化的 g=1、β=0 当作训练后参数。

于是对精确固定 head 的每个前缀，
$$
D_{\rm KL}\le \tfrac14 H^2\|\Delta W\|_{\rm op}^2
\le \tfrac14 H^2\|\Delta W\|_F^2.
$$
LayerNorm 是否恰好位于输出 head 之前是架构条件；如果之后还经过未纳入界的非线性或可变层，该结论必须修改。

### 8.1 官方源码核验和实际参数尚未读取

正常 GitHub 只读获取了 huggingface/transformers @v5.24.1 的
src/transformers/models/gpt_neox/modeling_gpt_neox.py：

- 原字节 26,557 B。
- Git blob 0ad1d221a997a530a4193675426dee4fddc2ef78。
- SHA-256 9368cb5bdcbc5703193a1e7c5ac0aa22ea6d167878ad8e09c31f185e668fe6ae。
- 本次读源码第 271 至 460 行；不声称完整模块或运行时证明。

此固定版本的 GPTNeoXModel 构造 final_layer_norm，并在输出 last_hidden_state 前应用；GPTNeoXForCausalLM 随后把 last_hidden_state 选择所需位置后送入 lm_head。get_output_embeddings 返回 lm_head。这是当前官方版本的路径，不能写成旧版 embed_out 字段。源里还声明输出/输入 embedding 的可绑权重键，因此未共享存储的运行时条件仍须核验。

另只读了本线程既有公开准备配置副本，698 B，SHA-256 f97f966a66c444890ed461fff2a51eefb15d74303df05b948124719f199b0b17：hidden_size=128、vocab_size=50304、tie_word_embeddings=false、layer_norm_eps=10^-5。其 torch_dtype/transformers_version 是模型资产元数据，不代表当前 actual 进程的 dtype 或已装版本。本次没有加载模型来验证这些字段的运行时对应。

官方来源：
- [固定 GPTNeoX 源](https://github.com/huggingface/transformers/blob/v5.24.1/src/transformers/models/gpt_neox/modeling_gpt_neox.py)
- [PyTorch LayerNorm 定义](https://docs.pytorch.org/docs/2.16/generated/torch.nn.LayerNorm.html)：仅用于核对 affine 公式、末维归一化和分母 d 的方差定义；不是当前实验安装版本的证明。

本次未读取真实 g_LN、β_LN，因此 H **未数值实例化**。也未建立 native LayerNorm 或 head 的统一舍入界，所以不能宣布当前 F32/BF16 实验已获得全输入保持保证。

### 8.2 原生算术的 η 必须有明确含义

若已另证同一前缀的实际 logit 差 v_native 满足
$$
v_{\rm native}=\Delta W h+e,\qquad \|e\|_2\le\eta,
$$
且 h 是上一节受 H 控制的实数特征，则
$$
D_{\rm KL}(\operatorname{softmax}z_{\rm parent,native}
\|\operatorname{softmax}z_{\rm new,native})
\le \tfrac14(H\|\Delta W\|_{\rm op}+\eta)^2.
$$
η 必须覆盖与本分解有关的存储、特征和两次 native 输出误差。它是整个 logit 差向量的二范数误差，不是未经维数转换的单 logit 最大误差。只在一个前缀测到的误差不能变成全前缀 η。若已有 ||h_native−h||≤η_h，还须计入 ||ΔW||_op η_h 及剩余输出计算误差。

或者，可以对已保存的实际有限 logits 直接使用第 6 节的 v_native；那只是对应已观察前缀的事后界。本稿没有取得或重算任何这类数组。

## 9. 序列 KL、greedy 和停止语义

给定同一个初始 prompt 分布，P、Q 分别是父/候选的自回归 softmax 序列分布，最大长度 T 固定。假设相同 token 支持及由共同前缀/EOS 决定的终止协议，或把 EOS 后补成共同吸收态。依赖不同模型内部量的额外停止门不能默认为相同转移。KL 链式法则给
$$
D_{\rm KL}(P_{1:T}\|Q_{1:T})
=\sum_{t=1}^T E_{X_{<t}\sim P}
D_{\rm KL}(p_t(\cdot|X_{<t})\|q_t(\cdot|X_{<t})).
$$
期望必须在父 P 的前缀分布下取，不能随意换成只含编辑样本的经验分布或候选 Q 的轨迹。

若每一步均有 ||h||≤H、同一个 η，则
$$
D_{\rm KL}(P_{1:T}\|Q_{1:T})
\le \frac T4(H\|\Delta W\|_{\rm op}+\eta)^2.
$$
更细的精确 body 界使用 Σ_seq=Σ_t E_P[h_th_tᵀ]，得到
tr(ΔWΣ_seqΔWᵀ)/4；若没有总体二阶矩，它仍只是条件定理。

因此 ρ≤2√ε/H 仅为**每前缀条件 KL≤ε** 的 Frobenius 半径充分条件。要使 T 步总序列 KL≤ε_seq，在 η=0、H>0 时需要
$$
\rho\le \frac{2\sqrt{\varepsilon_{\rm seq}}}{H\sqrt T}.
$$
有统一 η 时，可用 Hρ+η≤2√(ε_seq/T)。无限时域不能简单保留有限 T 的结论，需要可求和预算或其他终止控制。

greedy 不是 softmax 采样。小 KL 不能保证 argmax 不变：p=(1/2+a,1/2−a)，q=(1/2−a,1/2+a)，a>0，argmax 相反而 KL 随 a→0 趋于 0。不同确定性 greedy 输出的 Dirac 分布也不能套小 softmax KL 结论。

对拟编辑的有限目标序列，须在实际递归到达的每个目标前缀上有**正的 native margin**，并满足生成长度预算、每一步实际完成、EOS/stop/callback 同规则、cache/position/mask/processors 与特征一致，才能按前缀归纳得到目标 tokens。固定 12 个约束点不自动覆盖更长路径或所有输入；KL 保持和指定 greedy 路径接受是两个不同的命题。

## 10. 可达半径和保持充分半径的张力

定义
$$
\nu_*=\min\{\|u\|_2:Cu\ge b\},
$$
不可行时 ν_*=∞；以下半径 ρ≥0。若目标用能量值 min(1/2||u||²)，须先取该能量值两倍的平方根得到范数，再比较半径。由第 5 节存在性，
$$
\exists u:\ Cu\ge b,\ \|u\|\le\rho
\quad\Longleftrightarrow\quad \nu_*\le\rho.
$$
在精确正交保护坐标中，这也就是物理更新 Frobenius 半径的充要条件。

对任意 λ≥0，任一半径内可行 u 必满足
$$
\lambda^\top b
\le\lambda^\top Cu
\le \|C^\top\lambda\|\|u\|
\le\rho\|C^\top\lambda\|.
$$
若某个 λ 使左侧严格大于最后一项，即可排除该半径。若 Cᵀλ=0 而 λᵀb>0，则无任何可行更新。这是精确代数方向；浮点近似 λ、近零值或未绑定 b 不能直接升级为严格不可行结论。

在 H>0、η=0 的每前缀 KL 预算 ε 下，记保守半径
$$
\rho_{\rm suff}=\frac{2\sqrt\varepsilon}{H}.
$$
若 ν_*≤ρ_suff，精确 QP 最优解同时满足 margins 和该统一 KL 充分门。若 ν_*>ρ_suff，只能说“这个保守 Frobenius 球内没有所需 margin 解”，**不能证明真实 KL≤ε 的约束问题无解**。二范数/LayerNorm 界是单向上界，可能因分布权重、方向或 H 的保守性而松；球外仍可能具有较小真实 KL。算子范数充分集也可能比 Frobenius 球更大，不能将二者的半径问题混用。

若使用统一 η，充分门变为 Hρ+η≤2√ε；若右侧小于 η，该门没有非负半径解，仍不等于真实 KL 不可行。H=0 时不要除以 H：精确所有 h=0，head 编辑不能改变 logits；η=0 时 KL 为零，目标可行性由原目标是否已满足决定。

同理，序列总预算应用第 9 节带 √T 的半径或总体 Σ_seq，不得把单步半径不变地套到整个输出序列。

## 11. 接口、成本与下一版范围

这一推导减少的是明确受约束的线性系统，不删除原模型的特征获取成本，也不承诺 QP 比旧等式构造更快。未来真实流程须完整记录：

1. 同 parent/源/配置/词表/前缀下取得 body 特征与父 logits，固定未编辑最大值及其来源。
2. 编辑物理行与 tensor alias 检查，精确或有界保护基、投影和 Gramian 的构造/验证。
3. QP 可行性、非负乘子与互补条件的真实求解、失败、成本和数值残差。
4. F32/BF16 编码、存储重读、全部字段及 native margin/保护/范数检查。
5. 若宣称总体/序列保持，实际参数 H、η 或 Σ 的来源与适用前缀域；有限样本与总体证据不能互换。
6. Cell 统计传输、共同 λ 恢复、完整组合接受、I/O/CPU/wall/RSS 和未完成尝试；哈希或“没有 autograd”不能代替这些成本。

当前 typed Cell bridge V1 的 MAX_DIM=32，且其 parameter solution 是线性等式 Gramian 合同，**没有 QP 非负/互补契约**。36 条 margin 不能直接接入。原 Pythia 联合 44 约束也没有因本压缩定理自动得到 typed V1 准入。任何新增维数/解类型/预算都须新版本、单独源审与有限新资格，不能借理论文稿悄然放宽当前冻结门。

本稿不改变当前 V2 候选数量、模型前向次数、实验目标或派发计划。当前不存在本方法的新增候选、实测 norm 改善、实际 KL 或性能结果。

## 12. 独立边界复核和保全

greedy_and_frontier 在本稿写作期间给出一次纯数学短复核，未运行工具数值或模型：确认完整每前缀 k 法线的秩式、primal 唯一及满行秩 dual 唯一的条件、KL 的方向/常数，并特别指出序列总预算要带 √T。本文将这些条件全部显式列出；这条短消息不是完整源码资格或对最终全文的签署。主线程仍需全文复核本稿。

官方源原响应与精确文件身份另存在 SOURCE_ACQUISITION_V1.json、SOURCE_IDENTITIES_V1.json。首个未冻结的文本复制多出末尾换行，已在保存阶段依据原响应恢复为完全相同的 26,557 字节并通过原 Git blob/SHA；没有导入该源。source/prepared_public_config.json 是既有公开准备配置的逐字节副本，不包含任何权重。

所有新文件只在本任务独占目录与 Library 保全；不写 Git、不修改其他研究包。该成果是可审的理论文稿和有身份的架构读取，科学/优化/模型/旧测试/云执行计数全部为 0。



