# 有限 h/fuel 控制的完整小图参考

状态 SOURCE_ONLY，actual=null；离线期间没有 AST、import、数学、CI、H、模型或项目执行。旧20例实际只属于其原来源，不能转成新包 PASS。此包不声称564节点合同、Q4梯度、真实四模态或共享神经actor训练已完成。

## 1. 精确目标与计费

每个请求根状态固定，外部μ=(1/2,1/2)。状态含n剩余Flow层、k reset fuel、b剩余资源及clock=(N−n)h。所有合法动作由完整原输入定义。

\[
Q_S=g-c_S,\quad Q_R=V_{\rm child}-c_R,\quad
Q_F=-c_{\rm pre}+\gamma G^+_{h,\beta}(p,V_{{\rm child},i}-c_{{\rm post},i}),
\qquad\gamma=(1+\rho h)^{-1}.
\]

Flow让n减一、clock增h、k不变，每条原子扣pre_units+post_units；Reset让k减一、n/clock不变，不退资源；Stop也扣自己的资源。全部费用非负。Reset不乘γ；随机post_fee必须在G+内部。setup_fee只在各请求初值外扣一次，然后按固定μ相加。n=0的合法Reset继续保留。

本包复用的是真正概率约束G+，其全域单调性不依赖signed q是否合法。不是旧H^-1/logcosh目标，不宣称h=.25、γ=.8就是连续时间极限。

## 2. 有限图存在性与策略验证

秩n(K+1)+k沿所有child严格下降。有限非空动作集且Stop总合法，自底向上唯一确定
\[
V^*(s)=\max_{a\in A(s)}Q_a(V^*),\qquad V^\pi(s)=Q_{\pi(s)}(V^\pi).
\]
由G+单调和有限归纳，任意完整确定性表π满足Vπ≤V*。逐状态取真实argmax得到同一个完整表π*，其所有状态值等于V*。故全部确定性表逐状态的最大值等于Bellman最优，固定μ根目标也由该表取得。这不证明压缩特征或共享线性/神经actor可表示π*。

存在定理中的真实argmax与源码OPTIMAL.chosen_action严格区分：后者只是first-max-lower展示提示，不能称精确最优反馈，也不能把OPTIMAL.value当该提示策略的own值。真正可执行的lower只来自完整枚举中的一个固定表，另存selected_own。

## 3. 含根区间与own-child规则

每条G+ Flow分别对全部child lower−post_fee和upper−post_fee调用点核，保存两端完整支持/根见证。全域单调保证夹住真实值；两端支持可不同。Stop精确；Reset两端减一次费用；γ非负使Flow区间可缩放。最优节点区间取[max action lower,max action upper]。

固定π则选本表对应动作的区间；其每个action deviation也只用本表自己的children。不能把optimal children拼进own下界。producer按递归memo构造，每张表有独立memo；reader按(n,k,id)顺序，从先前已验证同表child重建全部操作数，不import producer、不求根。

若child宽度≤d，G+两次点核给出的宽度保守≤d+2·2^-96，Flow再乘γ，Reset不增加宽度。这个先验传播不取代任何实际保存方程。

## 4. 完整枚举和接受口径

固定8图分别有32/4/2/2/3/4/32/2个完整表，共81；8个OPT表加81 own表共89。每表保存全部状态、全部合法动作、质量/费用分解、两端G+原输入及根、own/optimal值和全动作envelope，包括该策略初始不可达的状态。

全部策略逐状态max包络与Bellman包络必须非空相交。相交本身仅是必要一致性条件；充分性来自此前完整原方程、G+外向区间及无遗漏策略枚举。

选择initial.lower最大的完整own表（相等时按注册顺序），upper仍来自optimal.initial.upper。两者之差是这完整有限表类的conditional gap上界；≤1/1000才写TOLERANCE_MET，否则保留BUDGET_HOLD。没有神经全局最优或梯度声明。

## 5. 固定案例及精确关系

| case | 核查内容 | 策略数 |
|---|---|---:|
| two_stage_reset | 两层Flow、同层Reset和terminal Reset | 32 |
| own_vs_optimal | own child与optimal child不可混用；非零Stop/setup费用 | 4 |
| truncated_zero_nominal | β=4截断、p0、重复child、并列值 | 2 |
| noop_discount | 同质量等待的负效用折扣敏感性 | 2 |
| branch_cost_inside | 同child不同原子post_fee必须分别保留 | 3 |
| terminal_reset | n=0的付费Reset和不利Reset | 4 |
| beta_zero_full_graph | 完整第一图的β0期望分支 | 32 |
| exact_support_boundary | 正/零权重阈值的严格/弱不等式 | 2 |

