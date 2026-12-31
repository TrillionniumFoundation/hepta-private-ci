"""Frozen CTMC uniform-bound CPU payload; execute only after independent approval."""
import json
import time
PAYLOAD_STARTED=time.perf_counter()
SOURCE_COMMIT='fbbbf511ddacd43750ce9a0f9e725f3c6130258a'
REQUEST_ID='hcsn-ctmc-uniform-r7r2-20261231-v3-durable'
FILES=json.loads('{"tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/PROTOCOL_ZH.md":"# 版本2独立事前协议：仅修订逆根求值顺序\\n\\n继承旧协议的全部对象、参数、误差门、顺序、限额和失败语义。此版本是已知失败后的公开实现修订，不是未见数据的首次试验；旧执行完整保留于 ad4951f016cc4e5147591f042602936f01b13d8c。不得复用旧请求键或改写旧原件。\\n\\n新请求建议为 hcsn-ctmc-uniform-r7r2-20261231-v1；当前仅准备源，科学执行0。放行前仍需独立source/wrapper审核和fresh正式provider准入。\\n\\n唯一模型变化：W/K在实部严格为正时各求一次逆，再乘得逆二次/三次幂。原 arithmetic.py、qualify.py 字节不变；所有参数、panel/jet等上限和180秒保持原值。实际请求数量由新执行原样计账，不能直接引用旧运行计数替代。若新表达式仍过宽、达到细分上限或预算失败，完整保存，不追加参数搜索。\\n\\n以下为继承的完整合同；其中“当前源未运行”特指本新版本，不抹去旧版本已失败事实。\\n\\n# 唯一固定全时间积分资格：事前协议\\n\\n## 目标及源状态\\n\\n本轮只资格理想有理CTMC与原Brownian reset过程在整个[0,6/5]上的累计事件均值误差。源未运行；审阅放行前不导入算术模块，不求任何区间、节点、尾或新参考。AST/字节摘要允许先做，必须与科学执行分开记录。\\n\\n科学源码为arithmetic.py、model.py、qualify.py；冻结参数和完整推导见THEORY_ZH.md。源码默认只用Python标准库，没有NumPy、SciPy、mpmath、金融核、Gaussian服务、GPU或外部生成器依赖。\\n\\n## 固定面板\\n\\n- D=8/25；μ依次−1/5、0、1/5；每μ先δ=1/8，再δ=1/16。\\n- a=17/20，h=1/5，R=4，Tmax=6/5。\\n- 每个配置同时计算fresh x=9/20，以及原mixed（质量1/2在1/4、1/4在5/4、1/4处于age=1/10的不应期）。\\n- 共6配置、12项全时间结论。原门粗1/50、细1/100，无门移动。\\n- q=1/2、Ω=4096、上出口q*=8、Decimal48位、trig阶32固定。\\n- 初始15频格为0,2^-2,…,2^12；只允许按已写确定优先级二分。\\n- 每配置最多1363个格请求（15初格+674次二分的1348个子格）。本地细分到限但尚未决定时记fixed_refinement_unresolved，继续后续配置；不是科学误差失败。\\n- 所有配置共享全局硬请求上限：panel8192、split4051、jet16384、tail6、context6、setup1、pi_term80、coefficient66、real_operation40000000、complex_operation8000000、transcendental400000、trig_term20000000、constant_conversion2000000。\\n- 区间原语请求是实现调用级计数，并非底层Decimal指令数或CPU指令数。嵌套失败分别归于各个实际未完成请求。配置/格/jet/尾/细分保存逐次started/completed/failed事件；底层原语保存聚合尝试/完成/失败及具体失败ID，避免为数千万原语另建同量事件数组。\\n\\n不使用保存36点的真误差选择q、Ω、精度、格分割或接受门。原Gaussian参考读取/重算次数均为0；原CTMC链重新推进次数0。本轮新增工作就是明确记账的复变换区间求值和积分资格，不能把它说成“零计算”。\\n\\n## 资格判定\\n\\n科学主门对每项要求严格上界E+≤原门。完整面板必须12项全过，加6项原语精确恒等式sanity全过，且预算/时间/源身份均满足；exit0或provider终态本身不替代门。\\n\\nlower_majorant>门时返回fixed_majorant_obstruction：这是固定绝对逆变换充分界的严格障碍，不能写成真实误差超过门。细分到限时区分fixed_refinement_unresolved。所有界/原语/预算异常立即保存失败，并保留后续not_started配置；不降精度、不改积分法、不换q、不补考。\\n\\n原语sanity只检查1/3外向包围、sqrt(4)、exp(0)、π粗有理范围、sin(0)、cos(0)，均属同一实际执行并记账。它们不替代THEORY中全域原语证明，不声称独立测试已经执行。\\n\\n## 资源及包装合同\\n\\n优先HeptaRuntime Colab/Kaggle，fresh正式准入；已有unknown请求不得重复占用。只有明确pre-submit不可用且本请求科学提交0时，才可按root授权一次正常ROG CPU回退。UNKNOWN只恢复原request，不重派。\\n\\n科学时间≤180秒；整个包装（准备、执行、保存、压缩、校验）≤240秒。必须在任何科学导入/构造前设置实际单CPU affinity；child RLIMIT_AS软/硬均≤1GiB、CPU≤185/190秒、单文件≤64MiB。qualify会读取实际限制并拒绝未设置环境。\\n\\n父控制面仍需要独立已审包装，不能把源码里的readback当作已经设置限制。父预算B应按实际VmSize确定并硬设置/读回，B不低于256MiB且不高于4GiB；父子同CPU，总内存合同为B+1GiB，不冒称总1GiB。沿用已审生命周期要求：child验证父身份并安装/读回PDEATHSIG，父收到TERM/XCPU/XFSZ走kill/reap，未知Popen状态绝不声称已确认回收。父整个240秒截止覆盖归档，外层额外清理只许有界回收与最小失败收据，不能接受超时结果。\\n\\n本提交尚无新wrapper或provider请求。wrapper源、实际载荷、单次request身份及源逐字绑定必须再冻结/审阅后才可放行。正文“优先云端”不等于目前已经分配或执行云端资源。\\n\\n## 保存与成本\\n\\n运行前创建不可复用的独立输出目录并写RESULTS_STARTED。所有配置和格在求值前挂入结果；成功格有中心Z/Zs、整格Zss、模范围、积分原包围以及父子结构。细分中途失败保留已完成子格、待提交关系及旧父界，不冒称未完成的分割已经闭合。\\n\\nPROGRESS只在初次、每16轮和配置终态落盘，保存摘要/计数/最近界；完整节点/事件仍在RAM。正常或可捕获异常的finally写完整RESULTS。OS强杀时未落盘数组属于未知，不声称保全。完整原始JSON、执行收据、stdout/stderr、全部资源/准入/取消/恢复证据、科学及包装耗时都须归档。\\n\\narchive≤32MiB，单文件≤64MiB，实际读取/写入、AST、provider准备/归档/恢复成本与科学成本分列。科学180秒计入Engine构造、sanity、全部区间/积分、细分与PROGRESS写入；最终完整序列化与压缩计入240秒包装并另报时间，不能漏账。\\n\\n## 已知范围\\n\\n成功仅覆盖指定正锚点/混合初态的理想空间误差，不覆盖全x或任意初态分布，不资格原保存F64程序所有时间的数值误差，不包含梯度、移动边界、状态依赖漂移或混合解析边界层新候选。R6的全正状态小时间反例仍保持已否定。\\n","tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/README.md":"# 固定正锚点全时间误差核：逆根实现修订\\n\\n旧R7唯一执行在复根三次幂的矩形包围求逆处拒绝；完整失败、静态定位及成本在 ../ctmc_uniform_bound_20261231_r7/RESULTS_ZH.md 与 FAILURE_EXPRESSION_ZH.md。\\n\\n本新目录仅将模型的根导数改成“先逆后乘”；原算术核与qualifier字节继承。数学对象、q=1/2、Ω=4096、原误差门、48位、180秒和全部请求上限不变。当前源仅AST/身份冻结，科学0，未声称全时间界通过。\\n\\n- THEORY_ZH.md：原完整推导及版本2的包含性证明。\\n- PROTOCOL_ZH.md：新请求身份、旧失败归属和不变的唯一面板合同。\\n- model.py：两种根的同一解析jet，避免高次幂矩形再次求逆。\\n- arithmetic.py / qualify.py：原字节继承。\\n- SOURCE_MANIFEST.json / STATIC_CHECK.json：准确身份、纯AST准备与最小diff。\\n\\n源码审核通过仍不等于执行放行。最终独立包装、payload及实际资源合同需另冻结审核；任何UNKNOWN只恢复原身份。\\n","tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/SOURCE_MANIFEST.json":"{\\n  \\"schema\\": \\"hepta.hcsn.ctmc-uniform-source-manifest.v1\\",\\n  \\"files\\": [\\n    {\\n      \\"path\\": \\"arithmetic.py\\",\\n      \\"bytes\\": 14487,\\n      \\"sha256\\": \\"a055db0870d8cb0f7413bd7a6619ecb1b3301b8adcb7ba62c78e8b49014ab149\\"\\n    },\\n    {\\n      \\"path\\": \\"model.py\\",\\n      \\"bytes\\": 17198,\\n      \\"sha256\\": \\"43cd3e8a817d8b51642a63309744fbcf2d9decff6e60af7ab5ce140cb09154c5\\"\\n    },\\n    {\\n      \\"path\\": \\"qualify.py\\",\\n      \\"bytes\\": 8460,\\n      \\"sha256\\": \\"bdf780b9fec26b777e91fe6b9611a875769a1c93087f5a04042f81d149ea3ef8\\"\\n    },\\n    {\\n      \\"path\\": \\"THEORY_ZH.md\\",\\n      \\"bytes\\": 9792,\\n      \\"sha256\\": \\"3fd19555cbd98986a3edcf96e61f48b746fe3a2f459e123cbf88d59654da6761\\"\\n    },\\n    {\\n      \\"path\\": \\"PROTOCOL_ZH.md\\",\\n      \\"bytes\\": 6582,\\n      \\"sha256\\": \\"5ecbadc1c939d614c5af18e8438e2a14b847e48c51c776eb5f340c0a1b0f5602\\"\\n    },\\n    {\\n      \\"path\\": \\"README.md\\",\\n      \\"bytes\\": 1034,\\n      \\"sha256\\": \\"936589add08ddb9c44cfbbe837c82ec062d7c7b957693dec43ab93533a81a695\\"\\n    },\\n    {\\n      \\"path\\": \\"STATUS.json\\",\\n      \\"bytes\\": 1091,\\n      \\"sha256\\": \\"6c35ea3d2be872c00c1ac2b4e53e6065cb3795b29f71e2c6e52981167f26b972\\"\\n    }\\n  ],\\n  \\"science_executions\\": 0\\n}\\n","tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/STATIC_CHECK.json":"{\\n  \\"schema\\": \\"hepta.hcsn.ctmc-uniform-r2.ast-only.v1\\",\\n  \\"python\\": \\"3.12.16 (main, Dec  8 2026, 22:30:23) [Clang 23.1.3 ]\\",\\n  \\"parsed\\": [\\n    {\\n      \\"path\\": \\"arithmetic.py\\",\\n      \\"ast_nodes\\": 3290\\n    },\\n    {\\n      \\"path\\": \\"model.py\\",\\n      \\"ast_nodes\\": 4882\\n    },\\n    {\\n      \\"path\\": \\"qualify.py\\",\\n      \\"ast_nodes\\": 1607\\n    }\\n  ],\\n  \\"elapsed_seconds\\": 0.06631322699831799,\\n  \\"imports_of_scientific_source\\": 0,\\n  \\"scientific_function_calls\\": 0,\\n  \\"provider_submissions\\": 0,\\n  \\"prior_source\\": \\"eec4948988c72c1082fa271c636d99f59db68a72\\",\\n  \\"arithmetic_sha256_unchanged\\": true,\\n  \\"qualifier_sha256_unchanged\\": true,\\n  \\"model_unified_diff\\": \\"--- old/model.py\\\\n+++ r2/model.py\\\\n@@ -115,26 +115,32 @@\\\\n         powers = [e.c(1)]\\\\n         for _ in range(highest):\\\\n             powers.append(powers[-1]*rho)\\\\n-        wd2, wd3 = wd*wd, wd*wd*wd\\\\n+        # Invert the root while its real part is strictly positive.\\\\n+        # A Cartesian enclosure of W**3 can contain zero even though W never\\\\n+        # vanishes. Powers of an already valid inverse require no new division.\\\\n+        inv_wd = wd.reciprocal()\\\\n+        inv_wd2, inv_wd3 = inv_wd*inv_wd, inv_wd*inv_wd*inv_wd\\\\n         discrete = {}\\\\n         for x, (n, theta) in self.spec.items():\\\\n             p, r = powers[n], powers[n+1]\\\\n             a0 = p*(1-theta) + r*theta\\\\n             a1 = p*(n*(1-theta)) + r*((n+1)*theta)\\\\n             a2 = p*(n*n*(1-theta)) + r*((n+1)**2*theta)\\\\n-            discrete[x] = (a0, -a1/wd, a2/wd2 + ar*a1/wd3)\\\\n+            discrete[x] = (a0, -a1*inv_wd,\\\\n+                           a2*inv_wd2 + ar*a1*inv_wd3)\\\\n \\\\n         zr, zi = e.i(self.mu*self.mu+4*D*Q), 4*e.i(D)*omega\\\\n         norm = (zr.square()+zi.square()).sqrt()\\\\n         u = ((norm+zr)/2).sqrt()\\\\n         wb = ComplexInterval(u, zi/(2*u))\\\\n         kappa = (wb+self.mu)/(2*D)\\\\n-        wb2, wb3 = wb*wb, wb*wb*wb\\\\n+        inv_wb = wb.reciprocal()\\\\n+        inv_wb2, inv_wb3 = inv_wb*inv_wb, inv_wb*inv_wb*inv_wb\\\\n         brownian = {}\\\\n         for x in ANCHORS:\\\\n             value = (kappa*(-x)).exp()\\\\n-            brownian[x] = (value, value*(-x)/wb,\\\\n-                           value*(e.c(x*x)/wb2 + e.c(2*D*x)/wb3))\\\\n+            brownian[x] = (value, value*(-x)*inv_wb,\\\\n+                           value*(e.c(x*x)*inv_wb2 + e.c(2*D*x)*inv_wb3))\\\\n         return discrete, brownian\\\\n \\\\n     def phase(self, s, duration):\\\\n\\"\\n}\\n","tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/STATUS.json":"{\\n  \\"schema\\": \\"hepta.hcsn.ctmc-uniform-bound.revision2.frozen.v1\\",\\n  \\"stage\\": \\"source_prepared_for_independent_review\\",\\n  \\"new_scientific_executions\\": 0,\\n  \\"old_scientific_executions\\": 1,\\n  \\"old_science_acceptance\\": false,\\n  \\"old_source_commit\\": \\"eec4948988c72c1082fa271c636d99f59db68a72\\",\\n  \\"old_raw_commit\\": \\"ad4951f016cc4e5147591f042602936f01b13d8c\\",\\n  \\"old_execution_id\\": \\"d9c48068-f64c-43c4-bdeb-7504528efe6f\\",\\n  \\"proposed_request\\": \\"hcsn-ctmc-uniform-r7r2-20261231-v1\\",\\n  \\"change\\": \\"Inverse roots before multiplication; no reciprocal of the Cartesian enclosure of root powers\\",\\n  \\"unchanged\\": [\\n    \\"arithmetic.py bytes\\",\\n    \\"qualify.py bytes\\",\\n    \\"q=1/2\\",\\n    \\"omega=4096\\",\\n    \\"upper escape q=8\\",\\n    \\"all physical parameters and anchors\\",\\n    \\"coarse gate 1/50 and fine gate 1/100\\",\\n    \\"48 digits and trig order32\\",\\n    \\"180 second scientific budget\\",\\n    \\"all primitive and high-level request caps\\"\\n  ],\\n  \\"runner_status\\": \\"Separate frozen wrapper still required\\",\\n  \\"scope\\": \\"ideal rational finite CTMC at fixed anchors; no old F64 uniform numeric or gradient qualification\\"\\n}\\n","tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/THEORY_ZH.md":"# 固定正锚点全时间 CTMC 空间误差核\\n\\n## 1. 对象与事前选择\\n\\n本目录实现 R6 的充分误差界，不重新计算 Gaussian 首达参考，不运行路径、不重做网格链，不改变原 R5 的 D=8/25、μ∈{−1/5,0,1/5}、reset a=17/20、确定不应期 h=1/5、上 failure 边界 R=4。δ=1/8 或1/16；门分别为1/50、1/100。fresh初态x=9/20；mixed初态为1/2 δ_(1/4)+1/4 δ_(5/4)+1/4 refractory(age=1/10)。\\n\\n本合同目标是每个固定配置的\\n\\\\[\\n\\\\sup_{0\\\\le t\\\\le6/5}|M_\\\\delta^R(t)-M(t)|.\\n\\\\]\\n离散对象为原精确有理目标生成元，并含原正hat初始/reset分布。不是原已存F64有限Poisson表的全时间实现误差，也不包含参数/状态梯度。\\n\\n冻结变换线q=1/2，频率上限Ω=4096，上出口Chernoff参数q*=8。它们不是试跑后挑选。仅六种μ/δ配置，各共享fresh/mixed的12项资格；不增加x范围或新μ。下面的全时间证明依赖区间结果实际通过，当前仅冻结源，不宣称已经通过。\\n\\n## 2. 复变换与同一表达式的切线\\n\\n沿s=q+iω采用R6证明的首达变换Lδ、L。对一个模型令\\n\\\\[\\nQ(s)=e^{-sh}L(s,a),\\\\quad B(s)=N(s)/(1-Q(s)).\\n\\\\]\\nfresh分子N=L(s,9/20)；mixed分子\\n\\\\[\\nN=\\\\tfrac12L(s,1/4)+\\\\tfrac14L(s,5/4)+\\\\tfrac14e^{-s/10}L(s,a).\\n\\\\]\\n离散式采用同一物理h与同样初态权重。\\n\\n源码整体计算\\n\\\\[\\nZ(s)=[B_\\\\delta(s)-B(s)]/s.\\n\\\\]\\n没有先分别积分两个模型的绝对值。包含的复数导数是这一个表达式关于s的解析导数，不是离散求解器梯度。\\n\\n记A=s+r++r−、W=√(A²−4r+r−)。对整数n，\\n\\\\[\\n(\\\\rho^n)\'=-n\\\\rho^n/W,\\\\qquad\\n(\\\\rho^n)\'\'=\\\\rho^n(n^2/W^2+nA/W^3).\\n\\\\]\\n非格点hat的两个幂分别按其正权组合。连续根K=√(μ²+4Ds)给\\n\\\\[\\nL\'=-(x/K)L,\\\\qquad L\'\'=(x^2/K^2+2Dx/K^3)L.\\n\\\\]\\n相位因子的两阶导数是−h e^(-sh)、h²e^(-sh)。乘积二阶使用完整交叉项2a\'b\'。商的导数为\\n\\\\[\\nB\'=N\'/d+NQ\'/d^2,\\\\quad\\nB\'\'=N\'\'/d+2N\'Q\'/d^2+NQ\'\'/d^2+2N(Q\')^2/d^3,\\\\quad d=1-Q.\\n\\\\]\\n最后\\n\\\\[\\nZ\'=\\\\Delta B\'/s-\\\\Delta B/s^2,\\\\quad\\nZ\'\'=\\\\Delta B\'\'/s-2\\\\Delta B\'/s^2+2\\\\Delta B/s^3.\\n\\\\]\\n\\n## 3. 复根与分母的严格范围\\n\\n固定a=q+r++r−>0、c=4r+r−，故a²−c>0。在ω≥0上写\\n\\\\[\\nW=u+iv,\\\\quad\\nu^2=\\\\{\\\\sqrt{(a^2-c-\\\\omega^2)^2+4a^2\\\\omega^2}\\n               +a^2-c-\\\\omega^2\\\\}/2,\\\\quad v=a\\\\omega/u.\\n\\\\]\\n直接平方比较可证a²−c≤u²≤a²，因而u>0。对正ω还可用等价稳定式\\n\\\\[\\nu^2=\\\\frac{2a^2\\\\omega^2}\\n {\\\\sqrt{(a^2-c-\\\\omega^2)^2+4a^2\\\\omega^2}-(a^2-c-\\\\omega^2)}.\\n\\\\]\\n仅在区间分母已严格为正时使用第二式，并与第一式和解析范围取交。每个交集均来自独立包含关系，空交立即失败，不通过裁切制造数值答案。\\n\\nρ=2r−/(A+W)的实部为正、虚部非正。正首达核给|ρ(q+iω)|≤ρ(q)，故对两个分量附加各自严格范围。这里保留完整矩形算术，未将其误当独立概率分量。\\n\\n更新分母满足\\n\\\\[\\n\\\\Re(1-Q(s))\\\\ge1-e^{-qh}L(q,a)>0.\\n\\\\]\\n源码先严格计算右端，再与直接矩形相交；虚部同时处于\\n[−e^(-qh)L(q,a),e^(-qh)L(q,a)]。该真实正下界可防宽频格把一个非零分母误包成零，但不保证其余包围足够紧。\\n\\n## 4. 单格积分的上下包围\\n\\n对频格[c−v,c+v]，令z0=Z(q+ic)，z1=Z\'(q+ic)，并有\\n\\\\[\\nH_2\\\\ge\\\\sup_{\\\\omega\\\\in[c-v,c+v]}|Z\'\'(q+i\\\\omega)|.\\n\\\\]\\n解析Taylor公式给\\n\\\\[\\nZ(q+i(c+t))=z_0+it z_1+R(t),\\\\qquad |R(t)|\\\\le H_2t^2/2.\\n\\\\]\\n线性部分的平方模积分中奇交叉项消失：\\n\\\\[\\n\\\\int_{-v}^v|z_0+it z_1|^2dt\\n=2v|z_0|^2+(2v^3/3)|z_1|^2.\\n\\\\]\\n由Cauchy–Schwarz和三角不等式，\\n\\\\[\\n\\\\boxed{\\\\int_{c-v}^{c+v}|Z(q+i\\\\omega)|d\\\\omega\\n \\\\le2v\\\\sqrt{|z_0|^2+v^2|z_1|^2/3}+H_2v^3/3.}\\n\\\\]\\n反三角不等式另给\\n\\\\[\\n\\\\boxed{\\\\int_{c-v}^{c+v}|Z(q+i\\\\omega)|d\\\\omega\\n \\\\ge\\\\max(0,\\\\,2v|z_0|-v^2|z_1|-H_2v^3/3).}\\n\\\\]\\n点值、点导数及整格二阶导数全部为区间；上式使用模的下端/上端的相应方向。不是以高精度点替代区间，不使用真实CDF参考。\\n\\n初始频格端点为0,2^-2,2^-1,…,2^12，共15格。每次仅二分一个已有叶格。父格自身包围与两个子格包围和都有效：更新下端取两者最大、上端取两者最小，逐层向根传播。所有父格原证据保留；父子更新不构成循环假设。\\n\\n细分优先级是尚未决定通道的叶格上下包围差最大者，平局按左端点及固定ID排序。这只是确定的分配策略，不承担证明。原始六配置按μ顺序、每μ粗后细运行；没有改变q、Ω、精度或积分策略的补考。\\n\\n## 5. 尾与上出口\\n\\nR6高频尾直接复用，而非用新参考估计。对于x=(n+θ)δ，\\n\\\\[\\nT_{\\\\delta,x}=(1-\\\\theta)(2r_-/\\\\Omega)^n/n+\\n \\\\theta(2r_-/\\\\Omega)^{n+1}/(n+1).\\n\\\\]\\n连续尾取\\n\\\\[\\nT_x=2\\\\exp[-\\\\mu x/(2D)-z]/z,\\\\qquad z=x\\\\sqrt{\\\\Omega/(2D)}.\\n\\\\]\\nfresh高频积分尾≤Tδ,x/dδ+Tx/d。mixed尾按原正权组合，初始不应期项额外乘e^(-q/10)。dδ,d为第3节的实q正分母。\\n\\n有限上出口只按首次逃逸计一次未来值：\\n\\\\[\\nE_R=e^{q_*T}\\\\rho(q_*)^{R/\\\\delta}\\n \\\\sum_{k=0}^{5}[e^{-q_*h}L_\\\\delta(q_*,a)]^k.\\n\\\\]\\n不是重复累计多次上撞概率，也不是拿Brownian尾替代CTMC自身尾。六项上限来自T/h=6及严格正活动首达时间。\\n\\n若低频积分区间为[I−,I+]，尾上界为Utail，则资格的充分上界是\\n\\\\[\\nE^+=\\\\frac{e^{qT}}{\\\\pi}(I^++U_{\\\\rm tail})+E_R.\\n\\\\]\\nE+≤原门才通过。不能因源码正常结束或部分配置通过就认定完整面板通过。\\n\\n另保存\\n\\\\[\\nL_{\\\\rm method}=\\\\frac{e^{qT}}{\\\\pi}I^-.\\n\\\\]\\n若Lmethod>原门，则这个固定q、对频率取绝对值的充分界无论怎样继续细分也不能低于原门。此时返回fixed_majorant_obstruction，**只是否定该固定充分界的资格能力，绝不宣称真实全时间误差超过门**。这与R6的真实边界角点反例是两种不同结论。\\n\\n## 6. 标准库严格算术\\n\\n采用48位Decimal上下文：加减乘除分别ROUND_FLOOR/ROUND_CEILING。整数与Fraction转换亦分别定向除法；拒绝bool、float、complex、NaN和无穷。负号使用copy_negate，避免默认全局上下文的隐式舍入。\\n\\nPython Decimal文档说明exp为正确舍入；sqrt返回上下文精度平方根。实现先在ROUND_HALF_EVEN上下文求每个端点，再向下/上各扩一个该精度可表示邻点；平方根0端点保持精确0。需要运行时记录Python/decimal/libmpdec版本，不把该库合同升级为新硬件形式证明。\\n\\nπ由Machin恒等式16 atan(1/5)−4 atan(1/239)构造。两条交错有理级数分别60、20项，真实值处于部分和及再加下一项之间。恒等式可由tan(4 atan(1/5))=120/119、再减atan(1/239)得tan=1及所在象限验证，不从一串未经证明的π点值开始。\\n\\n复指数用e^Re乘sin/cos(Im)。以π区间和整数k作2kπ约化；k只是一种选择，真实余角仍由区间减法保留。约化余角若不在[-4,4]中，sin/cos直接取合法范围[-1,1]，该退化次数单列。否则两条32阶（最高64/65次）Taylor多项式按区间Horner求值，统一余项\\n\\\\[\\n4^{66}/66!\\n\\\\]\\n覆盖cos的66阶余项和更小的sin余项。最后与[-1,1]相交。所有转换、原语、超越请求和Taylor项均计数；没有误把库exp或者一个高精度数值称为无误差实数。\\n\\n参考原始接口文档：\\nhttps://docs.python.org/3.12/library/decimal.html\\n特别是exp、sqrt、Context、next_minus/next_plus与copy_negate条目。\\n\\n## 7. 范围和剩余义务\\n\\n该实现即使通过，也只给固定正锚点和指定混合初态的理想空间误差全时间合同。它不恢复已经被严格否定的“全正状态含吸收角点均沿原门”，不提供任意分布的边界质量控制，不证明原F64运行程序在所有时间的数值误差，不给参数梯度或移动边界闭式。\\n\\n目前源和证明仅冻结待审；所有primitive sanity、区间积分、尾与资格均尚未执行。唯一面板必须另有已审核包装和正常资源准入，失败同样保存。不能根据结果修改本轮门并再跑。\\n\\n\\n## 版本2：先包围逆根，再求乘积\\n\\n本版本从科学源 eec4948988c72c1082fa271c636d99f59db68a72 只修改两种根导数的区间求值顺序。旧唯一执行及其失败记录固定于 ad4951f016cc4e5147591f042602936f01b13d8c；不把旧失败清零，不复用旧请求键。精确首次失败推导见旧目录 FAILURE_EXPRESSION_ZH.md。\\n\\n在离散表达式中 Re(W)>0 已由 discrete_root 的正下界证明；连续 K 的实部平方为 (sqrt((mu²+4Dq)²+(4Dω)²)+mu²+4Dq)/2>0。因此对任何有限频格，二者初次复数倒数的模平方区间严格为正。先用共轭/模平方得到 R=W⁻¹ 或 H=K⁻¹ 的有效矩形，再仅用乘法得到 R²/R³、H²/H³。后面的矩形可以包含0；这里不对它们再次取倒数，故不触发旧拒绝。\\n\\n同一解析表达式的导数改写为\\n(ρⁿ)\'=−nρⁿR，\\n(ρⁿ)\'\'=ρⁿ(n²R²+n(s+λ)R³)；\\nL\'=−xLH，\\nL\'\'=L(x²H²+2DxH³)。\\n\\n正hat仍逐项组合。该重写是严格相等的代数式，每次区间乘法具有包含性，所以所得 jet 仍包围同一函数及其一、二阶解析导数。区间相依性意味着新旧包围不必互相包含，不能宣称新包围必更窄；本修订只从结构上消除“对根的高次幂矩形再次求逆”的特定失败路径。\\n\\n既有 quotient、完整 Z 二阶导数、Taylor 积分上下界、低频细分、高频尾、上出口项和所有参数保持原样。原语实现和 qualifier 字节完全继承；没有额外数值来源。初次根倒数的宽度、三角函数包围和预算仍可能使全时间门未闭合；它们不由代数正确性自动解决。\\n\\n本版本的新科学执行为0。q=1/2、Ω=4096、q*=8、48位、原粗/细门和180秒科学预算不变；任何实际新面板须在新源、包装、清单与请求身份冻结并独审后才准入。\\n","tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/arithmetic.py":"\\"\\"\\"Outward Decimal intervals for the fixed CTMC transform proof.\\n\\nThis module performs no work on import.  Every arithmetic request belongs to\\none Budget.  No binary floating-point value is accepted as scientific input.\\n\\"\\"\\"\\nfrom contextlib import contextmanager\\nfrom decimal import (Decimal, Context, ROUND_FLOOR, ROUND_CEILING,\\n                     ROUND_HALF_EVEN, InvalidOperation, DivisionByZero, Overflow)\\nfrom fractions import Fraction\\nfrom math import factorial\\nfrom time import monotonic\\n\\nPRECISION = 48\\nTRIG_ORDER = 32\\nLIMITS = {\\n    \\"panel\\": 8192, \\"split\\": 4051, \\"tail\\": 6, \\"jet\\": 16384,\\n    \\"context\\": 6, \\"setup\\": 1, \\"pi_term\\": 80, \\"coefficient\\": 66,\\n    \\"real_operation\\": 40000000, \\"complex_operation\\": 8000000,\\n    \\"transcendental\\": 400000, \\"trig_term\\": 20000000,\\n    \\"constant_conversion\\": 2000000,\\n}\\nSCIENCE_SECONDS = 180.0\\n\\n\\nclass BudgetExceeded(RuntimeError):\\n    pass\\n\\n\\nclass Budget:\\n    def __init__(self, seconds=SCIENCE_SECONDS):\\n        if seconds != SCIENCE_SECONDS:\\n            raise ValueError(\\"The frozen scientific deadline cannot be changed\\")\\n        self.started = monotonic()\\n        self.attempts = {}\\n        self.events = []\\n        self.failures = []\\n        self.serial = 0\\n        self.low_operations = 0\\n\\n    def _begin(self, kind):\\n        self.serial += 1\\n        rec = self.attempts.setdefault(\\n            kind, {\\"started\\": 0, \\"completed\\": 0, \\"failed\\": 0})\\n        rec[\\"started\\"] += 1\\n        try:\\n            if kind not in LIMITS or rec[\\"started\\"] > LIMITS[kind]:\\n                raise BudgetExceeded(\\"request cap: \\" + kind)\\n            self.low_operations += 1\\n            if self.low_operations % 256 == 0:\\n                self.check_time()\\n        except BaseException as exc:\\n            rec[\\"failed\\"] += 1\\n            self.failures.append({\\"id\\": self.serial, \\"kind\\": kind,\\n                                  \\"error\\": repr(exc), \\"phase\\": \\"admission\\"})\\n            raise\\n        return self.serial\\n\\n    def check_time(self):\\n        if monotonic() - self.started > SCIENCE_SECONDS:\\n            raise BudgetExceeded(\\"scientific wall-time cap\\")\\n\\n    def unit(self, kind):\\n        self._begin(kind)\\n        self.attempts[kind][\\"completed\\"] += 1\\n\\n    def named_operation(self, kind, fn):\\n        token = self._begin(kind)\\n        try:\\n            ans = fn()\\n        except BaseException as exc:\\n            self.attempts[kind][\\"failed\\"] += 1\\n            self.failures.append({\\"id\\": token, \\"kind\\": kind, \\"error\\": repr(exc)})\\n            raise\\n        self.attempts[kind][\\"completed\\"] += 1\\n        return ans\\n\\n    def operation(self, fn):\\n        return self.named_operation(\\"real_operation\\", fn)\\n\\n    @contextmanager\\n    def request(self, kind, detail):\\n        event = {\\"kind\\": kind, \\"detail\\": detail, \\"status\\": \\"started\\"}\\n        self.events.append(event)\\n        begin = monotonic()\\n        try:\\n            event[\\"id\\"] = self._begin(kind)\\n            self.check_time()\\n            yield event\\n        except BaseException as exc:\\n            # _begin itself accounts for an admission failure.\\n            if \\"id\\" in event:\\n                self.attempts[kind][\\"failed\\"] += 1\\n            event[\\"status\\"] = \\"failed\\"\\n            event[\\"error\\"] = repr(exc)\\n            raise\\n        else:\\n            self.attempts[kind][\\"completed\\"] += 1\\n            event[\\"status\\"] = \\"completed\\"\\n        finally:\\n            event[\\"elapsed_seconds\\"] = monotonic() - begin\\n\\n    def snapshot(self):\\n        return {\\"limits\\": dict(LIMITS), \\"attempts\\": self.attempts,\\n                \\"events\\": self.events, \\"failures\\": self.failures,\\n                \\"elapsed_seconds\\": monotonic() - self.started}\\n\\n\\ndef counted(kind):\\n    def decorate(fn):\\n        def call(self, *args, **kwargs):\\n            budget = self.e.b if hasattr(self, \\"e\\") else self.b\\n            return budget.named_operation(kind, lambda: fn(self, *args, **kwargs))\\n        return call\\n    return decorate\\n\\n\\nclass Interval:\\n    __slots__ = (\\"e\\", \\"lo\\", \\"hi\\")\\n\\n    def __init__(self, engine, lo, hi):\\n        if not isinstance(lo, Decimal) or not isinstance(hi, Decimal):\\n            raise TypeError(\\"Internal endpoints must be exact Decimal objects\\")\\n        if not lo.is_finite() or not hi.is_finite() or lo > hi:\\n            raise ValueError(\\"Invalid finite interval\\")\\n        self.e, self.lo, self.hi = engine, lo, hi\\n\\n    def coerce(self, other):\\n        if isinstance(other, Interval):\\n            if other.e is not self.e:\\n                raise ValueError(\\"Mixed arithmetic engines\\")\\n            return other\\n        return self.e.i(other)\\n\\n    def __add__(self, other):\\n        b = self.coerce(other)\\n        return self.e.b.operation(lambda: Interval(\\n            self.e, self.e.down.add(self.lo, b.lo),\\n            self.e.up.add(self.hi, b.hi)))\\n\\n    __radd__ = __add__\\n\\n    def __neg__(self):\\n        return self.e.b.operation(lambda: Interval(\\n            self.e, self.hi.copy_negate(), self.lo.copy_negate()))\\n\\n    def __sub__(self, other):\\n        return self + (-self.coerce(other))\\n\\n    def __rsub__(self, other):\\n        return self.coerce(other) - self\\n\\n    def __mul__(self, other):\\n        b = self.coerce(other)\\n        def run():\\n            pairs = [(x, y) for x in (self.lo, self.hi)\\n                     for y in (b.lo, b.hi)]\\n            return Interval(self.e,\\n                            min(self.e.down.multiply(x, y) for x, y in pairs),\\n                            max(self.e.up.multiply(x, y) for x, y in pairs))\\n        return self.e.b.operation(run)\\n\\n    __rmul__ = __mul__\\n\\n    def reciprocal(self):\\n        def run():\\n            if self.lo <= 0 <= self.hi:\\n                raise ValueError(\\"Interval denominator contains zero\\")\\n            one = Decimal(1)\\n            return Interval(self.e, self.e.down.divide(one, self.hi),\\n                            self.e.up.divide(one, self.lo))\\n        return self.e.b.operation(run)\\n\\n    def __truediv__(self, other):\\n        return self * self.coerce(other).reciprocal()\\n\\n    def __rtruediv__(self, other):\\n        return self.coerce(other) / self\\n\\n    def __pow__(self, n):\\n        if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= 512:\\n            raise ValueError(\\"Only bounded nonnegative integer powers\\")\\n        ans, v = self.e.i(1), self\\n        while n:\\n            if n & 1:\\n                ans = ans * v\\n            n //= 2\\n            if n:\\n                v = v * v\\n        return ans\\n\\n    def square(self):\\n        def run():\\n            a = self.e.down.multiply(self.lo, self.lo)\\n            b = self.e.down.multiply(self.hi, self.hi)\\n            low = Decimal(0) if self.lo <= 0 <= self.hi else min(a, b)\\n            high = max(self.e.up.multiply(self.lo, self.lo),\\n                       self.e.up.multiply(self.hi, self.hi))\\n            return Interval(self.e, low, high)\\n        return self.e.b.operation(run)\\n\\n    @counted(\\"transcendental\\")\\n    def sqrt(self):\\n        def run():\\n            if self.lo < 0:\\n                raise ValueError(\\"Negative square-root lower endpoint\\")\\n            a, b = self.e.nearest.sqrt(self.lo), self.e.nearest.sqrt(self.hi)\\n            low = Decimal(0) if self.lo == 0 else self.e.down.next_minus(a)\\n            high = Decimal(0) if self.hi == 0 else self.e.up.next_plus(b)\\n            return Interval(self.e, max(Decimal(0), low), high)\\n        return self.e.b.operation(run)\\n\\n    @counted(\\"transcendental\\")\\n    def exp(self):\\n        def run():\\n            a, b = self.e.nearest.exp(self.lo), self.e.nearest.exp(self.hi)\\n            return Interval(self.e, max(Decimal(0), self.e.down.next_minus(a)),\\n                            self.e.up.next_plus(b))\\n        return self.e.b.operation(run)\\n\\n    def intersect(self, low, high):\\n        a, b = self.coerce(low), self.coerce(high)\\n        return self.e.b.operation(lambda: Interval(\\n            self.e, max(self.lo, a.lo), min(self.hi, b.hi)))\\n\\n    def pair(self):\\n        return [str(self.lo), str(self.hi)]\\n\\n\\nclass ComplexInterval:\\n    __slots__ = (\\"re\\", \\"im\\", \\"e\\")\\n\\n    def __init__(self, real, imag):\\n        if real.e is not imag.e:\\n            raise ValueError(\\"Mixed arithmetic engines\\")\\n        self.re, self.im, self.e = real, imag, real.e\\n\\n    def coerce(self, value):\\n        if isinstance(value, ComplexInterval):\\n            if value.e is not self.e:\\n                raise ValueError(\\"Mixed arithmetic engines\\")\\n            return value\\n        return self.e.c(value)\\n\\n    @counted(\\"complex_operation\\")\\n    def __add__(self, other):\\n        b = self.coerce(other)\\n        return ComplexInterval(self.re + b.re, self.im + b.im)\\n\\n    __radd__ = __add__\\n\\n    @counted(\\"complex_operation\\")\\n    def __neg__(self):\\n        return ComplexInterval(-self.re, -self.im)\\n\\n    def __sub__(self, other):\\n        return self + (-self.coerce(other))\\n\\n    def __rsub__(self, other):\\n        return self.coerce(other) - self\\n\\n    @counted(\\"complex_operation\\")\\n    def __mul__(self, other):\\n        b = self.coerce(other)\\n        return ComplexInterval(self.re * b.re - self.im * b.im,\\n                               self.re * b.im + self.im * b.re)\\n\\n    __rmul__ = __mul__\\n\\n    @counted(\\"complex_operation\\")\\n    def reciprocal(self):\\n        d = self.re.square() + self.im.square()\\n        if d.lo <= 0:\\n            raise ValueError(\\"Complex rectangle may contain zero\\")\\n        return ComplexInterval(self.re / d, (-self.im) / d)\\n\\n    def __truediv__(self, other):\\n        return self * self.coerce(other).reciprocal()\\n\\n    def __rtruediv__(self, other):\\n        return self.coerce(other) / self\\n\\n    def __pow__(self, n):\\n        if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= 128:\\n            raise ValueError(\\"Bounded integer complex power required\\")\\n        ans, v = self.e.c(1), self\\n        while n:\\n            if n & 1:\\n                ans = ans * v\\n            n //= 2\\n            if n:\\n                v = v * v\\n        return ans\\n\\n    def abs_interval(self):\\n        return (self.re.square() + self.im.square()).sqrt()\\n\\n    def exp(self):\\n        s, c = self.e.sin_cos(self.im)\\n        scale = self.re.exp()\\n        return ComplexInterval(scale * c, scale * s)\\n\\n    def pair(self):\\n        return {\\"real\\": self.re.pair(), \\"imag\\": self.im.pair()}\\n\\n\\nclass Engine:\\n    def __init__(self, budget):\\n        self.b = budget\\n        self.down = Context(prec=PRECISION, rounding=ROUND_FLOOR,\\n                            Emin=-999999, Emax=999999)\\n        self.up = Context(prec=PRECISION, rounding=ROUND_CEILING,\\n                          Emin=-999999, Emax=999999)\\n        self.nearest = Context(prec=PRECISION, rounding=ROUND_HALF_EVEN,\\n                               Emin=-999999, Emax=999999)\\n        for ctx in (self.down, self.up, self.nearest):\\n            for sig in (InvalidOperation, DivisionByZero, Overflow):\\n                ctx.traps[sig] = True\\n        self.cache = {}\\n        self.trig_full_range_returns = 0\\n        with budget.request(\\"setup\\", {\\"precision\\": PRECISION,\\n                                      \\"trig_order\\": TRIG_ORDER}):\\n            self.pi = 16 * self.atan_reciprocal(5, 60) - 4 * self.atan_reciprocal(239, 20)\\n            self.sin_coefficients, self.cos_coefficients = [], []\\n            for k in range(TRIG_ORDER + 1):\\n                for target, power in ((self.sin_coefficients, 2*k+1),\\n                                      (self.cos_coefficients, 2*k)):\\n                    budget.unit(\\"coefficient\\")\\n                    target.append(self.i(Fraction((-1)**k, factorial(power))))\\n            # Taylor orders 65 and 66 respectively; this one bound covers both.\\n            self.trig_remainder = self.i(Fraction(\\n                4**(2*TRIG_ORDER+2), factorial(2*TRIG_ORDER+2)))\\n\\n    def i(self, value):\\n        if isinstance(value, Interval):\\n            if value.e is not self:\\n                raise ValueError(\\"Mixed engine\\")\\n            return value\\n        if isinstance(value, bool) or isinstance(value, (float, complex)):\\n            raise TypeError(\\"Use exact integers, decimals or rationals\\")\\n        if not isinstance(value, (int, str, Decimal, Fraction)):\\n            raise TypeError(\\"Unsupported exact scalar\\")\\n        key = (type(value).__name__, str(value))\\n        if key in self.cache:\\n            return self.cache[key]\\n        def convert():\\n            if isinstance(value, Fraction):\\n                n, d = Decimal(value.numerator), Decimal(value.denominator)\\n                lo, hi = self.down.divide(n, d), self.up.divide(n, d)\\n            else:\\n                lo = hi = Decimal(value)\\n            ans = Interval(self, lo, hi)\\n            # Fixed scalars and coefficients only; computed endpoints are\\n            # wrapped directly instead of filling this cache.\\n            if len(self.cache) < 4096:\\n                self.cache[key] = ans\\n            return ans\\n        return self.b.named_operation(\\"constant_conversion\\", convert)\\n\\n    def interval(self, low, high):\\n        a, b = self.i(low), self.i(high)\\n        return Interval(self, a.lo, b.hi)\\n\\n    def c(self, real=0, imag=0):\\n        return ComplexInterval(self.i(real), self.i(imag))\\n\\n    def atan_reciprocal(self, base, terms):\\n        total = Fraction(0)\\n        for k in range(terms):\\n            self.b.unit(\\"pi_term\\")\\n            total += Fraction((-1)**k, (2*k+1)*base**(2*k+1))\\n        next_term = Fraction((-1)**terms, (2*terms+1)*base**(2*terms+1))\\n        a, b = sorted((total, total + next_term))\\n        return self.interval(a, b)\\n\\n    @counted(\\"transcendental\\")\\n    def sin_cos(self, x):\\n        twopi = 2 * self.pi\\n        midpoint = self.nearest.divide(self.nearest.add(x.lo, x.hi), Decimal(2))\\n        midperiod = self.nearest.divide(\\n            self.nearest.add(twopi.lo, twopi.hi), Decimal(2))\\n        k = int(self.nearest.divide(midpoint, midperiod).to_integral_value(\\n            rounding=ROUND_HALF_EVEN))\\n        reduced = x - k * twopi\\n        if reduced.lo < -4 or reduced.hi > 4:\\n            self.trig_full_range_returns += 1\\n            return self.interval(-1, 1), self.interval(-1, 1)\\n        y = reduced.square()\\n        outputs = []\\n        for coeff in (self.sin_coefficients, self.cos_coefficients):\\n            p = coeff[-1]\\n            for c in reversed(coeff[:-1]):\\n                self.b.unit(\\"trig_term\\")\\n                p = p * y + c\\n            outputs.append(p)\\n        s = outputs[0] * reduced\\n        c = outputs[1]\\n        error = Interval(self, self.trig_remainder.hi.copy_negate(),\\n                         self.trig_remainder.hi)\\n        return ((s + error).intersect(-1, 1),\\n                (c + error).intersect(-1, 1))\\n","tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/model.py":"\\"\\"\\"Fixed-anchor all-time CTMC comparison; pure standard-library implementation.\\n\\nThe object compared here is the ideal rational finite CTMC.  This is not a\\nuniform-in-time qualification of the old stored F64 Poisson evaluator.\\n\\"\\"\\"\\nfrom decimal import Decimal\\nfrom fractions import Fraction\\nimport heapq\\nfrom arithmetic import Engine, ComplexInterval, Interval\\n\\nD = Fraction(8, 25)\\nRESET = Fraction(17, 20)\\nREFRACTORY = Fraction(1, 5)\\nUPPER = Fraction(4)\\nMAX_TIME = Fraction(6, 5)\\nQ = Fraction(1, 2)\\nOMEGA = Fraction(4096)\\nTAIL_Q = Fraction(8)\\nANCHORS = (Fraction(1, 4), Fraction(9, 20), RESET, Fraction(5, 4))\\nMUS = (Fraction(-1, 5), Fraction(0), Fraction(1, 5))\\nGRIDS = ((\\"coarse\\", Fraction(1, 8), Fraction(1, 50)),\\n         (\\"fine\\", Fraction(1, 16), Fraction(1, 100)))\\nBREAKPOINTS = (Fraction(0),) + tuple(Fraction(2)**k for k in range(-2, 13))\\nCHANNELS = (\\"fresh\\", \\"mixed\\")\\nMAX_NODES_PER_CONFIGURATION = 1363\\n\\n\\ndef add(a, b):\\n    return tuple(x + y for x, y in zip(a, b))\\n\\n\\ndef scale(a, t):\\n    return tuple(x * t for x in a)\\n\\n\\ndef multiply(a, b):\\n    return (a[0]*b[0], a[1]*b[0] + a[0]*b[1],\\n            a[2]*b[0] + 2*a[1]*b[1] + a[0]*b[2])\\n\\n\\nclass Transform:\\n    def __init__(self, engine, mu, delta, record):\\n        if mu not in MUS or delta not in tuple(g[1] for g in GRIDS):\\n            raise ValueError(\\"Only the frozen parameter panel is admitted\\")\\n        self.e, self.mu, self.delta = engine, mu, delta\\n        self.record = record\\n        with engine.b.request(\\"context\\", {\\"mu\\": str(mu), \\"delta\\": str(delta)}):\\n            self.rp = D/delta**2 + mu/(2*delta)\\n            self.rm = D/delta**2 - mu/(2*delta)\\n            if self.rp <= 0 or self.rm <= 0:\\n                raise ValueError(\\"Positive rates required\\")\\n            self.lam = self.rp + self.rm\\n            self.spec = {}\\n            for x in ANCHORS:\\n                n = x // delta\\n                theta = x/delta - n\\n                if n < 1 or (n+1)*delta >= UPPER:\\n                    raise ValueError(\\"Hat support outside the fixed interior\\")\\n                self.spec[x] = (int(n), theta)\\n            self.rho_q = self.real_rho(Q)\\n            self.kappa_q = (engine.i(mu) +\\n                            engine.i(mu*mu + 4*D*Q).sqrt())/(2*D)\\n            phase = engine.i(-Q*REFRACTORY).exp()\\n            self.k = {\\n                \\"discrete\\": phase*self.real_hat(self.rho_q, RESET),\\n                \\"brownian\\": phase*(self.kappa_q*(-RESET)).exp(),\\n            }\\n            self.den = {name: 1-value for name, value in self.k.items()}\\n            if any(v.lo <= 0 for v in self.den.values()):\\n                raise ValueError(\\"Renewal denominator was not enclosed positively\\")\\n            record[\\"domain\\"] = {\\n                \\"rp\\": str(self.rp), \\"rm\\": str(self.rm),\\n                \\"rho_at_q\\": self.rho_q.pair(),\\n                \\"denominator_lower_enclosures\\":\\n                    {k: v.pair() for k, v in self.den.items()},\\n            }\\n\\n    def real_rho(self, q):\\n        e = self.e\\n        a = e.i(q + self.lam)\\n        w = (a.square() - 4*e.i(self.rp)*self.rm).sqrt()\\n        return 2*e.i(self.rm)/(a+w)\\n\\n    def real_hat(self, rho, x):\\n        n, theta = self.spec[x]\\n        return (1-theta)*(rho**n) + theta*(rho**(n+1))\\n\\n    def discrete_root(self, omega):\\n        e = self.e\\n        a, c = e.i(Q+self.lam), e.i(4*self.rp*self.rm)\\n        w0sq = a.square() - c\\n        real = w0sq - omega.square()\\n        imag = 2*a*omega\\n        norm = (real.square() + imag.square()).sqrt()\\n        u2 = ((norm + real)/2).intersect(w0sq, a.square())\\n        # Equivalent stable expression; use it only when its denominator is\\n        # definitely positive.  Intersecting two valid enclosures is valid.\\n        denom = norm - real\\n        if omega.lo > 0 and denom.lo > 0:\\n            stable = 2*a.square()*omega.square()/denom\\n            u2 = u2.intersect(stable, stable)\\n        u = u2.sqrt()\\n        w = ComplexInterval(u, a*omega/u)\\n        ar = ComplexInterval(a, omega)\\n        rho = e.c(2*self.rm)/(ar+w)\\n        # Positive-kernel |rho(q+iw)| <= rho(q), and Re rho>0, Im rho<=0.\\n        rho = ComplexInterval(rho.re.intersect(0, self.rho_q),\\n                              rho.im.intersect(-self.rho_q, 0))\\n        return ar, w, rho\\n\\n    def raw_jets(self, omega):\\n        e = self.e\\n        ar, wd, rho = self.discrete_root(omega)\\n        highest = max(n+1 for n, _ in self.spec.values())\\n        powers = [e.c(1)]\\n        for _ in range(highest):\\n            powers.append(powers[-1]*rho)\\n        # Invert the root while its real part is strictly positive.\\n        # A Cartesian enclosure of W**3 can contain zero even though W never\\n        # vanishes. Powers of an already valid inverse require no new division.\\n        inv_wd = wd.reciprocal()\\n        inv_wd2, inv_wd3 = inv_wd*inv_wd, inv_wd*inv_wd*inv_wd\\n        discrete = {}\\n        for x, (n, theta) in self.spec.items():\\n            p, r = powers[n], powers[n+1]\\n            a0 = p*(1-theta) + r*theta\\n            a1 = p*(n*(1-theta)) + r*((n+1)*theta)\\n            a2 = p*(n*n*(1-theta)) + r*((n+1)**2*theta)\\n            discrete[x] = (a0, -a1*inv_wd,\\n                           a2*inv_wd2 + ar*a1*inv_wd3)\\n\\n        zr, zi = e.i(self.mu*self.mu+4*D*Q), 4*e.i(D)*omega\\n        norm = (zr.square()+zi.square()).sqrt()\\n        u = ((norm+zr)/2).sqrt()\\n        wb = ComplexInterval(u, zi/(2*u))\\n        kappa = (wb+self.mu)/(2*D)\\n        inv_wb = wb.reciprocal()\\n        inv_wb2, inv_wb3 = inv_wb*inv_wb, inv_wb*inv_wb*inv_wb\\n        brownian = {}\\n        for x in ANCHORS:\\n            value = (kappa*(-x)).exp()\\n            brownian[x] = (value, value*(-x)*inv_wb,\\n                           value*(e.c(x*x)*inv_wb2 + e.c(2*D*x)*inv_wb3))\\n        return discrete, brownian\\n\\n    def phase(self, s, duration):\\n        v = (s*(-duration)).exp()\\n        return (v, v*(-duration), v*(duration*duration))\\n\\n    def quotient(self, numerator, qjet, mode):\\n        e = self.e\\n        den = 1-qjet[0]\\n        k, lower = self.k[mode], self.den[mode]\\n        den = ComplexInterval(\\n            den.re.intersect(lower, 1+k),\\n            den.im.intersect(-k, k))\\n        inv = den.reciprocal()\\n        inv2, inv3 = inv*inv, inv*inv*inv\\n        n0, n1, n2 = numerator\\n        _, q1, q2 = qjet\\n        return (n0*inv,\\n                n1*inv+n0*q1*inv2,\\n                n2*inv+2*n1*q1*inv2+n0*q2*inv2\\n                +2*n0*q1*q1*inv3)\\n\\n    def evaluate(self, left, right):\\n        e = self.e\\n        with e.b.request(\\"jet\\", {\\"mu\\": str(self.mu), \\"delta\\": str(self.delta),\\n                                  \\"omega\\": [str(left), str(right)]}):\\n            omega = e.interval(left, right)\\n            s = ComplexInterval(e.i(Q), omega)\\n            sd, sb = self.raw_jets(omega)\\n            ph = self.phase(s, REFRACTORY)\\n            ph_initial = self.phase(s, Fraction(1, 10))\\n            both = {}\\n            for mode, raw in ((\\"discrete\\", sd), (\\"brownian\\", sb)):\\n                reset = multiply(ph, raw[RESET])\\n                mixed = add(add(scale(raw[Fraction(1, 4)], Fraction(1, 2)),\\n                                scale(raw[Fraction(5, 4)], Fraction(1, 4))),\\n                            scale(multiply(ph_initial, raw[RESET]), Fraction(1, 4)))\\n                both[mode] = {\\n                    \\"fresh\\": self.quotient(raw[Fraction(9, 20)], reset, mode),\\n                    \\"mixed\\": self.quotient(mixed, reset, mode),\\n                }\\n            invs = s.reciprocal()\\n            invs2, invs3 = invs*invs, invs*invs*invs\\n            result = {}\\n            for name in CHANNELS:\\n                dd = tuple(a-b for a, b in zip(both[\\"discrete\\"][name],\\n                                               both[\\"brownian\\"][name]))\\n                result[name] = (\\n                    dd[0]*invs,\\n                    dd[1]*invs-dd[0]*invs2,\\n                    dd[2]*invs-2*dd[1]*invs2+2*dd[0]*invs3,\\n                )\\n            return result\\n\\n    def tails(self):\\n        e = self.e\\n        with e.b.request(\\"tail\\", {\\"mu\\": str(self.mu), \\"delta\\": str(self.delta),\\n                                   \\"omega\\": str(OMEGA), \\"tail_q\\": str(TAIL_Q)}):\\n            discrete, brownian = {}, {}\\n            ratio = e.i(2*self.rm/OMEGA)\\n            for x, (n, theta) in self.spec.items():\\n                discrete[x] = ((1-theta)*(ratio**n)/n\\n                               + theta*(ratio**(n+1))/(n+1))\\n                z = e.i(x)*e.i(OMEGA/(2*D)).sqrt()\\n                brownian[x] = 2*((-self.mu*x/(2*D)-z).exp())/z\\n            phase = e.i(-Q/10).exp()\\n            def mix(raw):\\n                return (raw[Fraction(1, 4)]/2+raw[Fraction(5, 4)]/4\\n                        +phase*raw[RESET]/4)\\n            high = {\\n                \\"fresh\\": discrete[Fraction(9, 20)]/self.den[\\"discrete\\"]\\n                         +brownian[Fraction(9, 20)]/self.den[\\"brownian\\"],\\n                \\"mixed\\": mix(discrete)/self.den[\\"discrete\\"]\\n                         +mix(brownian)/self.den[\\"brownian\\"],\\n            }\\n            rho = self.real_rho(TAIL_Q)\\n            reset = self.real_hat(rho, RESET)\\n            ratio_reset = e.i(-TAIL_Q*REFRACTORY).exp()*reset\\n            geometric, power = e.i(0), e.i(1)\\n            # ceil(T/h)=6, fixed once before execution.\\n            for _ in range(6):\\n                geometric = geometric+power\\n                power = power*ratio_reset\\n            escape = (e.i(TAIL_Q*MAX_TIME).exp()\\n                      *(rho**int(UPPER/self.delta))*geometric)\\n            return high, escape, {\\n                \\"high_frequency_integrals\\": {k: v.pair() for k, v in high.items()},\\n                \\"discrete_tail_by_anchor\\": {str(k): v.pair() for k, v in discrete.items()},\\n                \\"brownian_tail_by_anchor\\": {str(k): v.pair() for k, v in brownian.items()},\\n                \\"upper_escape\\": escape.pair(),\\n                \\"upper_escape_rho\\": rho.pair(),\\n                \\"upper_escape_reset_ratio\\": ratio_reset.pair(),\\n                \\"upper_escape_geometric\\": geometric.pair(),\\n            }\\n\\n\\ndef panel(transform, left, right, parent, nodes):\\n    e = transform.e\\n    node = {\\"id\\": len(nodes), \\"parent\\": parent, \\"left\\": str(left),\\n            \\"right\\": str(right), \\"status\\": \\"started\\", \\"children\\": []}\\n    nodes.append(node)\\n    try:\\n        with e.b.request(\\"panel\\", {\\"node\\": node[\\"id\\"],\\n                                   \\"left\\": str(left), \\"right\\": str(right),\\n                                   \\"mu\\": str(transform.mu),\\n                                   \\"delta\\": str(transform.delta)}):\\n            midpoint, half = (left+right)/2, (right-left)/2\\n            center = transform.evaluate(midpoint, midpoint)\\n            whole = transform.evaluate(left, right)\\n            local = {}\\n            evidence = {}\\n            h = e.i(half)\\n            for name in CHANNELS:\\n                z0, z1, _ = center[name]\\n                n0, n1 = z0.abs_interval(), z1.abs_interval()\\n                m2 = whole[name][2].abs_interval().hi\\n                lo = (2*h*e.i(n0.lo)-h.square()*e.i(n1.hi)\\n                      -e.i(m2)*(h**3)/3).lo\\n                hi = (2*h*(e.i(n0.hi).square()\\n                            +h.square()*e.i(n1.hi).square()/3).sqrt()\\n                      +e.i(m2)*(h**3)/3).hi\\n                local[name] = [max(Decimal(0), lo), hi]\\n                evidence[name] = {\\n                    \\"Z_at_center\\": z0.pair(), \\"Z_s_at_center\\": z1.pair(),\\n                    \\"Z_ss_on_cell\\": whole[name][2].pair(),\\n                    \\"abs_Z0\\": n0.pair(), \\"abs_Z1\\": n1.pair(),\\n                    \\"M2_upper\\": str(m2),\\n                }\\n            node[\\"evidence\\"] = evidence\\n            node[\\"local\\"] = {k: [str(v[0]), str(v[1])] for k, v in local.items()}\\n            node[\\"_bounds\\"] = local\\n            node[\\"_left\\"], node[\\"_right\\"] = left, right\\n            node[\\"status\\"] = \\"completed\\"\\n            return node[\\"id\\"]\\n    except BaseException as exc:\\n        node[\\"status\\"], node[\\"error\\"] = \\"failed\\", repr(exc)\\n        raise\\n\\n\\ndef propagate(engine, nodes, idx):\\n    while idx is not None:\\n        node = nodes[idx]\\n        if len(node[\\"children\\"]) == 2:\\n            a, b = (nodes[j] for j in node[\\"children\\"])\\n            for name in CHANNELS:\\n                lo, hi = engine.b.operation(lambda: (\\n                    engine.down.add(a[\\"_bounds\\"][name][0], b[\\"_bounds\\"][name][0]),\\n                    engine.up.add(a[\\"_bounds\\"][name][1], b[\\"_bounds\\"][name][1])))\\n                oldlo, oldhi = node[\\"_bounds\\"][name]\\n                newlo, newhi = max(oldlo, lo), min(oldhi, hi)\\n                if newlo > newhi:\\n                    raise ValueError(\\"Contradictory integral enclosures\\")\\n                node[\\"_bounds\\"][name] = [newlo, newhi]\\n        idx = node[\\"parent\\"]\\n\\n\\ndef total_bounds(engine, nodes, roots):\\n    ans = {k: [Decimal(0), Decimal(0)] for k in CHANNELS}\\n    for rid in roots:\\n        for name in CHANNELS:\\n            lo, hi = nodes[rid][\\"_bounds\\"][name]\\n            ans[name] = list(engine.b.operation(lambda: (\\n                engine.down.add(ans[name][0], lo),\\n                engine.up.add(ans[name][1], hi))))\\n    return ans\\n\\n\\ndef run_configuration(engine, mu, grid, record, progress):\\n    name, delta, gate = grid\\n    record[\\"status\\"] = \\"started\\"\\n    record[\\"nodes\\"], record[\\"roots\\"], record[\\"iterations\\"] = [], [], []\\n    nodes, roots = record[\\"nodes\\"], record[\\"roots\\"]\\n    try:\\n        transform = Transform(engine, mu, delta, record)\\n        high, escape, tail_record = transform.tails()\\n        record[\\"tail\\"] = tail_record\\n        factor = engine.i(Q*MAX_TIME).exp()/engine.pi\\n        record[\\"inverse_factor\\"] = factor.pair()\\n        record[\\"gate\\"] = str(gate)\\n        for left, right in zip(BREAKPOINTS[:-1], BREAKPOINTS[1:]):\\n            roots.append(panel(transform, left, right, None, nodes))\\n        statuses = {k: \\"pending\\" for k in CHANNELS}\\n        heap, heap_pending = [], None\\n\\n        def priority(nd, keys):\\n            gap = max(engine.b.operation(lambda k=k: engine.up.subtract(\\n                nd[\\"_bounds\\"][k][1], nd[\\"_bounds\\"][k][0])) for k in keys)\\n            return (gap.copy_negate(), nd[\\"_left\\"], nd[\\"id\\"])\\n\\n        while True:\\n            engine.b.check_time()\\n            integrals = total_bounds(engine, nodes, roots)\\n            stage = {\\"integrals\\": {}, \\"bounds\\": {}, \\"states\\": {}}\\n            for key in CHANNELS:\\n                lo, hi = integrals[key]\\n                upper = (factor*(engine.i(hi)+high[key])+escape).hi\\n                lower = (factor*engine.i(lo)).lo\\n                stage[\\"integrals\\"][key] = [str(lo), str(hi)]\\n                stage[\\"bounds\\"][key] = {\\n                    \\"space_error_upper\\": str(upper),\\n                    \\"absolute_transform_majorant_lower\\": str(lower),\\n                    \\"high_frequency_upper\\": str((factor*high[key]).hi),\\n                    \\"upper_escape_upper\\": str(escape.hi),\\n                }\\n                if upper <= engine.i(gate).lo:\\n                    statuses[key] = \\"qualified\\"\\n                elif lower > engine.i(gate).hi:\\n                    statuses[key] = \\"fixed_majorant_obstruction\\"\\n                stage[\\"states\\"][key] = statuses[key]\\n            record[\\"iterations\\"].append(stage)\\n            record[\\"latest\\"] = stage\\n            pending = tuple(k for k in CHANNELS if statuses[k] == \\"pending\\")\\n            if len(record[\\"iterations\\"]) == 1 or len(record[\\"iterations\\"]) % 16 == 0 or not pending:\\n                progress()\\n            if not pending:\\n                break\\n            if len(nodes) >= MAX_NODES_PER_CONFIGURATION:\\n                for key in pending:\\n                    statuses[key] = \\"fixed_refinement_unresolved\\"\\n                    stage[\\"states\\"][key] = statuses[key]\\n                record[\\"refinement_limit\\"] = MAX_NODES_PER_CONFIGURATION\\n                progress()\\n                break\\n            if pending != heap_pending:\\n                heap = [priority(nd, pending) for nd in nodes\\n                        if nd[\\"status\\"] == \\"completed\\" and not nd[\\"children\\"]]\\n                heapq.heapify(heap)\\n                heap_pending = pending\\n            if not heap:\\n                raise RuntimeError(\\"No refinable leaf\\")\\n            _, _, idx = heapq.heappop(heap)\\n            old = nodes[idx]\\n            with engine.b.request(\\"split\\", {\\"mu\\": str(mu), \\"grid\\": name, \\"node\\": idx}):\\n                left, right = old[\\"_left\\"], old[\\"_right\\"]\\n                midpoint = (left+right)/2\\n                first = panel(transform, left, midpoint, idx, nodes)\\n                old[\\"pending_children\\"] = [first]\\n                second = panel(transform, midpoint, right, idx, nodes)\\n                old[\\"pending_children\\"].append(second)\\n                old[\\"children\\"] = [first, second]\\n                old.pop(\\"pending_children\\")\\n                propagate(engine, nodes, idx)\\n                heapq.heappush(heap, priority(nodes[first], pending))\\n                heapq.heappush(heap, priority(nodes[second], pending))\\n        record[\\"status\\"] = (\\"completed\\" if all(s == \\"qualified\\" for s in statuses.values())\\n                            else \\"bound_method_rejected\\")\\n        record[\\"acceptance\\"] = all(s == \\"qualified\\" for s in statuses.values())\\n        return record[\\"acceptance\\"]\\n    except BaseException as exc:\\n        record[\\"status\\"], record[\\"error\\"], record[\\"acceptance\\"] = \\"failed\\", repr(exc), False\\n        raise\\n","tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/qualify.py":"\\"\\"\\"One frozen qualification. No reference/model imports or provider retries.\\"\\"\\"\\nimport argparse\\nimport decimal\\nimport hashlib\\nimport json\\nimport os\\nfrom pathlib import Path\\nimport platform\\nimport resource\\nimport sys\\nfrom time import monotonic\\nfrom uuid import uuid4\\nfrom decimal import Decimal\\nfrom fractions import Fraction\\nfrom arithmetic import Budget, Engine, SCIENCE_SECONDS, PRECISION\\nfrom model import (MUS, GRIDS, D, RESET, REFRACTORY, UPPER, MAX_TIME,\\n                   Q, OMEGA, TAIL_Q, BREAKPOINTS, run_configuration)\\n\\nHERE = Path(__file__).resolve().parent\\n\\n\\ndef clean(value):\\n    if isinstance(value, (Decimal, Fraction)):\\n        return str(value)\\n    if isinstance(value, dict):\\n        return {(\\"aggregate_integral\\" if k == \\"_bounds\\" else k): clean(v)\\n                for k, v in value.items() if k not in (\\"_left\\", \\"_right\\")}\\n    if isinstance(value, (list, tuple)):\\n        return [clean(v) for v in value]\\n    return value\\n\\n\\ndef atomic_json(path, obj):\\n    temporary = path.with_name(path.name + \\".part\\")\\n    data = (json.dumps(clean(obj), indent=2, ensure_ascii=False,\\n                       allow_nan=False) + \\"\\\\n\\").encode(\\"utf-8\\")\\n    with temporary.open(\\"wb\\") as stream:\\n        stream.write(data)\\n        stream.flush()\\n        os.fsync(stream.fileno())\\n    temporary.replace(path)\\n\\n\\ndef source_binding():\\n    raw = (HERE / \\"SOURCE_MANIFEST.json\\").read_bytes()\\n    manifest = json.loads(raw)\\n    rows = []\\n    for item in manifest[\\"files\\"]:\\n        relative = item[\\"path\\"]\\n        if Path(relative).is_absolute() or \\"..\\" in Path(relative).parts:\\n            raise ValueError(\\"Invalid manifest path\\")\\n        data = (HERE / relative).read_bytes()\\n        if len(data) != item[\\"bytes\\"] or hashlib.sha256(data).hexdigest() != item[\\"sha256\\"]:\\n            raise ValueError(\\"Frozen source mismatch: \\" + relative)\\n        rows.append(dict(item))\\n    return {\\"manifest_sha256\\": hashlib.sha256(raw).hexdigest(), \\"files\\": rows}\\n\\n\\ndef runtime_contract():\\n    affinity = sorted(os.sched_getaffinity(0))\\n    limits = {name: resource.getrlimit(kind) for name, kind in (\\n        (\\"as\\", resource.RLIMIT_AS), (\\"cpu\\", resource.RLIMIT_CPU),\\n        (\\"fsize\\", resource.RLIMIT_FSIZE))}\\n    if len(affinity) != 1:\\n        raise ValueError(\\"Actual one-CPU affinity required\\")\\n    for name, cap in ((\\"as\\", 1024**3), (\\"cpu\\", 190), (\\"fsize\\", 64*1024**2)):\\n        soft, hard = limits[name]\\n        if not 0 < soft <= hard <= cap:\\n            raise ValueError(\\"Finite actual child resource cap required: \\" + name)\\n    if sys.version_info < (3, 10):\\n        raise ValueError(\\"Python >=3.10 required\\")\\n    return {\\"python\\": sys.version, \\"implementation\\": platform.python_implementation(),\\n            \\"decimal_version\\": decimal.__version__,\\n            \\"libmpdec_version\\": decimal.__libmpdec_version__,\\n            \\"affinity\\": affinity, \\"limits\\": limits, \\"precision\\": PRECISION,\\n            \\"binary_float_scientific_values\\": False}\\n\\n\\ndef primitive_sanity(engine, checks, evidence):\\n    third = engine.i(Fraction(1, 3))\\n    evidence[\\"one_third\\"] = third.pair()\\n    checks[\\"one_third_outward\\"] = Fraction(third.lo) <= Fraction(1, 3) <= Fraction(third.hi)\\n    root = engine.i(4).sqrt()\\n    evidence[\\"sqrt_four\\"] = root.pair()\\n    checks[\\"sqrt_four_contains_two\\"] = root.lo <= 2 <= root.hi\\n    exp0 = engine.i(0).exp()\\n    evidence[\\"exp_zero\\"] = exp0.pair()\\n    checks[\\"exp_zero_contains_one\\"] = exp0.lo <= 1 <= exp0.hi\\n    evidence[\\"pi\\"] = engine.pi.pair()\\n    checks[\\"pi_in_coarse_exact_bracket\\"] = 3 < engine.pi.lo and Fraction(engine.pi.hi) < Fraction(22, 7)\\n    sin0, cos0 = engine.sin_cos(engine.i(0))\\n    evidence[\\"sin_zero\\"], evidence[\\"cos_zero\\"] = sin0.pair(), cos0.pair()\\n    checks[\\"sin_zero_contains_zero\\"] = sin0.lo <= 0 <= sin0.hi\\n    checks[\\"cos_zero_contains_one\\"] = cos0.lo <= 1 <= cos0.hi\\n    if not all(checks.values()):\\n        raise ValueError(\\"Exact primitive identity check failed\\")\\n\\n\\ndef main():\\n    parser = argparse.ArgumentParser()\\n    parser.add_argument(\\"--output\\", required=True)\\n    args = parser.parse_args()\\n    output = Path(args.output).resolve()\\n    output.mkdir(parents=True, exist_ok=False)\\n    started = monotonic()\\n    result = {\\n        \\"schema\\": \\"hepta.hcsn.ctmc-uniform-transform-bound.v1\\",\\n        \\"execution_id\\": str(uuid4()), \\"status\\": \\"started\\", \\"acceptance\\": False,\\n        \\"provider\\": os.environ.get(\\"HCSN_EXECUTION_PROVIDER\\", \\"unlabelled CPU\\"),\\n        \\"scientific_object\\": \\"ideal rational finite CTMC versus original Brownian renewal\\",\\n        \\"observations\\": \\"every t in [0,6/5], fixed anchors and mixed initial state\\",\\n        \\"new_gaussian_reference_calls\\": 0, \\"new_financial_calls\\": 0,\\n        \\"new_trajectory_simulations\\": 0, \\"new_ctmc_grid_trajectories\\": 0,\\n        \\"frozen_parameters\\": {\\n            \\"D\\": str(D), \\"reset\\": str(RESET), \\"refractory\\": str(REFRACTORY),\\n            \\"upper\\": str(UPPER), \\"Tmax\\": str(MAX_TIME), \\"q\\": str(Q),\\n            \\"omega\\": str(OMEGA), \\"upper_escape_q\\": str(TAIL_Q),\\n            \\"base_breakpoints\\": list(map(str, BREAKPOINTS))},\\n        \\"rows\\": [\\n            {\\"name\\": \\"mu%d_%s\\" % (i, grid[0]), \\"mu\\": str(mu),\\n             \\"grid\\": grid[0], \\"delta\\": str(grid[1]), \\"gate\\": str(grid[2]),\\n             \\"status\\": \\"not_started\\", \\"acceptance\\": False}\\n            for i, mu in enumerate(MUS) for grid in GRIDS],\\n        \\"open_scope\\": [\\n            \\"all-positive-state/all-small-time original gates are disproved\\",\\n            \\"uniform actual old F64 evaluator errors are not qualified here\\",\\n            \\"no state/parameter-gradient or variable-coefficient claim\\"],\\n    }\\n    atomic_json(output / \\"RESULTS_STARTED.json\\", result)\\n    budget = None\\n    try:\\n        result[\\"sources\\"] = source_binding()\\n        result[\\"runtime\\"] = runtime_contract()\\n        budget = Budget()\\n        engine = Engine(budget)\\n        result[\\"primitive_checks\\"], result[\\"primitive_evidence\\"] = {}, {}\\n        primitive_sanity(engine, result[\\"primitive_checks\\"], result[\\"primitive_evidence\\"])\\n\\n        def progress():\\n            atomic_json(output / \\"PROGRESS.json\\", {\\n                \\"execution_id\\": result[\\"execution_id\\"], \\"status\\": result[\\"status\\"],\\n                \\"rows\\": [{\\"name\\": r[\\"name\\"], \\"status\\": r[\\"status\\"],\\n                          \\"latest\\": r.get(\\"latest\\"),\\n                          \\"nodes_in_RAM\\": len(r.get(\\"nodes\\", []))}\\n                         for r in result[\\"rows\\"]],\\n                \\"attempts\\": budget.attempts,\\n                \\"scientific_elapsed_seconds\\": monotonic()-budget.started,\\n                \\"checkpoint_scope\\": \\"summary only; unflushed arrays unknown after OS kill\\",\\n            })\\n\\n        idx = 0\\n        for mu in MUS:\\n            for grid in GRIDS:\\n                row = result[\\"rows\\"][idx]\\n                row[\\"status\\"] = \\"preparing\\"\\n                progress()\\n                run_configuration(engine, mu, grid, row, progress)\\n                idx += 1\\n        budget.check_time()\\n        result[\\"acceptance\\"] = all(result[\\"primitive_checks\\"].values()) and all(\\n            r[\\"acceptance\\"] for r in result[\\"rows\\"])\\n        result[\\"status\\"] = \\"completed\\" if result[\\"acceptance\\"] else \\"bound_method_rejected\\"\\n    except BaseException as exc:\\n        result[\\"status\\"], result[\\"acceptance\\"], result[\\"error\\"] = \\"failed\\", False, repr(exc)\\n    finally:\\n        science_end = monotonic()\\n        if budget is not None:\\n            result[\\"budget\\"] = budget.snapshot()\\n            result[\\"science_seconds\\"] = science_end-budget.started\\n            if result[\\"science_seconds\\"] > SCIENCE_SECONDS:\\n                result[\\"acceptance\\"], result[\\"deadline_exceeded\\"] = False, True\\n        result[\\"process_peak_rss_bytes\\"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024\\n        result[\\"elapsed_before_result_write_seconds\\"] = science_end-started\\n        atomic_json(output / \\"RESULTS.json\\", result)\\n        raw = (output / \\"RESULTS.json\\").read_bytes()\\n        receipt = {\\n            \\"execution_id\\": result[\\"execution_id\\"],\\n            \\"scientific_acceptance\\": result[\\"acceptance\\"], \\"status\\": result[\\"status\\"],\\n            \\"results_bytes\\": len(raw), \\"results_sha256\\": hashlib.sha256(raw).hexdigest(),\\n            \\"total_entrypoint_seconds\\": monotonic()-started,\\n            \\"scope\\": \\"one bounded fixed transform-bound execution; no new Gaussian reference\\",\\n        }\\n        atomic_json(output / \\"EXECUTION_RECEIPT.json\\", receipt)\\n    print(json.dumps(receipt, sort_keys=True))\\n    return 0 if result[\\"acceptance\\"] else 2\\n\\n\\nif __name__ == \\"__main__\\":\\n    sys.exit(main())\\n"}')
FILE_SHA256=json.loads('{"tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/PROTOCOL_ZH.md":"5ecbadc1c939d614c5af18e8438e2a14b847e48c51c776eb5f340c0a1b0f5602","tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/README.md":"936589add08ddb9c44cfbbe837c82ec062d7c7b957693dec43ab93533a81a695","tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/SOURCE_MANIFEST.json":"3b48c49fba010d3d137e89bc2476fcbbd358f7f902cf134fb684ea1a09d9733c","tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/STATIC_CHECK.json":"c50fd9c4d75d447361b0120a050cca039760ede3184e9cefbc59fe557830f4ca","tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/STATUS.json":"6c35ea3d2be872c00c1ac2b4e53e6065cb3795b29f71e2c6e52981167f26b972","tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/THEORY_ZH.md":"3fd19555cbd98986a3edcf96e61f48b746fe3a2f459e123cbf88d59654da6761","tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/arithmetic.py":"a055db0870d8cb0f7413bd7a6619ecb1b3301b8adcb7ba62c78e8b49014ab149","tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/model.py":"43cd3e8a817d8b51642a63309744fbcf2d9decff6e60af7ab5ce140cb09154c5","tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/qualify.py":"bdf780b9fec26b777e91fe6b9611a875769a1c93087f5a04042f81d149ea3ef8"}')
DECLARED_SOURCE_BYTES=62174
CHILD_CODE='"""Owned, gated scientific child. No numerical import before resource admission."""\nimport ctypes\nimport json\nimport os\nimport pathlib\nimport platform\nimport resource\nimport runpy\nimport signal\nimport sys\n\n(root,source,output,commit,parent_pid,parent_ticks,cpu,gate_fd)=sys.argv[1:]\nroot,source=pathlib.Path(root),pathlib.Path(source)\nparent_pid,parent_ticks,cpu,gate_fd=map(int,(parent_pid,parent_ticks,cpu,gate_fd))\nWORKER_BYTES,FILE_BYTES=1<<30,64<<20\nWORKER_CPU=(185,190)\nlimits={"status":"started","pid":os.getpid(),"expected_parent_pid":parent_pid,\n    "expected_parent_start_ticks":parent_ticks,"expected_cpu":cpu,\n    "numpy_already_loaded":"numpy" in sys.modules,"entry_attempted":False,\n    "peak_rss_before_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}\n\ndef require(condition,message):\n    if not condition:\n        raise RuntimeError(message)\n\ndef identity(pid):\n    tail=pathlib.Path("/proc/"+str(pid)+"/stat").read_text().rsplit(")",1)[1].split()\n    return {"pid":pid,"pgid":os.getpgid(pid),"start_ticks":int(tail[19])}\n\ndef pin_threads():\n    for _ in range(3):\n        for item in pathlib.Path("/proc/self/task").iterdir():\n            try:\n                os.sched_setaffinity(int(item.name),{cpu})\n            except ProcessLookupError:\n                pass\n        masks={}\n        for item in pathlib.Path("/proc/self/task").iterdir():\n            try:\n                masks[item.name]=sorted(os.sched_getaffinity(int(item.name)))\n            except ProcessLookupError:\n                pass\n        if masks and all(mask==[cpu] for mask in masks.values()):\n            return masks\n    raise RuntimeError("All child threads must share the admitted CPU")\n\ndef save_limits():\n    path=root/"RESOURCE_LIMITS.json"\n    temporary=path.with_suffix(".json.new")\n    with temporary.open("w",encoding="utf-8") as handle:\n        json.dump(limits,handle,indent=2,allow_nan=False)\n        handle.write("\\n")\n        handle.flush()\n        os.fsync(handle.fileno())\n    temporary.replace(path)\n\nlibc=None\nread_death_signal=None\nsave_limits()\ntry:\n    require(sys.platform=="linux" and os.getppid()==parent_pid,\n            "Registered Linux and still-owning parent required")\n    before_parent=identity(parent_pid)\n    require(before_parent["start_ticks"]==parent_ticks,"Parent PID identity changed")\n    libc=ctypes.CDLL(None,use_errno=True)\n    libc.prctl.argtypes=(ctypes.c_int,ctypes.c_void_p,\n                        ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong)\n    libc.prctl.restype=ctypes.c_int\n    # SIGKILL guarantees no live independent session after abrupt parent death.\n    if libc.prctl(1,ctypes.c_void_p(int(signal.SIGKILL)),0,0,0)!=0:\n        raise OSError(ctypes.get_errno(),"PR_SET_PDEATHSIG")\n    def read_death_signal():\n        value=ctypes.c_int(0)\n        if libc.prctl(2,ctypes.byref(value),0,0,0)!=0:\n            raise OSError(ctypes.get_errno(),"PR_GET_PDEATHSIG")\n        return int(value.value)\n    require(read_death_signal()==int(signal.SIGKILL),"Parent-death signal readback")\n    require(os.getppid()==parent_pid and identity(parent_pid)==before_parent,\n            "Parent disappeared during PDEATHSIG installation")\n    limits.update(parent_identity=before_parent,parent_death_signal="SIGKILL",\n        parent_death_signal_readback=read_death_signal(),\n        parent_installation_race_check=True)\n    resource.setrlimit(resource.RLIMIT_AS,(WORKER_BYTES,WORKER_BYTES))\n    resource.setrlimit(resource.RLIMIT_CPU,WORKER_CPU)\n    resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_BYTES,FILE_BYTES))\n    masks=pin_threads()\n    for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):\n        os.environ[name]="1"\n    limits.update(affinity_actual=sorted(os.sched_getaffinity(0)),\n        thread_affinities=masks,rlimit_as_actual=list(resource.getrlimit(resource.RLIMIT_AS)),\n        rlimit_cpu_actual=list(resource.getrlimit(resource.RLIMIT_CPU)),\n        rlimit_fsize_actual=list(resource.getrlimit(resource.RLIMIT_FSIZE)),\n        set_before_numpy_import="numpy" not in sys.modules,\n        identity=identity(os.getpid()))\n    require(limits["numpy_already_loaded"] is False\n        and limits["set_before_numpy_import"] is True\n        and limits["rlimit_as_actual"]==[WORKER_BYTES]*2\n        and limits["rlimit_cpu_actual"]==list(WORKER_CPU)\n        and limits["rlimit_fsize_actual"]==[FILE_BYTES]*2\n        and limits["affinity_actual"]==[cpu]\n        and limits["identity"]["pgid"]==os.getpid(),"Child resource admission")\n    libc.fegetround.argtypes=()\n    libc.fegetround.restype=ctypes.c_int\n    limits.update(rounding_mode_before=int(libc.fegetround()),\n        rounding_mode_required="glibc FE_TONEAREST (0); checked, never changed",\n        libc=list(platform.libc_ver()),\n        float_info={name:getattr(sys.float_info,name) for name in\n                    ("radix","mant_dig","max_exp","min_exp","rounds")})\n    require(limits["libc"][0]=="glibc" and limits["rounding_mode_before"]==0\n        and sys.float_info.radix==2 and sys.float_info.mant_dig==53\n        and sys.float_info.max_exp==1024 and sys.float_info.min_exp==-1021,\n        "Binary64/rounding contract")\n    limits["scientific_dependencies"]="Python standard library only"\n    owner=json.loads((root/"OWNED_REQUEST.json").read_text())\n    require(owner["request_id"]=="hcsn-ctmc-uniform-r7r2-20261231-v3-durable"\n        and owner["source_commit"]==commit\n        and owner["parent_identity"]==before_parent and owner["cpu"]==cpu,\n        "Owned request binding")\n    before_modules={name:name in sys.modules for name in ("arithmetic","model")}\n    require(not any(before_modules.values()),"Scientific module was imported before gate")\n    limits.update(status="ready_before_gate",\n        scientific_module_imported_before_gate=any(before_modules.values()),\n        scientific_module_presence_before_gate=before_modules)\n    save_limits()\n    gate=os.read(gate_fd,1)\n    os.close(gate_fd)\n    require(gate==b"G" and os.getppid()==parent_pid\n        and identity(parent_pid)==before_parent\n        and read_death_signal()==int(signal.SIGKILL),"Unique live-parent gate")\n    handshake=json.loads((root/"RESOURCE_HANDSHAKE.json").read_text())\n    parent=handshake["parent"]\n    B=handshake["parent_limit_bytes"]\n    require(handshake["request_id"]==owner["request_id"]\n        and handshake["source_commit"]==commit\n        and handshake["child_identity"]==limits["identity"]\n        and handshake["child_limit_bytes"]==WORKER_BYTES\n        and handshake["total_process_address_limit_bytes"]==B+WORKER_BYTES\n        and (256<<20)<=B<=(4096<<20)\n        and parent["identity"]==before_parent\n        and parent["rlimit_as"]==[B,B]\n        and parent["rlimit_fsize"]==[FILE_BYTES]*2\n        and parent["rlimit_cpu"]==owner["parent_cpu_limits"]\n        and B==owner["parent_limit_bytes"]\n        and parent["thread_affinities"]\n        and all(mask==[cpu] for mask in parent["thread_affinities"].values()),\n        "Actual parent-child resource handshake")\n    limits.update(status="completed",science_gate_received=True,\n        parent_limit_bytes=B,total_process_address_limit_bytes=B+WORKER_BYTES)\n    save_limits()\nexcept BaseException as error:\n    limits.update(status="failed",error_type=type(error).__name__,error=str(error))\n    try:\n        save_limits()\n    except BaseException as recording_error:\n        print("Resource receipt could not be saved: "+repr(recording_error),\n              file=sys.stderr,flush=True)\n    raise\n\nmodule_path=source/"tools"/"hcsn"/"ctmc_uniform_bound_20261231_r7_r2"\nrequire("arithmetic" not in sys.modules and "model" not in sys.modules,\n        "Unexpected preloaded scientific module")\nsys.path.insert(0,str(module_path))\nsys.argv=["qualify","--output",output]\nlimits["entry_attempted"]=True\nsave_limits()\ntry:\n    runpy.run_path(str(module_path/"qualify.py"),run_name="__main__")\nfinally:\n    limits.update(arithmetic_module_present_after="arithmetic" in sys.modules,\n                  model_module_present_after="model" in sys.modules)\n    try:\n        limits.update(rounding_mode_after=int(libc.fegetround()),\n            affinity_after=sorted(os.sched_getaffinity(0)),thread_affinities_after=pin_threads(),\n            rlimit_as_after=list(resource.getrlimit(resource.RLIMIT_AS)),\n            rlimit_cpu_after=list(resource.getrlimit(resource.RLIMIT_CPU)),\n            rlimit_fsize_after=list(resource.getrlimit(resource.RLIMIT_FSIZE)),\n            parent_death_signal_after=read_death_signal(),\n            parent_pid_after=os.getppid(),\n            peak_rss_after_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,\n            numpy_imported_version=getattr(sys.modules.get("numpy"),"__version__",None),\n            post_status="completed")\n    except BaseException as error:\n        limits.update(post_status="failed",post_error_type=type(error).__name__,\n                      post_error=str(error))\n    try:\n        save_limits()\n    except BaseException as error:\n        print("Final resource receipt could not be saved: "+repr(error),file=sys.stderr,flush=True)\n'
CHILD_SHA256='9baa20045bd9f5e4e50db48542970f5adb46ac28bea9acc7007ce30bb181fca6'
"""Owned one-shot CTMC controller with a gated child and complete deadline."""
import hashlib
import json
import math
import os
import pathlib
from fractions import Fraction
from decimal import Decimal
import resource
import signal
import subprocess
import sys
import time
import traceback
import uuid
import zipfile
from datetime import datetime, timezone

