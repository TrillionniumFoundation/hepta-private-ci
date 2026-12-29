# J1 四位置文本 DP 上界：独立数学与源码审阅

## 结论

**ADMIT_CONDITIONAL_SOURCE_ONLY。所读完整五个新模块、THEORY 及指定原定义范围内，未发现确定反例、反向松弛或必须修改冻结源码的阻断。** 源身份是 `94400235c4b7412a159c6a629bb73a1124eba63e23bec55b3adeea69ed181e1c`。本结论不填写新的 DP 实际输出，也不把 source install 或 root 发起运行当成数学证书。

最关键的三点均成立：集合编辑距离给出可达输出超集上的最小距离，因而给出原文本质量的上界；native 均值界跟随原 centered-mean 的逐步运算，而不是替换为诊断概率点积；最终机器比较依赖原求根器返回值始终留在初始 bracket 内，所以不需要假设 `pow` 或 `tanh` 正确舍入。

这一机器证书是有明确前提的结论：同一已准入 parent、packet、事件律、费用、偏好与 native 来源；原基本运算遵循 binary64 round-to-nearest ties-to-even 的源顺序，没有改变表达式的 fast-math 融合或重关联；只覆盖原程序能够成功求值的控制。程序和文稿均保留这些条件。binary 摘要本身不能证明算术语义，两个历史端点的成功也不能证明整个控制盒的每点都成功。

## 本次实际读取与检查

完整语义读取五件活跃源码 `ieee64_exact.py`、`bound_core.py`、`extract_admitted.py`、`host_extract.py`、`colab_entry.py`，以及 `THEORY.md`、`PROTOCOL.md`、`STATIC_SCOPE.md`、delivery HANDOFF、安装器及实际安装请求。没有导入或调用其中任何函数。

原定义对照包括：af26 的 `j1_value.py`、`j1_scalar.py`、`j1_codec.py`、`j1_contract.py`；`j1_joint` 的 control、fee、carrier、generate 路径；ActiveStep 选择/carry 与文本位置、compose、serializer、decoder、quality、corruption 关系；`ndu_weighted_driver._solve_cubic` 完整函数。native 原件读取了 `weighted_conditional_moments` 的 CompensatedSum、scaled weights、anchor 和 centered_mean 路径，`ndu-finite-law-numeric` 的固定两原子构造/域/返回，以及 `finite_law_sensitivity` 保留 moments 的对应路径。这里只声称这些指定函数和相关段落，不扩成整个 Rust 仓库或全部编译器的审计。

独立保全核对为：53 payload 与 MF、54 ZIP 成员的完整字节/CRC/EOF/命名空间、38 份 provenance 与原位置逐字比较、所含 af26/935c 文件与各父 MF 对应项、五份 native Rust 原件与原 SOURCE_AFTER 对应项；32 source Python AST 加 1 external installer AST。安装 normal 的完整 stdin、内嵌 ZIP、installer 原字、资源字段亦核同。`STATIC_VERIFICATION.json` 记录 237 项关系，其中 227 为身份/包装元数据关系，10 为下述独立小有理关系。不存在 DP、RNE 模拟器、cubic、codec、native、模型、目标加载或 H 调用。

全部读取文件的字节数、SHA256 和 Git blob SHA 在 `READSET.json`。小有理核算只检查纸面误差式及常数关系，不产生实际文本界，也不构成该程序的运行资格。

## 1. 文本语言与编辑距离方向

原输出支持不是“整个 missing 集合只有四项”。实际输入中完整 missing 可更多；原文本 actuator 只采用其前四个字节位置，其他 output/raw 坐标从同一 original parent 保留。compose 仍处理全部 missing，因此非选取位置必须固定为 **实际 Stop 解码字节**，不能固定成 observed 的下划线。本包正是这样构造字节域。

observed 的字符序号与累计 UTF8 字节偏移分开处理；奇数字符且非空白必须为 `_`，再取前四个 missing。原多字节字符被替换成一个 `_` 后，输出长度和 target 长度可以不同，程序使用原质量定义的 `max(1,n,m)`，没有改成逐字符准确率。

