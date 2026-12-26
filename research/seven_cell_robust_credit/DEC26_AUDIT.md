# 12 月 26 日的全仓更新与可重放分支清单

[前一次审阅](LATE26.md) · [本次主干](dec26_main.json) · [分支快照](dec26_tree.json) · [提交标识](dec26_heads.txt) · [源码索引](dec26_sources.json) · [复核程序](dec26_audit.py) · [去除别名后复核](dec26_census.json)

**固定分支集合和较晚的主干版本分开核对。** GitHub 持续有其他人推送。下面每行针对指定提交，不能将各行拼成同时在线的一份运行程序。

| 主干提交 | 路径 | 不同内容对象 | 按路径总字节 | Rust | HIA |
|---|---:|---:|---:|---:|---:|
| [da9e4800](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/da9e4800954dba524804a4e5ad93ca60c29af66e) | 20,263 | 19,308 | 336,563,867 | 6,970 | 29 |
| [d41e7663](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d41e7663870ad0cdebbdacc98a1d11986b31911c) | 20,267 | 19,312 | 336,583,834 | 6,970 | 29 |
| [f18f3635](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f18f3635228b79e35f3406f5dd4fa98581dc9a39) | 20,305 | 19,347 | 336,896,947 | 6,970 | 29 |

后两行都读完每个文件对象并重算长度、Git 标识与独立内容摘要。两次分别增加 4、38 条路径。没有改动此前的主干文件。本次未将“按对象读取”扩展解释为每一行已做人工语义审计。

- [安全改进程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d41e7663870ad0cdebbdacc98a1d11986b31911c/research/wsp_continuation_20261226_e044/root_theory/verify_safe_improvement.py)隔离重跑，输出逐字节相同。145 对策略有 85 对满足候选占用的约束，其中 44 对严格改善。核验还包括 80 个平分边界样本。只检查旧占用会漏掉新进入的状态。改变风险目标时也须重新考虑混合分布的共同阈值，见[两场景计算](PEER.md)。
- [球约束下界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f18f3635228b79e35f3406f5dd4fa98581dc9a39/research/wsp_continuation_20261226_e044/root_theory/verify_hinge_dual.py)用 13 个原始可行点、共 3,328 组原始和对偶点复算。剔除 CPU 时间、墙钟、最大内存占用和解释器版本后，全部字段一致。支持优化精度比较，仍需看权重保存后的机器行为和测试任务。
- [更新的执行协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f36123c1ea558187fd893dab88b332d9dec0e718/research/wsp_continuation_20261226_e044/safe_action_margin_v6/independent_review/HOST_REVIEW.zh.md)在上述快照之后出现。静态审查不能替代协议要求的实际流程回执，未据此上调学习品质判断。

## 分支头

全量清单的主干为 d41e7663，本研究分支为 b8b25b99。5,907 个分支头对应 5,903 个提交、5,867 棵不同根树。逐个校验 Git 提交和目录对象，遍历 96,583 棵目录，得到 339,150 个不同叶标识。5,904 个分支有 Rust 文件，540 个有 HIA 文件。文件类型数可以重叠。HIA 按 .hia 或 .hepta 后缀计。328 个分支存在指定联合职责文件，5 个存在指定的记忆信用文件名。文件名出现不证明连接到了默认服务。

采用原有[文本范围](tip_sources.py)按路径类型和排除项选出 139,207 个不同对象。目录清单包含全体叶标识，正文的声明核查受选择规则限制。不要把之前的全文读取数字加到本次范围。实际传输中遇到断流，按对象重新列出缺项并分批完成目录和两行主干的核对。

## 独立复算

提交标识文件前 3 行为主干、本研究分支和一棵既定集成分支。其余按标识排序，保留同一提交出现的次数，省去分支名称。以替代名称重新生成分支表，在保留这三行的条件下，目录核查和源码索引仅原始分支名清单摘要发生变化。原始和替代表的摘要均写入回执。若将来某些旧提交在服务器不再可取，需使用保留了相应 Git 对象的克隆。

`MAIN` 是持有上述主干提交与文件的 Git 仓库，`TREES` 持有标识文件中所有提交和树。可向新建的裸仓库分批提供这些提交，按需取文件。脚本自身不写 Git 引用。最后一项是尚不存在的工作目录。

~~~sh
python3 -B -S dec26_audit.py main "$MAIN" | cmp - dec26_main.json
python3 -B -S dec26_audit.py census "$TREES" "$NEW" | cmp - dec26_census.json
~~~
