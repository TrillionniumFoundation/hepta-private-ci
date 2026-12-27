# iid45/state23：Q147 行为修复的数学条件

本文件是下一项研究的分析，没有启动新求解、Actor或世界。它使用已曝光design161；fresh128不用于挑选编辑。原设计集里的iid_45与其他数据集同名world不能混同，输入必须绑定原manifest SHA `08dfa55d7572556e87145fb3a93a826c857a2729eb6174f171f9b43a6f88c585`。

## 1. 精确单状态反事实与闭包

固定BP4的trunk/core/Belief、有限DAG、mask、两law的概率、费用与终止值。记原策略为π；π*只在t=`iid_45/state23`取WAIT1，其余状态仍取π。原t取READ2。

只保留旧π的可达状态不够。WAIT会打开旧READ策略未到达的后继。最小充分根值保护域为：从全部161个root出发，分别沿π*和每个law的严格正概率边求闭包，再取两law并集。闭包内候选动作必须等于π*；零概率边不能误作支持。更强的选择是保护全部71433状态的原BP4动作，仅t例外。两方案必须在新协议中明确选定。

闭包充分性由DAG逆序归纳得出：终止值相同；选定动作及其正概率后继相同，后继值相同即得到本状态的 `Σp(V_child−fee)` 相同，直到root。因此该闭包条件确实实现保存的单状态反事实，不能用旧策略支持代替。

若保护全部状态，因DAG不会再访问t，对任何状态s还有

\[
V^{\pi^*}_l(s)-V^\pi_l(s)=\Pr_s^\pi(T_t<\infty)
\left[Q_l^\pi(t,WAIT)-V_l^\pi(t)\right].
\]

括号在两个law下已精确证明为正，分别约0.462649928676和0.475371567551。原root到达质量为1，所以根增益等于上述数值；其他世界的到达概率为零。该结论只针对固定有限图标量价值，不扩展为未见世界或真实交易保证。

## 2. 更宽的 BP4 参考优势条件

精确保留其余BP4动作可能过强。令候选策略为μ，固定参考值为已验证的完整V_BP4，定义

\[
e_l(s)=T_{\mu,l}V_{BP4,l}(s)-V_{BP4,l}(s),\qquad
\Delta_l=e_l+P_{\mu,l}\Delta_l.
\]

若候选自身每个law的正概率可达闭包上e_l≥0，则逆序归纳给每根Δ_l≥0。目标动作强制WAIT、目标优势严格正且候选有严格正到达质量时，该根严格改善。没有保持前缀到达质量和全部后缀动作时，不应声称增益恰等于旧one-step数值。

可用共同安全集 `S(s)={a: A_BP4,l(s,a)≥0 对两个law均成立}` 编译。原BP4动作的优势恒为0，所以逐状态S非空；target WAIT已在S内。按候选自身两law闭包找负优势状态，追加这些状态的保留条件，然后再检查新候选自己的闭包，才能避免遗漏新分支。若用两law并集上的共同安全集，这是比逐law实际支持更保守的充分条件。

实现时，target必须另加WAIT对**所有其他合法动作**的argmax条件。只把WAIT加入safe集合或指定为safe witness不够：原READ也是safe，现有编译器只要求witness超过unsafe动作，READ仍可能胜出。若还要保证原one-step大小的严格增益，须保护到t之前的原前缀以保持到达质量1，或另行证明候选的到达质量下界；单独让target head输出WAIT不保证它会被访问。

这是复用现有 `reach_constraints.py`、保存值Bellman核验和候选可达反例流程，把reference改为BP4，不能作为新发明。原P/R参考的981条比较并未要求不劣BP4；新Q147已经修复target但损害另4根，正好说明旧reference的充分条件不覆盖新保留目标。

safe-winner条件允许多个安全动作，整体是若干线性区域的并。固定一个safe witness可以得到凸内问题，但并非整个安全策略空间都凸。已选witness若改变，应记录条件变更，不能声称数值约束始终嵌套。候选可达优势非负也是充分而非必要条件；一些负局部优势可能被其他正贡献抵消。因此该内问题失败仍不证明root floor无解。

## 3. 核对 H49 的独立性

已重新逐字读取原Actor闭包并按原pins核验：`joint_deploy.py` 为4445字节、SHA256 `c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26`；`joint_task.py` 为12845字节、SHA256 `51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5`。原路径前缀是 `tools/hcsn/wsp_native_value_20261105/value_edit/vendor/frozen_joint/`，来源commit `5669aa349fde9eb0b6692dbfaa55a1b9897f6e69`。

