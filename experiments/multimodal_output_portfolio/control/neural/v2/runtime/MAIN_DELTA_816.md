# main 增量源审计：fcc0dc → 816c5c

本次直接读取 GitHub 的 main 提交身份及固定提交比较，确认 `fcc0dc0884ac35ffb1685f84a2d038536606ffb8` 是 `816c5c27eaa994c0499932df0ee8d903637e74c7` 的祖先。新增 10 个提交，净变化只有 2 个文件、228 行变更。PR 的 base 字段不是 main 回退的证据。

## 读取范围

完整读取最终版 `codex-rs/hepta-agentd/src/compaction_checkpoint_host.rs`，并审阅 `codex-rs/hepta-agentd/tests/cognitive_store_product_writer.rs` 的全部变更及相邻上下文。两个文件的前后版本均已取回；四个精确 Git blob 身份及比较文件清单见 [main_delta_816_inventory.json](main_delta_816_inventory.json)。未运行 Rust 测试或性能基准；本记录不代表对全仓每行重新审计。

## 实际变化及研究含义

检查点宿主增加进程内滚动计时窗口，最多保留 512 个已结束的发布／恢复操作。每个样本包含进入串行信号量的等待时间、端到端耗时与成功状态；快照复制样本后计算最近秩 p50、p95、p99 与最大值，单位为微秒。计数属于当前窗口，不是进程终身累计。

源码保留原有信号量操作范围以及当前 writer authority 核验。发布和恢复操作返回以后记录计时，续租、manifest、撤销和 outbox 等路径不计入此窗口；被取消而没有走完返回路径的 future 也不能保证留下样本。这些观测没有新增持久化收据或服务性能保证。

新增测试源码检查 512 样本滚动保留、分位数和首次空恢复操作的成功计数。这里仅审读这些断言，没有把上游测试源码当成本轮测试通过证据。

完整比较中没有 encoder、decoder、hepta neuron、NDU 求解器、训练代码或科学实验文件变化。因此这次增量改善运行时可观测性，不能据此关闭多模态生成效用、学习方法或全预算最优性等研究 blocker。

## 固定来源

- [完整固定提交比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/fcc0dc0884ac35ffb1685f84a2d038536606ffb8...816c5c27eaa994c0499932df0ee8d903637e74c7)
- [最终宿主源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/816c5c27eaa994c0499932df0ee8d903637e74c7/codex-rs/hepta-agentd/src/compaction_checkpoint_host.rs)
- [最终测试源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/816c5c27eaa994c0499932df0ee8d903637e74c7/codex-rs/hepta-agentd/tests/cognitive_store_product_writer.rs)

审计日期：2026-12-14。仅在研究分支保存记录，未移动或改写 main。
