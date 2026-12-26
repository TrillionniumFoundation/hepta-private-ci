# HIA v2 实际 FFI 与保存奖励整数链：独立窄审

## 结论与范围

**本次限定审阅未发现确定阻断或实际算术不一致。** 独立 BigInt 审计器对原件完成 **57,662 个断言**：618 条 native 返回、1098 条 binding 的索引接合、原 mean 的 640 叶奖励、四个新列的 1280 叶槽、300 次 omit 因子乘法，以及两个固定上下文的同 μ 支持与 moment ratio，全部吻合。

这不是新增模型资格、FFI 测试或科学 H。实际证据来自正常提交 **f09e5d5b0df57043a4ca272b780526050efd0a13**，目录：

research/ndu_completion_20261219/at_q52_hia_control_20261222/generator_binding_v2/actual_v2/

结论仅覆盖已暴露训练上下文 **1059、205**、中心均匀分布与 **ε=1/512**。这里 n=2，不能把 ε 的分母 512 当成 512 个已验证上下文。loading/residency、selector、FFI、decoder 的完整物理定价和外部票的条件均匀性仍未闭合。

本审不重新读取 5,001,948 B 的完整 STUDY 或整个 outer RESULT；42 source、15 input、全 numerical Epoch、全部图像字值和生成实际工作向量的完整关联，属于 Root 已单独完成的全件审阅。本审完整读取 HIA_NATIVE/HIA_CHECKS/REWARD，独立复算它们可直接承载的链条，并读取必要生产源码确认关联门的位置。不可将这个范围扩写为再次独立审完全部生成过程。

## 1. 实际原件与读取身份

以下三件先经固定 native version 分块完整读取、逐片与全文件 SHA 校验，再从上述正常 commit 完整读取，字节全等；末次 h_file_info 的 size、SHA、version 亦与首读相同。[R]

| 原件 | Bytes | Git blob | SHA256 |
|---|---:|---|---|
| HIA_NATIVE.json | 146892 | eacfa7a2e318c5624c4b91f4b7c655be93b342dc | 38ffb678e503b8814fce1e04cb3572eb70d27bdcb0d7bd67570b5863b00518b8 |
| HIA_CHECKS.json | 9542 | 2fc81cb5f1409d2459650868b111c4935304b6c3 | 73565340b463024ab2af2c81659d23ae8344525db6df5b162282fa7c9ca58c6e |
| REWARD.json | 2454261 | dc56b3d2d9ff62d03cc2807b4556bf0654d0bf81 | 19bceda44bc696d84d8d23fa8e1326d970b2e417e1308b5dda190dd3a564cb1d |

合计 **2,610,695 B、42 个 native binary chunks**。其正常发布对应 Root 保存的 H 1a2b042dfd4-d253-2b783；本审没有调用 process/status 工具，也没有重派该 H。

原 mean 基线不从新 REWARD 的比较结论反推。它来自正常 ref **08893881c38a8f4c2529129bf5fc7218fa95f589**，canonical_reward_execution_v1/fold_actual_v1/originals 下 REWARD_RESULT.json 的九个原 b64 分片，完整重组 **4,313,955 B / a363004fbe84ad26d1fbc66f29ee4d7626fda76cd562b6c59a8eaecbcc3bdc49**。本审只对其中 LAW_mean600_P0.json、LAW_mean600_P1.json 两组作奖励语义复算，其余四组仅属于完整原字节的接收范围。[R]

九个必要源文件共 **83,743 B**，首末 immutable 全文回读相等。其中七个文件全文语义阅读：at_hia_native、at_hia_checks、at_q52_control、at_profile_control、at_profile_reward、canonical_reward_compare、single_law_graph。另两个文件只作明确范围阅读：shared_ti_catalog.original_mean，及 at_profile_study 的固定资格/正叶/费用接合。逐文件 pin、具体范围、全部原片 pin 均在 [R]，未把未读依赖列为已审。

## 2. 618 FFI 返回与原第四票的独立核验

从固定整数合同直接计算：

\[
Q=2^{52},\quad I=3473414407891,\quad E=4500126212962605=Q-I.
\]

当已观察的 refined token j<5，原第四票 t<E 返回 Emit=0，否则返回 Continue-I=2；当 j≥5，所有合法 t∈[0,Q) 返回 0。审计器没有调用生产 Python selector 或 ELF，而是对 618 条已保存的 (j,t,returned) 直接作 BigInt 阈值判定。[A][N]

全部调用满足合法 j、票域、初始 token、mode、顺序 index、binding index、expected/returned 一致、verified=true、error=null。618 条分为 18 条原资格调用和 600 条实际完整正叶调用；每个 mode 各 309 条，其中 9 条资格、300 条正叶。各 mode 的 206 次 Emit 与 103 次 Continue-I 是固定覆盖票的调用计数，**不是概率估计**。

