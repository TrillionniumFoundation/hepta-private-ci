# H2 音频反馈保持编辑：严格改善条件与有界候选接口

状态：纯数学、固定源码静读与已保存 JSON 的整数核；没有模型、codec、候选搜索、优化器或新的科学执行。本文只定义后继候选，所有实际新参数、搜索结果、资源通过与提交结果均为 unknown。

## 1. 固定前像与问题

接受前像始终是 checkpoint SHA256 95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2，功能标识 6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664；文本使用 encoder-memory 路由。不得把刚被拒的 912e92e5… 当接受前像。

源码定位：
- 接受模型 M：Git 281650ab9c84f747bf87d44b771c5837e12ae51b；新训练模型 fc39ac08d7fadf8fcb9d11e5c3ab8cb710e2ca7c 的 initial/policy/head/advance 推理定义相同。
- 实际 memory tree T：ae8ae423f7811f6b896e9da2039fe07a426b9b0f，build_tree_text_memory。
- Codec C：1e6ede5207f0a41ab642e5d551460e025e1b5f97，emit/decode/feedback/quality/joint_quality/fee/q32。
- 固定 32 行底线：9f25a11a0e0d1a8afb095de0cc92a9ab815aa225。
- 新训练实际 decision：bb2c8f21dadc37af6114e2b6adc66ad734f8e294；terminal：81e26a2b7158c2de2612f57f34adee41ff5435a7。

该 decision 原字显示：运行完成，CE 严格子门通过，8/32 行质量底线失败，最终 HOLD，全部文本差值为 0，接受前像未变。本文独立核了 32 行有理差值和真假，不据这两件小原件声称已完整接收新一轮全部媒体。

当前训练域有 8 个固定 context，每棵 H2 树为 76 次真实 emission、9 个 actor 节点、73 条 canonical 叶；每模态 19 次 emission。因此音频有 152 份、每份 N=16000 个 PCM 整数，合 2,432,000 个整数。本文的 s 指这 152 个发生位置，c(s) 指其 context；同 context 的目标 t_c 不随发生位置改变。

只冻结参数并不能自动证明推理原字一致；下文原字结论还要求同推理代码、同 dtype/backend/线程契约、相同输入下确定性，以及最终实际全输出核。本文不认证任何未核的跨环境 F32 等价。

## 2. Codec 的精确反馈等价类

当前音频 head 输出有限 F32，转为 Python float 后，codec 对每坐标计算
\[
y_j=\operatorname{round}_{even}(32767\,v_j).
\]
原合法输出范围为 [-32767,32767]，固定 mono/16kHz/int16 WAV，总原字节 32044。目标 WAV 的 int16 可以含 -32768；质量分母仍用完整跨度 65535。

第 k 个反馈区间为
\[
B_k=\{j:\lfloor16000k/15\rfloor\le j<\lfloor16000(k+1)/15\rfloor\},
\quad k=0,\ldots,14 .
\]
长度依次为 1066,1067,1067 的五次重复。当前 feedback 的该分量为 binary64 运算
\[
\mathrm{RN}_{64}\!\left(\frac{\sum_{j\in B_k}(y_j/32768)}{|B_k|}\right).
\tag{1}
\]

命题 1（精确反馈保持）。固定有效 WAV 长度、同一 codec 算术；若整数改动 z 满足每区间 \(\sum_{j\in B_k}z_j=0\)，且 y+z 仍在合法输出范围，则 15 个 binary64 反馈词及最后 valid=1 词全部相同。

证明。每个 y_j/32768 是精确 dyadic。任意区间部分和的整数分子绝对值至多 1067·32768=34963456<2^26，远小于 binary64 的精确整数范围；顺序相加没有舍入损失。加 shift=0 不改变数值。区间整数和相等使最后的除数、被除数相同，舍入结果逐字相同，包括零的正常符号约定。证毕。

反向说明：在此固定整数范围，两个不同区间和对应精确均值的距离至少 1/(32768·1067)>2^-26；[-1,1] 内一个 binary64 舍入单元宽度至多 2^-52。因此反馈 F64 词相同也强制区间整数和相同。该结论只说明当前反馈，不说明 flow 的可逆性：不同反馈也可能被 flow 映成同状态。

无 clip、无 wrap、固定长度、固定区间定义是必要合同。未来改成加窗、重采样、重叠区间或另一反馈函数时，不能继承本命题。实现可同时核区间整数和及实际 16 个 F64 反馈词。

## 3. H2 路径对应：保持的是数值状态与 law