允许每个选取位置独立取 ASCII 33..126，是对真实物理和 head 耦合的放松。所有成功 paid 文本被包含在这个 Cartesian 语言内；语言中的某些组合不可由任何 gain 实现，不损害上界。每个非选取位置与 Stop 相等还保证成功字符串仍是原 observed 长度；选取位置本来是单字节缺槽，不会截断 UTF8 编码。

DP 的删除、插入、匹配/替换三条递推正确。每个候选位置在编辑对齐里至多消费一次，独立字节集合使局部最小替换代价 `target_byte not in allowed` 能与最优前缀组合。故 DP 求的是语言内的最小 Levenshtein 距离，不是某条贪心对齐的距离。traceback 对删除位置补任一允许字节、对插入不消费候选位置，得到的是语言 witness；代码明确不声称它是 allocation witness。

由实际可达集合包含于放松语言，有 `actual_distance >= relaxed_distance`，所以 `q_T <= U_T`。singleton Stop 表用于核原精确质量，四次替换三角界用于额外一致性检查；两者都没有把松弛最优值误当实际生成结果。原 decoder 返回 UTF8 **byte tuple**，quality 使用字节编辑距离；本包与此单位一致。

## 2. 四质量合成、费用与理想实数比较

原硬收益为 `h = sum(q)/8 + min(q)/2`，各质量在 [0,1]。因此 `h <= (5 U_T + 3)/8`，无需假定文本在每条实际分支中都是最差模态。代码没有把旧实际 bottleneck 当成全盒不变式。

原费用分别为 terminal paid `E+4P`、outside paid `G+2P+R`、Stop `G+P+E`，其中 `P=1/2000`。原 child 是将精确 `hard_joint - terminal_paid` **整体一次**转换为 float；原 active 在 C0 返回后再减 `float(outside_paid)`；Stop 是精确 joint 减完整 Stop 费用后一次转换。提取器和 bound 核保持这一分组，未错误地逐费用词累加或把 terminal 费用挪到 C0 外。

理想立方函数 `F(y)=17y/16+y^3/32` 全局严格增加，风险扣减非负，故 active 的理想上界是 `F^{-1}(U_h-c_t)-c_o`。比较 `F(S+c_o) >= U_h-c_t` 的方向正确。起始实数区间由 0 与 rhs/(17/16) 构成，对正、负 rhs 都包围唯一根；128 次有理二分保留两端包含。文稿不把这个实数比较单独提升成原浮点程序的证书。

## 3. native 均值：实际 centered-mean 与统一误差

原 native 固定顺序为 minus、plus。anchor 是首个正质量原子，即 minus；总质量先按最大质量缩放，再按原 CompensatedSum 路径求和。六个原保存词包含 q、p、maximum、scaled total、两个诊断 normalized words。新核逐词核固定律及原补偿求和，但没有把这两个诊断概率拿来代替 centered mean。

令 s 为 scaled plus，T 为原 scaled-total 词，k=s/T。新核要求 0<s<=1、T>=1、s<=T。真实 centered mean 是：先 round(x_plus-x_minus)，再乘 s、除 T、加回 x_minus，每一步按源顺序舍入。第一次 centered term 为零；CompensatedSum 接收零与单个有限词时数值上返回该词，故这里没有遗漏第二个独立的非零求和误差。

成功 child 词的原域 [-0.35,1] 包含于 [-1/2,1]，差值绝对值不超过 3/2。四个误差依次受 s/T<=1、1/T<=1 及直接加法控制。独立小有理核算将文稿误差和展开为：

`7u + 9u^2 + 6u^3 + (3/2)u^4 + eta*(4+6u+4u^2+u^3)`，其中 `u=2^-53`、`eta=2^-1075`。

该式严格小于 `8u=2^-50`，所以代码的统一 `2^-49` 有余量。这个核算不是对实际 child 的重放，也不是两个端点的经验误差估计。

child 实际词不超过 `U_f=RN(U_x)`；于是 `mu_f<=U_f+2^-49`。关键的下一步 `mu_f<=RN(U_f+2^-49)` 也成立：对实数不等式两端应用单调 RN，左侧已经是可表示词而保持不变。因此这里允许右端 RN 向下，不需要把 RN 谎称为有向向外舍入。

