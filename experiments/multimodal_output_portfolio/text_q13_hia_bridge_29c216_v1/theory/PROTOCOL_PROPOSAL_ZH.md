# Q13 文本桥的后续准入提案（本片零执行）

## 固定对象

只消费已保存构造 V2 / reference V2 的真实输入与返回。旧文件不可覆盖。拟逐原 row/slot 的94类进行同一 Q13 准入；4 slot × 2 row 是固定有限参考结构，不在此预报任何通过数。没有新 target、模型、codec、生成或训练。

## 必须先于 HIA 执行的 host 门

1. 对照原 source/protocol、四份RAW来源和八份reference request/return/CHECKS、完整参数F64文件的实际身份。按真实row/slot/class加入，不按数值相近匹配。
2. 从保存F64词精确解码到有理数；检查有限、beta恰等于1、feature L1严格小于2、head绝对值至多32、bias至多4。
3. 对每类的16权重检查是否存在共同alpha∈[0,4]和符号-1/0/+1；不允许把不同幅度平均成一个alpha。全零特例规范化。
4. 原权重为零的位置按当前class置feature整数0；用固定nearest-even分别量化alpha、feature、head、bias，保留每个完整整数及原词的对应。不可clip或在失败后改Q。
5. 保留原F64输出对exact-affine的真实残差epsilon、每类量化误差界、全部93个竞争margin。先保存全部结果，再判定式(3)。任何未覆盖类均不能作“winner保持”结论。
6. 检查packed6字的canonical未用位、端序、范围和解包对应。不得把unsigned alpha32768当signed16；不得把返回u64直接用于unsigned argmax。

当前这六类门均为拟定执行义务。作者没有量化实际词、计算epsilon/margin或执行integer oracle。

## HIA 范围

SSA操作计划不是已准入Core。根须用实际opcode catalog和正式Core/assembly语法构造程序，使用已发出的 `validation_scalar_calls` profile及其scope；保留完整Core、object、finalELF、queries和真实receipt。源码容量64和expanded256只是必要边界。不能用默认single-function profile或一个独立JSON报告代替实际Agent receipt。

计划main恰6个u64参数、一个u64返回；sum4恰2个u64参数。两个函数都一个block，纯计算，无buffer/循环/递归/浮点/signed值类型；bool只作select条件。所有数值add/sub/mul采用wrap。三个helper shifts和四个main shifts都为安全固定常数。

计划63条source ops、4 call sites、保守174条expanded ops。正式checker若给出不同计数/不支持的opcode，应保留拒绝原件，另版修订；不扩大profile上限或静默删门。

## 未来固定工作负载与失败保全

根在唯一实际前另封资源和正常请求。若消费全部八份原reference，则应完整保全每份94类，共752个scalar ABI输入/返回，随后保存八份signed-firstmax结果及全部竞争关系。这个数量是待执行矩阵，不是本片实际次数。不能只挑原赢家或target类来证明94类保序。

任何失败保留完整请求、已返回值、实际计数、错误和normal终态；不自动增加精度、不按结果改标签/类集、不重造原输入。数学桥、Core admission、native refinement、真实执行、性能与部署採纳分别报告。原费用/目标/N7候选完全不变。

## 本片交付与零活动范围

本片只有THEORY、scope、SSA操作计划、来源pin和静态结构核对。允许的作者活动是读取已保存文本、创建新文件、hash和JSON结构计数；没有调用候选、量化函数、参考函数、数值oracle、HIA、模型、目标或Git。
