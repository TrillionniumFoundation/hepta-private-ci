# 严格 H 后继：实现合同与冻结标量菜单

状态：SOURCE_ONLY；5 个 Python 未 import、未 AST、未执行。
当前新增 H / inverse / risk / isqrt / model / provider / HIA 实际调用均为0。
本包不改正在执行的 joint SOURCE、checkpoint、费率、64context 或任何已保留结果。

## 1. 导入与接口

dyadic_interval.py：显式整数网格及失败门。
strict_h.py：两个固定 target、binary64 word 提升、H 包围及逆区间。
saved_law_adapter.py：单个已保存有限 law 的精确归一化与一次整数平方根包围。
fraction_reference.py：七锚点的独立正 cosh 级数 / log 区间参考。
QUALIFY_STRICT_H.py：固定42条标量资格菜单，不加载任何用户文件或模型。

调用：
- HEngine(target, p).h(Fraction(x)) 返回 Box；用同一 engine.grid.endpoints 转为精确有理端点。
- inverse_interval(rhs_lo, rhs_hi, target, output_bits, journal) 返回全部根的严格闭包围。
- journal 若传入必须是空 dict；异常后保留完成步骤及已有计数。
- normalized_saved_rhs 接收长度一致的 tuple of 16位 lowercase hex words，最多128原子。
- enclose_saved_node 只是上述单节点组合，不声明整张递归图已经区间化。

target 必须显式给出；无默认 profile 偷换。
SOURCE_COEFFICIENT_REAL_LIFT 与 PROFILE_PARAMETER_REAL_LIFT 的差另有严格界。
不将定点区间端点的中点命名为精确值。

## 2. 冻结菜单（共42条）

A. 14条 H 锚点：两种 target 各7点
-4,-3,-2,-1,-1/2,-1/128,0。
候选工作104 bits；独立参考正 cosh 至k32、atanh48项，最后向外成160位端点。
要求参考整个160位包围被候选包围包含，候选宽<=128*2^-104。

B. 8条有理 RHS inverse：两种 target 各4条
rhs=0,q=16；rhs=-2^-40,q=128；rhs=-1,q=80；rhs=-4,q=80。
逐行检查所有已保存括区更新的有理关系、最终嵌套、宽度和次数。
该保存更新检查不重新调用 H，也不冒称独立证明超越函数本身。

C. 4条同点回接：两种 target 各 x=-3,-1/2。
先用104位 H 包围生成 rhs 区间，再请求80位逆；要求精确锚点处于返回区间。
这测试区间输入的传播，不用已知近似小数根作标签。

D. 3条明确合成的保存 word law（不是实际训练样本）
1. 两个等权原子，payoff=-1,0，rate=0；
2. probability words为1/2与其上一个相邻binary64值，精确总和1+2^-53；
   同样payoff=-1,0，用于保留“机器显示和为1并不等于word精确和为1”的边界；
3. 四等权原子，payoff=-3/2,-1,-1/2,0，rate=-1/64。
均使用 beta=lift(0.1)、delta=1、SOURCE_COEFFICIENT_REAL_LIFT。
全菜单成功时此组恰3次新整数 isqrt；平方关系独立用 Fraction 核查。
不执行实际 waveform MSE，不构造新 decoder 输出。

E. 12条明确拒绝
未知target、x<-4、x>0、float输入、output_bits=15、
过宽rhs、正rhs、rhs=-5、颠倒rhs、NaN word、
操作预算耗尽、输入有理分母位数超限。
预期错误类型为 IntervalFailure；任何其它异常不是预期拒绝PASS。

F. 1条系数身份与两个已有 inverse 结果的接合
精确差 A_source-A_profile=5/2^58、B相同；
复用 B组rhs=-1,-4的结果验证全域逆误差桥。
不额外调用 H、inverse 或 sqrt。

统计只有实际运行后填写。预声明42不是42已通过。
未来正常执行必须保留失败case/完成前缀，不按失败减少菜单。

## 3. 数值与成本硬门

H工作精度40..192；inverse输出16..128，自动工作q+24。
输入有理数各4096bits；Grid整数16384bits；engine最多1000000 touch。
独立参考每锚点最多10000 keeper操作、262144bits，限已声明七点。
失败不改精度、无无限求根循环、无网络或随机抽样。

完整正菜单共15个inverse调用，另18个候选 H 点求值（14锚点+4回接）。
inverse包含自身定义域检查及逐步H；计数从实际 metadata 读取，不将15当H调用总数。
负例可能在失败前完成有限H工作，失败前缀或未知标志保留，不能把其算术算作0。
源码静态总上界低于14000000个Grid touch及140000个独立参考keeper操作。
这不是实际耗时预测。

建议 Root 用既有正常有界标量 owner：CPU<=120s、wall<=150s、AS<=512MiB，
单结果(stdout含换行)<=4MiB，stderr独立保留；最终具体owner由Root审阅。
本包没有另建科学owner，也没有派发 provider。
若实际超预算，完整保留失败而非自动扩大或重放。

## 4. 程序入口与隔离

可执行接口为 QUALIFY_STRICT_H.py；只向stdout写一份JSON，不自行写文件。
保持 Python -I -S -B。入口仅把自己的已冻结绝对source目录插入sys.path，
不加入cwd、输入目录或第三方site。
外部owner必须在启动前、终态后核5源及freeze全字节，并绑定无symlink的独占source目录。
输出归档、资源监督和父子终态由既有owner负责，本包不声称进程树总配额或硬杀后持久化。

内部异常返回FAILED且进程非零；保已完成rows、current失败、有限traceback。
inverse journal可保存其完成算术前缀；若其它case中途失败，failed_current_case_work_unknown=true。
最终JSON编码/写出/flush失败另在stderr给有界摘要，保留原失败及最终错误；退出2。
stdout/stderr都不可写、硬杀或存储损坏时，不承诺凭空保存原件。
候选报告大小门包含最后换行，恰4MiB也不再多写一字节。

## 5. 范围升级规则

ENCLOSED 仅覆盖对应 target 和输入rhs。
若rhs来自原机器值word，得到的是该word的实数H逆，不等于重算准确law的H逆。
若rhs来自 normalized_saved_rhs，得到的是明确重新归一化的保存有限law单节点值。
若要升级为完整递归目标，必须从terminal/cost/law起逐节点传播区间，并证明共同单调域、
同一branch/策略与费用顺序；不能把保存continuation中点当原递归真值。
若要升级到真实未舍入波形/MSE或自然联合分布，还需独立模型、算子和统计误差。
SOURCE_ONLY包不代替以上任何一项。

## 6. 现有原件与作者独立核

原 training_implicit_ndu.py 保持逐字；原80步/residual字段保持。
当前 joint PUBLIC_PACK为4b0b8e23593b0e251dbfad56daf0d99ca08a5ebd，
503658B/b8101c170e251e834e8107ca787a178bda88776df7f7c67728e97d84a9d5de22。
Root对新joint原请求的执行管理独立，本包不碰请求/资源/普通Git ref。

conditional_owner_r376 已仅对逆交叠分支、向外宽度、分离递推和保守域门作纸面窄核；
其意见原文另存，不扩大为五源全文接受或实际测试。
