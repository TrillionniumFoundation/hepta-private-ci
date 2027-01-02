# 手机 HCSN 特征和监督数据入口

本轮交付 HOST 数据入口与现有编辑器的输入编译器。没有修改手机 APK、后端、权重或状态，没有运行拟合，没有宣称训练成 foundation model。

## 已实现的接口

`phone_training_contract.py` 明确区分原 4092 参数模型与 leased316；逐列 schema 见 `FEATURE_SCHEMA.json`。

| 字段 | 原 4092 参数模型 | leased316 手机模型 |
| --- | --- | --- |
| 输入 | 32 个 F32，[0,1] | neutral32 候选，[0,1]，以 F64 传入 |
| 输入 0 | intent_known | 候选必须是精确正零；非零属于独立效果收据 |
| 输入 31 | 常数 1 | 常数 1 |
| 状态 | 64 个 F32 | 316 个 F64，并绑定 owner、cursor、runtime/model 身份 |
| 输出头 | 28 × 33 | 28 × 71 |

原 binary 未发布单独的输入/状态 ABI 字符串，`hepta.host.hcsn-rzr1.*` 是本次 HOST 封装名。其余 neutral32、leased316、phone-effect-support ABI 来自实际源码。上游 `explicit-numeric32-box-v1` 的 [-1,1] 输入不能仅凭同为 32 维冒充手机 neutral32。

`adapt_legacy_notally_candidate()` 复现现有 Java Notes 映射：只接受意图前缀 `[1,1,0,0]`，复制 1–31 列，第 0 列改成正零，并明确记录丢弃 intent_known。它不转换状态、权重、语言指令或行为权限。

## 编辑前的证据要求

`admit_episode(raw)` 先检查外部独立审计固定的 extract SHA，再验证输入 ABI、实际 input32/features71、原始状态 hash、observation/graph 身份、实际动作、独立效果 commit 和 candidate key 的对应关系。它不重做旧 extractor 的归档/JNI 审计，也不把 SHA 当作硬件执行证明。

默认只承认历史 027 B1 extract `11122f4b8d24ad8348dbae1c72a62163c55a3a9a72057b2f5923b930808eb0d6`。`SourceAuthority` 只能由可信集成代码提供，不能从编辑请求反序列化。增加新 digest 前，必须完成那次真实捕获与独立效果提取的审计。合成测试使用单独标记的 authority，不能通过默认入口。

`compile_readout_request(training, heldout, ...)` 输出现有 checked_scalar_edit/propose_edit 接受的请求字节与单独的证据 certificate，不另写数学求解器。它要求：

- 训练和 held-out 的 episode、workflow、model run 及源捕获均独立，禁止给同一捕获换名字复用。
- label 从实际效果重建：click 对应 21，type 对应 22。未知、未执行或没有 numeric commit 的 Back/终止提案保留 None，不能补成 0 或正例。
- held-out 的 expected head 必须来自实际效果，调用者不能自填；只允许指定比较集合、最低分、margin 和保护策略。
- 显式 protection mask 与实际存储 F32 更新预算；随后仍由原编辑器检查拟合、保护、held-out 行为和存储误差。
- 所有样本属于同一 stem/head，禁止跨 ABI、跨状态或跨模型自动混合。

真实 B1 兼容检查通过：1 个独立 episode、12 个候选、4 个正监督坐标、332 个未知坐标。没有 held-out，完整编辑请求因此被拒绝。没有补标签、拟合或写权重。记录只有 owner 绑定的状态 hash，没有完整 316 个 recurrent state 数值；这个入口适用于已验证 readout 数据，不授权完整 stem/recurrent model 训练。

11 项 HOST 测试通过，覆盖正确映射、异构 ABI 拒绝、负零/假 receipt、F32 数值、错误动作/状态 join、未知坐标、缺失状态身份、整数溢出、重复 JSON key、合成数据默认拒绝、伪 held-out、跨模型、缺保护/预算和调用者伪造 expected head。测试不算真实手机 episode。`ACTUAL_B1_CONTRACT_RESULT.json` 记录最终代码/test SHA 和真实旧数据只读结果。

## 通用任务理解仍需的实物

现有 HcsnIntent 是有限语法，32 维 controller 已将自然语言和 AX 文本压缩为布尔/数值属性。增加矩阵尺寸或改 NPU 无法恢复编码时丢失的含义。下一步需要来源绑定的真实 task instruction、完整 AX/角色字段、原始 HIA request、模型输入、完整状态、实际动作及独立效果，再接已有 HCSN stem/shared encoder。新的语言/UI 编码器、tokenizer、训练 checkpoint 和跨 app 留出验证必须有实物；随机初始化加几行 head 编辑不具备这一能力。

Rust cell/neuron 已有 model generation、encoder/source hash 和 lease 绑定的共享特征系统；缺的是它与 Android 手机观察/任务编码的实际桥接和真实数据训练结果。034 的 HIA 原始请求选择/owner 修复也不等于语言理解模型。

316 grouped HTP 集成必须保留新的明确 runtime profile、stem/head bundle、state/model 身份、原 TaskScope、已准入 event ID、两种原始时钟/截止时间、receipt sink 和 owner cleanup。组合 JNI 只有一个共享 process/ADSP_LIBRARY_PATH lease owner，不能在旧 owner 旁叠加另一个独立库；GPU 的 64-state/4092 权重不能改名交换。

## NPU 验证与下一步

现有 compare_instrumented_runs.py 足够输出单份 `hepta.six-group.actual-pair.v1`。完整验收需要 passed=true、full_suite_passed=true、每路 1344 events；smoke passed 不等于全量完成。未写重复比较器。

实际 QNN2.37 headers 有 MatMul、FullyConnected、UPDATEABLE_STATIC 和 tensorUpdateGraphTensors。更新 data/quantization 后需要再次 QnnGraph_finalize 才生效，backend 可能只支持部分类型。可在获准的 edit epoch 边界更新/finalize，不能宣称每 step 零成本更新。APP_WRITE 权重输入仍需真机验证相应 HTP op 支持。

现有 fixed dense 为 64×32、64×64、28×71。内置 FP16/量化算子与当前 scalar FP32 顺序累加的精度合同不同，不能继承其 bit-exact 资格。下一步需要实际 op validation、graph finalize、输出误差、owner/cleanup、执行 profile；HTP 成功或 HMX 配置常量不证明 HMX 使用。本轮遵照主线程指令暂停新 tester，保持现有 numeric qualification 路线。

## 固定源码

手机审阅固定于 [d65ef9d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d65ef9d81a9192918d97a0eed21817002532c529/tools/hcsn/mobile_razr_20261227)：core/ABI.md、candidates/027 的 GeneralAppHcsnNoteProposal.java、leased_state_hia316、grouped_htp/production、phone_readout_editor 及 B1 extractor/inputs。HCSN upstream/cell/shared encoder 审阅固定于 `19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0`。

SDK 为 `/home/qq/hepta-razr-daf91a-20261231/release022/hexagon-toolchain-r1/official-subset/qairt/2.37.0.250724/include/QNN`。QnnTensor.h SHA `44cb3bbba83ca522b3c2b02be725b0ad8d9d4973f08ed8a0972fef7abd05b254`，QnnOpDef.h SHA `71769d84c090b92713342fcb4edaa2b4175739b9b46bd9b7e32568ad1df00fd1`。
