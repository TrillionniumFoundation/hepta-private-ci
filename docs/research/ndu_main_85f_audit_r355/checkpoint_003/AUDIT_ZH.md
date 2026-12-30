# 固定 85f 生产链审计检查点 003

本件继承检查点 001 的完整 29,670 文件身份清单及检查点 002；固定 main `85f378d4738b655294ff3b31647a2817ba87232c`、tree `eee74624a5298d89daeb1000a3ded54535275ee8`。不追随并发 main 漂移，不将历史 647 等路径盘点转成全文语义审计。

新增 20 件完整源码阅读，含内嵌测试正文但未执行测试。当前 73 件新全文 + 385 件精确路径/blob 继承 = 458 个唯一文件；29,212 个文件仍仅身份或未读。既定 hepta/src implementation-candidate 分类为 917 件，当前覆盖 248 件，尚余 669 件。这是路径分类和阅读状态，不是生产资格。

## 可复用的真实接口

1. `planner_context.rs` 真的把已验证 context read 与 abstain 送入 NDU，但效用是已验证记录数量，资源是传递字节；不能把该目标替代媒体质量或未来条件效用。
2. `planner_weight.rs` 已有完整两候选接合：明确实验度量、基线与候选绝对质量区间、单位/聚合/归一化、推理/dispatch/一次性摊销费用、绝对资源预算。缺观察保持 Unpriced；场景假设与 calibrated provenance 分开。结果仍是 advisory，两个全局非劣/最优字段均 false，不激活模型。
3. `pinned_projection_v1.rs` 已提供真实完整 Q24 密集投影，最多 1024→512，包括 768→512 的接口范围；固定完整矩阵/bias、checked i128 和 ties-to-even，拒绝截断/饱和。无需再发明这一适配器，但它不加载或执行 encoder，不认证输入来源或授予 dispatch。
4. `stem_feature_binding.rs`、`shared_feature_snapshot.rs`、`shared_feature_v2.rs` 提供同一冻结特征缓冲的共享、逐次 scope/epoch/generation/head 绑定与独立最终使用检查。V2 缓存保留过期 Arc 读者费用和撤销水印；它的资源口径仍不是整个模型的物理费用。
5. `sequence_feature_v3.rs` 为研究用的有序 token/patch/time Q24 证据。四模态枚举、时间坐标与 mask 验证不等于四个物理 encoder 已执行。它没有 V2 的永久撤销水印或退休读者物理内存计量，文档要求外部 admission；不得无条件替换生产 V2 owner。

## 接入的真实剩余义务

必须沿实际 inference-control 选择模型与完整 source 输入，在一次真实 encoder 后绑定权重/预处理/输入/特征身份，再经现有投影、Cell dispatch、独立 witness 和实际结果进入被注册的效用/费用观察端口。已读模块足以避免重复创建数据结构，但尚不能凭它们声称真实四模态输出与 NDU/权重训练的端到端生产闭合。当前 materialized Rust 搜索只发现 weight evidence/context/cost trait 的测试实现，不能据不完整搜索声称全仓不存在生产实现；下一批继续读宿主和调用者。

## 具体接口硬化观察

Root 已接手 evaluator 的 clone/sort 前 count admission 修复，本文不改源。另记录三个独立检查点，尚未证明是实际远程暴露故障：`collect_authenticated_snapshot` 在下游 owner-count cap 前分配并验签；文件 publication 的 `read_optional` 先 `fs::read` 后 record/payload cap；`verify_neuron_feature_receipt_view_v1` 在输出长度验证前 clone 两个向量。最小修复方向分别为入口借用计数、受界限固定文件读、先借用校验；不能将它们与科学数值规则或权限扩大混合。

所有内容是只读源审及文本身份处理。H process / 模型 / solver / 测试 / 编译 / 普通 ref 写入均为 0。既有失败、未判定及 R354 私有实际证据范围不变。
