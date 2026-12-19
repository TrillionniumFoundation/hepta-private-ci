# 有限行参考求值器：源码与首次实际原件独审

## 结论和阅读范围

在声明的有限联合行、有限 facets 与固定 η 目标范围内，未发现阻断性的公式或实现对应错误；首次实际原件支持六组固定机制检查通过。
这不是严格浮点区间、总体 law 校准、生产 critic 或自然任务收益验收。accepted=false、rigorous_interval=false、operator_error_bound=null 均应原样保留。
本审阅没有 import/compile/执行候选，没有重跑验证、模型、采样或训练；只全文阅读、手工解析核对及原文件 SHA/元数据检查，没有 H/Git 写入。
根目录为 publication_queue/control_theory/monotone_solver；下表各文件均实际全文读取，不以作者摘要代替结果原件。

| 文件 | 行数 / B | SHA256 |
| --- | --- | --- |
| finite_monotone.py | 198 / 8676 | 8618199b6d56b1f7dbd7cc9091a0ecc969dd1c94d5186c1fbecf8a314c98e144 |
| verify_finite_monotone.py | 234 / 13572 | 4bc6b24572e06df82315dda74de2ef3f0b1e962d35a08b7962438c6d63fbbcd3 |
| PROTOCOL_ZH.md | 87 / 7005 | 0c5629135c87e92c590bc8fb7ec38c410f61d50bcd8b8465162824d301956145 |
| run_01/verification.json | 831 / 29409 | b37785c3498758d5d09e6a3c7b4eb10a76a47bbb00c1c01e4a13a8ab2f995d3a |
| EXECUTION_RECEIPT.json | 19 / 1271 | c6fe8df1f52e452dda9555bd4fa68383d99397a3cefc111eb87fc80110e1d1eb |
| SOURCE_MANIFEST.json | 36 / 1034 | 5182655fae51b597510196990eec5be6a373192ef28d478f5314b4e67017de09 |
| RESULTS_ZH.md | 41 / 3423 | 5e4045834e313c9eac5af3c18d4d7ef6c542b560572f3b9443b4120bf1bf0829 |

另读 COMMAND.txt 的完整 4 行；上层规范仍是已独审的 df91464393bbbe3b173a7a5a8552f408ea32b26f532b5462e5b81a32aa354081。
独立读取确认 source_before=source_after，并与当前两个源码文件和规范的实际字节数/SHA 完全相同；没有改写任何结果原文。
SOURCE_MANIFEST 的 run_already_executed=false 属于运行前冻结时点；EXECUTION_RECEIPT 与完整 verification 已给出后续实际成功状态。

## 源码与数学目标的对应

polyhedral 固定输入 p、X、W、facets，依 q_ji∝p_i exp(β_j·W_i) 计算各面片期望，再用 [max_j(A_j−h c_j)+h d]/(1−h a)。
它实现规范中的有限表示方案，不是完整 Fenchel supremum、Gaussian 条件积分或旧 Euler。代码没有 beta 搜索和隐藏的连续优化。
κ 同时用机器输入的 Fraction 精确值检查为正，并要求实际 F64 κ 正且有限；这避免把舍入后的非正分母继续用于求值，但不构成分母误差上界。
正概率行的减峰值 LSE 避免通常的指数溢出；权重或归一化权重下溢到零即拒绝，不静默删除原子。零质量位置保留。
entropic 以正质量原子的最小 X 为中心；对接近 1 的 partition 使用 Σp·expm1(offset) 与 log1p。
因为原输入机器概率的有理和被精确验证为 1，该近零计算对应同一个有限行目标，不需要偷加归一化。
非零 exponent 或加权扰动下溢另行拒绝；拒绝仅限定这个数值实现的适用域，不说明理想 entropic 值不存在。
固定 p/W/driver 时，理想 entropic 的 X 敏感度为 q，理想活动面片的敏感度为 q/κ；尚未包含 law、时钟、encoder 或 generator 参数的链式导数。
F64 分数的相等或最大不能证明真实活动集。若选定面片并非真实活动面片，返回值只近似该分支导数，不能称为真实 max 的次梯度；作者最终 RESULTS 已明确此点。
report 中确有权和 0.9999999999999999 的实例，且保留原数值，没有将最后一个权重改成补差或冒称机器权和严格为 1。

## 固定解析案例与实际结果

