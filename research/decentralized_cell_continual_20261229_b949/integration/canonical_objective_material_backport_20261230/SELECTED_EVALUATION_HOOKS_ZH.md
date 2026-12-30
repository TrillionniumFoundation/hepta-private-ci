# ObjectiveStart 接入 selected evaluation port

生产基底为 `ebf7585bd69c062fbe4cd9a8b6d608a3820ce14c`：它继承 `0193dc20d194e1f6f459642038b45f9b2495daa2` 的实际原始材料入口，并增加 root 独立回补的 evaluation/product/runner。此提交只接 ingress/state/lib 和真实入口回归。

## 真实调用顺序

原 compile/publish、journal 回读、AuthBus 验证完成后，由私有构造 material 进入 State：

1. 核对完整 RunStart/publication/admission。
2. 调用 provider.build_published。
3. 逐值核对返回的 envelope、profile、context，并验证 invocation 的 run、objective、epoch、generation/fence 与合法集合身份。
4. 再次读取原 AuthBus/Fleet 当前性，防止 build 期间信任撤回后仍打开新的 evaluator。
5. 调用 provider.selected_evaluation(identity, record)，将原样返回的 port 交给 runner.prepare_for_run_start_with_evaluation。
6. runner 继续执行原 owner 流水线；实际选择和 context 编译后才调用 material_for_use，取得既有 qualification 对本次使用的独立签名。

新增 provider 方法默认返回 None，保留已有预签材料路径。provider 开口错误直接返回，不重试为旧路径。Some(port) 与已有 signed_evaluation 同时存在时，由基底 runner 返回 AmbiguousEvaluationSource；hooks 不清空或覆盖任何一方。返回材料仍经 activated trust、实际 evaluator owner、候选/context/snapshot 绑定及原最终 freshness 检查。

## 真实入口回归

新函数 signed_objective_opens_evaluation_only_for_exact_current_invocation_and_forwards_port 使用原真实控制 socket、签名、持久 RunStart 和输入 owner，在五个独立场景检查：

| 场景 | 预期入口行为 |
|---|---|
| 合法材料和 invocation，evaluator owner 未部署 | factory 收到精确持久 record，其错误原样阻止运行 |
| 合法材料和 invocation，Some(port) 但无 activated learning trust | runner 返回 InvalidAuthorityVerifier，证明 port 已实际转交；material_for_use 未提前调用 |
| provider 替换原 objective | 在 factory 前拒绝 |
| provider 替换运行身份 | 在 factory 前拒绝 |
| provider build 期间撤回原 AuthBus 信任 | 新的当前性校验在 factory 前拒绝 |

夹具只构造可被 State 核对的 invocation 身份，明确保持后续 owner 未部署。每个场景断言没有创建运行，没有制造 authority 文件，没有调用缺乏信任的 evaluator callback。原有 runner 回归单独覆盖实际七 owner 选择/context 后的签名使用、双来源冲突、错误绑定、过期预算及 owner 变化；不能把本入口拒绝测试解释成生产 provider 已完全部署。

## 验证状态与剩余范围

本地只完成 source diff/whitespace 检查；发布后固定 SHA 的 Git 全文回读按实际回执另行报告。执行器没有 just/rustfmt/cargo，未另起 Rust 队列。新增源码回归待 root/provider 的同一固定源 Mac 验证。

本次重验的是原 AuthBus/Fleet 当前性，不是统一 provider 时间预算或 durable-objective deadline 修复。owned material、从原起点传递唯一 permit/总预算、最终写锁时钟，以及真实 committed-cell owner 仍按 FOLLOWUP_SCOPE_ZH.md 独立处理。没有引入 Cell V3，没有运行模型训练，没有新增 holdout 评估。