`represent(public,state)`由固定core/public/state生成mass、bank、pub，不读network的Q三行。原predict为

\[
h_s=\tanh(W_1[pub,mass,bank]+b_1),\quad z=W_2h_s+b_2,
\quad \bar h_s=[h_s;1]\in\mathbb R^{49}.
\]

Q是W2/b2的前3行，B是第4行。因此同一固定state下，core/W1/b1/B不变时，H49在数学和该程序数据流上独立于Q。不同策略访问不同state，不能把这件事误说成未来状态分布也独立于Q。

不同机器/BLAS的F64字节一致性另需验证。完整Actor门应继续检查mass/bank，以及q[0,4,5]/belief/logit与固定BP4逐字相同。现有Q147 `full_replay` 已包含这些检查；不能因为源依赖独立即删除它们。

## 4. 147维线性域与真实 tie 规则

令 `x=vec(Q−Q_BP4)`。对动作a=1/2/3，向量v_s,a仅在对应49维块放H49；常数c_s,a为BP4该行实数点积。动作0/4/5的v为零，c是固定终止分数，保留原sigmoid、clip及数值契约。于是 `q_s,a(x)=v_s,a^T x+c_s,a`。

调用方mask后argmax，并列时取最小合法ID。希望选a_s时，每个其他合法b满足

\[
(v_{s,a_s}-v_{s,b})^Tx
\begin{cases}
>c_{s,b}-c_{s,a_s},&b<a_s,\\
\ge c_{s,b}-c_{s,a_s},&b>a_s.
\end{cases}
\]

对必须严格比较的行使用预声明正裕量；允许tie的行保留弱不等式和独立部署误差保护。两个完全固定的终止分数先按实际tie规则判断。若给所有行统一正margin，必须明确那只是保守内问题：STOP=0与两相反终止分数的有效零间隔tie可能被统一正margin排除。

可预声明参数盒 `|x_j|≤ρ_j`，得到线性可行域；随后最小化 `||Q−Q_BP4||²/2` 得到本修复的最小改动内解。此目标不同于先前向R投影，不得直接混比两目标值。若额外加入L2半径，完整域是凸二次/锥域，不再是纯LP。

singleton只排除完全同输入的强制联动，不保证线性可分。保持其余状态动作是上述不等式；保持其全部分数逐值相同则是更强的线性等式，会不必要地消耗编辑自由度。

## 5. F32 部署保护与可行/不可行证据

候选需存成真实F32完整checkpoint。预先冻结参数域，得到每坐标存储舍入界r_j与存储权重幅值界M_j。学习动作的一个充分误差预算为

\[
E_{s,a}\ge\sum_j|H_{s,j}|r_j+
\sum_j|H'_{s,j}-H_{s,j}|M_j+
\gamma_k\sum_j|H'_{s,j}|M_j+\epsilon_{underflow}.
\]

四项分别对应F32舍入、source与目标profile的表示迁移、F64 dot/add舍入及下溢；γ_k必须绑定实际运算数与数值假设。分数差需覆盖两端误差之和；严格比较另加正裕量。终止常数若用解析区间，使用不利端点；若用保存的实际Actor输出，则证明并检查其逐字不变。不得假定桌面H就是Colab的实际H。

**可行证据：** 冻结候选/非Q张量身份；对全部保护行检查合法mask、tie与部署余量；运行原Actor得到实际动作表；固定图的完整价值门通过。若声称最小范数，还应给出有效原始可行上界及对偶下界。单纯solver success或小KKT残差都不足够。

**不可行证据：** 对闭合线性系统Ax≥b，提供y≥0、A^T y=0、b^T y>0的Farkas见证，并用精确有理数或外包误差复核。所有参数盒与保留条件都必须包括在A/b。严格行可用预声明margin，或在有界参数域内最大化公共strict slack；弱行保持弱，不能把允许tie的零值误判失败。带L2球时需要相应锥/二次对偶证书。

保守内问题可行可以给充分证据，但其不可行不证明真实动作不可实现。要宣称指定行为不可行，应使包含真实可行集合的外松弛也不可行，或直接证明原精确问题无解。即使得到该证书，它仍只排除指定trunk/B、目标动作、保护条件、margin和参数域；不能推出任意根NDU改进都无解。

