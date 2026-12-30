# Agentd v4 独立只读审阅

**在本次声明的“宿主注入、只读认知排序”范围和可信回调契约下，没有发现新增的源码级 release blocker。** 这不等于自动部署完成、跨 owner 的原子 effect admission，或 RSI 效果验证。

三份主要源码均完整读取；审阅前后的 SHA256 与冻结 v4 清单一致。清单 SHA256 为 `3efe60d0f7fc59946b2b60a08441f69cc13ad8b8dd517a820775598a28c36235`。完整源身份保存在 `SOURCE_IDENTITY.json`，三份精确副本保存在 `reviewed_sources/`。本审阅未改 ROG 或仓库源码，没有运行 Rust 测试、格式化、Git refs 操作或科学实验；根代理的测试结果是另外的执行证据，不在这里重复计数。

## 复核结论

- **评估身份与当前性。** `hepta-agentd/src/cognitive_ranker_admission.rs` 第 65–94 行，在真实 supplied writer 的锁内取得宿主时钟与 trust，比较 writer trust，绑定被选择的原始 dataset/head/objective，并调用当前活动记录复核。`hepta-learning-ledger/src/production.rs` 第 591–605 行先验证完整 receipt，再逐项检查冻结源记录是否仍活动；`dataset_receipt_v3.rs` 第 57–103、159–181 行覆盖原始字段身份。不是只验证历史 selection token，也没有错误地要求当前账本 head 等于冻结 head，因此无关追加不会自动废弃仍有效的数据集。
- **锁与消费范围。** `hepta-agentd/src/intuition_policy.rs` 第 99–109 行实际持有 writer Mutex 直到同步闭包返回；该闭包通过 admission 一直覆盖到 `cognitive_ranker.rs` 第 356–405 行的评分及重排。同一个 owner 的更正不能插入这段执行。artifact CURRENT provider 先返回 owned view，再取得 evaluation writer；没有跨此边界携带 artifact guard。
- **错误后关闭。** `cognitive_ranker.rs` 第 279–326 行先取走 cache；CURRENT 错误、admission 错误、模型错误和 panic 路径都不能把旧 candidate 放回去。嵌套 Result 的两个 `?` 分别传播 admission 与 model failure。评分全部完成后才执行重排；不支持的 cell 导致整次 abstention，保留原顺序。
- **计算边界。** 数据集限制为 1–4096 个源记录，rank 限制为 1024 项和 2048 字节 query。`hepta-learning-ledger/src/ledger.rs` 第 253–269、883–938 行通过已有索引检查活动状态，没有完整历史扫描。模型是已解码表格的二分查询；普通读取在 `cognitive_context_core.rs` 第 267–274 行先把 content 留空，因此排序不复制尚未加载的记忆正文。
- **回滚。** `cognitive_ranker_admission.rs` 第 197–234 行绑定被独立选择的 exact predecessor、payload/model identity 和新的 rollback runtime generation。回滚也经过当前 artifact 和独立授权复核，并要求同一 evaluation cut 仍有效。评估更正或撤回会同时关闭 rollback，代码没有承诺这类故障后的自动恢复。

## 发布说明必须保留的边界

这些不是本次新增缺陷，但不能在最终报告中写成已经闭合的能力：

| 边界 | 实际语义与证据 |
|---|---|
| actual owner 的选择 | `cognitive_ranker_admission.rs` 第 43–49 行明确由可信宿主提供真实 owner；构造器不发现部署中的唯一当前 owner，也无法自行排除宿主传入历史副本。 |
| 跨 owner 的原子 effect admission | `hepta-learning-artifacts/src/pinned.rs` 第 225–235 行明确没有全局 publication/use 锁。此次 writer 锁覆盖模型排序，不覆盖后续外部效果。 |
| 最终使用检查 | `cognitive_context.rs` 第 272–300 行及 `cognitive_context_core.rs` 第 620–639 行再次检查 ranker；随后 writer 已释放，还会 await owner-cut 验证。不能把这次检查描述为持续持锁直到未来 async dispatch。 |
| 回调与耗时 | `CurrentCognitiveAdmissionV1` 在 writer/cache 锁内同步运行，必须使用独立 clock/trust，不能重入 owner、ranker 或 artifact publication。代码未给 mutex 等待或回调设置硬超时；输入数量上限不等于硬实时保证。 |
| 统计和实际采用 | `cognitive_context.rs` 第 494–516 行以空 item vector 调用 rank 做 policy 复核，这也增加 `rankings_applied`。该计数不是非空重排次数，更不是能力增益；默认 CLI 尚不自动提供此独立 admission/owner。 |

## 测试审阅与交付

已读取五项 v4 currentness 测试以及对应真实 writer/receipt/selection/rollback 代码。测试内容覆盖历史 token 与当前账本的区分、错误 owner/cut、load 后更正、final-use 前更正和 writer serialization。本结论依据生产代码中的锁作用域、完整身份检查与错误传播，不把测试中的断言文字当作独立证明。

没有要求修改冻结源码。根代理可按既定顺序继续最终 fix/fmt；若格式化改变源字节，应另记最终身份并保留原 v4 冻结清单及测试身份，不静默改写历史证明。
