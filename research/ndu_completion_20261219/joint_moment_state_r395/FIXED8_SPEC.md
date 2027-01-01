# R395 固定八个联合 law 的资格合同

状态：SOURCE_ONLY；候选尚未 import 或运行，下列数量是冻结的预期。

## 入口边界

reduce_atoms / evaluate / difference_bound 只处理精确有理联合事件。d=1..8，1..64 atoms，总非负整数count=1..1,000,000，每个接纳输入和受检结果最多256 bits，每API最多8192次受检有理运算。运算临时值与拒绝结果在检查前可能更大；这不是临时分配上界、整机指令数或完整RSS证明。
discount/fee声明上界在[0,4]；全部atom（包括count=0）必须满足支持。continuation及误差盒在[-4,4]，beta在[0,4]。总count为零拒绝。
自由构造Moments只做必要支持检查；点处非负方差不提供全局PSD/联合可实现性。difference_bound要求两输入另有合法联合law。
atoms提供有限合成witness，真实来源/时钟/完整费用/预算/合法菜单在本入口之外。负方差拒绝，不裁零。

## 冻结工作量

J01/J02同Z及相同discount/fee边缘，改变联合配对。在v=-1，均值相同、方差1/64与9/64；delta=1/80、beta=1/4、H=2u时预期根差1/320。
J03/J04两个后继，拆分count后同一概率law，矩不变。
J05/J06的discount支持{1/4,3/4}与{0,1/2,1}互斥，TV=1，但m=1/2、a=5/16及其余矩相同。有限测点不代替开放盒识别证明。
J07零discount、零count、非零fee；J08四后继与相关费用，三种continuation。
8次reducer、27次evaluator、3次error bound，预期38次正常返回；每评价点对固定纸面答案和独立原子中心化方差参考。
7组精确平方根等式及H=2u解析根；E01/E02/E03有10组直接原子误差比较，能配对的同delta精确风险也核对。
15个拒绝：零count越界fee、越界discount、state索引、总count零、负fee、负count、总count上界、bit上界、PSD但违反支持、自由矩负方差、bool count、atom数、维数、continuation域、beta域。
候选总进入53次，正常返回38次，预期拒绝15次；其他异常为失败。

## Profile 和 owner

P01/P02/P03只检查已证明的两个域不等式，delta=1、mH=2，L分别1/2、1/2、0。P02含lambda=1，但不执行logcosh或非线性求根。
收益域和逆根域分开，fee不再在reward重复扣除。固定STOP可保留，自由NoOp不继承严格收缩。
operation_key为ndu-joint-moments-fixed8-282018-r395-local-v1；新physical root为/home/agent/ndu-joint-moments-fixed8-282018-r395-v1。
复用已审launcher原字；owner仅改模块/身份/schema/固定计数。两模块一次加载、一次qualify(fresh_journal)。
CPU10/15秒、AS256MiB、FD64、CORE0、FSIZE64MiB、单CPU、nice>=15、alarm30、parent45+cleanup5、free floor256MiB，完整RESULT逻辑界2MiB。
保留双流、首错/次错、source/interpreter before-use-after及逐API journal；正常返回对象在任何对照断言前完整记入candidate_calls。失败不自动改检或重跑。
无模型/provider/H/HIA/预算写入/旧资格；不证明实际encoder、全模态质量、全局神经参数最优、生产采用或实测加速。

