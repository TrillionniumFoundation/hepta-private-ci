# 精确近似内层 gap：22 次候选与 8 次独立参考资格 V1

## 1. 范围和冻结对象

本包只验证既定 exact Fraction 小核及其原件保全。没有训练、NDU 求根、模型调用、自然采样、有限差分或实际校准。输入中的 task/law/model/fee/point/epoch 是调用方声明；名义类型和字符串相等不认证完整物理模型 P0、同点梯度覆盖或共同统计事件。

原核心16件来自 packet 6d19658ca45bbd01aa6d39288140ed7d2321f8a0，全部逐字保留在 core_source。ROOT 独立源码接受 d1b0b3238f5fd66f281f12ae42bdff2e4132935a 也作为原件保存。新资格不更改五个核心 Python 模块、512/8192 bit 门、128 原语或单次5秒合同。

这是未执行的首次完整资格源码。所有计数均为冻结计划/纸面值，实际字段须由首次运行填入。源码审阅不是实际资格通过。旧失败和 UNKNOWN 不被覆盖。

## 2. 固定调用序列

顺序为 P01–P08，再 R01–R14；恰22次 compute_gap。每例只构造一次 fixture、只新建一个外部 GapWork、只调用一次公开入口。没有预热、重试、隐式基准调用，也没有 WORK_REUSED 案例。若以后增加复用案例，必须另版并明确第一次实际调用的归属。

| 例 | 固定边界 | 返回或首拒码 | attempts/completed |
|---|---|---|---|
| P01 | K=1，两个有符号梯度端点 | 成功，SG=0，gap=1/4 | 33/33 |
| P02 | K=4，epsilon=1/K，整个可行集一点 | 成功，SG=0，gap=3/4 | 114/114 |
| P03 | 同一 w 的正负方向 | 成功，SG=1，gap=3/4 | 52/52 |
| P04 | 全负梯度盒、epsilon=1/4 | 成功，SG=3/4，gap=1 | 52/52 |
| P05 | 非活跃可行律的线性界为0，内层差非0 | 成功，SG=0，E=gap=1/2 | 52/52 |
| P06 | K=3，全坐标梯度相同 | 成功，SG=0，first tie=0 | 79/79 |
| P07 | 512-bit 分子/分母、正负梯度 | 成功，first tie=0 | 114/114 |
| P08 | 不同大分母、全带符号梯度盒 | 成功 | 114/114 |
| R01 | M 为 int，而非 Fraction | FRACTION_TYPE | 2/1 |
| R02 | K=0 | SHAPE | 1/0 |
| R03 | K=5 | SHAPE | 1/0 |
| R04 | epsilon<0 | EPSILON | 13/13 |
| R05 | epsilon>1/K | EPSILON | 14/14 |
| R06 | 一个梯度区间反序 | GRADIENT_ORDER | 20/20 |
| R07 | 权重和不是1 | WEIGHT_SUM | 25/25 |
| R08 | L>U0 | VALUE_ORDER | 17/17 |
| R09 | L<-M | VALUE_RANGE | 16/16 |
| R10 | 513-bit 梯度分子 | INPUT_BITS | 8/7 |
| R11 | 外部操作帽30 | OPERATION_BUDGET，第31次未完成 | 31/30 |
| R12 | 实际 final callback 抛固定异常 | FINAL_CALLBACK，完整 provisional 仍在 | 52/52 |
| R13 | deadline_ns=0 | DEADLINE，入场即到期 | 0/0 |
| R14 | 一个权重低于epsilon | WEIGHT_DOMAIN | 19/19 |

R13只覆盖预先到期，不冒充计算中后段的墙钟期限试验。R12是候选完成原语后真实触发 final hook；它不测试自然超时。所有数学无效项按真实源码首拒命名。

22次合计：public_attempts=22，public_returns=8，原语 attempts=829、completed=824；checkpoint_attempts=1683、checkpoint_completed=1681。8个成功例贡献610完成原语，14个拒绝贡献214。R11未完成原语和R12/R13未完成检查分别保留；不能用成功次数补齐失败工作。

## 3. 先原件，后参考

每例先保存独立 typed INPUT，再写 candidate_enter 事件并增加外部 dispatch_attempts。正常返回时独立序列化实际 GapResult 到 RETURNED；无论返回或异常都保存核心 record_bytes 的完整 WORK，以及原异常类型/有界原 traceback、返回状态、计数和 provisional 身份关系到 OUTCOME。拒绝输入不经过核心 validate 或成功输入 record 来“清洗”。

