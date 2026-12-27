# Hepta Neuron 最新 main 再核对

本次把先前完整审阅的 main `9b849ab60cb26677831b3fcac409317093e9585e` 与随后读取到的 `dd25ea192c1be82044066706d38d894f74865ee6` 比较。新 main 前进 4 个提交，完整 Git 比较仅列出 hepta-intelligence 内 4 个 prompt delivery/pipeline 源码及测试文件。与 WSP 数值问题直接相关的以下 7 个完整子树均保持原身份：

| crate | 完整子树 Git SHA |
|---|---|
| hepta-neuron | `14bf2d8cf0cecaf7ca438b974980abb5efcb3534` |
| hepta-ndu | `ac84a4ddbb1a9ee73ec76bf587846dd18079ab32` |
| hepta-bellman-operator | `e8818b43bca8d5302fd8d26e76fd4a10d2973119` |
| hepta-objective | `970822134cca0cfe4dee8d4932b925313eb5b078` |
| hepta-plasticity | `ef802b37b812618faa59f2e690659f916fbef7d2` |
| hepta-runtime | `7cd35a81429c2ca4d65d03290b3478da0af5dafc` |
| hepta-infer-worker-host | `e80614df78a1e73f521f0dc397c8d982f87d8fc9` |

因此，先前对 Neuron 数值算子、NDU、Bellman、plasticity 与该 worker 接入边界的已读源码结论仍适用于这些相同子树。这个判断只涉及 Git 内容身份；它不把未执行的新测试视为通过，也不推断设备当前部署或外部模型文件相同。本次没有执行模型、测试、构建或部署。

新的 hepta-intelligence 子树为 `ba688f3ad36f444c9194409c07b810dd51ad79dd`；这里只确认变化路径，没有把提交标题当作代码行为或安全审阅结论。4 个变化文件为：

- `codex-rs/hepta-intelligence/src/prompt_delivery.rs`
- `codex-rs/hepta-intelligence/src/prompt_delivery_tests.rs`
- `codex-rs/hepta-intelligence/src/prompt_pipeline.rs`
- `codex-rs/hepta-intelligence/src/prompt_pipeline_tests.rs`

来源：[当前固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/dd25ea192c1be82044066706d38d894f74865ee6)、[完整提交比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/9b849ab60cb26677831b3fcac409317093e9585e...dd25ea192c1be82044066706d38d894f74865ee6)。原 API 回应与机器可读树比较一并保存。
