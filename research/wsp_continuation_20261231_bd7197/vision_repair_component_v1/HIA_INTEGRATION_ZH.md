# 目标字 patch IR 与 HIA：仅源级接入建议

本包的 PATCH_IR.schema.json 是独立接口建议，未接入任何 HIA 服务。本文不触碰 fullnorm582 正在使用的 retained store，也不授权新的 lease 或 native 调用。

## 两阶段边界

先由隔离 builder 把有限操作编译成确定目标 word；随后把目标 word、父 word 和固定写集交给原 HIA 事务路径。不要把独立组件的内存 roundtrip 当作 HIA 资格。

目标记录应至少包含父容器身份、解码布局身份、模型/因子语义身份、程序及 builder 源 hash、word offset、旧 word、目标 word、声明写集与候选完整 hash。word offset 是解码数组的偏移；不能当作 NPZ 等容器的字节偏移。

## 直接目标字，不隐式变成 delta

本实验的 2^25→1 反例要求安装器逐 word 验证目标。若现有接口只接受加性差分，应显式增加“实际应用后目标 word 相等”的门；不能因为 builder 输出目标合法，就把加性安装的舍入误差忽略。

浮点算术操作的资格应与字节置换分列。一个组件通过固定小病例，不能扩大为任意后端、NaN payload、subnormal、布局、并发或别名的普遍保证。

## 保留原 HIA / Pocket 责任

后续若 Root 单独批准接入，应使用新任务、真实 service 身份和新 lease；不得重用已释放/UNKNOWN 的状态。固定父锚、页界、SQL/CAS、配额、租约释放和原字恢复仍使用原合格路径，实际每次调用独立计账。

Pocket 还必须先证明所需有效编辑落在固定 B、行范围、秩以及每层/全局母锚预算交集中，并按原 nested forward 消费。结构诊断没有权限改变 profile、放宽预算或替换 consumer。

“诊断相容”是计划生成器的证据状态；“目标字已写对”是执行状态；“任务质量更好”是统计/语义状态。三者分别记录。负对照返回未识别时，不得生成自动采用许可。

本次所有 HIA 接入、真实模型消费、生产采用字段均为 false。
