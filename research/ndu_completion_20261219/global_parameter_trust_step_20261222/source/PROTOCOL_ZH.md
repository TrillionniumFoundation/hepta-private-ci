# 共享参数单步有限资格协议 v1

状态：SOURCE ONLY。本轮只写源码、AST与身份，不执行数值、模型或旧资格。本文的E1–E8属于151行单步稿；此前桥接8/78保持原件，不重跑或合并计数。

## 固定输入与验收

全部计算用标准库Fraction与整数，比较容差严格为0；标量度量G=1。E1–E3固定h=1/2、p=1/2+θ/4、child差2、零逻辑费用及完成叶；θ域[-1/2,1]保持正支持。E4–E6与E8同样是零费用有限目标；E7另有全部付费事件/STOP/期限。

| 案例 | 固定输入与关键预期 | 命名检查 |
|---|---|---:|
| E1 | θ=1/2,s=1/4,L=1/24；全链95/48，增益及紧界379/768 | 16 |
| E2 | 同点，漏噪声ĝ=2；ε=1/48正确，ε=0错误界383/768 | 10 |
| E3 | encoder x=−θ，θ=0,s=1/4；真增益−43/256，漏encoder错误接受 | 12 |
| E4 | J=θ−θ²，θ=0,s=3/2,L=2；增益−3/4 | 9 |
| E5 | J=θ²，θ=0,s=1/4,L=2；真实+1/16，保守界−1/16 | 9 |
| E6 | J=−θ，critic=J+T65/16，θ=0,s=1/64；值界1/16不等于导数误差65/16 | 13 |
| E7 | H3/B1，θ=0与1/16，a费1/2+θ、STOP费1/2；a后点不可完成，safe仍可行 | 14 |
| E8 | 旧估计0，新3/20或1/4，两误差均1/10；下界−1/20与+1/20 | 10 |

总计8案例/93命名数学检查。journal固定118行=8开始+8完整数值+93检查+8完成+1计划终结；E6的66级双数/解析参照和E8的8个区间角点在数值行内部，不另冒充独立案例。
E1–E3候选按隐式局部导数累加；参照只求显式有理多项式的值/一二阶导数，不调用implicit。E6双数递推与θ=0的奇偶解析式独立；|T65|≤1是已证明的解析输入，不是通过有限点枚举证明的实模型统一界。
E7参照从4条完整事件序列逐个检查预算/期限；拒绝STOP不能扣费或产生终值，保留计划总支出、已付支出和拒绝原因。E8对两个矩形各枚举四角，独立比较公式下界。各路线共用Fraction库，不声称多套独立运行时。

## 工作与失败账

PLAN.work固定14个计数：case_calls8、implicit_nodes5、polynomial_values12、polynomial_gradients6、polynomial_curvatures4、quadratic_bound_calls9、chebyshev_recurrence_updates64、chebyshev_closed_levels66、completion_paths4、completion_event_checks12、completion_admitted11、completion_refused1、endpoint_bound_calls2、endpoint_corner_pairs8。
这些是函数/递推/事件库存，不是底层Fraction指令数、MAC或训练成本。case计时包括有理参照及预期结构构造；check_and_journal计时从完整数值行写出后开始。RESULT的总wall/CPU截止其写入前；末次RESULT/MANIFEST/退出开销须由实际外层另计。
保存全部正负例、错误门、保守拒绝、可行与不可行记录；遇首个算术/计划/身份失败立即停，不调阈值或自动重跑。E5拒绝不是无益证明，E7是可行域假设失效而不是给不可行政策定义真值。

## 来源、入口与输出

科学目录仅4源与references两份原文，另加正式SOURCE_FREEZE.json；4源为finite_examples.py、qualify.py、本协议和SOURCE_BINDINGS.json。运行前必须精确核6成员及freeze请求SHA，source闭包不能夹其他代码；输出为新建、与源分离的目录。
正式freeze.schema=hepta.recursive-shared-trust-step.freeze.v1，files恰6个相对文件的bytes/sha256，plan必须与qualify.py顶层字面PLAN相等。python绑定version/resolved_path/bytes/sha256，fractions绑定resolved_path/bytes/sha256；冻结由root实际读取后完成，草案不冒充正式runtime绑定。
入口为固定解释器 -I -S -B qualify.py --out <new-absolute-dir> --freeze-sha256 <fixed> --publication <40hex>；optimize必须0、无customize。publication字段只是身份记录，实际Git正文/readback证据由root另提供。只绑定所列解释器与fractions.py，不声称整个标准库或恶意解释器防护闭包。
首次候选import之前核源/runtime，结束重新核对；没有模型/外部solver/Torch/RNG或子进程。科学执行建议直接受有界H监督：60s、256MiB、CPU100%、nice10；若采用Popen外层，其独立deadline/实际wait另保存，不从RESULT推定退出。
通过时恰4输出：START.json、records.jsonl、RESULT.json、MANIFEST.json（绑定前3件、排除自身）。失败增加FAILED.json并保留partial journal；参数解析或新目录创建前的失败只由真实外层记录，不能声称一定有START/FAILED。
验收须同时有实际进程exit0/完整双流、RESULT passed、8/93/118、14项工作库存、源/runtime首末相等及完整MANIFEST；任一缺失均不作通过。生成文件/AST成功不等于本资格已运行。
本轮不拟合模型、不证明实模型统一曲率/critic误差、不改变一般NDU目标，也不把固定中点q采样积分当理想P的真实导数。
