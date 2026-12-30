# 真实 Torch 结果接入 Runtime 质量门：只读可行性核对

**结论：已安装的 Linux Runtime 有真正的 Rust 线性头质量门及自动反向恢复，但现有 API 不能直接消费本轮真实 Torch 的 PRICE 结果。因此目前不能完成所要求的“真实分类结果 → 正式 Rust 质量门 → 自动 artifact restore”闭环。**

没有启动新的 Runtime、运行模型、重新拟合、调用质量门或重复 patch/restore，也没有更改 CI 源、生产指针或允许根。本目录记录一个真实接口缺口，不把外部 Python 的判断再调用 restore 记为既有 Rust gate 集成。

## 已核到的实际部署入口

复用了原工件链保存的完整 `tools/list` 字节，1,942,180 B，SHA `d601fb764781310b752f9dc4b931a9a4842306fffafe573589a220a6bc164731`。在 x230 用一个有界只读进程读取该固定文件、复核全 SHA 并抽取真实 schema；没有再启动服务。进程 `1a2c532c8e7-49c7-1d033` 已 succeeded / exit 0，输出完整、durable，stderr 为空。公开目录包含去除SSH目标、操作目录与launch nonce的 [EXECUTION.public.json](EXECUTION.public.json)，以及6,378 B的原schema输出。三个原始工具回执保留在仓库外，并由该文件记录完整长度与SHA；科学RESULT与已执行源字节保持不变。

这份目录对应先前实测的 Linux binary SHA `ac9ff7670a861deb3fe1f88c41df8f3bb0f391c43441c83477f618c8ea350664`，完整源 commit `2d6af0fc259986e2a048c1fc783b800fe987805f`。它没有继承尚在验证的 `0d1ca654` 完整 CI 或新增 FirstPassageMass guard 资格。

捕获目录确实列出 `weight_guarded_linear_patch`，另有 patch/restore、cohort、linear forward/ridge、Bellman 与固定 continuation/semantic 工具。这个既有普通 stdio 配置的捕获目录没有外部模型评估回执接入工具。

## 真正的 Rust 路径是什么

| 环节 | 实际源码/入口 | 当前行为 |
|---|---|---|
| 公开 MCP 方法 | `src/mcp/server.rs::weight_guarded_linear_patch` | 接收严格类型的请求，经过既有 effect owner admission |
| 请求与评分 | `src/mcp/weight_guard.rs::GuardedPatchParams / score / evaluate_with_roots` | 在 Rust 内部重新计算单 tensor F32 前向，再计算负 MSE 或 realized action value |
| 实际前向 | `src/mcp/weight_forward.rs::forward_with_roots` | 最多 64 行，计算 X × Wᵀ 加共享显式 bias；从完整 SHA 绑定的文件/工件捕获一个 tensor |
| 质量拒绝 | `weight_guard.rs` 的 `accepted` 判定 | gain 必须严格大于非负 minimum_gain，且所有约束满足 |
| 自动恢复 | `weight_artifact.rs::restore_with_state` | 拒绝后在 Rust 内调用，完整父 SHA 和重复线性预测都必须恢复相同 |
| durable 身份 | `weight_guard_journal.rs` | 绑定 canonical 请求、具名源码散列和状态根；显式处理中断与恢复失败 |

真实 schema 的顶层字段只有 `patch`、`inputs`、`bias`、`objective`、`minimum_gain`、`constraints`、`max_update_l2_norm`，并禁止未知字段。没有 `external_logits`、`metrics`、`evaluation_receipt` 或其 SHA；也没有用于直接接入先前评估工件的 `artifact_id` 参数。相同 exact patch 可以复用先前 candidate，但评分仍由它自己的单 tensor forward 生成。

`action_value` 在每一行的声明输出列中做 argmax，按所选列取预给的 realized value；对真正的线性多类别 head，这可以表达相应的有限行分类得分。它没有直接复现本例的 RowLoRA、GELU、base 权重、B3、缩放、PRICE mask 与七类别图的执行入口。

安装源的 guard SHA 为 `4defa1534a686ec5618b2c28f9cf5bf2e43b30c2835023799bd62e27d188ddde`，journal SHA 为 `5fa9401a36da620e7fb2f2d78c383d8348f7c157739f97ff6a5f116b1f27b78c`；forward SHA 为 `dadb00544ecbb080bc1d480b2aa9165900d25c135627dad8b04b02a39037a161`。完整旧/当前源码对照保存在 `RESULT.json`；当前 guard/journal 加入 FirstPassageMass 来源绑定，但没有增加外部质量回执入口。

