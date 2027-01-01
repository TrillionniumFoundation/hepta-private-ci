# 双折现 Laplace 严格区间核：独立全文静态审阅 V1

## 判定与范围

对固定 tree 19ed1d3f6f05eb8dd1f8dd91e0772dc21330dc30 的三件原文完成全文阅读及字节身份核对。没有发现需要先修源码的数学或入口接线阻断。可以据这些固定字节继续由根线程审定有限资格；本报告不授权执行，不代表已运行通过，也不确认外部观测来源。

核心 brownian_laplace_box.py：13517 B，SHA256 1c455927610a9c5c94ef55099e5a69d278014bbb16eb53233877793c6b663ddd，blob d84d0a304f1481802897e18881c0e071c321c84c；全文321行及末尾LF已读。理论/协议：10087 B，SHA256 fa43f1df8780bff3ce4fb3eb355a23b3ab0e1839fdbbaed852ab35b37c96a572，blob 54821271e67628dea18eb4786642a1c6966a0296。manifest：2843 B，SHA256 ed94384a6b3fc364874c7da30ecd638cd2853cbe704ac68438dba4538f200cff，blob 92c909befb6265ad1ac8713dc4eb690f9d00c993。[核心原字节](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/d84d0a304f1481802897e18881c0e071c321c84c)；[理论原字节](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/54821271e67628dea18eb4786642a1c6966a0296)。

本轮0源码导入、0AST/语法执行、0函数求值、0测试、0样本/数组/模型、0作业/H/CI、0commit/ref变化。以下计数、例子与不等式均为人工静态推导。

## 1. 与识别对象的对应

无条件连续首达量满足 q_i=exp(−a k_i)，且
rho_i=mu k_i+v k_i²/2。
故 k_i=−log(q_i)/a，并且
v=2(rho2/k2−rho1/k1)/(k2−k1)，
mu=rho1/k1−v k1/2。
源码的2因子、漂移减号、variance而非sigma的角色均正确。

这里要求同一已知距离a、同一常数mu/v law、两个已知有序正rho以及v>0。正确的observation_contract标签不能证明数据确为无条件量；law/source ID只是回传的调用者声明。源码正确拒绝不同标签，并在输出明确不验证provenance、不构造统计置信度、不声称一般parameter field识别。

该API没有实现带ell/kappa/reset距离的价值函数反演。不能把先前value inverse需要的标量rootfinding说成这里已实现；本核只包围Laplace量的对数。

## 2. 每步256-bit dyadic包围与96项尾界

设S=2^256，helper输入准确z=n/d∈[0,1/3]。初始floor(Sz)、ceil(Sz)分别向外；以非负性为前提，后续平方、奇幂递推和除以奇数均保持方向。若 p^-≤S z^(2j+1)≤p^+，则
floor(p^-·s^- /S)≤S z^(2j+3)≤ceil(p^+·s^+ /S)。
这只需要z²的区间包含关系，不要求上端点恰好仍≤1/3。

源码在每项上分别floor/ceil，然后准确累加。它没有先算一个近似log、最后才统一加一次epsilon。LOG_BITS=256是固定网格精度，不是宣称最终log有256位相对准确度或正确舍入；累计区间宽度可以是多个网格单位。

96项末项是z^191/191，首个遗漏项为z^193/193。准确余项为正，且
R≤2z^193/[193(1−z²)]≤9·3^(−193)/(4·193)<2^(−256)。
最后一个严格不等式可由3^192=(3²)^96>2^288直接得到。analytic尾界用真实z≤1/3，而非舍入后可能略大的zhi/S；因此上界再加一个dyadic单位是合法的。逐步舍入误差已经通过端点传播计入，这一单位只处理解析尾项。z=0时所有项、舍入端点及尾项均准确为0，但循环仍完整进行96项。

## 3. range reduction及减法方向

