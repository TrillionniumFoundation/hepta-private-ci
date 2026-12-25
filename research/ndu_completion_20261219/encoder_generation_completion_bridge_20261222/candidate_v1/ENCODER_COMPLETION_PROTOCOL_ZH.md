# Shared Encoder → 实际 worker → 已验证完成：最小类型化接点

## 固定父版本与本轮状态

父分支为 research/ndu-completion-control-20261219-ec2b，本轮观察并固定 commit `f0705be44b3a02065a56d3e982fc0e02e8dbbb50`。复用既有 `GenerationWorkerSessionV1::execute`、`GenerationOutputValidatorV1`、`SharedEncoderOwnerV1` 与 `SharedFeatureBatchV1`。没有复制 owner、生成控制算法、媒体验证器或 decoder。

本包只是不可变源码候选和真实目标 crate 的测试源。作者未运行 Cargo、测试、H、模型、AST，也没有写宿主、main、FinalNativeV3 或移动 ref。旧 worker v9 的六个 framework 通过、Cargo 101 和四个关闭错误原样保留。后继执行仍依赖 Root 对缓存/旧目录关闭问题的实际处置，不能因为这份代码可独立审查就宣称 v10 ready。

## 一个明确而受限的接口

新增 `GenerationEncoderBindingV1::from_shared_encoder(batch, cell_id)`。batch 的字段是既有 neuron 模块私有字段，只能从其已验证 owner 路径取得；构造器核 cell 是 batch 的实际接收者。绑定记录 encoder request、cell、encoder identity/generation、input digest、feature digest，并用固定域、两个有长度的 ID、generation 和三个固定 32 字节 digest 构成 observation 身份。最大逻辑哈希输入 417 B；没有复制 feature 向量。

新增 `GenerationWorkerSessionV1::execute_with_shared_encoder` 接收该类型，而不是一组自由填写的 encoder 字段。其唯二新执行门为：

1. 当前 decision.before.observation_digest 必须等于上述完整 observation 身份。
2. 原授权 WorkerRequest.payload_digest 必须等于该 batch 的 input_digest。

满足后原封调用 `self.execute(...)`；它继续核 decision、已加载 model/worker generation、原 grant/request/lease、防重复、原 modeled charge、实际终态、真实输出 validator 和 task/validator/output 三重绑定。输入不相等直接返回类型化错误，不改 request，不换 payload，不降级调用。

这是“同一个 canonical Q24 输入”profile。Shared Encoder 的 input digest 有固定 canonical Q24 编码域。若现有音频、文本、图像或视频 driver 使用其他输入编码，必须保留不支持的实际接入缺口；不能把其原媒体摘要硬塞进该 input_digest，也不能仅通过一份 caller 映射声明为同一内容。本包不新增这种转换器或权重/runtime。

调用形状为：

```rust
let binding = GenerationEncoderBindingV1::from_shared_encoder(&batch, &cell_id)?;
config.initial_observation_digest = binding.observation_digest();
let mut session = GenerationWorkerSessionV1::new(&worker, model_id, config, model)?;
let decision = session.plan()?;
let receipt = session.execute_with_shared_encoder(
    &mut worker, now_ms, decision, authorized_same_input_request, binding, &mut validator,
)?;
```

若是 refinement，任务验证器必须在真实检查之后返回下一实际可见状态的完整 observation 身份；随后新的 binding 必须与该状态匹配。新代码不替它选择后继，不证明任何 learned state classifier，也不自动将 request/cell ID 当作部署策略可用的观测特征。ID 在此仅用于 provenance 与隔离，不能据此进行任务 ID 查表或未观察标签分组。

## 返回类型与重复语义

`GenerationEncoderStepReceiptV1` 的字段和构造路径私有；公开访问只有不可变借用。它只在原 execute/validator 成功返回后构造，保留：

- encoder 绑定；
- 完整原 `GenerationWorkerStepReceiptV1`，包括真实 request/reservation/worker generation、model/input/output identity、terminal、tokens/memory、decision/after/phase；
- 原 owner 的 completion：refinement 为 None；经实际验证并 sealed 的 emission 为 Some。