STARTED=globals().get("PAYLOAD_STARTED",time.perf_counter())
DEADLINE=STARTED+240.
MIB=1<<20
PARENT_MIN,PARENT_MAX,CHILD_BYTES=256*MIB,4096*MIB,1024*MIB
FILE_BYTES,ARTIFACT_BYTES=64*MIB,32*MIB
CHILD_CPU=(185,190)
ROOT=pathlib.Path.cwd()/("hcsn_ctmc_uniform_"+SOURCE_COMMIT[:12]+"_replica_v3")
REPO,OUT=ROOT/"source",ROOT/"science"
WRAPPER={"schema":"hepta.hcsn.ctmc-uniform-wrapper.v1",
    "execution_id":str(uuid.uuid4()),"utc":datetime.now(timezone.utc).isoformat(),
    "source_commit":SOURCE_COMMIT,"request_id":REQUEST_ID,
    "provider":os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),
    "provider_identity_authority":"External HeptaRuntime dispatch/collection receipt",
    "status":"preparing","accepted":False,"child_attempts":0,"child_processes_started":0,
    "science_gate_writes":0,"gate_write_intent":False,
    "wrapper_deadline_seconds":240,"scientific_budget_seconds":180,
    "child_soft_timeout_seconds":225,"child_hard_timeout_seconds":240,
    "parent_extra_cpu_seconds":[60,65],"child_cpu_seconds":list(CHILD_CPU),
    "single_file_limit_bytes":FILE_BYTES,"artifact_profile_bytes":ARTIFACT_BYTES,
    "parent_min_as_bytes":PARENT_MIN,"parent_max_as_bytes":PARENT_MAX,
    "new_gaussian_evaluations":0,"new_reference_evaluations":0,"saved_reference_rows":0,
    "source_progress":[],"artifact_reads":[],"source_sha256":{},"parent_signals":[],
    "global_deadline_triggered":False,"soft_timeout_triggered":False,
    "hard_timeout_triggered":False,
    "provider_release":"External original-request inspect/collect must confirm release",
    "memory_scope":"Actual parent hard budget B plus child hard 1 GiB; never total 1 GiB",
    "durability_scope":"Journal stages are fsynced. Arrays may remain only in RAM until finally archive; hard kill leaves unarchived work unknown."}
