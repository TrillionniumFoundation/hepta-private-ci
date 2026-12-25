# 固定backbone的完整两token输出边界：构造定理与实施条件

2026-12-19。本文是条件证明与实际实验方案，不含新模型/模拟/远端执行。接续 [自回归答案边界](AUTOREGRESSIVE_OUTPUT_BOUNDARY_ZH.md)。旧两坐标log-prob实验及1e−6准则保持原样；新的离散文本轨迹实验不算旧门限通过。

## 1. 已有证据与尚未取得的量

当前父模型的完整结果文件是 /workspace/scratch/53fa14228509/audit/FULL_PARAMETER_INVERSE_RESULT.json，SHA ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d。其执行已经完成并恢复父状态，两个embedding分别出现在canonical参数及aliases记录中。

[固定loader](../calibration_forward/original_worker/natural_runtime.py)的SHA为91f2445dd3ae651906fc6712c3d79895e913bbd8fd47919a4a7a7a6550d9a450。load_model显式拒绝output-head带bias或与input embedding共享data_ptr；还核验128维、6层、4头，并固定CPU/F32/eager/eval/use_cache=False。原成功加载因此已经提供untied、无bias读出的实际资格证据，新实验仍应复核。

已核对的Transformers 4.57.3 modeling_gpt_neox.py原始快照在 /workspace/scratch/53fa14228509/audit/promoted_forward_source/modeling_gpt_neox.py，SHA 340a7b5beabde6b5531c3557a3340289f584966d99c6bf6df1a06409b66b0d98：backbone在final_layer_norm之后返回last_hidden_state；embed_out是无bias线性层，canonical logits直接由该hidden得到。类上的_tied_weights_keys声明本身不能代替实际storage是否共享的检查。

原config现已完整取回：/workspace/scratch/53fa14228509/audit/PYTHIA14M_EXACT_CONFIG.json，698字节，SHA为f97f966a66c444890ed461fff2a51eefb15d74303df05b948124719f199b0b17。其明确给出eos_token_id=0、bos_token_id=0、tie_word_embeddings=false、max_position_embeddings=2048、hidden_size=128、vocab_size=50304。因此预定轨迹固定为[285,0]，129长度在位置范围内。config的torch_dtype=float16及use_cache=true是原文件声明；实际新执行仍须沿用已资格化的CPU/F32/eager/use_cache=False路径，不能把配置声明当成运行dtype。原结果另已核验head_shape=[50304,128]。本次没有准入tokenizer字节，故只宣称确定token轨迹，不猜测token285的可见文本。

尚未观察新第二prefix的h2，因而没有证据断言实际H满行秩或安装后达到margin。下面证明说明要检验什么。

## 2. 精确定义

固定一个prompt token串x，长度L，目标新token轨迹为(y,e)，其中e是唯一停止EOS、y≠e；只在新生成token为e时停止。不给raw logits加processor，不采样，无工具或隐藏路由，允许至少两个新token。

固定backbone参数、输入embedding、所有buffers及执行模式。令
\[
h_1=\phi(x),\qquad h_2=\phi(x\Vert y),\qquad
H=\begin{bmatrix}h_1^\top\\h_2^\top\end{bmatrix}\in\mathbb R^{2\times d}.
\]
phi返回预测下一个token的最后位置、final-layer-normalized hidden。输出头为 \(W_0\in\mathbb R^{V\times d}\)，参考实数logits定义为 \(z_t=W_0h_t\)。有限固定bias也可纳入z并保持不动；当前已资格化模型无bias。

这里只改token y和e的两个head行，其他行及backbone固定。untied是必要的结构前提：若修改head同时修改input embedding，则h1或h2可能变化，此线性证明不能照搬。

## 3. 满行秩下的构造

给定设计margin \(\gamma_d>0\)，定义
\[
M_t=\max_{v=0,\ldots,V-1} z_t(v),\qquad
a_1=M_1+\gamma_d-z_1(y)>0,\quad
a_2=M_2+\gamma_d-z_2(e)>0.
\]
按列顺序[y,e]写 \(U=[\delta w_y,\delta w_e]\in\mathbb R^{d\times2}\)。
所需四个等式是
\[
HU=C,\qquad C=\begin{bmatrix}a_1&0\\0&a_2\end{bmatrix}.
\]
对角项提高正确token，两个零项保持另一可写token在交叉prefix上的旧logit。不能省略交叉条件，否则提高EOS可能先在第一步胜过y。