类型没有公开构造器或 Clone。多次借用同一 receipt、读取原 session.completion() 都只是重复观察事实，不触发新的工作，也不代表独占外部 effect capability。第二次真正 execute 仍由原 owner 的 Sealed 或 used_requests 门拒绝；没有新增第二个去重账本，没有声称跨进程重启 exactly-once。

任务 validator 拒绝、task/output 替换或未知终态返回原 `GenerationWorkerErrorV1` 的包裹形式，其原实际回执/错误信息和已扣 modeled charge 保留。新绑定门在原 begin 之前，因此 cell/state/input 错配不增加一次 dispatch 或 charge。取消仍按原逻辑：begin 后 worker 返回 Cancelled，driver 未调用但 modeled charge 已发生；deadline 在原 validate_run_request 拒绝时未 begin。该差别不能统一成“所有拒绝零费用”。

## 已有边界继续存在

Shared Encoder owner 核来源字段与向量摘要，但它的 concrete driver 仍是已有可信执行端口；本包不是对神经计算真实性的独立证明。原 GenerationOutputValidatorV1 也仍是已固定 host 任务验证端口，不因新绑定而获得另一种认证。

输入 encoder 的实际成本发生在本方法之前，必须由原调用者保留其预算和观测记录；本模块未认证它为零，也未把它计入新的 modeled charge。新增 hash/ID 复制的主机工作不冒称完整物理 MAC 计量。原 worker grant、tokens、RAM、unknown poison 和 unload 语义均未修改。

有限模型 state_index 和完整策略 law 仍来自已准入控制模型。本包只封一条实际 step 的 provenance，不能补足反事实支持、全目录概率、物理 q+、训练/外部域约束、LP dispatcher 或全模态 decoder 资格。

## 精确代码范围

生产分组：三个文件，186 行新增、0 删除。新增 177 行模块；原 generation wrapper 仅附加模块与三导出六行；model_worker 仅三条公开导出。旧 execute 正文逐字不变。

测试分组：两个文件，342 行新增、0 删除。新 339 行八例；原 integration test 仅三行子模块接线。无需改 Cargo.toml、Cargo.lock、BUILD.bazel、默认 features 或 Owner。实际 crate 是 `codex-hepta-infer-worker-host`，实际 target 是 `--test generation_execution`。

父 target 的 observed_path_tests.rs 有已知宏歧义，Root 已收独立一行宏修复。后续在此 target 真实编译时必须同时消费那份固定修复，不能把其未修状态当本包成功，也不能把它的四例变更混入新八例计数。TEST_PLAN 单列该前件。

## 八个有限回归及覆盖意义

1. 实际 fixture 后端写入整数输出 bytes，真实 fixture validator 读取并检查，绑定 receipt 后 sealed；再次 execute 不再调用 driver。
2. refinement 保持 completion=None；同 request 在下一 decision 被拒；新 request 才能完成第二步。
3. 缺失 cell 拒绝；即使 input/feature 相同，另一个已绑定 cell、encoder、encoder request 也不能替换当前完整 observation。
4. payload 与 lease 自洽但不是该 encoder input 时，新增门在实际 driver 调用前拒绝。
5. validator 明确拒绝保留实际执行和费用，并终止 owner。
6. task 或 output 摘要替换经过原 validator 绑定门拒绝。
7. Failed/Indeterminate 不变成 completion，不调用 validator，不允许随后重试。
8. cancelled 和 expired deadline 保留原不同扣费/终态语义。

这些是接口/生命周期回归：fixture 后端只执行有明确整数输入的有限标量计算，不能作为真实多模态模型、媒体解码或硬件证据。测试尚未运行；TEST_PLAN 的预期是待验收合同，不是 actual。

## 交付与证明义务

SOURCE_BINDINGS 与 PATCH_MAP 固定父文本、五个修改/新增文件、两个新路径在该固定父目录不存在的观察、以及旧宏修复前件。两份分组 patch 和完整新文件同时给出；三个既有文本 hunk 已纯文本零模糊正反重构。

Root 可先审这份窄接口，不必等整个媒体工程完成；但实际编译需等待有依据的 v10/cargo 后继，实际神经后端仍需证明它确实消费同 canonical 输入并保留完整任务、runtime、权重和费用来源。这里没有预填上述事实。