child=None
child_identity=None
child_started=None
gate_read=gate_write=None
science=receipt=limits=None
inner_verified=False
parent_stop_raised=False
cleanup_active=False

def require(condition,message):
    if not condition:
        raise RuntimeError(message)

def check_deadline(stage):
    elapsed=time.perf_counter()-STARTED
    if elapsed>=240.:
        WRAPPER.update(global_deadline_triggered=True,deadline_stage=stage,
                       deadline_observed_seconds=elapsed)
        raise TimeoutError("Complete wrapper deadline, including archive")

def parent_stop(signum,frame):
    global parent_stop_raised
    WRAPPER["parent_signals"].append({"number":signum,"seconds":time.perf_counter()-STARTED})
    if signum==signal.SIGALRM:
        WRAPPER["global_deadline_triggered"]=True
    if cleanup_active:
        return
    parent_stop_raised=True
    raise RuntimeError("Owned controller interrupted by signal "+str(signum))

def identity(pid):
    tail=pathlib.Path("/proc/"+str(pid)+"/stat").read_text().rsplit(")",1)[1].split()
    return {"pid":pid,"pgid":os.getpgid(pid),"start_ticks":int(tail[19])}

def memory():
    result={}
    for line in pathlib.Path("/proc/self/status").read_text().splitlines():
        if line.startswith(("VmSize:","VmRSS:","VmPeak:")):
            key,value=line.split(":",1)
            result[key+"_bytes"]=int(value.split()[0])*1024
    use=resource.getrusage(resource.RUSAGE_SELF)
    result.update(peak_rss_bytes=use.ru_maxrss*1024,user_cpu_seconds=use.ru_utime,
                  system_cpu_seconds=use.ru_stime)
    return result