固定源码：[guard](https://github.com/TrillionniumFoundation/hepta-runtime/blob/2d6af0fc259986e2a048c1fc783b800fe987805f/src/mcp/weight_guard.rs)，[journal](https://github.com/TrillionniumFoundation/hepta-runtime/blob/2d6af0fc259986e2a048c1fc783b800fe987805f/src/mcp/weight_guard_journal.rs)，[forward](https://github.com/TrillionniumFoundation/hepta-runtime/blob/2d6af0fc259986e2a048c1fc783b800fe987805f/src/mcp/weight_forward.rs)。

## 真实结果和工件身份已能在研究记录中对应，尚未成为该门的输入

现成 `native_cached_price/RESULT.public.json` 全 SHA 为 `a14301db83cce150c6323f3914e4ce878fd3f4670e5b1ed54cd6fb77205bed66`；原协议 SHA 为 `eec65634fc6bc990adc9665b59657fea9e3503e44328688d43bc13d9b7b3d758`；实际 driver SHA 为 `63e959349ea243f4816dd03e7ccb27945f55b97aa191531a25a5d3af7d06381b`。本次重新读取并复核这两份已有公开文件，没有执行 driver。

该记录执行的是缓存后的 LayerNorm h1 → 实际 RowLoRA W1 → GELU → 实际 RowLoRA A3/B3 → PRICE/mask 的 CPU FP32 图。它没有重跑 encoder 或 ACT，没有评估 NDU 或收益；32 行全部是已经训练、测量、校准或候选选择暴露的历史行。

| 身份 | 完整模型 SHA | 原记录 PRICE 分类命中 |
|---|---|---|
| historical parent | `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` | 1/32 |
| current child | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` | 1/32 |
| 固定 unprotected/direct_guarded_ball candidate | `39f85685dbdbcc33a4468b330828cdf8a3be81d2176863bc9c752111f4698a68` | 1/32 |

candidate 的实际 PRICE CE 为 2.3393253032866457，child 为 2.3504292292117963；Brier 分别为 0.9795937816204285 和 0.982978880511895。分类命中数均为 1，不满足一个预先声明的“分类准确率严格改善”门。原记录的 PASS 是既定 CPU cache 一致性、预算等资格门的 PASS，不是分类改善 PASS，更不是新的盲测结果。

candidate 唯一修改 `model.scorer.3.A`，shape [1,768]。把这个 A3 单独交给现有线性门，得到的是一列低秩中间量，并非原结果中的七类别 PRICE logits。将现成 Torch logits 编成另一组输入/标签，或用一个人工 identity head 运算，也不会使这个门真实执行给定 checkpoint 的原计算图。

原 PRICE 结果已绑定原协议中的 feature manifest、CPU inputs、原 job、base、child/parent 和模型 source；native 工件链也已绑定 candidate 全 SHA。两者可以在研究综述按 SHA 对应，但现有 Rust 请求没有字段和验证路径来自动检查这个跨系统关联。

## 实现该接入所需的最小合同

需要一个明确版本的原生回执准入接口：绑定完整 parent/candidate SHA、原生 artifact ID、不可变评估 bundle、执行来源、图/source、base、数据行顺序、标签、mask、dtype 和指标语义。它须检查可信的原始执行关联，再在 Rust 中从已认证 raw outputs 重算门值，不能仅接收调用者填写的 accuracy 或一个无来源保证的 digest。散列一致本身不能证明哪个模型产生了 logits。

拒绝过程还要持久绑定同一个 candidate 和预声明门，并通过现有 `restore_with_state` 生成精确反向工件；恢复失败继续显式标记为未验证。对于现成的 1/32 结果，后续首次集成运行只能声明为已知结果的工程重放，科学新观察数仍为 0。

这次没有编写或冻结一个可运行的名义闭环协议：所需接口尚不存在。用户已授权持续开发；这里的阻碍是接口及可信执行关联尚未实现，不是缺少用户许可。预计在现有 API 下能够忠实执行的此次质量闭环调用数为 0；实际新增 quality、model、patch、restore 调用均为 0。只有一次读取既有目录的 Python 进程，它没有进行科学计算或 Runtime 业务执行。

后续已完成的三个样本完整 CPU 矩阵，见独立补充 [FULL_CPU_RESULT_ADDENDUM_ZH.md](FULL_CPU_RESULT_ADDENDUM_ZH.md)。它增加了真实模型执行证据，没有为现有 API 增加外部结果接入能力。本目录原 RESULT 和原工具回执保持原字节。
