# R355 evaluator：借用输入的前置容量检查

生产修复已推送到独立分支，PR [#8859](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8859) 已打开，尚未合并。固定提交 `bf4f15a08e003871e3f09dc3ee918887e7cdafe9`，父提交 `85f378d4738b655294ff3b31647a2817ba87232c`。

## 问题与行为

原入口在 coefficient profile、policy 和 scalarization 的借用向量上，先复制/收集，再检查既有容量。修复在 clone/collect/sort 之前检查长度，沿用 utility 8 项、risk/resource 32 项、required organs 32 项的上限。合法排序、摘要和有界 legacy empty/zero-digest 路径保持原行为。

独立 scalarization 的超过 8 项权重现在直接拒绝；多个非法条件并存时，容量错误可以先返回。这是明确的准入顺序改变。调用方已构造的输入和整个 evaluator 的所有前置工作不属于“零分配”保证。

## 实际验证

| 门 | 实际结果 |
| --- | --- |
| TEST | `just test --locked --offline -p codex-hepta-ndu --success-output final`；172 通过、0 跳过、6 binaries |
| FIX | `just fix --locked --offline -p codex-hepta-ndu` 成功；移除 3 个测试中的无用 clone |
| FMT | `just fmt` 成功 |
| 最终实现 | 与通过测试的生产源逐字相同 |
| 最终测试 | 仅上述 clone 清理及格式化；断言未改 |
| 提交回读 | 两文件完整回读一致；314 additions / 9 deletions，323 changed lines |
| 追加测试 | 按仓库 AGENTS，FIX/FMT 后未再执行 TEST |

十三项新增回归覆盖 10 个 cap+1 情形、全部 exact caps 的反序合法输入和输入不变、两种有界 legacy 兼容路径。完整测试 stderr 为 87,354 B / `3f3ae4b83a68fdf122f2bc6eb1171dc46cf30f90095200d6ae948c9b5b18a14a`；stdout 为空。六页原始 H 记录、请求、状态、完整字节和后续 FIX/FMT 原件保存在 ACTUAL_EVIDENCE.json。

## 版本范围

后来观测的 main `025fa5bb456847487f68eaa66f745c7c33a9aa93` 上，这两个父文件仍与被测父本逐字一致。未把这一检查当成后来 main 的整体集成测试。独立分支只含 evaluator 与其测试文件。

PEER_SOURCE_BUNDLE.json 是测试前源审阅与边界矩阵原件；其中 SOURCE_ONLY/UNRUN 描述的是该源包形成时的状态。实际执行由本记录和原始 H 证据另行证明。