def pin_threads(cpu):
    for _ in range(3):
        for item in pathlib.Path("/proc/self/task").iterdir():
            try:
                os.sched_setaffinity(int(item.name),{cpu})
            except ProcessLookupError:
                pass
        masks={}
        for item in pathlib.Path("/proc/self/task").iterdir():
            try:
                masks[item.name]=sorted(os.sched_getaffinity(int(item.name)))
            except ProcessLookupError:
                pass
        if masks and all(mask==[cpu] for mask in masks.values()):
            return masks
    raise RuntimeError("Every owned parent thread must share the one admitted CPU")

def parent_resources(cpu=None):
    try:
        return {"status":"observed","identity":identity(os.getpid()),
            "affinity":sorted(os.sched_getaffinity(0)),
            "thread_affinities":pin_threads(cpu) if cpu is not None else {},
            "rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),
            "rlimit_cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "rlimit_fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "memory":memory()}
    except Exception as error:
        return {"status":"unavailable","error_type":type(error).__name__,"error":str(error)}

def dump(path,value):
    temporary=path.with_suffix(path.suffix+".new")
    with temporary.open("w",encoding="utf-8") as handle:
        json.dump(value,handle,ensure_ascii=False,indent=2,allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)

def sha(path):
    digest=hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            check_deadline("hash:"+path.name)
            chunk=handle.read(1<<20)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()

