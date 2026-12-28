# 数字终点 N2 严格值包：独立源码与数学审阅

## 1. 结论与实际可执行状态

结论为 **ADMIT_CONDITIONAL_SOURCE_ONLY**。在本文列出的来源和实数问题条件内，未发现要求修改冻结源码的确定数学或执行阻断。该结论不等于已有可启动的实际请求。

**当前不能把已完成的旧 N2 归档直接交给本包运行。** `de_capture.capture_n2` 要求原 N2 的活对象、同一 recorder，以及新增 `endpoint.complete_word_binding` 的真实完整回执；本包没有保存数据提取器，也没有接入 capture 的新 producer outer。旧 N2、Joint、Active 或 H2 的成功状态不能代填这一缺项。作者的 INTERFACE §A 已明确该限制，因此这是当前实际接线尚未完成，非其已声明入口的自相矛盾。

冻结身份：SOURCE_MANIFEST 12,476 B，SHA256 `cf764998f71b2f241cfded351e984f60c8f6bdb2192be7611a2334f49447df95`；73 payload。原完整源码 ZIP 562,298 B，SHA256 `3162b339d585dc38aceb0bc4c13e13e48be5a04a7e2bb277ded7e010ed220c7f`；74 成员。HANDOFF 2,560 B，SHA256 `d74eb6bd1ab8b42efa899f908d8f97c32bd4aa898891620bcc952f82feb79766`。

本轮为源码及手工证明审阅。没有导入或调用候选、区间、模型、codec、native、目标或 H；没有产生五项实际值，没有替 root 授权执行。

## 2. 完整读取与独立身份检查

全文语义范围为 36 个 payload：11 个运行模块与 installer，4 份当前说明，5 模板，2 元数据，SOURCE_PINS，11 个原 producer 模块，以及继承 strict 的理论说明。其余历史 provenance 全字身份/归档核对；其中 Python 做 AST/compile-only，不将身份检查扩称历史所有源的新一轮语义批准。

实际完成 350 项元数据断言：73 payload 全 SHA/长度、精确目录，74 ZIP 成员全字/CRC/EOF，继承 strict 原 ZIP 与恢复目录/旧 manifest，两个活跃算术模块原字，以及11个 producer pin。38 个 Python 或 `.py.original` AST/compile-only 通过，其中当前活跃12个。检查数是一个静态审阅过程的字段断言，不是350次科学实验。

补读并保存旧 `natural400_objective_adaptive_actor_native.py` 原模块24,358 B，SHA256 `23b4fde3168831fb7bc8775109df65f269cc64ddd107d07e81c177adbf3f10cb`，只扩大语义范围至其导入/常量、`_ce`、`_context`、`_step_record`。该模块由已冻结53f349桥的 manifest 钉住；不以那个桥的运行状态为本包准入。

我方首次元数据脚本把旧 strict manifest 的列表 `files` 当作字典，229项已过后以 TypeError 退出。原脚本和失败 JSON 完整保留。另版仅按实际 `name` 列表解析后完成350项；未运行候选。第二版 read-list 的两项分类路径文字另有最终清单修正，身份结果未变。以 `metadata_v2/READ_LIST.final.json` 为精确读取范围。

## 3. 新实数问题的定义成立，但不是旧 F64 指标改名

本包定义 `ndu.digital-endpoint.n2.normalized-utility-four-gross.v1`。候选只固定一个，输入是已暴露的两条 development 观测；每行完整保留16静态和8付费终点。递归 J 实际使用 static15 的 Stop 加四模态两符号共9终止路径，不根据目标再挑另一静态菜单。

