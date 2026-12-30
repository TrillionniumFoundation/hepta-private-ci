# Q96 非二进有理根修订：独立差分复核与关闭记录

## 1. 结论与身份

**结论：根作者的 v1r1 已闭合父版唯一已确定的 Q96 断言错误；本次范围内未发现必须继续修改的源码问题。结论仅为源码条件准入，不是十四行算术已经执行、八个错误副本已经被实际拒绝或运行时已准入。**

审阅对象为 `ndu_root/finite_probability_robust_dual_v1r1`，SOURCE_MANIFEST.json 为 5,188 B / `b9722302ee44da0685371ccbbb4567a44e63940011ff29b4b5d694846eda60cb`；完整 SOURCE_ORIGINALS.zip 为 184,141 B / `8d669d2ad6597b1f560e26bdbb769590b495ec0ab53749deb70ba9e19a86d6b6`，共 27 成员。父版 25de 的完整源码、清单与原错误均保留。

本次分工须明确：父版理论和参考核的作者是 ndu_theory_resume；本次修订作者是 root；本报告作者独立检查 root 的精确修订及其与父核的关系。它不把作者对父版的再次阅读冒称为另一位作者对整个父版的独立同行审阅。根此前对父版理论及三活动模块的全文审阅仍是另一份来源。

本次实际只进行了文件读取、字节比较、哈希、ZIP CRC/全集核对、JSON 解析与 AST 解析。没有导入或调用 dual_reference、dual_saved、dual_suite，也没有调用任何数学核、项目、H、云、模型或 Git。数值 actual 保持 null。

## 2. 完整差分和原件范围

STATIC_METADATA.json 记录本次真实完成的 115 项纯元数据关系。其范围为：

- 父版 21 个 payload 完整字节与父清单相等；新版本 26 个 payload 完整字节与新清单相等。
- 父版 21 个 payload 中恰有 20 件逐字不变，唯一变化是 `saved/dual_suite.py`：8,025 B / `8f24ac94ce3636a3c7728f65e4c6aa2071dfc15848cff58fe3a6f8d83ae19044` → 8,269 B / `3ba270adda788a000d71745b7d1ace6fba00cbae3640851ff3efa4e73a9f1db6`。
- 完整实际 diff 与 ROOT_TAU_CORRECTION.patch 的 1,174 B / `1e4f1509b7aec7a2f8d3226b86ea0ec2878b9b3f407b496830c93060767bcf0f` 逐字相等。
- AST 层面，suite 的 imports、常量、辅助函数及 `check_complete` 的其他语句未变；唯一旧 require 被替换为一个保留精确 S/G 的 require、一条 tau 端点赋值和一个 Q96 require。
- 新增五件仅为修订说明、修订元数据、精确 patch、完整父 ZIP 和父 MF；父输入、理论、两数值/保存核、14 案例和 8 负例全部原字。
- 两个完整 ZIP 分别为 27 与 22 成员，名称全集无重复、无遗漏、无额外文件，每件 CRC/完整解压字节与对应冻结原件相等；新包 7 个 Python 文件仅做 AST 解析，其中包括 4 份 inert provenance。

新 manifest 明确原 READSET.json、STATIC_METADATA.json 是父包历史记录。本报告不将其中 8,025 B 旧 suite 的 pin 当成当前版本。原父元数据不必为本次修订被篡改；新 manifest、ROOT_REVISION_METADATA 及本次读集承担当前版本身份。

READSET.json 给出所有全文阅读/完整保全文件的绝对原路径、保存路径和完整 pin。本报告完整阅读三活动模块、原始 FIXED_INPUTS、修订 patch/说明/元数据、接口、案例预期和未来实验合同；其他父理论及 provenance 的逐字不变性通过完整归档核对，不扩大为本轮重新全文审阅它们的声明。

## 3. 原错误为何必然发生

边界例固定

\[
p=(4/5,1/5),\quad v=(0,15/8),\quad h=1,\quad\beta=5/6.
\]

精确代数给出

\[
m=3/8,\quad \operatorname{Var}=9/16,\quad S=5/4,\quad
q^*=(1,0),\quad d(q^*\Vert p)=1/4,
\]

以及

\[
\tau^2=\beta^2-d/h=4/9,\qquad \tau=2/3,\qquad G=1/6.
\]

`dual_reference.root` 返回的是 Q96 二进网格端点，并非任意有理根的符号化表示。设 \(Q=2^{96}\)。因为 3 不整除 Q，不能存在整数 j 使 \(j/Q=2/3\)。因此父版要求保存的 tau 两端点都精确等于 2/3 的断言，必然拒绝该参考构造的正确输出。这是未执行前即可确定的源码错误；没有相应的实际失败进程，不应捏造失败 actual。