def read_result(path):
    record={"path":str(path.relative_to(ROOT)),"status":"started"}
    WRAPPER["artifact_reads"].append(record)
    if not path.exists():
        record["status"]="missing"
        return None
    try:
        check_deadline("read:"+path.name)
        require(path.stat().st_size<=FILE_BYTES,"Result exceeds the admitted single-file cap")
        record.update(bytes=path.stat().st_size,sha256=sha(path))
        value=json.loads(path.read_text(encoding="utf-8"))
        require(isinstance(value,dict),"A result object is required")
        record["status"]="completed"
        return value
    except Exception as error:
        record.update(status="unreadable",error_type=type(error).__name__,error=str(error))
        return None

def terminate_and_reap(process,expected,reason,grace_seconds=0.):
    record={"reason":reason,"needed":process is not None and process.poll() is None}
    WRAPPER.setdefault("termination_attempts",[]).append(record)
    if process is None:
        record["confirmed"]=True
        return
    for sig,grace in ((signal.SIGTERM,grace_seconds),(signal.SIGKILL,10.)):
        if process.poll() is not None:
            break
        if sig==signal.SIGTERM and grace<=0:
            continue
        try:
            current=identity(process.pid)
            if expected is None:
                # A not-yet-reaped direct child cannot have its PID reused.
                tail=pathlib.Path("/proc/"+str(process.pid)+"/stat").read_text().rsplit(")",1)[1].split()
                if int(tail[1])==os.getpid() and current["pgid"]==process.pid:
                    expected=current
                    record["late_owned_identity"]=current
        except (ProcessLookupError,FileNotFoundError):
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
            break
        if expected is None or current!=expected or current["pgid"]!=process.pid:
            record.update(identity_mismatch=True,observed_identity=current)
            break
        try:
            os.killpg(process.pid,sig)
            record.setdefault("signals",[]).append(sig.name)
            if sig==signal.SIGKILL:
                WRAPPER["owned_kill_used"]=True
        except ProcessLookupError:
            record["group_already_absent"]=True
        try:
            process.wait(timeout=max(.001,grace))
        except subprocess.TimeoutExpired:
            continue
    record.update(confirmed=process.poll() is not None,returncode=process.returncode)