| 对象 | 本包定义 | 与历史点的区别 |
|---|---|---|
| 动作 law | 对保存 log-policy 词按精确 `exp(log)/Σexp(log)` 归一 | 旧 `_ce` 直接消费机器 log mass；本包不抹掉其可能的 mass 偏移 |
| 事件 law | 保存正 raw q/p 词精确归一 | 不假设两机器权重精确和为1 |
| 上下文 | 两观测固定等权、精确归一 CE | 不猜旧 `-np.log(2)` 的机器词 |
| 质量 | 原 hard return 的4个 exact Fraction，joint沿原公式 | 不从 scalar joint 倒推4个模态分数 |
| C0 | exact `a=1+rho_word`，kappa/A 为保存词 | 不称等于旧机器先舍入的 `1.0+rho` 系数 |
| 输出 | J 与4个 gross-quality CE 的严格区间 | 不是整个 IEEE 生成程序的统一误差或梯度证书 |

状态依赖 ψ 保持原 `ndu_weighted_driver` 源函数，而不是把所有节点的 rho/kappa/A 冻成同一常量。owner变化可改变状态，从而改变该固定函数的值；这必须与自由训练效用偏好区分。跨候选比较须仍具有同一任务、ψ函数、费用、输入顺序和实际目标来源。

## 4. 两原子 C0 与四质量图

对真实保存的两增量 \(x_-<x_+\)，正事件概率 \(q,p\) 精确归一后，令 \(d=x_+-x_-\)。同一两点 law 下

\[
\frac{\operatorname{Cov}(x,u)}{\operatorname{Var}(x)}
=\frac{pq\,d(u_+-u_-)}{pq\,d^2}
=\frac{u_+-u_-}{d}.
\]

因此 `de_math.c0` 的 z 不漏概率因子，也没有要求两个增量已精确均值0/方差1。它没有把事件 law 换成 Gaussian。

每模态两个 child 为原 joint quality 减同一原 terminal fee。均值按上述事件 law，负风险号为 \(\mu-A\tanh^2 z\)。解

\[
(1+\rho)y+\kappa y^3=\mu-A\tanh^2z.
\]

四个 action 分别在逆算子外减 current 与 dynamic_root；Stop 为 static15 joint 减 static_total15；动作 CE 之后再减 critic。`de_evaluate` 与原 `modal_finite_objective` 的费用位置一致，只更换已明确声明的精确数值/law语义。

四个 H 的9路径权重依次为 Stop 的 routing weight，以及每模态 routing weight 乘其两个归一事件概率。每个 H 消费对应原 hard return 的单模态质量，不扣现金、不扣 C0 风险。四个行值再各做等权上下文 CE。H 是独立报告的 gross 指标，不能因 J 已含费用便把 H 也称成净效用。

## 5. 原费用、真实离线工作和时序

`fixed_fee_rule` 对原 policy、每行 visible_count、完整 fee_record 和16静态菜单逐一核同。令 \(P=1/2000\)、\(B=1/1024+V/2^{24}+extra\)，代码固定

- static_total(mask) = 6P + emit + B + popcount(mask)P；
- terminal = emit + P，current = refine；
- dynamic_root = 11P + B，critic = P。

emit/refine/extra保留原 exact Fraction来源，没有用十进制近似重造。per-row visible count可不同，policy身份必须相同。完整离线枚举的实际资源账另外核总数和上限，不按 routing 概率退款，也不以规范现金价冒称硬件时间校准。

消费端独立检验：输出完整回执和 generation seal 在 target request 前；target request < return < capture；48 hard call 在 release 后；critic/policy 在 seal 前；8个 native C0 record 在 release 后。源中的 target callback仍由原授权入口掌握，本 bridge 不调用它。

源级 chronological join 成立，但其语义依赖后置 root 对原 normal/typed 图的全字审阅。仅凭任意 JSON 中 sequence 递增不能证明实际目标释放历史。

## 6. 有向整数区间的包含性

固定 \(S=2^{192}\)，区间端点为有符号整数除以S。`q`、`mul`、正分母 `div` 使用 floor/ceil 向外取整，负数亦用整数地板除；`scale` 对负乘数交换端点。有限复合按包含性归纳，不依赖 libm 或 Decimal。