**定理。** 若rank(H)=2，则 \(G=HH^\top\succ0\)，且
\[
U_* = H^\top G^{-1}C
\]
只改变两个head行，就使两步各自的目标token对完整词表的所有竞争者有margin至少gamma_d。确定greedy输出完整(y,e)并在第二步停止。

证明：\(HU_*=C\)。第一prefix的y得分变为 \(M_1+\gamma_d\)，e及其他所有token的得分保持原值，均不超过M1。因此第一步唯一生成y。此后实际prefix恰为 \(x\Vert y\)；第二prefix的e变为 \(M_2+\gamma_d\)，y和其他token保持旧值，均不超过M2，所以第二步唯一生成e并停止。证毕。

定理不需要训练梯度；它需要真实获得h1、h2及两个prefix的完整词表读出。已知目标token索引本身不给出这些量。

## 4. 最小能量与可行性边界

U*唯一求解
\[
\min_{U:\ HU=C}\frac12\|U\|_F^2.
\]
任一可行U可写成 \(U_*+N\)，其中HN=0，且
\[
\langle U_*,N\rangle_F
=\operatorname{tr}(C^\top G^{-1}HN)=0.
\]
于是 \(\|U\|_F^2=\|U_*\|_F^2+\|N\|_F^2\)，等号只在N=0时成立。能量为
\[
\frac12\operatorname{tr}(C^\top G^{-1}C),\qquad
\|U_*\|_F\le \frac{\|C\|_F}{\sigma_{\min}(H)}.
\]

这是四个明确等式、固定backbone和两条可写行下的最小能量。它没有最小化所有可使greedy答案正确的head更新；例如某步原来已有足够margin，本构造仍将其提高到M+gamma_d。更没有全参数最优或历史权重恢复结论。

因为a1、a2都为正，C秩为2，所以本构造的HU=C要求rank(H)=2；若rank不足，此指定等式系统不可解，但不证明其他head/backbone更新无法生成该文本。近秩亏会放大更新范数和数值误差，必须报告条件数而不是把2×2系统等同于稳定。

若换成指定 \(Q\in\mathbb R^{d\times d}\succ0\)，目标为 \(\frac12\operatorname{tr}(U^\top Q U)\)，最小能量解为 \(U=Q^{-1}H^\top(HQ^{-1}H^\top)^{-1}C\)。Q的求解成本也要计入；拟议最小实验固定Q=I。


## 5. 有限精度与实际greedy是另一道门

实数定理的z、h、W须属于同一个参考读出定义。不能一边用canonical F32 logits，一边用F64线性头运算，然后把两者的基线差当成精确线性等式。拟议方案先把H32与W0,32的每个数值精确提升到F64，再作F64矩阵乘法得到 \(\widehat Z_{64}\)；不是先作F32乘法再提升结果。同时保留canonical F32旧logits，用该F64参考读出统一构造C，并报告二者差值。F64读出也经过舍入，不将它标为严格实数证书。

F64计算G和U仍有求解残差，不是严格实数认证。下面将已存H、提案和C视作实数数组定义残差；浮点计算这些残差也只是诊断。设实际安装增量为 \(\widetilde U=\widehat U+E\)，其中E是F32存储相对F64提案的误差；令 \(R=H\widehat U-C\)。在固定H的线性参考中，
\[
H\widetilde U=C+R+HE.
\]
因此第t步目标与另一可写竞争者的margin损失至多
\[
|R_{t,1}|+|R_{t,2}|+
\|h_t\|_2\bigl(\|E_{:,1}\|_2+\|E_{:,2}\|_2\bigr).
\]
其余竞争行没有参数更新误差。若C用已舍入的Z64构造，在可写集合S=[y,e]上参考是虚拟仿射读出 \(\widehat Z_{64,:,S}+H\widetilde U\)，其余列保持Z64；不能直接把它等同于精确的 \(H(W_{0,S}+\widetilde U^\top)^\top\)。若另外取得每个参考logit到实际计算logit的统一误差界eta_t，还需减2eta_t；该界须包含基线F64读出舍入、实际head内核以及任何hidden路径差异。这里没有取得这样的整词表严格界；实际margin检查应标为本次固定执行的数值证据。