## 4. 新条件的充分性及调用顺序

由 \(Q\equiv1\pmod3\)，令

\[
k=(2Q-2)/3\in\mathbb Z,
\quad\tau_-={k\over Q}={2\over3}-{2\over3Q},
\quad\tau_+={k+1\over Q}={2\over3}+{1\over3Q}.
\]

于是

\[
\tau_-<2/3<\tau_+,\quad \tau_+-\tau_-=1/Q,
\quad \tau_-^2<4/9<\tau_+^2.
\]

这就是非二进有理根正确的相邻外向区间。没有降低精度、改变根构造或放宽平方证明。

修订后的 suite 在检查 tau 前先完整调用 `S.verify(inputs,result)`。其中 `square_record` 要求：完整四字段、bits 必须是精确 int 96、radicand 与原始候选散度精确相等、端点非负且均在 Q96 格上；非退化情形还要求宽度恰为 1/Q 且严格平方包围。边界例的 radicand 由独立的归一化散度恒等式得 4/9。随后新 suite 再核严格包含 2/3、相邻宽度和平方包含。因此新条件同时保证正确语义和唯一网格区间。

**不能把新增的三条不等式脱离前面的完整保存核单独称作 Q96 资格。** 仅有宽度和严格包含而没有网格条件时，也存在非网格端点；当前真实调用顺序没有这个漏洞。

S=5/4 是可精确二进表示的根，故原精确 S 关系保留。G 的有理运算得到 1/6，并没有要求 G 必须位于 Q96 网格，故精确 signed_G 关系也保留。tau 的非零宽度不妨碍有依据的概率值区间与精确合法 signed_G 相交为单点；此处没有把独立端点相关性错误地当作同一个数。

同一例的纯有理几何检查仍成立。候选取名义 p 时，目标为 3/8，故 gap=5/24。另一边

\[
{S\over2\beta}\left[\sum_i{(p_i-q_i^*)^2\over p_i}
+h(\beta-2/3)^2\right]
={3\over4}\left({1\over4}+{1\over36}\right)={5\over24}.
\]

这里使用解析有理值 2/3 的代数恒等式是合法的；错误只在把保存根网格的两端点强制等同于它。

## 5. 其余十四行的静态一致性审查

下表是对固定输入和代码断言的纸面核查，不是执行结果表。所有完整输入都在本报告保存的 FIXED_INPUTS.json 中。

| 固定行 | 对真实源码的核查与结果范围 |
|---|---|
| beta_zero | 分支在 tau/残差除法之前退化为 q=p、G=m；tau=None 与单根计数一致。m=15/32。 |
| constant_values | 方差 0、S=1、tau=1/2、G=3/8；没有非二进根单点断言。 |
| singleton | p=1、方差 0、G=−1/16；整球/盒判据用乘法而非除以 1−p，不引入除零。 |
| uniform16_flow | 完整 16 项 p=1/16，交替 0/1，方差 1/4、S=√2；使用外向平方区间，无精确根单点要求。 |
| rare_reference_legal_box | βD=17/32<1 保证整盒 q 合法；整仿射球却可包含 (−1/1000,1001/1000)，其散度 4/999<1/16。两类声明没有混用。 |
| initial_fixed_mu | 原 h0=1/2、β0=1/4 与 flow 参数分开；相同值跨度下的盒合法性成立，概率权重为固定半半。 |
| exact_support_boundary | 本次唯一修正；闭盒条件可取等，q 的第 1 项索引为零，不冒称严格正。 |
| off_box_raw_vs_probability | m=1、方差3、S=2、G=0，而 signed q 的高值权重为 −1/8；显式概率候选 (1,0) 的 tau=√(2/3)，概率目标为 1−√(2/3)>0，不允许与旧 G 静默互换。 |
| omitted_penalty | q=(3/4,1/4) 在半径平方1/4的球面，无惩罚线性值1/2；旧 G=3/2−√2/2>1/2。含 1/tau 的候选 API 没有将这个球面理论点当成运行候选。 |
| law_gradient | 真切向 g1−g0=1；错误替换 q1−q0=−1/(4√2)<0。第二 logit 的真导数1/4来自精确中心平方消去，不靠浮点差。 |
| cash_shift | omitted_penalty 的两个值各加3，pairwise 方差及 q 完全相同，g/G 每个端点分别精确加3；相同根调用输入保证保存端点关系。 |
| small_beta | β=1/64,h=1/16，S²=353/64；tau 严格正并远大于 Q96 网格。没有把非零小 beta 退化为零。 |
| nonuniform4 | 完整四项正 law 归一，m=47/128，方差2919/16384；βD=17/32<1，均值/方差的两条实现路径代数一致。 |
| bad_box_good_point | 当前常数值有合法 q=p，但声明盒 [0,4] 的高值坐标条件 margin 可为负；源码分别记录 point 与 whole-box，不互相替代。 |