对于0<n<d，初始e=max(0,bitlen(d)−bitlen(n))；若n·2^e<d，仅再增一次e。由位长界可证最终 d≤n·2^e<2d，而且e≤128。没有漏掉额外迭代，也不需要float frexp。

r=2^e q，log(r)的atanh参数为(2^e n−d)/(2^e n+d)∈[0,1/3)。于是
−log q=e log2−log r。
源码179–180行准确使用
lower=e·log2.lower−logr.upper，
upper=e·log2.upper−logr.lower。
这是需要特别防止颠倒的地方，本版正确。准确−log q>0使max(0,lower)仍为安全下界。

对q区间，−log反单调。源码用q上端的负log下界构造k下界，用q下端的负log上界构造k上界，再除正distance；没有把两个端点反过来。

手算非dyadic定位例：q=3/5得到e=1、r=6/5、z=1/11，因此−log q=log2−log(6/5)。q=5/6会走一次额外shift，得到e=1、r=5/3、z=1/4。这两个例子分别能区分普通range路径和额外shift分支；本轮未执行。

## 4. v盒与mu盒

令真实k_i∈[L_i,U_i]。先要求L_i>0及L2>U1，则差k2−k1在正区间[L2−U1,U2−L1]。

n=rho2/k2−rho1/k1在
[n_-,n_+]=[rho2/U2−rho1/L1, rho2/L2−rho1/U1]。
代码只在n_->0时继续。因此所有后续除法的分母及关键分子均有已证明的符号，能够推出
2n_-/(U2−L1)≤v≤2n_+/(L2−U1)。
原理不依赖k1、k2或参数误差独立。它忽略相关性，可能较宽，但没有因此改变包含方向。

对正v、k，f(v,k)=rho1/k−vk/2分别随v和k递减。因此mu下界使用v_+、U1，mu上界使用v_-、L1，源码274–277行正是这个方向。mu可以为负；输出有理数允许负分子，输入非负字符串合同不限制这个输出。

同一参数盒不是最紧像，也不意味着盒内每个任意组合的mu/v都能对应原观测。源码只宣称包围，未宣称这种反向充分性。

## 5. 两次isqrt与零下界

对正v=n/d，令A=S²n，t=isqrt(floor(A/d))。整数isqrt定义给出
t²d≤A<(t+1)²d。
源码不仅依赖isqrt返回，还用准确整数乘法复核这两个不等式。下界t/S正确；上界只有在t²d=A时才能取t/S，否则必须取(t+1)/S。本版205–207行正确区分。

两个端点各调用一次isqrt，完整成功路径恰好两次；not_established提前返回时则没有这两次调用。v=0不属于公共成功合同。文稿所说“零”应理解为可出现floor(A/d)=0或sigma报告下界0，不能理解为接纳零variance。

有限手算oracle：
- v=4：两个端点都准确返回sigma=2；
- v=1+S^(-2)：t=S，合法包围为[1,1+S^(-1)]；
- v=1/(4S²)：t=0，包围[0,S^(-1)]包含真正正数1/(2S)。

最后一个例子说明输出sigma.lower=0并不否定v>0。源码用sigma_strictly_positive_from_variance与sigma_reported_lower_is_positive两个不同字段，处理正确。本轮没有调用helper。

## 6. 输入、位宽及账本

入口要求空普通dict trace；request恰有九键；ID限1–128个可打印ASCII；数值只收规范无符号十进制pair，先限制长度、128-bit分子/分母与正分母，再要求gcd=1。float、负号、前导零、错误维度、区间反序、q等于0或1、有误rho顺序和非正距离都会在对应门拒绝。极端字串不先触发不受限大整数构造。

每个显式Work算术先记attempted，预算通过记admitted，函数真正返回后记returned，位宽通过才记validated。结果超位宽时可以returned>validated，不能把它写成没有算过。普通Exception将保留已有trace及原因。进程被杀、资源不足到不能写回、非Exception的终止等仍需外层观测，纯函数没有虚构终态。