所有22例完成后，119件原件构成 CANDIDATE_SEAL：22×3个 INPUT/WORK/OUTCOME、8个成功 RETURNED、44个进入/退出事件及 SOURCE_BEFORE。每件在封存前原字节读回；seal保存完整 SHA/长度和候选模块来源。此时没有导入 checks 或 reference。

seal之后才导入独立 reader 和整数参考，核普通模块 __file__/spec.origin。先检查全部22个原件及冻结手锚；然后严格8次参考，顺序P01–P08。每次参考原返回、部分工作、期限、输入/候选 WORK/seal 链接先落盘，再做比较。异常时保存首错并停止后续参考，不重新调用候选。

正常62事件为44候选进入/退出、1封存、16参考进入/退出和1科学检查完成。参考不是额外候选；字节回读和有理关系检查也不计成候选调用。

## 4. 独立性与数值判据

reference.py 不导入核心；采用共同整数分母，枚举所有K个 simplex 顶点和每个梯度盒的2^K个角点，得到每个方向最大线性值。它不复制核心的逐坐标符号选择。所有比较精确，无 Decimal、float、容差或求根。

reader另核完整方向、选择的梯度端点、带符号乘积、每个累计和、全部顶点最大值与first tie。五个最终有理字段、所有顶点末和、全部方向及选中顶点必须与独立参考完全相等。不能截断负乘积、不能把反序 gap 改为0、不能遗漏同点内层项 U0-L。

P05的纸面锚是两个可行仿射值 V0(w)=-1/4-w/3，V1(w)=-3/4+w/3；w=0时当前最坏值-3/4，而选用P0=V0的线性上界方向为0，内层E=1/2。真实最大最坏值在w=3/4为-1/2，真实差1/4。该构造说明线性gap=0不能省略内层误差；资格不为此增加NDU根调用。

独立参考的8次 steps 为41、609、85、85、85、217、609、609，总2340。MAX_STEPS=1024是逐次帽；其原语定义与候选不同，绝不要求两种计量相等。参考所有原始角点整数和方向都留存，超时/位宽拒绝保留 caller-owned work。

## 5. 期限、资源与失败

固定单一资格进程：科学阶段180秒，cleanup至多额外30秒且不晚于开始后210秒；运输/树外帽计划240秒。每次候选沿原5秒，参考也各5秒；30次调用上限共150秒只是公共调用预算，加上源身份/保存/检查仍必须受180秒共同门约束，不能因此保证任何机器完成。

使用一个允许的CPU，RLIMIT_AS=512 MiB，RLIMIT_FSIZE=4 MiB；Python>=3.11、Linux。未声明真实聚合cgroup上界或物理费用。源码和输出根分离，输出create-only；运行源与完整已冻结原件前后核 SHA，普通模块来源闭合，最终要求 ECHILD。

Failure保存第一次异常和原traceback；候选后的记录异常与cleanup异常分列secondary。存在原拒绝时，后续观察错误不能替换它；完整局部Failure也保留到外部state，以免只有stage名称。成功路径的cleanup/flush失败仍失败。stdout flush后、失败journal后、disarm后都有持久到期/实际elapsed检查。

4 MiB WORK、1 MiB RETURNED/REFERENCE、64 KiB普通JSON、4 MiB FAILURE/SECONDARY，inclusive总128 MiB、文件帽256。正常180文件；允许196个名字。实际partial文件不会覆盖或删除，其预留全额仍占账。无法留存完整诊断时不得声称成功，原异常保留于内存并有尽力stderr摘要；完整回收仍由外层验收。

## 6. 最终接线

入口 RUN_QUALIFICATION.py 接受 --source-root、--output、--freeze-sha256。运输先绑定入口和freeze，再在空输出目录中启动一次。核心只在全源身份通过后导入；checks/reference只在seal后导入。

QUALIFICATION.scientific_checks_passed为科学关系检查的阶段结果；complete_transport_result保持False，需最终exit0、全部180原件、实际SOURCE_AFTER/RESOURCE、完整收取和外层身份闭环才可接受。source-only包没有具体provider/RUN执行授权。

physical_cost、calibration_coverage、physical_model_feasibility均保持None。这里没有验证真实P0可行性、自然数据共同事件、模型生成律或神经网络全局最优；执行权限始终DENY_ALL。