命题 2。冻结 encoder/adapters、flow、policy、非音频 heads、memory route 与费用表；只改变音频 head 的实现。假定 152 个对应发生位置都得到原 PCM 加同一个固定 z，满足命题 1，所有结构完成状态不变。则按同一 action/innovation 路径对应，两棵训练树的 h0、c、h1、actor 概率 F32 词、合法菜单、整数 counts、非音频 payload 原字及叶概率/深度费用全部相同。

证明。initial 不读音频 head，故 h0 和 c 不变。root actor 只读 h0、remaining、mask；所有模态的完成标志不变，故菜单和 D16 计数相同。首动作非音频时 payload/反馈本来不变；首动作音频时命题 1 保反馈词。advance 只读 h、action、反馈、remaining、mask，不读 raw 字节或历史哈希。因此同路径 h1 相同，后续 actor/counts 相同，非音频 head 输入相同。第二步音频后没有新的控制状态。费用只按原深度取 (10,15,19)/64，故不变。证毕。

严格区别：audio-first 的 raw WAV 和 public_history_sha256 通常改变。T 的 key 是 root_key+(action,实际 raw)，不能声称完整 public 记录相同。固定无 clip 的平移 y↦y+z 是单射，所以相同/不同 audio raw 的等价关系被保持；新旧 history 分组通过路径同构对应。若策略或状态转换直接消费 raw key、完整字节内容或其摘要，上述数值不变证明不适用。

当前结论仅覆盖已声明的 H2 推理和显式费用模型，不自动覆盖更长时域、连续总体、真实实时 CPU/延迟费用或通用 recursive g。新增搜索/输出控制的物理计算成本须另外记账；不能由 fee(depth) 不变推断真实执行成本不变。counts 不变也不能被称为动态资源分配优于 static 的证据。

## 4. SSE、32 行底线与严格 CE

令 \(D_s=\|t_{c(s)}-y_s\|_2^2-\|t_{c(s)}-y_s-z\|_2^2\)。精确整数恒等式为
\[
D_s=2z^\top(t_{c(s)}-y_s)-\|z\|_2^2.
\tag{2}
\]
若同一反馈区间内 i<j，取 \(z_i=\sigma d,z_j=-\sigma d\)，其中 \(\sigma\in\{-1,1\},d\ge1\)，则
\[
G_s=(t_{c(s),i}-t_{c(s),j})-(y_{s,i}-y_{s,j}),\qquad
D_s=2d(\sigma G_s-d).
\tag{3}
\]
这里的 t/y/d 都是 PCM 整数；不能将 d 直接当成 head bias 或 tanh 前 logit 的增量。

命题 3（保守改善）。在命题 2 的同 law 条件下，若全部 152 个 \(D_s\ge0\)，则每 context 的 audio 期望质量不降，另外三个模态的期望质量相同，故对当前接受前像的 32 行 actual-law 底线全部保持。若有正概率且结构完整的叶保留了 \(D_s>0\) 的音频，则同一有限 law 的非量化 entropic CE 严格提高。

证明。codec 给出 audio \(q_s=1-\mathrm{SSE}_s/K\)，其中
\[
K=16000\cdot65535^2=68717379600000 .
\]
每叶只保留一份最终音频。其它三项 q 不变，joint gross utility \(G(q)=\sum_mq_m/8+\min_mq_m/2\) 单调，且 audio 增益至少贡献 \(D_s/(8K)\)。完整叶同费，故净收益逐叶不降，并在上述叶严格提高。有限正概率加权下，\(\mathbb E e^{-\eta R}\) 严格下降，\(\mathrm{CE}_\eta=-\eta^{-1}\log\mathbb E e^{-\eta R}\) 严格提高。证毕。

FAIL 的限制不能省略：T 对未完成叶使用固定净值 -1；仅改变这种叶的分量质量不一定改变净值。本轮固定域须真实核全部 canonical 叶完整。更一般命题只对正概率 complete 的严格改善作保证，不能丢弃失败概率。

点态 \(D_s\ge0\) 是充分条件，不是 32 行的必要条件。若 \(\rho_{ce}\) 是固定 law 下最终保留该 context 第 e 份音频的概率，\(\sum_e\rho_{ce}=1\)，则单一 audio 底线的精确条件为
\[
\sum_e\rho_{ce}D_{ce}\ge0
\iff 2z^\top(t_c-\bar y_c)\ge\|z\|_2^2,\quad
\bar y_c=\sum_e\rho_{ce}y_{ce}.
\tag{4}
\]
这允许部分发生位置变差，但不单独保证风险敏感 CE；实际 CE 严格门仍须独立检验。下面固定 selector 采用较强的全部发生位置保证。

