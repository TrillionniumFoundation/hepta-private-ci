# R4 内部半径规范化：focused 回归完整独立静态审阅

## 结论与身份

未发现阻止 ROOT 按冻结合同执行这一次数据回归的新增问题。此结论覆盖两处最小源码修复、518 行回归入口、其完整 INPUT/PROCESS、菜单、预算和失败出版路径；不是运行通过，也不扩大为新科学方向、VJP/Gram 来源或 θF 可行性证明。

作者包：c57d7a31c394a0b018ccc0d544e824fddef1b635。回归源：6c994051942b47680060fda7bcd30e646017dde3，29342 B，SHA256 325ae99629ac60cd28a3b1f66c3f01965fc20f20f478c2f4e89809c26d255c71。INPUT：b7204b07076d056ea8a1dfc542c5502835efc0eb。PROCESS：098f778b4e2482b16c078f41d40cab3655700883。

本审阅由 T 独立完成。N 是修复和回归源码作者，ROOT 是唯一实际执行者。T 没有调用 Python、compile/import/AST、模型、VJP、codec、求解器、H、OS 进程或任何 ref 写入。

## 原失败与两处修复

实际原模型 05849bcfbab84f06fb8c8a67aa957ff630268781 为 143097 B；原半径 fb0c1de5e37cf5d98089c24ccfdfd67f26e1a8cc 的整数 n=120，因此内部数值为 120/1024=15/128。原 child 在 original_model 348 行把内部未约分 pair 交给严格外部 parser，原失败 f70ea82fc4d7db210d61a2fa2b1420556ab446bd 保留 ValueError 及 solver_calls=0。原 producer 结果 7ad2f01e19160cd2ae4fb1b536065b7c27d100df 仍是 INCOMPLETE_FIXED_MENU，proposal_completed=false，actual tree 0。本回归不改写这些原件。

child 新 6b5649ab1c50ed4391d514d2690af17be3db9eb8 只把内部比值改为 type(n) is int、1..127 的准入后 F(n,1024)；外部 fraction() 106–117 附近的完整函数字节不变。core 新 261a52849f2c2caa0eebdec82b88da83e37fdea0 只把 nominal_L2_radius 的直接数组编码改成 pair(F(n,1024))。两单 hunk 差异已正反完整重建，原数学半径不变。先前全链静态审阅漏掉该可约性接口错误的事实保留，未追改旧 peer。

