# Joint step 核心三源独立静态审阅

完整读取 step_math.py158行、step_case.py158行、primitive_checks.py91行与原 WORK_PLAN/STAGE_A_MANIFEST，实际9cad59/0。参照为已全文审过的原finite_ndu及四个区间/图/全局界模块。没有import、数值案例、图构造、求根、FD或模型运行。
结论：这三份固定源码及已声明三case范围内，未发现确定数学/实现错误。尚不含后继gate/ledger/driver、执行封套或新增envelope案例。

## 核心语义

- 全部三个初值与原PROTOCOL顺序/值一致。主mask只改前四坐标，完整七维ghat/ε保留；后三driver逐hex不变。
- power_two_floor用整数位长与有理比较给唯一dyadic floor。D₂=0、方向余量非正、L=0分支明确；没有回溯、换方向或要求阳性。
- 一次精确dyadic和转换为实际binary64后，以真实s检共同盒、重算ghat·s−Σε|s|−L||s||²/2；未用理想λd替代提交后的s。
- NULL/舍入成原值也只做一次预声明新点评估；actual_coordinates_changed是主接受必要项。
- 主接受事前固定LB−δ₀−δ₁>0；LB−δ₁只单列相对旧实际policy。δ来自最优value upper减固定policy lower，不从F64决策gap推零缺口。
- 独立区间增益upper用于发现与理论下界矛盾，不要求保守interval lower超过理论LB。非正主余量保留为结果，不算实现失败。
- policy0完整history/delivery在新点复用，policy1另求值；最优值只走value-only fold。旧/新物理排序都与原程序匹配，未对最优max反传。
- NumPy数组/浮点/整数/bool显式转换；Fraction用有界hex记录，无default=str或NaN放行。

## 原 Stage A 计数

每main32检查；primitive为2+9+4+3+1+1+1+1=22，共118。若ledger只写每check和11个case一次则129记录，该写出条件仍待后继driver审。新增envelope组应另版PLAN，不覆盖此历史计划。
预算3完整历史25、动作核12、STOP组合95；STOP手算1+4+6+12+20+20+32。六次原solve给150/72/570，三种图每case一次给225/108/855。固定policy至多15访问节点/7事件，PLAN固定/上界口径一致，未实际执行。
zero-root值为0，七导数期望(1/2,1/2,0,0,0,1/2,1)正确；源码允许tanh(0)区间有宽度，只要求导数包围。
sqrt(hp(1−p))<9/25给continuation分子更紧下界233/2500，与正文较松737/10000不冲突。shared-square保留2Bx²交叉项；四拒绝例均明确超域。

## 范围

主余量针对binary64常数实数延拓、实际θ′及实际选定π₁；原Float trace同时保留，不能据此称libm正确舍入。梯度ε和函数值包围语义分开。
局部phase不含全部I/O/来源读取，外层需保存整体wall/CPU及部分失败真实退出。本报告不预先背书未审SOURCE_FREEZE、完整输出、超时或实际终态。