旧 fixed-μ strict-all-B 的其它三项为相等，因此旧 B 仍不通过。新方案只可使用明确的新 CE∧32-floor 协议，不得追溯改写旧 B 或把相等宣称为严格改善。

## 5. 已预固定的低维 selector

这是训练集上的未来科学候选构造，尚未执行。所有目标只在离线选择/评分端；实际 forward 不接收 target、context ID 或预存目标 payload。

枚举每个反馈区间内 i<j 且 j-i 属于 [1,7,31,127,257,503] 的 pair。因为各区间长均大于 503，pair 数精确为
\[
6\cdot16000-15(1+7+31+127+257+503)=82110.
\]
每 pair 访问至多 152 个保存 PCM/训练目标差。若 \(\min_sG_s\ge2\)，取 \(\sigma=1\)；若 \(\max_sG_s\le-2\)，取 \(\sigma=-1\)；其它 pair 不进入菜单。两条件不可能同时成立。

令 \(g_{\min}=\min_s\sigma G_s\)。无 clip 容量为
\[
c_{\rm clip}=
\begin{cases}
\min_s(32767-y_{s,i},\,y_{s,j}+32767),&\sigma=1,\\
\min_s(y_{s,i}+32767,\,32767-y_{s,j}),&\sigma=-1.
\end{cases}
\]
取 \(d=\min(1024,\lfloor g_{\min}/2\rfloor,c_{\rm clip})\)。必须显式跳过 d<1：同号收益条件不能排除某个旧 PCM 已在边界使 cap=0。

有效 pair 的最坏收益精确为
\[
s_p=2d(g_{\min}-d)>0,\qquad s_p\ge2d^2 .
\tag{5}
\]
按 (s_p 降序,i 升序,j 升序,sign) 确定排序，依序最多选 64 个坐标互不相交的 pair。禁止用 dev/eval 的结果选 pair、d、停止点或此排序。

互不相交使式(2)的平方项直接分解，没有交叉项。令
\[
S=\sum_{p\in P}s_p,\qquad
D_{\min}=\min_s\sum_{p\in P}2d_p(\sigma_pG_{s,p}-d_p).
\]
则 \(D_{\min}\ge S>0\)（P 非空）。通常不等号严格：不能把逐 pair 最坏值相加冒称实际联合最小值。

参数界：
\[
|\operatorname{supp}z|\le128,\quad \|z\|_\infty\le1024,\quad
\|z\|_1\le2^{17},\quad \|z\|_2^2=2\sum_pd_p^2\le2^{27}.
\tag{6}
\]
这些是 PCM 空间的界，不是 bias 空间的 R8。normalized PCM 的 \(\|z/32768\|_2\le2^{-3/2}\) 也不能替代权重距离验收。

若后续 bias 实现将某 d 缩为正整数 d'≤d，式(5)仍为正，但须按 d' 重新计算 s_p/S/D_min。若删除 pair，也须重算，不能保留原完整菜单的收益证书。零 pair/实现失败只意味着此有限菜单未找到提案；不证明一般可行域为空，贪心也不是最大权匹配或全局 QP 的最优解。

## 6. 从 SSE 到当前 Q32 接受门

若全部叶完整且 \(D_{\min}>0\)，每叶净收益至少增加
\[
\delta=\frac{D_{\min}}{8K},\quad
8K=549739036800000.
\]
同一 law 下现金平移单调性给出 \(\mathrm{CE}_{new}-\mathrm{CE}_{old}\ge\delta\)。可用 S/(8K) 作保守下界。

两模型各自逐叶 Q32 舍入误差≤2^-33，entropic CE 在 sup-norm 下 1-Lipschitz，故量化 CE 差至少为 \(\delta-2^{-32}\)。令真实已算区间宽度总和
\(\omega=(U_{new}-L_{new})+(U_{old}-L_{old})\)，则
\[
L_{new}-U_{old}\ge\delta-2^{-32}-\omega.
\]
因此现有严格门 \(L_{new}-U_{old}>2^{-32}\) 的充分条件是
\[
\frac{S}{549739036800000}>2^{-31}+\omega .
\tag{7}
\]
这不是必要条件。忽略宽度时整数阈值为
\(D_{\min}>536854528125/2097152\approx255992.18756\)；
式(2)在整数零和 pair 下为偶数，首个可超阈值的偶整数是 255994。该整数仍需留实际区间宽度余量，不能直接写成最终通过。