if any((pathlib.Path.cwd()/name).exists() for name in
       ("CTMC_UNIFORM_RESULTS.zip","CTMC_UNIFORM_RECEIPT.json")):
    print(json.dumps({"status":"rejected_existing_artifacts","request_id":REQUEST_ID,
        "source_commit":SOURCE_COMMIT,"child_attempts":0}),flush=True)
    raise SystemExit(2)
try:
    ROOT.mkdir(exist_ok=False)
except FileExistsError:
    print(json.dumps({"status":"rejected_existing_run","request_id":REQUEST_ID,
        "source_commit":SOURCE_COMMIT,"child_attempts":0,
        "instruction":"Inspect the original request; never rerun this payload."}),flush=True)
    raise SystemExit(2)

cpu=None
parent_limit=None
parent_cpu=None
try:
    require(sys.platform=="linux","Fixed Linux resource environment")
    for name in ("SIGTERM","SIGXCPU","SIGXFSZ","SIGALRM"):
        signal.signal(getattr(signal,name),parent_stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,DEADLINE-time.perf_counter()))
    REPO.mkdir()
    before=parent_resources()
    require(before["status"]=="observed" and before["affinity"],"Actual parent preflight")
    WRAPPER["parent_resource_before"]=before
    quantum=64*MIB
    parent_limit=max(PARENT_MIN,
        ((before["memory"]["VmSize_bytes"]+quantum-1)//quantum)*quantum+quantum)
    require(parent_limit<=PARENT_MAX,"Parent exceeds the declared 4 GiB AS ceiling")
    cpu=min(before["affinity"])
    cpu_base=math.ceil(before["memory"]["user_cpu_seconds"]+
                       before["memory"]["system_cpu_seconds"])
    parent_cpu=(cpu_base+60,cpu_base+65)
    old_as=resource.getrlimit(resource.RLIMIT_AS)
    old_cpu=resource.getrlimit(resource.RLIMIT_CPU)
    old_file=resource.getrlimit(resource.RLIMIT_FSIZE)
    require(old_as[1]==resource.RLIM_INFINITY or old_as[1]>=max(parent_limit,CHILD_BYTES),
            "Inherited hard AS cannot admit the declared parent and child")
    require(old_cpu[1]==resource.RLIM_INFINITY or old_cpu[1]>=max(parent_cpu[1],CHILD_CPU[1]),
            "Inherited hard CPU cannot admit declared relative budgets")
    require(old_file[1]==resource.RLIM_INFINITY or old_file[1]>=FILE_BYTES,
            "Inherited single-file hard cap is incompatible")
    # Preserve inherited hard AS/CPU only until the blocked child has forked.
    resource.setrlimit(resource.RLIMIT_AS,(parent_limit,old_as[1]))
    resource.setrlimit(resource.RLIMIT_CPU,(parent_cpu[0],old_cpu[1]))
    resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_BYTES,FILE_BYTES))
    pin_threads(cpu)
    WRAPPER.update(parent_limit_bytes=parent_limit,child_limit_bytes=CHILD_BYTES,
        total_process_address_limit_bytes=parent_limit+CHILD_BYTES,
        parent_cpu_limits=list(parent_cpu),logical_cpu=cpu,
        parent_budget_rule="max(256MiB,ceil(VmSize/64MiB)*64MiB+64MiB), at most4GiB")
    dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
    require(set(FILES)==set(FILE_SHA256),"Embedded source/hash path sets differ")
    actual_bytes=0
    for name,content in FILES.items():
        check_deadline("materialize_source")
        relative=pathlib.Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts,
                "Safe fixed source path")
        record={"path":name,"status":"started"}
        WRAPPER["source_progress"].append(record)
        data=content.encode("utf-8")
        digest=hashlib.sha256(data).hexdigest()
        require(digest==FILE_SHA256[name],"Embedded source identity: "+name)
        path=REPO/relative
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
        require(path.read_bytes()==data,"Materialized source changed")
        actual_bytes+=len(data)
        WRAPPER["source_sha256"][name]=digest
        record.update(status="completed",bytes=len(data),sha256=digest)
    require(actual_bytes==DECLARED_SOURCE_BYTES,"Frozen byte count differs")
    module_prefix="tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/"
    manifest=json.loads((REPO/(module_prefix+"SOURCE_MANIFEST.json")).read_text())
    for item in manifest["files"]:
        bound=module_prefix+item["path"]
        require(bound in FILE_SHA256 and sha(REPO/bound)==item["sha256"]
            and (REPO/bound).stat().st_size==item["bytes"],"Frozen manifest differs")
    child_path=ROOT/"child.py"
    child_path.write_text(CHILD_CODE,encoding="utf-8")
    require(sha(child_path)==CHILD_SHA256,"Child source identity")
    owner={"request_id":REQUEST_ID,"source_commit":SOURCE_COMMIT,
        "parent_identity":identity(os.getpid()),"cpu":cpu,
        "parent_limit_bytes":parent_limit,"parent_cpu_limits":list(parent_cpu),
        "wrapper_execution_id":WRAPPER["execution_id"]}
    dump(ROOT/"OWNED_REQUEST.json",owner)
    WRAPPER.update(source_identity_verified=True,source_bytes=actual_bytes,
        child_source_sha256=CHILD_SHA256,preparation_seconds=time.perf_counter()-STARTED,
        status="child_starting",child_attempts=1)
    dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
    env=dict(os.environ)
    for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        env[name]="1"
    env.update(PYTHONDONTWRITEBYTECODE="1",
               HCSN_EXECUTION_PROVIDER=WRAPPER["provider"]+"; "+REQUEST_ID)
    gate_read,gate_write=os.pipe()
    check_deadline("child_start")
    child_started=time.perf_counter()
    WRAPPER["child_spawn_outcome"]="attempt_started"
    with (ROOT/"STDOUT.log").open("xb") as stdout,(ROOT/"STDERR.log").open("xb") as stderr:
        child=subprocess.Popen([sys.executable,"-B",str(child_path),str(ROOT),
            str(REPO),str(OUT),SOURCE_COMMIT,str(os.getpid()),
            str(owner["parent_identity"]["start_ticks"]),str(cpu),str(gate_read)],
            cwd=REPO,env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
            pass_fds=(gate_read,),start_new_session=True)
        WRAPPER.update(child_pid=child.pid,child_processes_started=1,
                       child_spawn_outcome="popen_returned")
        os.close(gate_read)
        gate_read=None
        child_identity=identity(child.pid)
        WRAPPER.update(status="child_ready_wait",child_identity=child_identity)
        # The child inherited the original hard limits; harden parent separately.
        resource.setrlimit(resource.RLIMIT_AS,(parent_limit,parent_limit))
        resource.setrlimit(resource.RLIMIT_CPU,parent_cpu)
        parent=parent_resources(cpu)
        require(parent["status"]=="observed"
            and parent["rlimit_as"]==[parent_limit]*2
            and parent["rlimit_cpu"]==list(parent_cpu)
            and parent["rlimit_fsize"]==[FILE_BYTES]*2
            and parent["memory"]["VmSize_bytes"]<=parent_limit,
            "Actual bounded parent admission")
        WRAPPER["parent_resource_admitted"]=parent
        dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
        ready_deadline=min(DEADLINE,child_started+30.)
        ready=None
        while time.perf_counter()<ready_deadline:
            check_deadline("child_ready")
            path=ROOT/"RESOURCE_LIMITS.json"
            if path.exists():
                ready=json.loads(path.read_text())
                if ready.get("status")=="failed":
                    raise RuntimeError("Child resource admission failed")
                if ready.get("status")=="ready_before_gate":
                    break
            require(child.poll() is None,"Child exited before the scientific gate")
            time.sleep(.05)
        require(ready is not None and ready.get("status")=="ready_before_gate",
                "Thirty-second child readiness deadline")
        require(ready["identity"]==child_identity
            and ready["parent_identity"]==owner["parent_identity"]
            and ready["parent_installation_race_check"] is True
            and ready["parent_death_signal_readback"]==int(signal.SIGKILL)
            and ready["rlimit_as_actual"]==[CHILD_BYTES]*2
            and ready["rlimit_cpu_actual"]==list(CHILD_CPU)
            and ready["rlimit_fsize_actual"]==[FILE_BYTES]*2
            and ready["numpy_already_loaded"] is False
            and ready["scientific_module_imported_before_gate"] is False
            and ready["thread_affinities"]
            and all(mask==[cpu] for mask in ready["thread_affinities"].values()),
            "Bound child resource receipt")
        handshake={"request_id":REQUEST_ID,"source_commit":SOURCE_COMMIT,
            "parent":parent,"child_identity":child_identity,
            "parent_limit_bytes":parent_limit,"child_limit_bytes":CHILD_BYTES,
            "total_process_address_limit_bytes":parent_limit+CHILD_BYTES,
            "logical_cpu":cpu,"wrapper_absolute_monotonic_deadline":DEADLINE}
        dump(ROOT/"RESOURCE_HANDSHAKE.json",handshake)
        require(child.poll() is None,"Child disappeared before the gate")
        check_deadline("scientific_gate")
        WRAPPER["gate_write_intent"]=True
        dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
        require(os.write(gate_write,b"G")==1,"Unique science gate write")
        os.close(gate_write)
        gate_write=None
        WRAPPER.update(science_gate_writes=1,status="child_running")
        dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
        soft_deadline=min(child_started+225.,DEADLINE-15.)
        try:
            child.wait(timeout=max(.001,soft_deadline-time.perf_counter()))
        except subprocess.TimeoutExpired:
            WRAPPER["soft_timeout_triggered"]=True
            terminate_and_reap(child,child_identity,"Declared soft deadline",
                               max(0.,min(15.,DEADLINE-time.perf_counter())))
            WRAPPER["hard_timeout_triggered"]=any(
                "SIGKILL" in row.get("signals",[]) for row in
                WRAPPER.get("termination_attempts",[]))
    WRAPPER.update(child_seconds=time.perf_counter()-child_started,
        child_returncode=child.returncode,
        status="child_terminal" if child.poll() is not None else "child_unknown")