exp 将每个 endpoint 缩至 \(|x|/64\le1\)，保留0至128次项。下一项为129次；后续比率不超过1/130，故尾为下一项上界乘130/129。每个项与和本身已向外取整，再做6次向外平方；负输入取正倒数。不是只对精确级数加尾而漏掉计算截断。

log 用整数 bit_length 求二进制尺度 k，mantissa严格包住原值，atanh变量非负且受1/2门限制。128项之后的尾指标257正确；尾分母用 \(1-t_{hi}^2\) 的正下界。ln2同一算法，仅初始化一次。k<0的乘法经 `scale` 交换端点，未漏负尺度情况。

tanh²先包住绝对值。跨0时下界取0；随后 `exp(2|z|)`、单调分式 \((e-1)/(e+1)\)、非负平方。由数学上非负而与0相交合法；这不是把未知 C0 或 J 盲目截进理想盒。

系数准入要求 rho/kappa/A在192位网格上精确为point；a≥1、kappa≥0。`signed_inverse` 从[-2,2]对 RHS 两端分别固定194步，比较

\[
a_I nS^2+\kappa_I n^3-RS^3
\]

的精确整数符号。初始两端及最终两端不等式均检查；194次把初宽4S压至至多1。所得区间合并低RHS根的下界和高RHS根的上界。严格单调性来自 \(a+3\kappa y^2\ge1\)，与旧F64二分是否光滑无关。

原费用域给 child在[-1/4,1]，因此精确风险 RHS在[-1/2,1]，足以使用所声明 signed bracket；实际有向区间仍必须通过代码的域门。exp/log的正分母、固定数域和bit/operation门若不满足就失败，不提高精度或裁结果。

这是固定真实终点词问题的包含证明；无须另外假设完整生成器有一致Jacobian界，才允许比较已经独立包围的终点。但没有这些额外界就不能据此认证 proposal梯度、Armijo或收敛。

## 7. 固定计算矩阵与保全单位

每行：5个 routing exp、4个风险 exp、5个 action exp、4×9个质量 exp，共50；5个CE各2个log，共10；4个cubic。两行后5个上下文各2exp/2log。因此固定110 interval exp/220endpoint、30 interval log/60endpoint、1次ln2、8 signed cubic、3104二分步。额外64个初末多项式符号检查不混作二分步。

命名请求为准入、ln2、2row、5context，共9对、成功18records。每个数值return与完整内部trace写入、fsync、回读后才ACK；内部每次mul不是单独durable外部调用。异常保留已完成trace与pending状态，资源/写盘/绝对截止可能只剩先前durable prefix，不伪造缺失返回。

每行24bundle×4输出×2行：192 payload，192完整F64数组，加2个root400，共386数据文件；CAPSULE是第387件。数组数据18,358,272B，root6,400B，payload上界6,291,456B，总24,656,128B；加4MiB元数据为28,850,432B，小于32MiB硬门。所有386路径必须各使用一次，完整SHA/EOF，不能只留摘要。

本消费者自己的结果ZIP不再次复制386件大输入和13个外部来源原件；它保留两份完整输入元数据与其来源pins，依赖先前已准入原归档。不能称小结果ZIP独自包含全部原始生成证据。

## 8. 运行关闭与资源门

ENTRY强制新进程 `-I -B -S`，在候选包import前设240秒/CPU200–230秒/AS512MiB/NOFILE128；source/精确可导入命名空间先全SHA核验。math窗口180秒，close绝对截止为 \(\min(entry+240,math\_end+60)\)。工作闹钟先武装关闭截止再抛错误；关闭截止不可捕获退出124，因此不会被ZipFile异常展开吞掉后继续重I/O。

收据和stdout仍受同一截止。RESULT.math_passed与最终成功分开；最终还需完整归档readback、FINAL_RECEIPT.passed、外部normal exit0及完整两流。没有receipt、超时、unknown、写盘失败均不得冒认成功。

