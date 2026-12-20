# 最终研究源码的真实 scoped suite：285 通过

原有 candidate completion 最终 clippy / fmt 源没有整轮 runtime test 的缺口，现在由一次新的实际执行闭合。原 Desktop 隔离 checkout 保留原 aa7 基础和已发布的 7 个最终 Rust 文件；本轮未修改源码、断言、Cargo.lock、nextest watchdog 或默认 skip 设置。

| 步骤 | 实际观察 |
| --- | --- |
| 只读 preflight | 7 个源码的 bytes / SHA-256 与已发布 final identities 全部一致；Rust 1.96.0、nextest 0.9.137、just 1.51.0；旧 target 缓存及 CLI 前置存在 |
| 最终源码执行 | `just test -p codex-hepta-infer-core -p codex-hepta-infer-worker-host --test-threads 1 --retries 0` |
| 真实终态 | succeeded、exit 0、output_complete、output_durable、无日志截断 |
| 原 nextest 汇总 | **285 tests run：285 passed，1 skipped；61.389 秒** |
| 逐项日志复核 | 285 条 PASS 的 ordinal 精确为 1..285；原有 CLI 问题用例本轮 4.172 秒 PASS |
| 只读 postflight | 7 个源码字节与 preflight 完全一致；Cargo.lock 摘要仍为 `6b84e0ff635464845fe5ce1fd95cedc72f3837bfbc3cd98c2210b3a706392997` |

原 suite job 为 `1a2926f143d-774e-bbde`；稳定 operation key 和完整参数的脱敏派生表示在请求文件内。测试只提交了一次，没有在收日志失败时重发测试。中间日志读取遇到 SSH deadline / connection closed，随后继续读取同一原 job 的同一字节区间；最终六页恰好覆盖 0..84,295，EOF 已确认。

原 stderr 为 **84,295 bytes**，SHA-256 **`c45db89881abff314979ce91a3be0b07a73dfa9e12a852cb5a55af6fa8d9abf2`**；stdout 为 0 bytes。完整原字节在任务私有 workspace 保存。公开 [NATIVE_SCOPED_SUITE.stderr.redacted.log](NATIVE_SCOPED_SUITE.stderr.redacted.log) 已替换私有宿主 home / SSH 目标 / 邮箱，是明确的派生文本；原件和派生件各自的摘要保存在 [NATIVE_SCOPED_SUITE_RESULT.json](NATIVE_SCOPED_SUITE_RESULT.json)。全部 tool 请求 / 回执同样标记派生表示并保留完整原始 native 文本的 bytes / SHA，不能把脱敏 JSON 当作原工具字节。

285 是实际运行通过数；另有 1 skipped，日志没有逐项打印其名称，未将其算成通过。61.389 秒是 nextest suite 口径，不是包含编译、远端启动及回读的全部成本，也不是模型性能基准。

本结果覆盖最终研究版 7 文件及其 aa7 基础，与已合并 `da3f05d4` 的相关源码字节一致。它不覆盖之后准备接入的 main `e833fb6` feature-grant 增量。下一轮主线合并若改变 owner 容量逻辑，应在新固定源码上另行验证。

旧原失败、超时和未建立的根因仍保留。新整轮通过不能追溯解释旧失败，也不证明永不出现时序波动；更不证明全仓正确、普通产品入口已组合、真实多模态语义质量或神经训练已经完成。
