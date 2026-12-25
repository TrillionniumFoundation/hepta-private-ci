# 有限联合生成图：区间后向递推实际结果

固定源码84bbc56be2219bcb87d5bb4808da717672e57f3a，15件源完整回读并绑定正常ref后，唯一H运行1a2a5262cce-d253-16784实际exit0，双流EOF、完整持久确认。12个图案例及4个bridge负例按预定顺序完成；所有预先声明的比较均满足。完整原始36件、1,027,465B均收入FULL_ALGEBRA.tar.xz，各成员逐字核对；没有重跑求解器、模型或原Rust测试。

## 关键结果

| 预先固定的情形 | 完整有限图根值与动作 | 原冻结续值给出的选择 |
|---|---|---|
| 原Adaptive | V*=1/4；排除Text；Emit/Audio/Image/Video四项重叠，按原协议保留unresolved | Text，冻结值3/4 |
| Clean | V*=1/4；唯一合法Emit | Emit |
| Committed[Text] | 根值1/4-log(cosh(1/2))；唯一合法Text | Text，但冻结值3/4过高 |
| Refine每次额外扣1/16 | V*=1/4，Emit严格优于其余；分离下界1/16 | Text |
| 确定性后续增益 | V*=1，Text严格优于其余；分离下界3/4 | 全零续值选Emit |
| tiny正差 | Text的数学净优势严格正且低于1e-12 | 数学固定字值备份同样选Text；原Native容差行为尚未实际执行 |

原Adaptive的四项重叠没有被改写成唯一最优动作；当前协议连精确点平局也不分配动作。表中结论是固定完整合成图的数学值和动作区间，不是实际大模型输出或一般递归NDU的收益证明。

缺合法动作、未知后继、rank不降、后继预算不符、结构预算不足五个坏图均按声明拒绝。eta=64超出固定区间算子域，按声明记为operator_unresolved，而非模型不可行。四个bridge负例（缺条目、eta字值错误、重算digest后非零终值、target digest错误）全部拒绝。

## F64 continuation与原生接口

导出每个状态的F64位串、RN-even舍入格和误差上界，重新计算这些固定字值的数学Bellman残差。Adaptive、Clean、fee和gain的最大continuation误差与数学残差均为0；Committed和tiny的完整非零有理上界保留在SUMMARY及原结果。

source-derived packet并未调用实际Native构造器。native_constructor_readback、model readback、F64算子数值误差、收费前动作准入和真实backend仍未完成，相关字段保持false或null。原Native V3 finalized源及既有测试均未改动或重跑。

## 实际费用范围

Budget计时起点至最终RESULT写入前的CPU为35,743,465ns，wall为68,620,778ns；进程peak RSS为21,912KiB。预留backup原子访问645次、interval tick15,658次，包含已开始但按预定算子域拒绝的工作；不能冒称全H进程或实际推理延迟。

19次exp区间调用、9次log区间调用、864个exp非常数项与2,432个log级数项按实际记录保留。离线区间成本与Native 3N结构预算、模型MAC、GPU费用分别计量。字节打包的CPU/wall另存PACKAGING.json，不加到模型成本。

MANIFEST.json描述原字节打包产物；README与ACTUAL_PACKAGING为后加的发布说明和实际打包终态。全部科学原件的完整身份见RAW_MANIFEST.json，完整数据见归档。