8192-bit门针对规范Fraction；32768-bit门针对显式Work保留整数；输入另有128-bit门。未登记的循环变量、比较及标准库内部步骤不是“零费用”。源码不承诺gcd/isqrt或Fraction内部每一个临时值也≤相同cap。文稿明确给出乘法65536 bit、加减32769 bit、最大512位shift至33280 bit以及Fraction交叉乘加16385 bit的保守中间界，没有把这些写成硬件执行成本。

公共有效路径的Fraction构造参数来自已受输入/整数门限制的值或小常量。Work类不是供恶意Python调用者随意传巨大对象的安全边界；本接受意见仅针对公开invert_laplace_box路径。

## 7. 工作量逐项独立核对

| 部分 | 人工静态计数 |
|---|---:|
| 七个输入，每个gcd+Fraction | 14 |
| 单series：domain/scaling/square8；96项×4；95次幂递推×4；收尾3 | 775 |
| 五个series | 3875 |
| 每range额外10，若追加shift再加1；四次上界 | 44 |
| 四个根端点除法 | 4 |
| variance路径 | 13 |
| mu路径 | 8 |
| 每sqrt端点：shift、floor、isqrt、两次平方×分母、successor、Fraction | 9 |
| 两个sqrt端点 | 18 |
| 总上界 | 3976 |

计数与manifest一致。3976是上界，不是每条成功路径的恒定值。manifest中的解析正例q1=1/2、q2=1/4，四个range都不需要追加shift，故人工预计显式总数为3972；这不是运行观测。固定五series、480项、四range、两isqrt则在完整成功路径保持不变。

20,000 cap在正常有效公式路径上不会自然耗尽；降低cap作负控制必须如实标为故障注入。series_attempted在domain门之后增加，因此它是已进入series主体的次数；若故障注入恰在domain乘法失败，实际Work尝试仍记录在arithmetic中，不能仅靠series_attempted断言没有发生helper前置工作。这不影响本版正常路径或完整费用保留。

## 8. not_established的手算区分与外层条件

正例rho1=1、rho2=3、a=1、q1=1/2、q2=1/4给
k1=log2，k2=2log2，v=(log2)^(-2)，mu=(2log2)^(-1)，sigma=(log2)^(-1)。
这核对了2因子、mu符号和sigma层；不能把本核自己的log端点再拿来充当独立oracle。

两个有区分力的not_established例：
1. q1=q2=1/2，根盒相同，严格分离门不成立。
2. q1={1/2}，q2=[1/16,1/4]。此盒包含上述正面law，但保守n_-对应最大k2附近，无法统一保证正variance。因此not_established绝不能翻译为“整个观测盒无兼容模型”。若根分离门先因包围宽度拒绝，语义同样仍是未建立。

相反，q1={1/2}、q2={1/16}的准确k比为4>rho2/rho1=3，确实没有正v；本方法仍只返回not_established，而不提供完整不可行性证明。这是接口选择的保守性，不是误报存在性。

公开入口把not_established作为正常返回：returned=1、enclosure_completed=0，包含已算根盒及固定原因；算术cap另抛ArithmeticBudgetExceeded，输入合同错误另抛InputRejected。三者不能合并为同一个“识别失败”。

尚未实现的外层须另行固定：输入JSON≤4096 B；输出与trace合计编码后≤65536 B再写；单核/512MiB/CPU30–35s/wall45s及最多5s cleanup；完整child终态、启动/序列化/退出和监督成本。纯函数与manifest均明示这些只是未来预算，不宣称已落实。外层若无终态，不得用本报告改写为成功或零成本。

## 最终接受条件

本版固定数学、逐步向外舍入、参数盒方向、isqrt见证、主要账本和not_established语义均可接受，未发现必须修改原源的阻断。后续有限资格应以独立手算或不同推导的oracle检查，并保留真实结果；本报告不替代它。不增加精度、不自动重试、不从样本造置信度、不扩大为reset-value或一般LLM权重识别。
