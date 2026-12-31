# 外部 MCP 提案采纳与后继请求：接口源码阶段

本阶段基于统一集成 `9dedc334592e912399b4a3fdaac8991230ba389f`，新增外部提案到原 publication/adoption owner 的接口，再将另一份原始请求绑定到实际新代 head。它是独立后继源码，不进入已冻结的 `3c3f6e5d33ebc24fe9e3347aceacf2fe3a135707` 外部捕获回归或 `3a173352f87f8c5bde268c4adddf4d8c456e1ac0` 组件作业。本阶段没有执行 Rust，执行资格待相应实际回归。

## 采纳关系

`ExternalMcpCellProposalV1::adopt_published` 要求完整 prepared update 与原 host 的 prepared update 相等；原发布 manifest 中的 dataset/source-use lineage 必须匹配该 opaque 提案。随后重新读取实际 Memory 源，由原 `PublishedCellHeadAdoptionOwnerV1` 完成两本地可写 owner 的采纳，沿用独立 artifact selection、successor definition/calibration 和原现行版本检查。这里不生成 publication、selection、来源许可或 mutation 权限。

返回的 `ExternalMcpAdoptedCellHeadV1` 保留原始 opaque Replay 和真实采纳回执。若采纳已完成而后续来源/当前版本检查失败，错误仍带原回执，避免把已发生的采纳错误地说成撤销。实际 artifact publication 的持久化与 bundle/state 的本地内存安装保持原有区别；本阶段没有增加双 owner 跨进程恢复、分布式事务或自动回滚。

## 后继原始请求

`ExternalMcpCellObservationV1::predict_adopted` 接受两个明确的真实 Memory owner 入口，分别复验新请求与训练来源。两份独立 Replay 必须指向同一 consumer/workspace/parameter scope；各自 owner 可以不同，但是否构成跨运营商可信系统仍需真实部署证据。

原请求从本次 observation 的 opaque Replay 原件重新读取，按既定逐字节 Q24 profile 构造完整 input，不从监督标签反推输入。实际 batch 与新代 head 的 request/input/generation/encoder 绑定交由原当前 head owner 核对。来源检查、有效期以及 artifact/bundle/state 当前关系在实际计算前后重新检查；没有对外部 Memory 或文件锁作超出原接口的承诺。

预测结果只提供新 head 的建议性读数。此接口消费的观察来自已经完成的外部调用，不是提前替代 teacher 的在线动作控制器；它不会自行执行 MCP、选择实际效果或支付 useful-work 奖励。一次 owner API 尝试的成本单独保留，历史 capture/parser/Encoder 成本不得再次计成新增工作。

## 后继实际回归范围

下一独立源码阶段将使用同源 App Server/CLI 和真实 ordinary MCP 两次原始请求，分别验证：真实发布/冷载与两个 owner 的新代安装；新请求读取实际新 head；错 scope/错 owner/旧代 batch 拒绝；训练来源或新请求来源分别撤回后停止读取；artifact withdrawal 后 current-use 拒绝；采纳历史不会重新安装旧代。原 Native MCP 失败用例保留，本阶段不以接口检查代替其修复或执行。

没有修改 Cargo/lock、Bazel data、任何沙箱或审批开关、原 Cell update 数值门、原 owner 的 mutation 逻辑。没有新 trait、可序列化能力或任意 driver 替身。所有新增生产模块少于 500 行；测试后仍需 scoped `just fix` 和最终 `just fmt`，之后不重复执行测试。
