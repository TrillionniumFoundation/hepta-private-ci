# 主线正文、路径和增量审计

范围为 TrillionniumFoundation/hepta-private-ci 的固定主线提交。截至 a8119162 的仓库文件已按内容核验。65536 字节以上的归档也按完整文件计入 Git 标识，未把内部成员当作独立源码执行或通读。这里只对消除重复后的无 NUL、可作为 UTF-8 解码的正文做词项筛查，保留不能按文本审查的文件。此处没有把所有历史分支、Git LFS 外部载荷、外部训练工件或所有包含该字样的行都认定为验证过的研究。

| 快照 | 路径 | 文件总字节 | 不同 Git blob | 独立文本 | 文本行 | 匹配 HCSN 的独立正文 |
|---|---:|---:|---:|---:|---:|---:|
| f8348ee4 | 23,725 | 420,618,279 | 22,407 | 21,740 | 5,642,809 | 1,650 |
| 05a9d85e | 23,917 | 423,160,884 | 22,567 | 21,892 | 5,669,924 | 1,693 |
| a8119162 | 24,129 | 425,216,712 | 22,753 | 22,078 | 5,705,343 | 1,737 |

每版的核对单位是 Git blob 标识、文件大小和完整路径，以制表符分隔，按整行排序后连同换行计算 SHA256。没有覆盖权限位。符号链接计其 Git 对象内容，不读取指向的文件。另计算每个不同对象的 SHA256 再汇总。任务开始时旧归档传输中断，保留了 184,549,376 字节，完整读出前 23,325 条。RECOVERY.json 列出补读的最后 400 路径共 379 对象，均按 Git 版本和大小复查后合并。第三方可直接提供完整旧归档。DELTA.json 的 192 个新增和 3 个修改项向前衔接，另核对 9198f5af 中间版本的 23,914 条路径。APPEND.json 在此基础上追加 212 个文件，其中 192 个不同对象，合计 2,055,828 路径字节。

a8119162 的最终正文清单与独立读取的根树和全部 23 个一级子树逐项汇总一致，子树无截断。去掉 212 项又得到 05a9d85e 的清单摘要。按路径或无 NUL 字节中出现 ASCII hcsn 判定，最新共 2,874 个路径，2,547 个直接见于路径，其余 327 个见 A811.json 中的 other_focal。按独立文本正文计，HIA 1,088、Hepta Neuron 或 Cell 557、权重写入 261、RSI 138、参数场 79。精确规则见 scan.py，计数可重叠，不能用作进度百分比。

## 对干细胞方案的影响

- 主线三版 codex-rs 对应的 10,453 个文件清单未变，其中 6,663 个 Rust 文件。with_intelligence_invocation_provider 只有一个匹配位置，with_published_committed_intelligence_v1 没有匹配。propose_cell_update 有 4 文件 11 处，submit_parameter_plasticity_v1 有 3 文件 4 处。静态匹配不覆盖宏生成或外部调用。robust 分支的原件交接与临时重启结果单独列在相邻 causal_objective_handoff 和 causal_objective_restart 目录。不能把分支的调用接口或离线测试算作主线生产接入。
- [基线保留记忆](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a8119162d689c9b5ee950ff85bad29226a501c78/experiments/multimodal_output_portfolio/baseline_preserving_memory_20261229) 的上游回执报告 52 个功能用例、450 个账本事件。保留原 25,088 参数 fast 路径，按需启用 10,624 参数的记忆分支。自然质量未测。这支持保留可关闭的编辑分支，仍需验证额外状态的真实增益。
- [生成接口](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a8119162d689c9b5ee950ff85bad29226a501c78/experiments/multimodal_output_portfolio/forward_process_interface_20261229) 的 14 个预算案例与 [HIA 预算结转](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a8119162d689c9b5ee950ff85bad29226a501c78/experiments/multimodal_output_portfolio/hia_budget_chain_20261229) 的 200 次原生调用分别验证单机外部事务所有者和实际结转返回值。同一早期决策的四个晚期分支互斥。干细胞的状态快照不可回卷已花费资源，状态恢复与支付须分离。
- [真实视频负例](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a8119162d689c9b5ee950ff85bad29226a501c78/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction/actual_rog_v1) 在 8 个真实 capture 上报告两次训练均未通过固定资格。HCSN 的验证最优为第 0 步，MLP 的输出未显示必要的输入影响。由此继续要求对零状态、置换状态、持久性和低维直接规则分别对照。每组结论均引自同一固定版本上游记录，未在这里重跑上游训练或外部服务。

## 复核

通过 `sha256sum -c SHA256SUMS` 检查封存。完整本地仓库有以上四个版本的 Git 对象时，可用 Python 3.12 运行 `python3 -B from_repo.py "$LOCAL_REPOSITORY"`。这条可选路径构造仅含对象字节的临时归档，按清单重新读取，不会运行被审仓库代码。当前实测使用下列直接路径，尚未用完整四版本本地仓库运行该包装器。

```bash
python3 -B complete.py "$BASE_ARCHIVE" "$DELTA_TREE" "$RECOVERY_OBJECTS"
python3 -B appended.py "$BASE_ARCHIVE" "$DELTA_TREE" "$RECOVERY_OBJECTS" "$APPEND_OBJECTS"
```

旧归档根目录须以 f8348ee4 完整 40 位提交号结尾。DELTA_TREE 按相对路径存新增和修改的内容。其余两处目录以 Git blob 标识作文件名，完整归档不需要恢复目录。BASE、LATEST、A811 分别对应表中三行，名称沿用各次实验写入顺序。所有复核命令默认只读比较。