CEGAR若每轮真实部署保证已加入状态安全，则新的负优势反例必须是新状态/新law条件。重复出现已约束状态应视为数值或实现门失败，不应无限重复求解。新协议应预声明求解/Actor/DP预算和停止条件，完整保留拒绝的候选；没有自动改目标、调margin或扩大参数域的授权。

## 6. 完整状态输入上界与262144字节source限制

已本地核对原452520字节科学manifest的完整SHA，及161世界index/71433连续状态的覆盖。一个足以覆盖原Actor、全部图、BP4动作/精确值、旧P/R值、source H和migration证据的输入profile含815个原文件，加原manifest共 **55,401,146字节**。这是冻结文件的逐项字节和，不表示本轮已向Colab上传这些数据；明细见 `NEXT_REPAIR_INPUT_BUDGET.json`。

| 完整71433状态的结构 | 数量/字节上界 |
|---|---:|
| H49，F64数组 | 28,001,736字节 |
| 6位bool合法mask，按6字节存储 | 428,598字节 |
| 原动作，uint8 | 71,433字节 |
| 3个固定终止分数，F64 | 1,714,392字节 |
| 每状态至多5个比较 | 357,165行 |
| 若直接铺成357165×147的F64矩阵A | 420,026,040字节 |

可用共享H与 `(state, winner, loser)` 索引表示比较行，不必在传输时重复147个系数。求解器内部是否展开、复制矩阵仍需单独检查；上表不是峰值内存承诺。若采用闭包缩减输入，必须先从完整原图求得并验证闭包，证明所有正概率后继覆盖；不能为缩小payload任意删状态。

262144字节限制应只约束可执行source/单次请求，数据通过已验证的文件或artifact入口独立提供。若只能分片传递，64KiB原始片的base64为87384字节，加小型writer仍能留在source限制内；调用前测量完整UTF-8 source字节数，不能只看Python字符数。

原18,125,678字节H49 NPZ需要277个64KiB片。上述完整profile按文件逐一分片需要1481片；作为连续封装的理论下限为846片，实际archive另计header/压缩。优先一次受控artifact传输，避免大量source提交。若分片，每片固定offset/长度/SHA、create-only或同hash幂等写入；收齐后验证总长度与原整文件SHA，再允许 `np.load(..., allow_pickle=False)`。清单必须包括161世界完整身份、mask、动作、两law及必要源码，不能把“上传成功的一部分”视为全集。

先证明Colab运行时会话与文件持久性、路径及双端SHA。若每次source在不同临时环境，分片不能隐式拼接，输入门应保持未通过。认证ready仅是eligibility；分配回执、实际运行时身份及数值profile另行固定。新增计算优先Colab；不为换平台重跑已有实验。

## 7. 与已冻结Q147结果的关系

另一个本轮固定B实验已冻结候选 `a9324c360dba72b18e30fd30175176ed5b7b85b1d3937fcec6e28005b44b8e9f`，实际将目标READ2变成WAIT1，根增益恰等于保存的one-step数值；它同时使另外4个设计世界的根值下降，所以被拒绝并保留BP4。该结果见父任务恢复的 `Q147_SAVED_OUTPUT_SUMMARY.json` 和完整原输出。

这已证明某个共享Q147可以实际翻转目标，未证明它能同时满足完整保留条件。下一方法要检验的是BP4价值保护与目标修复能否共同实现，不能把这个已完成候选的失败重新标成新试验，也不能用已曝光fresh128来调整保护域、margin或候选。

## 8. 复用来源与本文件的状态

- 原Actor：`tools/hcsn/wsp_native_value_20261105/value_edit/vendor/frozen_joint/joint_deploy.py`、`joint_task.py`、`legacy_task.py`，原source pins与完整版本绑定已保留。
- 已有共同安全集/可达反例/固定witness：`qualification/wsp_fit53_matched161_autograd_20261217_2a7_v2/source/reach_constraints.py` 的 `reachable`、`safe_at`、`compile_choices`、`actual_margin`。
- 已有精确保存证据与单状态反事实：`qualification/wsp_saved_first_divergence_application_20261218_601614/`。
- 本次alias只提供已执行v1失败路径的有限恢复；v2完成状态仍unknown，不能算作新的成功实验。

本文件没有给出新的可行权重或不可行证书。它明确了两种可验证的修复目标、完整输入的保护范围、数值条件和相应证据要求，为下一份独立冻结协议提供依据。