源复制总量≤2MiB；输入元数据/记录/工作/ZIP分别有明确硬门，单条record2MiB、证据24MiB、ZIP25MiB、自由磁盘64MiB。作者内存小计为计划依据，不是实测峰值或对任意Python对象RSS的保证。本审阅不把180秒、512MiB的源上限认作已实际足够。

## 9. 来源真实性的真实边界

后置 root origin admission 包含13个原件角色和完整 generation archive pin。消费者逐字读取13件、核capsule SHA及所有用到的 receipt seq/SHA；它不自行解析每个normal的状态语义，也不在180秒内重扫大归档或重新解码原typed图。

因此必须先由root独立核：同job/key/source/owner环境、完整两流exit0、全档、全部typed aliases/数组/payload、每个capsule字段对原图的逐字关系、以及真实pre-target freeze。没有这个上游结论，本包不能靠 `root_approved_scope` 字符串自证来源。模板null均拒绝；本轮没有填入实际值。

SHA链无循环：capture source/request/freeze在运行前已有；完整词绑定capture在最终归档前；archive/reader结束后生成root admission。未来归档SHA不回填capsule。

## 10. 怎样复用已有原件而不重做科学

可复用的数学输入确实来自旧 N2 producer 已保存的对象：48 hard bundles、192 emitted bytes、完整output arrays、root400、4个原native records/行、policy/critic、精确费用和work ledger。原源接口表明这些对象有相应保存点，但本peer没有展开任何真实目标或大科学档，不能将“按设计应在档中”写成某份实际档字段已经逐字提取通过。

当前两种接线出口应严格区分：

1. **新 live capture-bearing outer。** 在原N2实际score/evaluate之后、原归档之前调用capture，真实MF包括接线；这是一份新producer版本和完整实际请求，不是修改旧运行。新生成/评分若需要，仍由root另审授权，不能因本peer自动重跑。
2. **独立保存数据提取器，优先考虑。** 从已完整准入的旧typed图提取同字已存在值，逐项证明与原输出/硬评分/时序一致；给提取工作自己的新回执、源/namespace，并版本化capsule来源ABI。不得补造旧 `endpoint.complete_word_binding`，不得把独立还原字典冒作旧活对象或复用旧recorder。该代码目前未提供。

完整Joint gain/Active资格只是不同固定图的forward/VJP证据，缺本包所需的真实48 hard返回和原N2接口；新active→C0 target-free资格也不能静默替代。没有必要为了这个peer重复任何旧科学运行，实际采用哪条接线由root确定。

## 11. 终点接受的准确含义

`compare_saved`不是CLI或优化器。它要求相同目标定义、cohort/target law、ψ来源、费用及context次序；候选必须不同。Jtrial.lo>Jcurrent.hi及4个Htrial.lo≥Hcurrent.hi是充分终点条件，失败只表示未由这些区间认证，不自动提高精度或重跑。

它当前比较的是同一个current的J和H。若以后研究采用“J相对当前，H相对固定初始”的较宽floor，需要显式三个端点绑定或外部组合，不能把此两端点函数解释成已实现该语义。输入也必须是完整准入成功结果，不能将任意手写有序端点字串当成数值证明。

质量floor仅适用于任务明确选择的规范约束；J上升而某H下降本身不证明NDU框架错误。该包亦未训练actor/generator/encoder，没有对实际硬输出增益、泛化、全局最优或完整IEEE给出新的结论。

## 12. 交接

所审数学与当前源码无需确定修订；实际准入继续关闭，等待真实capsule及其producer/保存提取器来源链、完整root origin admission和固定normal。

完整作者源码ZIP、MF、HANDOFF、补读原模块、我方两次元数据原始结果、最终读表均保留。原被审目录未修改。代码及报告作为单独peer交付，root保留最终实际准入与发布责任。
