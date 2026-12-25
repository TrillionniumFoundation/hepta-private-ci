# HAR 原始结果验证器独立静态审阅

日期：2026-12-18（America/New_York）。审阅对象是 `audit_common.py`、
`population_reference.py`、`verify_qualification.py`，并补充检查共享的
`record_checks.py`。没有修改冻结科学源码，没有运行验证器、Torch 或新科学面板。

**资格验证器静态就绪。** 完整训练主验证器不在本次结论之内。

203 点的角点、随机点、合法不应期切点、sigmoid 饱和点顺序，与冻结构造相同；
各 dtype 先做实际物理参数舍入，再求参考。新的标量参考没有导入原 analytic：
C、P0、有限和 mean/rate 和全部 4×4 Jacobian 的系数、符号、无效时长处理正确。
六项上限来自本次冻结参数盒，不能用于任意更短的不应期。

actual/reference 误差、冻结 abs/rel 缩放、通道域及 case 决定均重新计算。
域判据已直接采用冻结的 `T*rate <= 5.1+tolerance`，不通过倒数转换上界。
协议、manifest、模型、各源字节数和原始结果哈希均有绑定检查。
独立参数量算式得到 Flat 的 102174 和 Transformer 的 107142。

V1 没有保留 classifier logits、梯度或初始化张量；其有限性和共享初始化
只作收据一致性核查，不能由布尔标志独立重建张量。源码已明确这项限制。

## 科学门与记录完整性

负面的科学结果也可能拥有完整记录。验证器分别报告
`record_integrity_passed` 和 `scientific_gate_recomputed`。CLI 的零退出码只表示
记录完整性通过；训练资格仍须由冻结科学 summary 的 passed/complete 和身份
条件满足。不能把该退出码单独解释为科学资格通过。

未完成结果只接受预定 case 顺序的前缀，完成结果须有全部 case；异常与未观测
case 保留。审计器异常会记录失败检查，不会据此默认为成功。

## 已落实的审阅修复

`metric_record` 在转换前检查标签为非空、一维、原始整数且位于 0..5，避免
静默截断浮点标签或把负值解释成末类索引。稳定交叉熵、混淆矩阵方向、六类
宏 F1 和零分母处理正确。

`check_test` 新增交叉约束：只要存在完整测试指标，必须恰好记录一次测试启动，
并已完成完整训练/选模计划。此前仅限制启动次数上界，不能排除“已有测试
指标但 started=0”的自相矛盾收据。此修复只增强新验证器，没有改变科学训练。

阶段费用核查只验证非负、分离账目及 elapsed 包含关系，不能重新测量过去
耗时。CUDA baseline/peak allocated/peak reserved 的顺序，测试 labels、subject、
窗口索引和保存预测的算术均有独立检查。完整 seed 计数、模型选择和 ridge
系统仍需随其主验证器另审，本次不提前宣称覆盖。