独立核对了固定 27 项资格中进入 native 的全部 18 条具体票：两条携带预算的失败调用，两个上下文各八条 keep/omit 边界调用。原有两个预算拒绝发生于 native 返回之后，回执没有丢弃此前已付费 FFI。HIA_CHECKS 的另八项参数拒绝均保存预定错误，qualification_native_calls=0；不拿它们替代 18 条生成侧资格。

实际四个完整正叶组，各 270 个生成调用，其中 150 个 T/TI 进入 native。审计器从固定叶布局反算全部 600 条的 mode、i、j、动作和 cell midpoint，逐项吻合。四组 native 对应的原全局调用索引分别为 37..186、307..456、577..726、847..996。1098 个 binding 比 618 多出的 480 个对应非 T 正叶；1107 个调用中无 binding 的九个索引恰为三项原 profile 拒绝与六项 legacy 非 T 对照。[A][N]

绑定的真实文件仍为 13,720 B、SHA256 4b4e6b21332945dc750349a3a2e37b2b98ffa46288c10f0c951aa17eeaf046f5，部署名 libat_q52_control.so，导出名 at_q52_control，SysV AMD64 两个 u64 参数/一个 u64 返回。三个 phase 的完整文件 SHA 相同，六个 before/after stat 字段逐项相同。mtime/ctime 的原十进制整数为 **1798253383996967827**；审计器直接比较原文本 token，未把超过 JS safe-integer 范围的 Number 当成精确纳秒整数。[A][N]

回执中的 ffi_ns 总和 **1,343,848**、comparison_ns 总和 **634,954** 都等于逐调用求和；这些是本次观察，不是物理费用单价。source 中通过同一个 O_NOFOLLOW FD 加载、三次复核并在 close 时关闭 FD，CDLL/function 保留到 after-Epoch 和进程退出；本审未把 descriptor_closed 解读为已执行 dlclose。fallback_calls=0、first_error=null、cleanup_errors=[]。

## 3. 完整 law 与奖励整数链

原 mean 的 640 叶全为正支持。新 keep/omit 四列各保存 320 槽，其中 270 正叶、50 个高桶 TI 零叶。审计器从旧叶质量独立构造每个 T 前缀的新分支，不依赖新结果自报 probability_normalized：

设原同一前缀的两个叶质量为 nT、nTI，令 P=nT+nTI。新叶必须满足

\[
Q n'_T=P\,E_j,\qquad Q n'_{TI}=P\,I_j,
\]

低桶取 (E,I)，高桶取 (Q,0)。共检查 **800 个终端质量等式**；全部非 T 叶质量逐项保持。每列总质量严格等于 D=2^208。keep 与 omit 只改变费用，概率质量相同。零叶的分数、exp、费用均为空，未用虚构执行补齐。[A][F]

对所有原、新正叶，按冻结 token/label 重新核：

\[
Q_{\rm quality}=\mathbf1_{\rm correct}(1-\mathrm{pixel}),\qquad
r=Q_{\rm quality}-\mathrm{fee}\cdot\mathrm{MAC}.
\]

保存质量整数与像素整数、固定分母、原 6080/9568/14496/11296/14496 路径费用全部接合。omit 只在 T/TI 减去 288，得到 9280/14208；p0/a0/pt 和原 costs buffer 的合同不因此改写。

所有正叶的 exp 自变量整数均按 -5r 独立重算。keep 逐叶复用原 exp160；omit 的 300 个 T/TI 正叶使用同一个已保存的新因子

\[
F=\exp(-5\cdot\mathrm{fee}\cdot288).
\]

本审**没有新算 F 或任何 exp**，只验证保存因子的精确自变量/来源以及 300 次有向区间乘法：
lower=floor(old_lower·F_lower/2^160)，upper=ceil(old_upper·F_upper/2^160)。非受影响叶 exp 与原件逐字相同。六个 context score 的 pixel、quality、−quality、raw MAC、MAC/18000、net reward、moment160 全部重新从叶质量加权并按规定方向取整，和保存结果一致。[A][F]

所用旧叶 exp 外包及新一次 F 外包的解析正确性继承各自已认证 interval 来源；本审核保存整数乘法及绑定，不声称另做一次 Taylor/exp 资格。新 REWARD 保存的唯一 exp 工作向量、6 个算术块、21,280 record units、1,574,912 integer-expression reservation，以及 attempted=returned 均与原 source 公式一致。两个 comparison 各 28,672 reservation、0 model/exp/log。

## 4. 同 μ 支持、ratio 与收益

这里两个顶点的权重是 (513,511)/1024 与 (511,513)/1024。审计器以这两个显式向量逐顶点直接加权，未使用生产代码的 sums-plus-row 写法。每个指标都比较同一个 μ 下 new−mean；没有相减两个独立 worst 值。

