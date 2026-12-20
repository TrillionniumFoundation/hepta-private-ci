# 输出组合控制的集成复核

源码基准（十个引用文件已逐一核对本地审阅版本与远端 blob SHA 相同）：`9b3539edc4b239a52e261375917d257dd1748d1a`。本轮用 `rg` 检查当前检出的 `codex-rs`、`scripts`、`experiments`；对未检出的 v6 continuation 源码与说明只读取具体 `git show HEAD:<path>`。`hepta-ndu` 工作树与该提交无差异。未做全量 blob 拉取、运行时提交或 NDU 测试重跑。下面的“未找到调用者”限定此次可见代码；基线全树检索范围另见现有仓库审计。

**结论：未发现现有调用点已经把 audio 与 image 交换的证据。真正缺少的是把 solver、实际生成执行与 rollout collector 接起来的适配层；不能把不存在的转换误报为已实现，也不能将两个不同顺序本身判定为运行错误。**

## 1. 模态顺序：明确的契约，尚未出现转换调用点

| 模态 | MP1／feedback 输出 tuple 下标 | rollout presence mask 位值 |
| --- | ---: | ---: |
| text | 0 | 1 |
| audio | 1 | 4 |
| image | 2 | 2 |
| video | 3 | 8 |

MP1 的 `ModalityV1`、状态数组和输出 bundle 都使用 `text/audio/image/video` 顺序。协议在解析 `EMITTED` 时明确检查这四个名称和顺序，响应也逐个写出名称；这里没有错误的位移转换。[MP1] [MP1 owner] 两动作 feedback owner 则以文档规定同一顺序，`EMITTED` TSV 仅有四个位置参数，没有携带模态名称。[Feedback] [Feedback protocol]

`generation_rollout` 明确规定 `text/image/audio/video = 1/2/4/8`，接收的是整数 mask、支持证据摘要和完整轨迹指标，没有接收或解包上述四元 digest tuple。[Rollout] 本轮只找到该入口的导出和测试，未找到从 MP1／feedback 输出到 rollout 的 collector，因而也没有可以确认已按名称转换的真实边界。

未来 collector 必须独立按名称映射，例如 `text→1, audio→4, image→2, video→8`，不能使用 `1 << tuple_index`。四模态全输出时两种顺序都得到 15，单测只覆盖 15 会掩盖错误；接入时应区分 `text+image=3` 与 `text+audio=5`。现有 rollout fixture 使用 3 表示 text-image，与其自身契约一致，但它没有调用 MP1，不能算转换已验证。[Rollout tests]

另外，当前学习实验的四个 quality bits 表示质量状态，源码明确说它们不是模态存在性 mask；collector 也不能将这些 bit 直接用作产出覆盖证据。[Learning]

## 2. 实际调用链

| 组件 | 已找到的连接 | 当前边界 |
| --- | --- | --- |
| 新 `solve_generation_control_v1` | solver 单测、`native_control.rs` 数值 driver、`generation_control_feedback.rs` 集成测试 | 输入为外部给定的有限状态、转移、成本和终值，没有 encoder／decoder 调用 |
| 两动作 `FeedbackGenerationSessionV1` | `ndu-feedback-generation` 协议入口；上述新集成测试 | 只理解 Emit 与一个固定成本 Refine；执行和反馈仍由调用者提供 |
| MP1 `SessionV1` | `ndu-modality-portfolio` 单独可执行文件、协议与测试 | 固定四种 refinement 加 Emit 的研究 profile；比较外部 Q 值，保留解码预算 |
| `evaluate_generation_rollout_v1` | 导出、rollout 测试；内部调用 `evaluate_candidates_with_policy` | 对已完成轨迹做离线 NDU 评估，返回 `DENY_ALL`；没有 solver 或模型调度入口 |
| 保留的 v6 continuation | 线性 head 的 TSV 数值程序 | 不包含 encoder、decoder 或新 solver 接入；其源码和说明均明确此边界 |

新集成测试确实把 `solution.action_values(...)` 送进真实 feedback owner，并验证扣费、反馈前阻止下一决策、最终四输出绑定。但它显式断言 `Refine(index)` 的 `index == 0`，反馈和输出是测试字节摘要；不是一次神经联合生成，也没有接入 rollout 适配器。[Integration] v6 的四个动作还采用 `refine_semantic/refine_image/refine_text/couple` 名称，不能把其列号当成 MP1 的四模态下标。[V6]

## 3. 潜在接口风险与尚需完成的连接

- **动作语义。** 新 solver 的 `Refine(index)` 是当前状态内不可变动作列表的下标，允许最多八个动作和联合状态变化，并不是模态 enum。两动作 owner 只支持一种固定成本 refinement；MP1 的确认逻辑要求非目标模态的 latent digest 保持不变。因此一般跨模态 refinement 不能未经适配就交给这两个现有特化接口。[Solver] [Feedback] [MP1 owner]
- **资源单位。** solver 接收 `cost_units`，feedback／MP1 使用 MACs。测试中的 `u64::from(cost_units)` 只是小型 fixture 的数值对应，没有建立真实生成器的单位换算或测量契约。接入时须固定单位、初始化与完整解码成本，并绑定实际模型版本。[Integration]
- **近似相等时的选择。** solver 按严格 `>` 选择，两个 owner 按 `> best + 1e-12` 更新。静态上，若 Emit 为 0、可行 Refine 为 `5e-13`，规则会选择不同动作。这是已确认的接口数值约定差异；目前未见生产调用因此出错，现有集成 fixture 也不覆盖这个间隔。适配层应明确接受的容差及误差界，不能默认两者逐动作等价。[Solver] [Feedback] [MP1 owner]

最小的后续集成应是一个版本固定的 runner／collector：把真实 encoder 与当前联合输出状态映射到模型状态；将 solver 的动作身份映射到明确的生成回调；收到真实结果后更新状态与成本；最后按模态名称生成 mask、输出证据和完整 wall time，调用现有 rollout evaluator。当前没有找到这条实际联合生成调用链。它是工程接入缺口，不是已经复现的 audio/image 交换事故；本次没有据此修改任何实现。

[MP1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b3539edc4b239a52e261375917d257dd1748d1a/codex-rs/hepta-ndu/src/modality_portfolio_protocol.rs
[MP1 owner]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b3539edc4b239a52e261375917d257dd1748d1a/codex-rs/hepta-ndu/src/modality_portfolio.rs
[Feedback]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b3539edc4b239a52e261375917d257dd1748d1a/codex-rs/hepta-ndu/src/feedback_generation.rs
[Feedback protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b3539edc4b239a52e261375917d257dd1748d1a/codex-rs/hepta-ndu/src/feedback_generation_protocol.rs
[Rollout]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b3539edc4b239a52e261375917d257dd1748d1a/codex-rs/hepta-ndu/src/generation_rollout.rs
[Rollout tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b3539edc4b239a52e261375917d257dd1748d1a/codex-rs/hepta-ndu/src/generation_rollout_tests.rs
[Integration]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b3539edc4b239a52e261375917d257dd1748d1a/codex-rs/hepta-ndu/tests/generation_control_feedback.rs
[Solver]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b3539edc4b239a52e261375917d257dd1748d1a/codex-rs/hepta-ndu/src/generation_control.rs
[Learning]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b3539edc4b239a52e261375917d257dd1748d1a/experiments/multimodal_output_portfolio/control_20261214/learned_control.py
[V6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b3539edc4b239a52e261375917d257dd1748d1a/experiments/multimodal_output_portfolio/v6/continuation_native.rs