| 组 | 独立解析核对 | 原件记录 |
| --- | --- | --- |
| G1 | p 各半、W=±1、β=2、X=(1,0)：Euler 为 −1/2，正倾斜为 1/(1+e^4) | 新值 0.017986209962091555，passed |
| G2 | κ=3/4、均值 3、c=1/8、d=1/4、h=1/2：值 49/12；平移 2 导致 8/3；各敏感度 2/3 | 值、平移、保序和常量/并列检查 passed |
| G2 小 η | X=(1,3) 给 2−log(cosh η)/η=2−η/2+O(η³) | η=10^-12 时 1.9999999999995 |
| G3 | 反相关两产出同时各半为常数 0；选择一个的均匀彩票为 −log(cosh 1) | 0 与 −0.4337808304830272 |
| G4 | 三点行有 A(β)=−coshβ/(1+coshβ)，连续域最优 β=0 | ±1 面片 −0.6067761335170362；加冗余 0 面片 −0.5 |
| G5 | 零质量原子不影响理想目标，但位置与 metadata 保留 | 与去掉零质量原子的固定比较 passed |
| G6 | 43 个非法/数值失效输入分别要求指定异常类与原因子串 | 43 条完整实际拒绝消息，全部命中 |

G1/G4 都是指定有限行，不把 W 的矩恰好相符误称为 Gaussian；G4 的中间最优是解析已知例，不是一般 Fenchel 优化已实现。
结合固定验证器控制流与完整 passed 报告，核定 18 次成功 backup：G1 一次、G2 九次、G3 两次、G4 两次、G5 四次。
报告保存每组的结果；部分平移/对照调用保留值而非完整输出对象，不能改称 18 份独立完整求值记录。
六组状态均 true、全局 passed=true、pending=null。absolute/relative=2e−13 只是这些案例的预定比较门，不是任意输入的舍入上界。

## 实际执行与保留边界

原件命令为 python3 -I -B verify_finite_monotone.py，退出码 0；EXECUTION_RECEIPT 记载运行次数 1，review 没有新增一次运行。
原报告 self user/system CPU 分别 0.241911 / 0.086078 秒，合计 0.327989 秒；Linux maxrss 为 14,155,776 B。
main 起点至报告写入前 wall 为 0.2211975860000166 秒，tool 进程 wall 为 0.625243588 秒；CPU 生命周期含 main 前启动，三个时间范围不能混用。
实际报告 CPU RLIMIT 为 5/6 秒、AS 为 268,435,456 B；源码另设置 CORE=0 与 10 秒 alarm。没有将 AS 写成 RSS/cgroup 硬限额。
源码创建新 run_01，拒绝覆盖旧目录；受 try 捕获的执行异常会保留 pending 与已完成组，再尝试发布失败报告。
协议的异常保留描述须按该实际控制流理解：OS 强杀、目录创建失败或报告发布自身的 I/O 失败，不保证新报告完整落盘。本次实际成功的完整原件不受这个边界影响。
源码只使用 stdlib，没有模型加载、随机数、网络、子进程或科学工作流重跑；这支持有限机制验证的实际范围。

## 与生产联合 API 的连接仍需哪些条件

Atom 标签、cost、terminal、reset 与三个身份字符串是调用者声明；本实现不核真实 mask、reserve、owner、净费用、completion 或 filtration。
terminal=true 不会自动把 continuation 清零；cost 不会再扣一次；这些选择与协议一致，前提是上游已按真实目标正确生成 X。
输入限制为 256 atoms、32 facets、16 维。新 Rust joint API 允许每组 1,024 atoms，因此未来适配器必须处理这个准入差异，不能截断支持集。
Rust count/N 保留精确经验 law；直接 float(1/3) 后不自动满足此 Python 的精确二进制质量合同。
Rust Q32 raw/2^32 可提供可精确转成 F64 且有理和为 1 的有限 law，但这是另一投影 law，其与 count/N 的误差必须保留。
缺少 W 的数据只能在外部 entropic 合同成立时使用 entropic；不得补 W=0 进入 polyhedral，也不得用 next_state 标签推断完成语义。
下一步仍需真实 owner 绑定的联合行、总体/经验误差、数值区间、实际 actor τ、共同成本/可行域和自然闭环收益门。
本审阅确认的是已声明参考实现与首次固定机制原件的一致性；没有把它升级为生产接线、训练完成或全局 NDU 最优。