except BaseException as error:
    if child is None and WRAPPER.get("child_spawn_outcome")=="attempt_started":
        WRAPPER["child_spawn_outcome"]="unknown_popen_return"
    if WRAPPER["source_progress"] and WRAPPER["source_progress"][-1]["status"]=="started":
        WRAPPER["source_progress"][-1].update(status="failed",
            error_type=type(error).__name__,error=str(error))
    WRAPPER.update(status="wrapper_failed",accepted=False,error_type=type(error).__name__,
                   error=str(error),traceback=traceback.format_exc())
finally:
    cleanup_active=True
    for fd in (gate_read,gate_write):
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
    gate_read=gate_write=None
    try:
        if child is not None and child.poll() is None:
            terminate_and_reap(child,child_identity,"Owned finally cleanup",0.)
    except BaseException as error:
        WRAPPER["cleanup_error"]={"type":type(error).__name__,"message":str(error)}
    WRAPPER["child_launch_confirmed_absent"]=(child is None
        and WRAPPER.get("child_spawn_outcome") is None)
    WRAPPER["child_termination_confirmed"]=(
        WRAPPER["child_launch_confirmed_absent"]
        or (child is not None and child.poll() is not None))
    if child is not None:
        WRAPPER["child_returncode"]=child.returncode
    if child_started is not None:
        WRAPPER["child_seconds"]=time.perf_counter()-child_started
    try:
        if parent_limit is not None:
            resource.setrlimit(resource.RLIMIT_AS,(parent_limit,parent_limit))
        if parent_cpu is not None:
            resource.setrlimit(resource.RLIMIT_CPU,parent_cpu)
    except BaseException as error:
        WRAPPER["parent_final_hardening_error"]={"type":type(error).__name__,"message":str(error)}
    WRAPPER["parent_resource_after_child"]=parent_resources(cpu)
    cleanup_active=False