own_vs_optimal的R:Flow,A:Stop有R=−37/80；偷用optimal A:Flow的child则R=−9/80。新增显式输入修订：S.Stop fee=1/32、units=1；request0 setup=1/64、request1 setup=1/32。这些不改节点/动作/策略数；旧INPUT完整blob和精确delta保留，原先全零费用的审阅不冒作新费用覆盖。

terminal_reset有R=−3/8、S=−1/4、固定μ根值−5/16，不能乘γ。exact_support_boundary里h=1/4、β=10/3、p=(1/2,1/2)、v=(-3/4,0)，低值单支撑P=1/2,M=16/9,H=1/4,τ=8/3；高值恰在零权重阈值，G+=−7/12，Q96值区间未必精确合并。以上是纸面关系，不是执行结果。

noop例S=−1/2、γ=4/5、cpre=1/20，Flow−Stop=(γ−1)S−cpre=1/20。质量没有提高；固定μ目标只增加这一请求贡献的一半。此是目标含义，不是生成质量或训练提升。γ=1/其他时间费应另立operator，不改本次目标。

## 6. 独立性和16负例

四个父纯核保持逐字。producer按raw moments选全部tie-prefix，reader按pairwise C、完整中心矩和平方端点核验。共享case_input只做输入/schema/图秩/资源/clock准入，不计算Bellman或风险。双方仍共享Python Fraction及部分输入合同，因此不称无共享代码。

MUTATIONS.json固定16个case/path/replacement或copy_from以及特定原谓词error.code。每份保存完整base关联和完整mutated object；reader另重建全部mutation，要求非no-op、无额外编辑，再由原完整谓词拒绝。只捕获声明的Rejected，不把任意程序异常当成功。

覆盖：p、p0映射、支持全集/索引、中心矩、根端点、非活动等号、点值、递归child、重复child不同费用、own→optimal child、Reset折扣/重复费用、完整policy删除、固定μ结果和伪造成功标签。未来实际仍须确认每个error.code和全部原件；作者未运行它们来挑选输入。

## 7. 结构计数、完整字节和资源

纸面结构计数：41节点、60动作槽、81完整policy、89表、682表节点、1049表动作；225次interval调用对应450次point（198 β0），其余252行各构造一根。它们是源码推算，不是测量。全部原支持前缀/根/负例均保留，输出采用compact JSON，仅去空白不删字段。

按上述对象数和有限两层Q96有理串，完整数学JSON预计为几MiB量级；这是未执行估算，不作完成保证。单case/negative硬帽3MiB，全部输出80MiB、128文件；源级代码约100KiB。若任一完整文件超过帽则失败保留前缀，不能截断、删case/action/prefix或调误差使其通过。真实CI必须报告各文件和总字节。

producer与saved分别独立一次进程：work120秒、close≤60秒、absolute180秒；CPU90/120秒、AS256MiB、oneCPU、nice≥15、FSIZE4MiB、NOFILE64。外部CI可用210秒/512MiB上限，源码更严格。8192-bit reduced Fraction/32768-bit根整数帽保留；合法输入不保证任何中间运算都在帽内。saved独立核root/prefix/coordinate完整inventory，其它显式原语计数仅核范围，不冒称重算Python内部工作量。

工作过期时先发布完整不可延长close tuple、安装hard alarm，再抛异常。普通失败也先close再保全。硬关闭只保证已经fsync的前缀及外部日志，不能保证RECEIPT等最后文件必存在。

## 8. 来源、执行及尚未闭合

固定INPUT整SHA、全部source before/after、原producer REQUEST/root review、PROCESS/manifest/receipt、真实exit0及完整stdout/空stderr逐项相连。saved独立全目录两遍完整读取，核所有原件SHA/token/EOF和无额外失败文件。其producer观察仅接受根授权的github_actions actual；没有虚构H或Colab身份。

source-only模板approved=false、actual=null。源码writer未来的passed仅代表其实际完成范围；producer写完整负例时仍标CREATED_NOT_VERIFIED，saved必须另跑。当前根可独立审读并在短boundedCI进行AST/两阶段实际；作者没有调用任何候选程序。原目标0b884/c76f、旧kernel实际及原564计划保持原字，各自范围不混淆。
