# 普通 ObjectiveStart 的原材料交接集成

目标基线：`76c27c9f4eaaef35b37c26a02ce45646fe375446`。来源：`0cc431a7592f3a6c322dce02d26cbe3b7a8ff785`。
本段只移植经过认证和持久化的 objective 材料交接；不带入来源分支的 model pin、head solver、HCSN session 或其他改动。

## 解决的实际问题

原普通 ObjectiveStart 已完成来源认证、目标编译和 RunStart 持久记录，但传给 canonical invocation provider 的只有 Agentd identity 与记录。摘要不能还原原始 envelope、profile 和 context，provider 因而缺少正确组成现有 owner 请求所需的材料。

本次在原 ObjectiveRuntime 内构造 `AgentdCanonicalObjectiveMaterialV1`，借用该次执行已经选定和核验的材料；构造函数只向原父模块开放。现有状态入口核对它与原 durable record 的一致性，传入 provider，然后检查 provider 返回的三个 objective 输入与原材料完全相等，再调用既有 runner。材料本身不创建执行、模型或采用权限。

## 移植范围与保持的边界

- 8 个文件逐字节取自固定来源；`lib.rs` 只增加 objective material 的导出，不带入另外两个 model-pin 导出。逐文件 SHA-256 和来源 blob 见 [PORT_IDENTITY.json](PORT_IDENTITY.json)。
- 保留原 AuthBus/currentness 检查、持久化与回读顺序、production host 门和半配置拒绝。provider 缺省仍为 None；此补丁不会自动安装一个能够完成任务的 provider。
- `require_record` 绑定完整 record、snapshot、admission、profile、已编译目标语义及非零 publication 身份；`require_inputs` 检查 provider 没有替换 envelope/profile/context。
- 精确重试仍沿原 RunStart 日志回读。publication disposition 可变为 IdempotentReplay，当前检查时间可更新；目标内容和原持久记录不可替换。
- provider 可以在重试时再次被调用；持久化幂等性属于原 RunStart publication。后续宿主装配需要遵守其原 owner 的幂等/重放合同，借用材料包装本身不提供 provider 恰好执行一次或七 owner 独立冷恢复。
- 不修改 wire 协议、Cargo manifests、Cargo.lock、默认配置或已有 authority/learning/adoption owner。

这是明确的 Rust 源码接口变更：公开 trait `AgentdIntelligenceInvocationProviderV1::build` 新增第三个借用材料参数。当前固定仓库中没有既有 trait 实现需要迁移；新集成测试提供两个实现。仓库外或其他分支的实现必须更新签名并使用原材料。它不是序列化协议变更，也不应把“仓库内无旧实现”写成对仓库外 ABI 的保证。

## 行为验证对象

新增测试使用真实签名控制请求、控制 socket、RunStart 日志与原 Agentd 入口，覆盖：

1. 成功交接的材料与实际 publication 一致；provider 未就绪时精确重试仍未就绪，原日志不重复写入；撤销来源或错误请求在 provider 前拒绝。
2. runner-only、provider-only 和缺生产 host 的配置保持原拒绝结果。
3. provider 分别替换 envelope/profile/context 时，在进入原 runner 之前拒绝；测试不制造准备成功或 authority 文件。

这些测试不模拟任务质量，也不把未就绪 provider 计为任务执行。测试中的 observer 是用于检查边界的实现，不是生产 learner 或默认部署。

## 当前验证状态

代码已落地，独立源码审阅已完成，未发现此次最小移植的实现阻断问题；详见 [REVIEW.md](REVIEW.md)。9 个文件的当前字节身份与 manifest 一致，新增文件的基线对象明确为 null。ROG 原 workspace 验证正在进行。正式结果、命令、实际通过数量、源码与原锁身份将在取得执行回执后补入；不使用来源分支历史通过数作为本轮结果。