为避免把边界舍入当成功，拟议方案在数据运行前固定设计margin1.0、实际验收margin0.5；不运行gamma网格，也不失败后降低阈值。新gamma定义与旧log-prob的1e−6目标没有等价关系。

安装后必须真正从x作确定greedy：先取完整词表argmax，若不是y，立即记轨迹失败；不能仍然teacher-force y再把第二步当真实生成。若第一步正确，才把实际输出y拼接到x，检验第二步argmax为e、两步实际margin均至少0.5且EOS停止。到长度上限仍未EOS算失败。

应使用相同的完整prefix、batch形状、mask、position与use_cache=False路径。每个prefix单独、无padding，明确全1 attention mask、0到长度−1的position/cache_position、past_key_values=None；不得凭旧128长度缓存代表新129长度prefix。canonical forward返回的最后一层hidden与该次全词表logits一起保存，避免另外一次backbone调用的路径差异被忽略。

[现有行安装接口](../calibration_forward/original_worker/natural_runtime.py)要求classes已排序。因此物理列按sort({y,e})排列；如果EOS<y，C不能直接按[y,e]的diag顺序交给它，而应通过token到列的映射设置 \(C_{1,j_y}=a_1,C_{2,j_e}=a_2\)。它执行RN64(parent_F32+delta_F64)后RN32，并检查未写head行和其他参数。

该接口本身没有完成全buffers/grad flags/training flags的保存；新实验需联合 [FullParameterIdentity](../full_parameter_inverse/parameter_identity.py)（SHA f9101a4de5443b852e964d0147c224cde5905bb13aba4c7b7affab71c24d9244）实施完整父状态核验和finally恢复。不能把只核head恢复写成全部模型状态已恢复。

## 6. F32有限可达集与离散文本事件

固定参数个数N、有限F32可选值、输入、buffers及完整确定性执行协议。将执行有定义且输出有限的参数集合记为 \(\Theta_{\rm ok}\)。它是有限集合，所以
\[
\widehat F(\Theta_{\rm ok})\subset\mathbb R^m
\]
也是有限集合。除这些有限个值外，其余指定实值向量都不可能被精确命中；若目标从连续、无原子分布中选取，精确命中的概率为0。

这是可达集的基数结论，不能用于判定某个已固定目标的近似可达性。若 \(\Theta_{\rm ok}\ne\varnothing\)，
\[
d(t)=\min_{\theta\in\Theta_{\rm ok}}\|\widehat F(\theta)-t\|
\]
存在；t不在像集时d(t)>0，但没有由有限性推出其大小的有用下界。尤其不能据此说本次1e−6容差不可达。旧目标本身是有限精度计算得到的固定向量，也不能直接套连续分布的概率断言。

只检查过12个冻结J路径点，不等于检查该路径的全部F32状态，更不等于检查全模型参数网格。此前未达标事实及原门限须完整保留。

完整离散文本是另外一个事件：参数落入逐prefix的目标argmax区域，就可精确输出有限token轨迹；不要求log-prob等于预选实值，更不要求softmax概率为1。连续参数中的正margin可行域非空，也不自动证明F32网格与它相交。本次实际RN32安装及greedy验收正是要检查一个具体候选网格点。

## 7. 保护与一般化的界限

这项两行构造仅保证所指定的两个prefix；它可能改变其他上下文，尤其EOS行的变化可能改变其他prompt的停止倾向。保护panel的前后测量不等于把保护约束放入求解。

若确需在固定保护hidden矩阵P上严格保持两行logits，还需 \(PU=0\)。令Pi为ker(P)的正交投影；仅当 \(H\Pi H^\top\succ0\) 时，才能用
\[
U=\Pi H^\top(H\Pi H^\top)^{-1}C
\]
得到兼顾这些等式的最小能量解。若P列满秩，Pi=0，当前非零C便不可能满足。这是另一个明确问题；本次最小方案不在观察结果后加入P、重挑panel或换解法。

同理，对T个固定prefix、可写token集合S，可令C每行只在该步目标token列非零，其值为旧全词表最大+gamma减原目标分数。rank(H)=T时 \(U=H^\top(HH^\top)^{-1}C\)给出同样条件构造；它要求真实T个hidden及完整竞争检查，T>d时不能继续假定满行秩。这里只提出两token实际检验，不把这个条件式当成任意长答案已被解决。