非空解析例：取全部 152 份 y=0，所有八个训练目标在 64 个互不相交同-bin pair 上分别为 (+64,-64)，其它坐标 0。选 z=t，有 \(D_{\min}=S=524288\)，feedback 不变，32 行不降，δ 超过 2^-31。若实际包络满足 \(\omega<524288/(8K)-2^{-31}\)，严格门必过。它证明条件并非空集，不是当前权重或数据上存在这些 pair/bias 的证据。

## 7. 路径 A：实现为原 head2_b 的实际权重编辑

### 7.1 不能由 PCM 增量直接推出 bias 增量

原 audio head 为 \(v_{s,j}=\tanh(\mathrm{linear}_{F32}(x_s,w_j,b_j))\)，private x_s 由固定 h 与原 innovation 构成，与16000维PCM残差z不同。对两个 bias 作相反浮点增量，通常不会使所有 152 个 PCM 得到同一个相反整数增量：tanh 斜率、F32 仿射舍入、PCM 单元均随 s 变化。

理想精确实数模型中，令 I(k) 为满足 round_even(32767·tanh(a))=k 的 a 区间。它由 \([(k-1/2)/32767,(k+1/2)/32767]\cap[-1,1]\) 经 atanh 拉回；ties 的端点按 k 奇偶处理，±1 对应无穷端点。给定固定 w/x，存在可用 bias 的充要条件是
\[
[-4,4]\cap\bigcap_s\left(I(y_{s,j}+z_j)-w_j^\top x_s\right)\ne\varnothing .
\tag{8}
\]
这只是理想实数结论，不能认证当前 F32 linear/tanh 内核。实际一维可行集合与任意 backend 单调性目前没有形式证明。

### 7.2 预固定 F32 查询器是找候选，不是不可行性判定器

对原 F32 bias 的全部有限词使用单调整数 key：负数 bits 取逐位补，非负 bits 异或 0x80000000。[-4,4] 对应闭区间
\[
[0x3f7fffff,0xc0800000],
\]
共 2164260866 个词；-0 的 key=0x7fffffff，+0 的 key=0x80000000。两种零是不同 checkpoint 词，必须保留明确顺序或显式规范化，不能靠实数比较使搜索停滞。此区间不含 NaN/Inf；中点计算使用足够宽的整数。

对每个选定坐标 j 及正幅度 d，谓词为
\[
P_j(b)=\bigwedge_{s=1}^{152}\{q_{s,j}(b)\ge y_{s,j}+z_j\}.
\]
所有模型查询必须调用原完整 model.head(h,2,sigma)，不得用手写两行 linear 或另一 batch shape 假称原数值内核。量化使用与 codec 一样的 Python float 乘 32767 和 round；不能未经核实换成 Torch round。

先实际测 +4。以 low_key-1 为不执行的虚拟左界、+4 为已实测的右候选，最多 32 次二分足以把每个有效 key 区间缩至相邻，因为词数<2^32。上端 probe、最终坐标核、初始/最终完整 152 音频核都在 32 次之外。

若未证明实际谓词单调，P(+4)=false、候选 overshoot、或所有预固定幅度均未找到，都只能报告 not_found，不能给出不可行证书。即使搜索过程中其它 bias 同时改动可能影响具体 backend 的舍入行为，最后的完整实际核仍是唯一接受依据；不得把批量坐标独立性无条件当成硬件定理。

预固定幅度日程可取 max(1,d>>level)，level=0,…,10，重复幅度跳过。每 level 同时查询所有尚未成功的 pair 的≤128坐标；最多 1 上端+32 二分+1 坐标终核=34 批，每批152原 head。加初始和最终完整各1批，总上界
\[
152(11\cdot34+2)=57152
\tag{9}
\]
次完整 audio head 调用。失败前缀必须区分“调用进入”与“正常返回”计数；不能把完整成功上界反当未返回原语的计量。

只有同一 pair 的两个坐标在全部 152 份上同时精确等于 old±d 才可一起保留。最终组装所有保留 bias 后，必须核全部 2,432,000 个 PCM 整数，包含所有未选坐标；还须核未选 bias 原 F32 词不变。任一整体核失败则恢复/丢弃整个候选；若另设计删 pair 后重试，必须事前单独预算并重新完整核，不能悄悄增加查询。

局部 finally 只保证正常 Python 异常展开时恢复内存 bias，不能宣称 SIGKILL/主机丢失时执行了恢复。最终 checkpoint/结果出版必须仍受外层完成门保护。查询器的时间检查是合作式检查，单个 native head 或最后整数组合可能跨过 deadline；实际 normal process/CPU/RSS 限额需独立执行和观察，本文不授予资源通过。

