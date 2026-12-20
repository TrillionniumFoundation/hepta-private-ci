# Batch22 窄回归需求

这是待 ROOT 在隔离完整 checkout、当前 preimage 上执行的普通功能计划；未运行测试、漏洞复现、科研或远端请求。正式命令使用 just test、just fmt；未来若改依赖须同步 just bazel-lock-update 与 MODULE.bazel.lock。本批设计不需要依赖变化。

## A. F22-01 驱动取消

固定 driver.rs Git 690d684dc5151c0250ece07fb1fdeda4c692ef6b，driver_tests.rs Git fd8953e77bd0b46ebf12ca6762771e5273cc97b4。

覆盖五个写入点各自的成功、返回 Err 和取消生命周期。测试 writer 在部分 write_all 或 flush 阶段主动 Pending；调用方正常取消本地 future 后，后续发送与 finish 必须拒绝。保留预发送 raw/receipt/token 证据，不断言“没有外部发送”，不补发。成功路径保持 app 五条/MCP 四条和四个样本 token；Ready BrokenPipe 保留原错误与失败。窄参数化矩阵须确保全部五处状态代码实际受测，不能只测一个 helper。

## B. 同一数值模型的训练与评估消费者

延伸已有 tabular_reload 数值链，保持原 independent selector、producer、trust、manifest、dataset/objective、generation 与撤销约束。同一 fitted payload 经冷进程 loader 对固定 heldout 输入产生预测，再交给已有 evaluator，明确预测源 payload identity。对照不同合法参数的预测差异，不能只断言 digest 改变或状态变成 Trained。

Lane E 当前拟合调用与手填 OPE 概率不相连；新增测试只补预测产生边，保留独立 holdout、资格门、原控制组。estimator 适用条件须另审，不能由接线完成自动声称质量提升或 NDU 全局最优。

## C. owner 当前视图

1. 保留 owner service 的恢复 fence、head change、expiry、signer revoke 拒绝；历史 ACK 只作重放证据。
2. 对独立 reader 先明确阶段可见性契约，再比较 RegistryDurable / WitnessDurable / Acknowledged 持久阶段下的 current head、witness 和 view。当前生产代码接受 >=RegistryDurable，不能未经设计复制 service 的 recovery_required 为已有保证。
3. 独立 floor 必须来自已有保留状态，不能从待验证 bundle 自行派生。使用更高 floor 时拒绝回退；completed publication 后 reader 共存不覆盖 pending publication。
4. final use 前再取 fresh view，保留撤销/expiry 判断；point-in-time view 不授予跨后续 effect 的锁或永久资格。

B/C 是集成与契约回归需求，不将尚未确认的 visibility 差异记成新生产缺陷。真实 encoder、全模态输入、递归 NDU 训练需另建科学合同；本批测试源码不能替代。