只修 child 仍会在第一个 basis 的 nominal_L2_radius 外部校验失败。原模型 48 个该字段确实都是原字面 [\"120\",\"1024\"]；回归要求准确观察这第二处失败，而不是假定第一处修复足够。

## 固定三段真实函数调用

回归 129–143 从完整固定 child 源字节在四个私有模块名下载入定义；顶层只有标准库及常量/函数，不进入 __main__。没有调用 child.main/admit/runtime_admission/solve_once，不执行 core 的 Torch 函数。四份 WORK 分开，原 writer 不被替换。

第一段原 child + 原模型必须在内部 rho 处拒绝，已读取 2304 个 A 词和 96 行，norm 产品为 0。第二段修 child + 原模型必须在 nominal radius 处拒绝，首列 17 个平方项已完成，anchor/prepare/solver 都为 0。失败检查同时核准确异常文本、真实 original_model traceback 行和原数据未改变。

第三段修 child + 派生规范化视图完整调用 original_model，并且只调用一次 prepare_lp。独占 actual_one/prepared 由 wrapper 创建；原 child write_json/write_output 以 xb 写出 LP_SYSTEM.json。完整原 writer 读回和原条目 SHA/Git/bytes 仍被检查，不用旁路 stub 冒充该路径。

## 派生视图与全部保存字段

field_audit 枚举 96×5 + 48×2 =576 个实际外部有理字段，要求非规范字段恰为 48 个 nominal_L2_radius。只这些路径被修改，全部 patch 逐项保存，逆向恢复后的完整 JSON 必须等于原模型；A 原 hex 和全部科学行保持相等。

NORMALIZATION_VIEW 是派生视图。其保留的原 fresh_basis_file provenance 是历史来源，不声称新 JSON 字节等于旧 basis 报告。NORMALIZATION_PATCH 显式声明该区别、原 A 只用于这一次回归。原 child_cfg 的来源 pin 不被伪改成新生成科学模型。本次绕过 child 文件级 admit 是固定回归接口，不是未来科学入口资格。

## 195×97 构造与检查

prepare_lp 的原 195 行次序完整保留：96 signed quality、96 非负部分、L1 simplex、tau 非负及上界；97 变量为 u+、u−、tau。gamma 仍由原 bar_t0 取向上幂二，行缩放仍为正 dyadic。无求解调用。

wrapper 对实际返回的全部 18915 个系数和 195 个 RHS 逐项反缩放，与原单位目标构造比较；另核 195 条零方向/弹性锚点不等式。它同时比完整 G/h 序列化字节、原 A、d/dbar、小项位置（包括 tau 列）和原 writer 输出。独立有理乘项为 18915+195+195=19305，未假称包括所有 gcd、除法或原函数内部的标量乘法。

成功分支原 WORK 必须为 2304 A 词、96 行、816 sparse norm 产品、4608 anchor 产品、18915 扫描和 solver=0。带弹性的零方向可行只是该保存模型的锚点，不是神经原 96 κ 可行。

## 边界菜单及其覆盖限度

135 项是 n=0..127 加 -1、128、False、True、120.0、\"120\"、None。所有合法正 int 经 canonical 编码后调用未改的原外部 parser；未约分旧编码的接受与 gcd=1 一致。另有合法 canonical zero 及四个非规范外部 pair，外部 parser 没有被放宽。

必须准确区分：这 135 项的内部 type/range 分支由源码中相同三行的独立小函数测试；不是 135 次完整 original_model。真正全 original_model/prepare 路径只有固定原 n=120 的三段调用。核心实际稀疏基生成没有被导入或重新执行。该有限覆盖足以针对已发生的两处接线错误，不构成全部输入/运行路径证明。

## 资源、原件与出版

12 个 stage 文件共 339703 B；完整源码/INPUT/十依赖两遍读取 679406 B，小于 2 MiB 上限。11 个作者 payload 120110 B 均已普通 Git 全文身份核对。原失败 manifest 的全文 pin 被绑定；仅本回归消费的五个原件与该清单逐项匹配，未声称 T 重读了原失败目录全部约 350 MB。

工作门是累计 6 CPU/10 wall 秒，出版累计 8/12；这些是合作检查，不误称 OS 精确截止。RLIMIT_CPU 软8硬9、AS512 MiB、FSIZE1 MiB、总墙钟 alarm12、外 H20、CPU5/nice15/quota100% 在入口和 PROCESS 一致。child 定义中较大的原常量不会重设外层限制，因为 runtime_admission 未调用；四个模块的加载和所有数据运算都在同一实际进程内。

原 child prepared 文件与 wrapper 输出一并计入 4 MiB 总帽。成功有 10 payload 加 manifest；manifest 不把自身列作 payload，但自身写入仍受总帽。非预期异常保存 FAILURE 和已形成的 prepared 文件，保持非零退出；硬杀或出版不足不能被解释为正常完成，ROOT 必须收外部终态及完整 manifest。

## 静态检查记录和接收边界

本次普通文本、JSON 字段、bytes/SHA/Git 身份与固定常量对齐共 109 项通过；没有执行字段规范化、Fraction 数据回归或矩阵算术。第一次 T 元数据谓词误搜 run.products 而原方法使用 self.products，造成 JS 文本检查失败；纠正的是审阅器字符串，候选源原字未改，失败记录单列保留。不能把这些静态检查计作真实回归测试。

ROOT 后续只有真实 exit0、完整固定菜单与可接收输出才可把本回归记为通过。下一科学尝试须独立 v2 namespace 与新 source/INPUT/PROCESS，重新完成 fresh48/2304、单 LP、三实际端点和冷验；本包不自动发起它，也不改变 θ0、κ、文本等式、原半径或接受规则。