本文的parameter field是有限头矩阵中两行的增量。它依赖给定父模型及真实hidden/完整读出，给出受限场的存在性和选择；没有从输入与答案标签单独识别所有未知权重。也不需要把本例包装成已经解开一般未知权重FBSDE。


## 8. 单候选实际方案（待实现，未运行）

固定方案见 [TWO_TOKEN_HEAD_PROBE_PLAN.json](TWO_TOKEN_HEAD_PROBE_PLAN.json)。这是新实验的设计记录，还不是已经存在并运行的可执行harness。

1. 使用同一个已钉住的父模型和原calibration文件。只取adaptation row0、label285；不扫描其他prompt。固定原config的EOS0及位置上限2048，并在执行时核对；缺项或不符即拒绝。目标新token恰为[285,0]，已有prompt中的0不触发提前停止。
2. 对x和x拼接285分别作一次canonical full-model F32 forward，保存完整词表logits和该次返回的最后hidden；从同一F32父head精确提升F64，另作一次两行reference-readout矩阵乘法，统一构造参考Z64、G和C。
3. 一次固定F64 Gram求解；要求G有限、最小特征值正、condition(G)≤1e8，且 \( \|H\widehat U-C\|_F\le10^{-8}\max(1,\|C\|_F)\)。失败即记录，不换样本、gamma、ridge、伪逆或精修算法。
4. 在原父模型评估原protection_calibration的固定前16行，以batch16作一次canonical full-vocabulary forward。它是此前已曝光、已使用的同一16行保护panel，不是新留出集。
5. 只安装一次候选的两条head行；从真实greedy第1步开始验证，最多两次full-model forward。第一步不对即记轨迹失败，不在该分支teacher-force目标第二步。
6. 只要执行仍有定义且有限，就在同一已安装候选上评估同一16行保护panel（一次batch16）；即使目标轨迹未成功也不换候选。逐行报告保护NLL变化、完整词表top1变化、旧winner的实际margin、EOS top1，并汇总。任何异常保留已完成计数并进入恢复。
7. finally逐字恢复并核验全部参数、buffers、grad slots/flags和训练标志。父恢复失败绝不能标记complete；无自动重试、repair循环、best selection或额外质量集合。

保护panel在此是预先固定的诊断，没有用于构造或筛选候选。target_boundary_solved、protected_top1_preserved、parent_restored分别记录；保护未保持时，不能把目标命中称为“有保护的更新”。其结果也不给泛化证明。

完整两步路径的普通模型工作：2次parent-prefix、1次parent-protection、2次actual-greedy、1次candidate-protection，共6次forward、36个prompt、4610个input-token访问。第一步greedy失败时第二步不运行，实际变为5次/35个prompt/4481个token访问。更早门失败或异常按真实started/completed留账；loader两次probe另列。

除model forward，还必须记录输入/源码/J之外的实际文件读写（本实验不需要原全参数J）、H与G构造、F64全词表reference readout、求解、全部hash/字值检查、安装与恢复、panel指标和artifact成本。两行reference readout包含 \(2dV=12877824\) 个逻辑乘积；不能把hidden或完整词表竞争当免费数据。

目标prefix的完整F32 logits、H、G、C、提案/实际两行增量、Gram谱/残差和真实生成轨迹单独保存。父与候选的完整16×50304保护logits也各自保存，并附逐行NLL/argmax/margin/EOS指标及SHA/dtype/shape。单个F32保护logits数组为3219456字节，两份共6438912字节；分别写入artifact可满足既有4MiB单文件上限，并保留64MiB总输出预算。不得保存完整权重副本。

建议继续采用4CPU/8GiB/900秒、64MiB新输出预算及source-admitted一次启动；只保存小型两行增量，不保存完整模型或head副本。每个预算都是未来harness须实现的门，本文没有宣称它们已经执行。

目前已闭合实数条件构造、原架构证据及固定EOS/长度配置来源。新运行中的实际对象与源码准入、H的rank/condition、F32安装后的两token完整greedy、16行保护变化和恢复回执仍待这一新注册实验验证。它与旧1e−6两坐标任务分别记账。
