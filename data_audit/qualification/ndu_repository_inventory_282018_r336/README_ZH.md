# 固定主线全树清单与语义审查范围

本轮固定主线为 `26b5b860643ba82f8ce475b364257d4a92e355b2`，根树为 `a474b0d5f624ec256488648ec7c3bd5122c76e6d`。通过根树加 23 个一级目录递归分片取得完整清单，每片均确认 `truncated=false`，并逐片绑定根树中的 SHA。

清单包含 25,948 个条目、22,789 个 blob，总 blob 字节数 396,833,639；有 1 个符号链接，0 个 gitlink。`MAIN_TREE.json` 保存每个路径、mode、type、Git blob/tree SHA 与可用的字节数。它是完整目录证据，语义逐行审计仍按模块进行。

| 区域 | 文件数 |
| --- | ---: |
| codex-rs | 10,426 |
| research | 9,069 |
| tools | 1,413 |
| qualification | 683 |
| docs | 244 |
| experiments | 203 |
| scripts | 191 |
| .github | 159 |

相对先前固定审查点 `dcf21de7635ae7f295f87748bee040bc49f62bd5`，主线新增 28 个提交、涉及 179 个路径（170 added、9 modified）。差异元数据见 `MAIN_DELTA.json`。此差异没有修改 Cargo/MODULE 依赖锁、AGENTS、CALLERS 或 .github 工作流；9 个 Rust 路径仍需独立核对其与正在执行的旧基点 52 文件集成的兼容性。

正在推进的语义审查围绕一般 NDU 敏感度、joint-clock、InitialState、采样根梯度、自然输入证据、原生 ledger/owner 接口与 HIA 后端。已全文审过的候选、执行过的冻结版本与尚待审查区域分别记录，不能把目录计数当作全仓逐行证明。

新主线材料报告既有 Colab CPU 运行；本轮再次读取实际资源可用性，三个 Colab 账户均已认证但各有一个需显式归属绑定的现存 runtime，三个 Kaggle 账户返回 HTTP_ERROR。此观察没有新分配、接管或释放云资源。新的自然输入冻结实验继续使用已核验 ROG CPU 环境。

当前研究分支上的公开信息约束证明和 21 项原参考实际结果，已在 `../ndu_observability_control_282018_r335/` 发布。研究分支没有因本次目录刷新而自动合并 main，原测试链的固定父本保持可追溯。
