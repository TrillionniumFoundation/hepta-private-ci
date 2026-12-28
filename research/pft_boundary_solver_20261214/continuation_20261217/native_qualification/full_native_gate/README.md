# 原生入口完整验证与测试后源码审阅

日期：2026-12-17（America/New_York）。实际执行主机为 Mac，固定源 commit `3161ccac6e222c0c3cda19ec7d3029dba6a4d80f`，tree `29d015376c4c99c75a30b94c829531d16699932e`。

## 实际结果

| 验证 | 结果 |
|---|---:|
| `just test --locked -p codex-hepta-neuron` | 372 通过，0 跳过 |
| 显式 example 单元测试 | 10 通过，0 跳过 |
| 原 exact-PSD 输入 | 5 个正例、6 个拒绝例全部通过 |
| 新 charpoly 输入 | 5 个正例、8 个拒绝例全部通过 |
| `just fix -p codex-hepta-neuron`、`just fmt` | 均退出 0 |

旧版和新版 24 个输入使用同一实际 example 二进制，前后 SHA256 均为 `6fd1153f7a8c304b68380b1ce00dbc69845b9ef00c632d952d918f08c4249764`。五个正例覆盖归档 Pythia 特征宽度 1、4、16、32、64；保留原始 Gram、RHS、prior、目标函数、独立候选及完整行 oracle。读取既有激活没有产生新模型 forward。

完整测试最初遇到 sparse checkout 缺失自动发现 target roots，随后 example 又缺少原仓的 `include_str!` fixture。恢复的均为同一个固定 commit 的原文件，没有替换 manifest、关闭测试或添加桩。372 个 crate 测试完成后没有重复执行；恢复原 fixture 后继续余下 example 和输入验证。两次准备失败原件仍在归档中。

## 唯一测试后源码改动

`just fix` 只修改 `head_charpoly_psd_math.rs` 的一条整数表达式：

~~~rust
// before
width * entry_exponent + width + (width * ceil_log_width + 1) / 2
// after
width * entry_exponent + width + (width * ceil_log_width).div_ceil(2)
~~~

原文件 Git blob `4bf405a217fe01df126c82915f977169a3301953`，修复后为 `714b98c23691bf6acee5dbca2af4f38326854dfa`。独立读回比较确认除此之外逐字节相同。调用前 width 已限制在 1..=65，ceil_log_width≤7，因此中间乘积≤455，旧表达式加 1 不溢出；无符号整数 `(k+1)/2=ceil(k/2)`。据此接受此修改，没有在 fix/fmt 后重复整套测试。

原 helper 因检测到测试后源码变更正确记录 `passed:false`、`source_mutations_review_required:true`；[原件](NATIVE_FULL_GATE_POST_FIX_REVIEW.json)不被改写。[ROOT_POST_FIX_ACCEPTANCE.json](ROOT_POST_FIX_ACCEPTANCE.json)是单独的审阅结论，不冒充重新编译后的测试。根审阅实际校验了 18 份完整原文的字节数及 SHA256，连同源码、二进制、原始日志和回执绑定共 110 项；复核实现见 [review_native_gate.mjs](review_native_gate.mjs)。

拒绝用例 runner 新增对 forbidden exact witness 与 null transform 两项的明确错误阶段检查。原两项实际 stderr 都是 `Error: "charpoly profile does not accept PSD witness fields"`，退出 1、stdout 空。新的两项断言已经从原始回执读回复核；没有声称修改后的 runner 又执行了一轮二进制。输入 manifest、候选 oracle 和生产数学源码不因这一 runner 改进而改变。

## 原始证据与成本范围

- [NATIVE_CRATE_PASS_EXAMPLE_FIXTURE_GAP.json](NATIVE_CRATE_PASS_EXAMPLE_FIXTURE_GAP.json)：372 个测试原始日志及随后缺失 fixture 的原始失败。
- [NATIVE_FULL_GATE_POST_FIX_REVIEW.json](NATIVE_FULL_GATE_POST_FIX_REVIEW.json)：example、两套输入、fix/fmt 与审阅待办的原件。
- [OUTPUT_ARCHIVE_MANIFEST.json](OUTPUT_ARCHIVE_MANIFEST.json)：91 个 payload 文件的逐项路径、大小、SHA256；归档另包含 manifest 本身。
- [native_qualification_outputs.tar.gz](native_qualification_outputs.tar.gz)：208,487 字节的完整实际输出归档，SHA256 `a3ec4c6ec8b17f3da523725a08e4349464101249c34947ab2b98eb6301c6d6bf`。包含 24 项 stdout/receipt、拒绝 stderr、测试日志、fix/fmt 及准备失败记录。
- [post-test-source.patch](post-test-source.patch)：唯一生产源码差异。

这里是正确性验证。debug 整个进程的 width64 单次观察，旧入口为 0.650975500 秒、新入口为 0.774152833 秒；这组记录没有显示端到端更快。同二进制 release 算术核心的交替配对测量另见 [native_pair](../native_pair/README.zh-CN.md)，最大归档维度的核心中位数比约 2.54，但前面三个小规模核心反而更慢。二者范围不同，不能把核心比值写成模型训练或完整链路加速。

GitHub workflow 手动派发的 403 原件另存于上级目录；此处完成的是实际 Mac 原生验证，不声称 GitHub workflow 已绿、外部数据来源已认证、候选已采用，或真实模型任务质量与物理去中心化成本已通过。