off-box 行的概率 lower 严格正不是随意阈值。以 \(4/5<\sqrt{2/3}<5/6\) 对当前 Q96 端点作宽松包含，其候选目标下界至少 1/6；第一坐标斜率落在 [2/5,5/12]，第二坐标斜率更大，保守 residual 至多 1/60，因此 lower 至少 3/20。实际 Q96 区间更窄。此纸面论证说明 suite 的严格正断言与真实候选相容，并没有产生模拟输出。

一般源 API 的输入门并不承诺全部可接受有理输入都能完成固定精度残差：严格球内、tau 下端点正、8192-bit 中间量等仍可能安全拒绝。固定十四行没有发现上述必然失败。实际运行仍必须执行这些门并保留所有原件，不可从本报告预填 LOCAL_WIDTH_MET。

## 6. 八个错误副本及独立性

八个变异构造仍是父版原字，每个从完整 result deepcopy 起步，并在未来返回内保存完整错误副本和 ValueError 原因。正例先完整验收。逐项静态核对如下。

| 错误副本 | 独立保存核必需拒绝它的关系 |
|---|---|
| missing_complete_case | records 长度必须与完整 input cases 相等。 |
| whole_ball_falsely_called_probability | rare 行整球条件由 radius·(1−p)≤p 重算；严格 typed 全字段比较拒绝伪 True。 |
| q_substituted_for_g | law 行 g 的原始矩公式与 q 不同；跨例反号证据另保留。 |
| off_box_objective_silently_replaced | 独立 KKT residual 给严格正概率 lower，不能用 signed_G 的 [0,0] 替代。 |
| penalty_omitted_from_candidate_objective | 由候选 q、tau 和原 h/beta 重算的目标含 penalty；[1/2,1/2] 不相等。 |
| uncertified_collapsed_square_interval | omitted_penalty 的 S²=2 不可能是 Q96 有理单点平方；square_record 的单点条件拒绝。 |
| wrong_raw_first_moment | 独立原始一阶矩为1，与被改成0的 mean 不同。 |
| bool_masquerades_as_exact_count | candidate_calls 要求 type 为 int，True 不能冒充 1 或任何完整计数。 |

保存核不导入 producer，也不构造根；方差用 raw second moment−mean²，对照 producer 的 pairwise 公式。候选散度用归一化恒等式 Σq²/p−1，并另核平方距离。根只验证端点平方和网格。它没有独立重新解一个概率优化问题，而是在有限数据上验证 producer 提交的完整可行候选、KKT residual 及合法交集，故报告名称与结论必须保持这一范围。

14 行含一次 beta=0，计划代码路径为 27 个根构造，声明帽 28。一次正验加 8 个最多完整负验，对应最多 126 行与 243 平方 witness 检查；错误可能更早拒绝。这些只是源级上界，未记录为实际耗用。

## 7. 未闭合的外层与最终关闭决定

新 source 与未来合同仍明确 actual=null、producer/saved/root 执行标志 false、runtime wrapper 未实现。`dual_suite.check_complete` 只通过固定名称次序及数学关系判断，不替代未来外层对 FIXED_INPUTS 全字节 pin、完整 SOURCE/manifest、进程 normal、资源、source-before/after、日志与 archive 的准入。

因此：

1. 原 25de 的确定源码错误仍保留，不改写为实际运行失败或历史成功。
2. 本次 b972 修订在既定调用顺序下足以关闭该错误；20 个父 payload 和全部其他数学/输入/负例未变，未发现新的确定矛盾。
3. 本报告没有科学 actual，不保证未来 runtime、任一外部模型、Bellman 全图或 shared actor 通过。
4. 局部宽度目标仍为 1/1,000,000；不足时保留 BUDGET_HOLD，来源/保存失败仍是 FAILED。

当前可供 root 继续处理的状态是 **ADMIT_CONDITIONAL_SOURCE_ONLY_Q96_CORRECTION_CLOSED**。新增外层或正式运行须独立绑定本次唯一 MF，不能用父版 suite 或任意兼容源码替换。