即使最多128个 bias 且新旧各在[-4,4]，只得到物理权重距离平方≤128·8²=8192，并非 R8。若后继仍声明 R8，应另以完整实际 F32 词精确计算 \(\sum_j(b'_j-b_j)^2\le64\)，且以接受前像为中心。该门不能由式(6)代替。本路径尚未找到实际可行 bias，不能称架构已改或权重编辑已实现。

## 8. 路径 B：显式 codec-aware 整数残差控制

这是另一种新功能模型，不能在路径 A 失败后未经独立契约自动启用。保持旧 audio head 产生 v；先按原 codec 量化得到整数 y，检查 y+z 全在 [-32767,32767]，再送现有 codec
\[
r_j=\mathrm{RN}_{32}\bigl(\mathrm{RN}_{64}((y_j+z_j)/32767)\bigr).
\tag{10}
\]
新参数是共享稀疏整数 z；目标不进入 forward，原 codec 不修改。显式越界拒绝，不能 clip/wrap 后仍声称反馈保持。

在通常 IEEE round-to-nearest 的这两次转换条件下，令 q=y+z，\(|q|\le32767\)，则
\[
|r-q/32767|\le2^{-24}+2^{-53},\qquad
32767(2^{-24}+2^{-53})<2^{-9}<1/2 .
\]
有限 F32 r 乘整数32767至多需要39个有效二进制位，表示成 Python binary64 后乘积精确，无 F64 下溢风险。因此原 round_even 恢复 q；q=0 或 ±32767 也成立。实现仍须逐原输出验证该 roundtrip，不能由论文代替实际 backend/转换事实。

本路径改变输出控制/功能身份，不能只保存原 827123 词 checkpoint 并复用旧 functional ID。完整身份至少绑定原权重、z 的规范整数原件、路由控制源码、M/T/codec、布局和外围数值运行契约。未来状态中若出现越界，其语义和代价须明示；只证明152训练输出合法，不保证自然总体或所有未来 h 合法。不可把新增拒绝擅自解释成 T 原固定 FAIL=-1。

两路径都可以满足命题1–3，但实现类别、参数空间、资源与可部署身份不同。当前优先检查路径 A 是否能实现；路径 B 是另立的结构候选，不是旧 head2_b 方案已经成功的替代说法。

## 9. 最小可执行契约与明确的未知量

输入必须完整绑定接受前像95899/6d982、8个训练context顺序、目标原件SHA、152个action/innovation发生位置、每个原h16与PCM、M/T/codec原字和布局。baseline真实fullhead须先重现全部保存PCM，不能以 rejected proposal 或不同route的近似h代替。训练目标用于 selector；dev只在决定提交之后观察，不选参数。

独立保存：
1. 固定82110菜单/排序/64上限、所选pair/sign/d、每pair gmin/cap/score，以及所选z的15整数和与精确SSE收益；不隐藏零菜单或舍弃pair。
2. 原模型 bias 路径保存每次有界查询计数、F32 key/bias词、幅度日程、完成pair与失败原因；最终完整checkpoint差只允许已保留head2_b坐标。参数范数报告空间与中心；需要R8则单列验收。
3. 结构残差路径单列新参数/输出控制身份，不能复用路径A或旧模型身份。
4. 全152实际最终PCM精确 old+z、完整原字输出/feedback核；fresh baseline/candidate各8训练树，按路径对应核h/p/counts/非音频原字与结构完成，允许audio历史SHA变化。
5. 使用候选自己的真实完整law重算32行底线及原严格CE区间。点态/解析界只能辅助，不替代真实门；旧strict B仍原样报告。
6. 提交或HOLD决定完成后，仅一次保留模型的8个dev树后验报告；自然总体改善、开发集不降及成本效益均不自动成立。

32树/24树等具体计量必须服从实际最终W/P：此处建议fresh baseline8+candidate8+判后retained-dev8，共24树、1824实际head/decode。若加上式(9)查询，原head调用上界58976；不是在旧4CPU/8wall修复窗中自动获准。完整原中间head若全部落盘会非常大，候选源必须冻结必要原件/每件与总输出上限；不能口头声称保存所有中间fullhead。时间/CPU/内存/磁盘预算尚待独立资源包，超限应保未知/失败前缀，不放松门或重跑科学。

现阶段真实阻断是：尚无已观察的非空selector结果、尚无原bias实现可行性、尚无其新预算执行证据；但每项充分条件都可由固定整数数据与最终实际forward逐项验收。本文未运行82110枚举、未查询任何候选head、未改权重/codec/路由、未新作eval，也不把新协议写成旧B通过。
