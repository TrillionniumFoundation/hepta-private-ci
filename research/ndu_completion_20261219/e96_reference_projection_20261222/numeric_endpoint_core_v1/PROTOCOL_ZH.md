# Robust 96 字值候选的端点核心接线

本包仅源码；未导入、执行、编译、运行模型或形成候选。五个模块沿用已执行 mixed96 的两参数角色、物理评价、恢复和完整父端记录，改变候选来源 schema 与 Armijo 预测字段。后继仍须冻结真实字值阶段的完整来源准入、搜索与缓存集合、最终装配和实际请求；本包不能独立启动科学。

## 1. 同一实际位移

候选必须为 `hepta.e96.robust-vertex.word-slot.v1`，`qualified=true`。两个参数依序为 image_refiner.2.bias 的 64 字和 image_refiner.0.bias 的 32 字；加载后的原始两组字值和全部 21 个 role 仍逐字绑定同一 STEP600。其他 19 个 role 不变。旧 `E96BiasEdit` 的逐 copy 事件、部分失败 poison、仅允许恢复 baseline、两成员 NPZ 与父端角色序列原实现保持。

形成阶段使用原 r=1/16、t=2^-k（k=0..7）、一次 RN-even 与至多一次内向 nextafter；端点只消费保存的字值。独立形成核验已要求实际 s 的全部 2048 个原行：1536 个 hard 上界非正、512 个 root 下界严格正。它们是冻结光滑参考的验证条件，不能代替整数 q+ 的真实指标，也不证明八步必成功。

## 2. 完整 96 维 Armijo

子端只读新字段 `root_reference_prediction`，即同一实际 s 的精确 p=g·s，要求 p>0；独立以 p/4 比对 `armijo_reference_threshold`。父端重复同一读取、除法与位长门，并除去实际 elapsed_ns 后逐字段比较算术费用。旧 `e96_pair_slot.Work` 与 Book.read 默认 raw_input=False 的真实帽为 32768；新 p 的已证明界小于 22000 位，因此不提高帽。

不再读取旧 mixed96 的 `full_reference_products[0]` 或 `full_reference_root_prediction`；不能将新方向伪装成旧严格方向加 sparse z 的四个聚合内积。子端另核 summary 的 512 IDs 等于新 slot IDs，且 slot 声明完整实际位移行检查。

## 3. 五个物理门和失败

原 root CE 严格增、quality 均值非减、pixel 均值非增、路径 MAC 均值非增及 p/4 Armijo 原样保留。cheap 三门任一 false 时，CE 与 Armijo 均为 not_evaluated/null；全 cheap true 才消费原区间 CE。综合状态不把未评估项当 false，也不把异常当科学拒绝。后继固定 epsilon=1/512 的真实 robust 诊断单独保存，不追改本次五门或选择规则。

`MODEL_ROLES.json` 仍在成功计数门之前保存；每个已尝试 copy 及 cleanup 首错保留。原 10 witness、同一次初始模型/输入、全部叶 MAC、无新 reverse/optimizer 的含义不变。实际 H 非零或未知不可能由保存 JSON 的局部成功覆盖。

## 4. 后继边界

模型入口和父端须消费同一个独立字值阶段的完整实际 H/manifest/result/form/verify 来源，而非只信 slot 布尔。搜索必须保留 word_reference_rejected 与 word_reference_bounds_unresolved，不能要求旧 24 mixed slots 全 true。没有物理启动的 seed 不产生 baseline origin；相关动态集合、费用与原 first-feasible 搜索在后继源码闭合。本包不声称这些调用点已经修改。
