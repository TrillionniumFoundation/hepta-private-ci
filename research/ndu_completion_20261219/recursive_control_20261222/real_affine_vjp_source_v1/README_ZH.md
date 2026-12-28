# 实际 projector / cell head 的仿射 VJP 源码

本目录保存审过的 c609 源码候选及 Root 审阅。它直接读取现有 ModalityProjectorV1 和 CellHeadV1 的参数布局，在同一个已完成私有 graph 的工作量账户内计算连续仿射扩展的 VJP。

## 已实现的源代码范围

Q24 原生截断的残差在参数基点冻结，使扩展在该点与实际前向值一致。输出 seed 为 Q32 区间，乘 Q24 系数后保留精确 Q56 i128 结果；包含输入、权重、偏置的反传，以及符号正确的向外 Q32 转换。接口保留实际输入/参数版本和失败前缀，没有新模型权重写入。

新增9项回归源码，包含8个独立精确有限差分坐标与真实两块组合路径。它们尚未编译或执行；fixture 的 IdentityEncoder 不代表学习得到的 encoder。

## 文件

- `SOURCE_BUNDLE.json`：完整42成员原稿，含8个候选文件、准确父文件、两块真实原生前向、测试和门槛。
- `ROOT_REVIEW.json`：完整源码审阅与27项独立拼接核对。
- `PROOF_ZH.md`：连续扩展、精确单位与边界证明。
- `BACKEND_SOURCE_AUDIT_ZH.md`：实际模型路径和剩余连接。

下一步是与已核对的 NDU 后继组合，在成功52文件候选的最终格式化源码上运行普通资格链。完整 learned encoder、联合世界 law、终端评价的参数 Jacobian 和真实有限更新收益仍需接通。
