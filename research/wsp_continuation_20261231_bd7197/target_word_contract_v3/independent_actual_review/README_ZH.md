# 目标字 lowering：v3 一次离线实际结果与保存产物审查

本次固定 85 病例全部通过，Root 的原始外层工具终态为 exit 0。它验证的是 Python 离线 lowering、固定原容器与 typed-head 绑定、字域及模拟清理流程。SDK、SQL、原生 HIA、模型前向、梯度与 RNG 调用均为 0；不构成真实 587 调用事务或生产采用资格。

## 实际结果

- lowering：53 次尝试，7 次返回，46 次预期拒绝。
- 原 FixedPlan：9 次构造尝试，3 次返回，6 次预期拒绝。布尔值与整数的严格 lowerer 检查另覆盖原 tuple 相等行为。
- 7 个辅助 F32 字域病例明确保留负零 80000000，拒绝非有限词。
- 两个原 9,988 B 容器只在主机内存克隆中测试；共 3,072 次 u32 写入，包括恢复；两次完整容器恢复，其中一次有注入异常。
- 19 个模拟流程病例：18 次模拟 stage、11 次模拟 restore、8 次模拟 postcommit。全部进入 finally。numeric pass 与 numeric fail 都恢复；数值事实没有正向接受权。
- returned rejection、非字典返回、未知 status、畸形 rejection 均保持 UNKNOWN，不据此推断真实 native 调用数为零，也不猜测逆向操作。

## 计数与身份

原负向事务的 stage 与 AlwaysRestore 都只使 epoch 加一，generation 不变；最后两次 epoch 余量和 signed generation 最大值被分别覆盖。正向采用的 generation 增量不在本次权限内。

原 ARTIFACT_MANIFEST 只列 CASE_RESULTS 和 RESULT，并未列 INTENT、自身或 TERMINAL。审查逐字核对了全部五个 actual 文件及 Root 的 source review、admission、外层观察；原清单保持原字，新完整打包清单单独增加。v1 的 82 病例与 v2 的 85 病例都未执行；v2 Root 解释器 symlink 预检失败是 metadata，不是组件失败。v3 保留名义 Python argv，只把内容散列定位到原 regular python3.12，没有放宽 O_NOFOLLOW。

## 时间与证据范围

RESULT 给出的 wall 0.6625510949961608 s、CPU 0.57994 s，以及 TERMINAL 前缀 wall 0.6634606520019588 s、CPU 0.58085 s 相互重叠，不相加。外层 tool wait 时长不是完整进程 wall；精确全过程 wall 未独立测量。外部 exit 0 是单独保存的权威结束观察。

本次 saved-only 审计独立重读 43 个冻结源/输入与 41 个所选 runtime key，核对 85 条原记录和计数；未重跑 suite、未解码 adapter、未导入原模块。审查者是组件源码作者，执行由 Root 完成；这里的独立性指对保存执行结果的再次读取，不冒充独立设计作者。

公开树保留聚合、逐病例 ID/状态、原 RESULT/TERMINAL/INTENT、清单与明确删去临时 session handle 的外层投影。原私有病例详情、完整 typed-head/capability 与 adapter 原字只在私有包。所有 source-only 及实际结果都不签发未来 controller 或生产采用权限。