moment 使用 new_lower−old_upper / new_upper−old_lower。其余四项从精确有理差投影到 160-bit grid，负数 floor/ceil 均明确实现，不能用 JS BigInt 除法的向零截断代替。normalized MAC 与 raw MAC 分别核验，没有用一次浮点 /18000 替代精确有理恒等式。

以下是独立整数结果的十进制显示；准确分子分母保存在 [A]：

| support 上界 | keep_at | omit_at | keep / omit 最紧 context |
|---|---:|---:|---|
| moment(new−mean) | −0.00003412772104789251 | −0.00010528892453458771 | 1059 / 205 |
| −quality(new−mean) | −0.000001736484848494978 | 同左 | 205 / 205 |
| pixel(new−mean) | −3.740959635211839×10^-19 | 同左 | 205 / 205 |
| normalized linear MAC(new−mean) | −0.000008510442561294425 | −0.003725030471701685 | 1059 / 205 |
| raw linear MAC(new−mean) | −0.15318796610329963 | −67.05054849063032 | 1059 / 205 |

五项上界均严格小于零，包括四个原 hard rows 与另列 raw MAC。pixel 的余量极薄，不能容纳尚未认证的数值、状态、分布或输出改变。

对每个顶点，令 ratio=Mnew/Mmean。分母严格为正，线性分式在此线段上的最大值由端点给出，故检查同一两个顶点的 ratio 上下端足以界定最坏同 μ CE 增益。没有计算 log，使用

\[
(1-r_{\rm hi})/5\le-\log(r)/5\le(1-r_{\rm lo})/(5r_{\rm lo}).
\]

| 最坏同 μ CE 增益外包 | 下界 | 上界 |
|---|---:|---:|
| keep_at | 0.0003757938776232915 | 0.000376501312063244 |
| omit_at | 0.0011604911699359488 | 0.0011672641687399757 |

这些是 exact-formula / fixed-linear-MAC profile 的增益外包，不是 exact logarithm，也不是完整物理费用下的 NDU 收益。[A][C]

## 5. 费用、覆盖与不扩大的结论

从固定叶布局独立重算 source 期望的生成工作：每个 keep 完整组 3,304,960 linear MAC，每个 omit 组 3,261,760；原 27 项资格 258,848；两上下文两模式总和 13,392,288。此处是 source 与保存分数费用的整数闭合；完整实际 network vector 和全部失败事件由 Root 的全 STUDY 审阅另行闭合，不能把本审未重读的向量写为已再核一次。

保存结果的 physical_controller_cost、loading_and_residency_cost、decoder_cost、full_physical_feasibility、optimality_claim，以及 native 的 selector/FFI/loading/external-ticket 定价，全部仍为 null。已有的 source-level comparison slots 和纳秒观察没有被填作这些未知价格。两个训练上下文的完整 law 覆盖也没有被称为 USPS 新块、P1078/C512 全域、部署 encoder 或泛化认证。

原 v1 导入失败历史不改；本审只对上述固定 v2 实际原件出具结论，无新源码修复建议。

## 审计附件与来源

- [A] HIA_V2_SAVED_AUDIT.js：blob **24a347c5eb0e987d7928455ef89f4f5d580b040e**；终版 BigInt 校验器，输入仅四份原 JSON 文本。执行结果 HIA_V2_SAVED_AUDIT_RESULT.json：blob **23cdc6759b9a7f0895b3a45d84a7e9697f8c3840**。57,662 是审计断言数，不能写作 57,662 个模型/资格案例。
- [R] HIA_V2_ACTUAL_READS.json：blob **c6fceb9c200972d34412b7a8cc2a4c7fd4849f3e**；三个实际文件首末 version/SHA、42 块、九个基线原片、九源首末读回与语义范围。
- [N] at_hia_native.py **7b34e3fad6e0c6964f05c5d80e49f2e2ea1a5a0c**；at_hia_checks.py **261283320e66f8bdd295e570a921efe48cde7672**。
- [F] at_profile_reward.py **a947f4f7e3ccd6955021f4164a966967d728e59d**；single_law_graph.py **36890c634adc6a8cb73dee40aae7ec5a1a620b31**；原 frozen source commit **a38532bdf31e1b756cf5bb02ad761929d08f1cb1**。
- [C] canonical_reward_compare.py **3ecfb0a4782fa83c36b89698743d69d63706de7f**，完整原字 9228 B / f73961eea5684cf6fe8894d757860209d0d90b8e9be08ffcc74e600395938260。

审计动作：只读原件、静态源阅读、保存整数 BigInt 复算与 immutable blob 留档；0 H / 0 model / 0 FFI / 0 exp / 0 log / 0 training / 0 host write / 0 ref mutation。