try:
    require(WRAPPER["child_termination_confirmed"],"Unreaped child; no archive work admitted")
    check_deadline("evidence_read")
    limits=read_result(ROOT/"RESOURCE_LIMITS.json")
    science=read_result(OUT/"RESULTS.json")
    receipt=read_result(OUT/"EXECUTION_RECEIPT.json")
    progress=read_result(OUT/"PROGRESS.json")
    WRAPPER["resource_limits"]=limits
    WRAPPER["science_status"]=science.get("status") if science is not None else "unknown"
    WRAPPER["science_acceptance"]=science.get("acceptance") if science is not None else None
    WRAPPER["science_execution_id"]=science.get("execution_id") if science is not None else None
    WRAPPER["final_science_receipt"]=receipt
    WRAPPER["last_saved_progress_status"]=progress.get("status") if progress is not None else "unavailable"
    parent=WRAPPER.get("parent_resource_admitted",{})
    parent_after=WRAPPER.get("parent_resource_after_child",{})
    limits_ok=(limits is not None and limits.get("status")=="completed"
        and limits.get("science_gate_received") is True
        and limits.get("scientific_module_imported_before_gate") is False
        and limits.get("entry_attempted") is True
        and limits.get("arithmetic_module_present_after") is True
        and limits.get("model_module_present_after") is True
        and limits.get("set_before_numpy_import") is True
        and limits.get("numpy_already_loaded") is False
        and limits.get("affinity_actual")==[cpu]
        and limits.get("rlimit_as_actual")==[CHILD_BYTES]*2
        and limits.get("rlimit_cpu_actual")==list(CHILD_CPU)
        and limits.get("rlimit_fsize_actual")==[FILE_BYTES]*2
        and limits.get("rounding_mode_before")==0
        and limits.get("post_status")=="completed"
        and limits.get("rounding_mode_after")==0
        and limits.get("affinity_after")==[cpu]
        and limits.get("rlimit_as_after")==[CHILD_BYTES]*2
        and limits.get("rlimit_cpu_after")==list(CHILD_CPU)
        and limits.get("rlimit_fsize_after")==[FILE_BYTES]*2
        and limits.get("parent_death_signal_after")==int(signal.SIGKILL)
        and limits.get("parent_installation_race_check") is True
        and limits.get("parent_pid_after")==os.getpid()
        and limits.get("scientific_dependencies")=="Python standard library only"
        and limits.get("numpy_imported_version") is None
        and parent.get("rlimit_as")==[parent_limit]*2
        and parent.get("rlimit_cpu")==list(parent_cpu)
        and parent.get("rlimit_fsize")==[FILE_BYTES]*2
        and parent_after.get("rlimit_as")==[parent_limit]*2
        and parent_after.get("rlimit_cpu")==list(parent_cpu)
        and parent_after.get("rlimit_fsize")==[FILE_BYTES]*2
        and parent.get("affinity")==[cpu] and parent_after.get("affinity")==[cpu]
        and parent.get("thread_affinities") and parent_after.get("thread_affinities")
        and all(mask==[cpu] for mask in parent["thread_affinities"].values())
        and all(mask==[cpu] for mask in parent_after["thread_affinities"].values())
        and limits.get("thread_affinities_after")
        and all(mask==[cpu] for mask in limits["thread_affinities_after"].values())
        and WRAPPER.get("science_gate_writes")==1)
    post_source_verified=False
    WRAPPER["post_source_progress"]=[]
    if science is not None:
        for name in ("arithmetic.py","model.py","qualify.py","SOURCE_MANIFEST.json"):
            relative="tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/"+name
            row={"path":relative,"status":"started"}
            WRAPPER["post_source_progress"].append(row)
            try:
                digest=sha(REPO/relative)
                require(digest==FILE_SHA256[relative],"Source changed during execution: "+name)
                row.update(status="completed",sha256=digest)
            except BaseException as error:
                row.update(status="failed",error_type=type(error).__name__,error=str(error))
                raise
        post_source_verified=True
    WRAPPER["post_source_verified"]=post_source_verified
    raw_result_verified=(science is not None and receipt is not None
        and science.get("execution_id")==receipt.get("execution_id")
        and bool(science.get("execution_id"))
        and receipt.get("results_sha256")==sha(OUT/"RESULTS.json")
        and receipt.get("results_bytes")==(OUT/"RESULTS.json").stat().st_size)
    identities_ok=(raw_result_verified and post_source_verified
        and science.get("sources",{}).get("manifest_sha256")==
            FILE_SHA256["tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/SOURCE_MANIFEST.json"]
        and science.get("sources",{}).get("files")==manifest["files"])
    spec_ok=False
    if science is not None:
        rows=science.get("rows",[])
        primitive=science.get("primitive_checks",{})
        params=science.get("frozen_parameters",{})
        counts=science.get("budget",{}).get("attempts",{})
        caps=science.get("budget",{}).get("limits",{})
        expected_names=["mu%d_%s"%(i,g) for i in range(3) for g in ("coarse","fine")]
        shape=(len(rows)==6 and [r.get("name") for r in rows]==expected_names
            and all(set(r.get("latest",{}).get("states",{}))=={"fresh","mixed"} for r in rows))
        count_ok=(bool(counts) and all(k in caps and 0<=v["started"]<=caps[k]
            and v["started"]==v["completed"] and v["failed"]==0 for k,v in counts.items()))
        gates_ok=shape and all(
            r.get("acceptance") is True and r.get("status")=="completed"
            and all(r["latest"]["states"][k]=="qualified"
                and Fraction(Decimal(r["latest"]["bounds"][k]["space_error_upper"]))<=
                    (Fraction(1,50) if r["grid"]=="coarse" else Fraction(1,100))
                for k in ("fresh","mixed")) for r in rows)
        spec_ok=(shape and gates_ok and count_ok and len(primitive)==6
            and all(v is True for v in primitive.values())
            and params.get("D")=="8/25" and params.get("reset")=="17/20"
            and params.get("refractory")=="1/5" and params.get("upper")=="4"
            and params.get("Tmax")=="6/5" and params.get("q")=="1/2"
            and params.get("omega")=="4096" and params.get("upper_escape_q")=="8"
            and 0<=science.get("science_seconds",float("inf"))<=180.
            and all(science.get(k)==0 for k in ("new_gaussian_reference_calls",
                "new_financial_calls","new_trajectory_simulations","new_ctmc_grid_trajectories")))
    WRAPPER.update(resource_contract_verified=limits_ok,
        result_identities_verified=identities_ok,frozen_panel_shape_verified=spec_ok,
        raw_result_receipt_verified=raw_result_verified,inner_archive_required=False)
    WRAPPER["accepted"]=(WRAPPER.get("status")=="child_terminal"
        and child is not None and child.returncode==0
        and not WRAPPER["soft_timeout_triggered"] and not WRAPPER["hard_timeout_triggered"]
        and not WRAPPER["global_deadline_triggered"] and not WRAPPER["parent_signals"]
        and WRAPPER["child_termination_confirmed"]
        and WRAPPER.get("source_identity_verified") is True
        and limits_ok and identities_ok and spec_ok
        and science.get("acceptance") is True and receipt.get("scientific_acceptance") is True)
except BaseException as error:
    WRAPPER.update(accepted=False,evidence_read_error_type=type(error).__name__,
        evidence_read_error=str(error),evidence_read_traceback=traceback.format_exc())

WRAPPER["before_archive_seconds"]=time.perf_counter()-STARTED
try:
    dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
except BaseException as error:
    WRAPPER.update(accepted=False,wrapper_save_error_type=type(error).__name__,
                   wrapper_save_error=str(error))

archive=pathlib.Path.cwd()/"CTMC_UNIFORM_RESULTS.zip"
receipt_path=pathlib.Path.cwd()/"CTMC_UNIFORM_RECEIPT.json"
archive_started=time.perf_counter()
archive_error=None
archive_hash=None
archive_bytes=None
try:
    require(WRAPPER["child_termination_confirmed"],"No archive until owned child is reaped")
    check_deadline("outer_archive_start")
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as packed:
        for path in sorted(ROOT.iterdir()):
            check_deadline("outer_archive_root_file")
            require(not path.is_symlink(),"No artifact symlink")
            if path.is_file():
                require(path.stat().st_size<=FILE_BYTES,"Single-file artifact limit")
                packed.write(path,path.name)
        if OUT.exists():
            for path in sorted(OUT.rglob("*")):
                check_deadline("outer_archive_science_raw")
                require(not path.is_symlink(),"No artifact symlink")
                if path.is_file():
                    require(path.stat().st_size<=FILE_BYTES,"Single-file artifact limit")
                    packed.write(path,"science/"+str(path.relative_to(OUT)))
    archive_hash,archive_bytes=sha(archive),archive.stat().st_size
    check_deadline("outer_archive_completed")
except BaseException as error:
    archive_error={"type":type(error).__name__,"message":str(error),
                   "traceback":traceback.format_exc()}
    try:
        dump(ROOT/"OUTER_ARCHIVE_FAILURE.json",{"wrapper":WRAPPER,"failure":archive_error})
    except BaseException as recording_error:
        archive_error["recording_error"]=repr(recording_error)

parent_final=parent_resources(cpu)
child_peak=limits.get("peak_rss_after_bytes") if limits is not None else None
parent_peak=parent_final.get("memory",{}).get("peak_rss_bytes")
size_ok=archive_bytes is not None and archive_bytes<=ARTIFACT_BYTES
elapsed=time.perf_counter()-STARTED
deadline_ok=elapsed<=240. and not WRAPPER["global_deadline_triggered"]
final={"schema":"hepta.hcsn.ctmc-uniform-receipt.v1",
    "request_id":REQUEST_ID,"source_commit":SOURCE_COMMIT,"wrapper":WRAPPER,
    "archive_sha256":archive_hash,"archive_bytes":archive_bytes,
    "archive_size_within_32_mib_profile":size_ok,"archive_error":archive_error,
    "external_archive_seconds":time.perf_counter()-archive_started,
    "wrapper_seconds_through_archive":elapsed,"wrapper_240_seconds":deadline_ok,
    "parent_resource_final":parent_final,"owned_child_peak_rss_bytes":child_peak,
    "conservative_parent_child_peak_sum_bytes":parent_peak+child_peak
        if parent_peak is not None and child_peak is not None else None,
    "peak_sum_note":"Separate historical peaks, not a simultaneous measured maximum. Hard address budget is B+1GiB.",
    "total_process_address_limit_bytes":parent_limit+CHILD_BYTES if parent_limit is not None else None,
    "acceptance":WRAPPER["accepted"] and archive_error is None and size_ok and deadline_ok
        and not WRAPPER["parent_signals"],
    "provider_release":"Pending external original-request inspect/collect confirmation"}
try:
    with receipt_path.open("x",encoding="utf-8") as handle:
        json.dump(final,handle,ensure_ascii=False,indent=2,allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    final["wrapper_seconds_after_initial_receipt"]=time.perf_counter()-STARTED
    if final["wrapper_seconds_after_initial_receipt"]>240. or WRAPPER["parent_signals"]:
        final.update(acceptance=False,wrapper_240_seconds=False)
        dump(receipt_path,final)
except BaseException as error:
    final.update(acceptance=False,receipt_save_error_type=type(error).__name__,
                 receipt_save_error=str(error))
finally:
    # At deadline only bounded reap/minimal failure bookkeeping remains;
    # neither scientific work nor another archive attempt is started.
    signal.setitimer(signal.ITIMER_REAL,0)
print(json.dumps(final,ensure_ascii=False,allow_nan=False),flush=True)