`ieee64_exact` 的有限词解码、指数选择、subnormal quantum、ties-to-even、一次 normal carry、有限域拒绝均已逐段审读。exact Fraction 合并正负零；负非零下溢仍返回负零。这个差别不影响本证明的数值序关系或固定正质量 normalization，但不应扩展成任意 signed-zero native 路径的位级复现声称。

## 4. 实际 cubic bracket 与 paid-fee rounding

原 Python 风险扣减为 `mean - amplitude*t*t`，amplitude 是正的 1/8；对成功有限路径，该乘积非负，即使不使用 tanh 精度合同仍有 `rhs_f<=mean_f`。这一步也没有使用 z 的连续梯度正确性。

原 `_solve_cubic` 的初始端点是 `rhs/(17/16)` 与 0。后续只能把端点替换为 `low+(high-low)/2`，最后只从端点与同类中点中选值。对同号有限端点，差值不会溢出。subnormal 差值是最小 subnormal 单位的整数倍且可表示；normal 差值的舍入半差上界为 `(1/2+3u/2)*(H-L)<H-L`。加回端点后，单调 RN 仍不能越出可表示端点。因此即使 residual 的舍入符号判断不理想，成功返回值仍留在初始区间内。

以 `M_f` 替代 rhs 的单调除法，得到 `y_f <= max(0,RN(M_f/(17/16)))`。这只是利用 bracket 的保守界，未声称它是精确 cubic 解；也未暗中要求 `pow(x,3)` 正确舍入。最后用原 `C_f=RN(c_o)` 和单调 subtraction 得到 `active_f <= RN(Y_f-C_f)`，与原 Stop word 做 exact comparison。费用转换和实际终端 subtraction 的顺序一致。

只有机器上界不超过 Stop 词时，输出才能声明原成功控制均不能打败 Stop，且原严格 `>` exercise 规则在等号时选 Stop。若只有理想界通过而机器包络未通过，代码返回 BOUND_INCONCLUSIVE；这个区分必要且已实现。

## 5. 原件提取、执行合同与剩余前提

host adapter 只消费八条原 retained 记录：observed、preference、hard definition、fee、Stop bundle、Stop hard return、旧 target release、完整 hard objective。Stop 记录由原 key 确认，不靠“首条就是 Stop”的隐含猜测；生成、释放、评分序列关系保留。native law 取 af26 J1 `primal` 的真实字典 ABI，没有沿用旧 N2 的 tuple 假设。

root 必须先提供固定 935c reader 的真实成功 RESULT/PROCESS/RECEIPT 和完整 saved-semantics 准入，才允许提取。Colab 三个最小私有文件只带已经保存的文本和数值，calculator 不独立重新证明原图来源，且明确说明这一信任边界。actual reader admission 或源/输入 pins 缺失不能用 producer PASS 补足。

新 Colab 核的 input/module/entry 原字门、source/input before-after、private CPU600 进程合同、输入整数位数与输出 cap 已读。两张 64×64 表、128 个有理根步骤与最多128条有限词操作有显式上限。host 提取的合作式计时和外层 normal 上限没有被描述为另一个不可捕获的数学子进程硬截止。未来只接受本次实际成功退出、两件完整输出、输入前后相同和真实 resource receipt 的合取；存在单个部分结果文件不构成证书。

本次额外核了安装 normal 原 `stdin` 等于完整 packet、`-c` 等于安装源码、packet ZIP 等于冻结 ZIP，及实际 CPU/memory/nice/timeout 字段。源码安装通过只说明这些原件可安装。root 已告知 DP 正式实际另行启动；本 peer 没有读取或采纳其未来终态，未填写新 U_T、machine margin 或 certificate PASS。

## 6. 非阻断的解释边界

无需为了本审查修改冻结包。后续报告应继续保留三条分界：证明以同一固定 parent 和当前输出支持为条件；机器结论以声明的 RNE 源语义为条件；不能由成功集合上的定理推出全部可行 gain 都可成功执行。

若实际机器证书通过，结论是当前支持/费用/偏好下的成功 paid continuation 无法越过共同 Stop，不是模型总体最优或所有更大动作空间都无改善。扩大 gain 搜索和扩大可控文本位置是不同实验。若以后增加可控支持，必须新来源、真实 forward/VJP 和原完整 J 端点接受，不能沿用本包的四位置不可改善结论。
