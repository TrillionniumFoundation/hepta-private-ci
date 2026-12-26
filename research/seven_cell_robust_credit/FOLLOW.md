# 冷恢复之后，策略能继续执行，准确率没有迁移优势

[取数前登记](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8e60165d0da5b60d373fb44043d4477adc346929) · [答题后评分前固定](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b3a8250bf2d7630ea6f62305fca05fdcaf2e657b) · [恢复](follow_cold.json) · [对照和评分](follow_score.json) · [服务汇总](follow_live.json)

**工程验收通过，两个域的迁移判据都未通过。** A 拟合、B 选择、C 使用，再由新进程重建 [B/C 的 3,432 笔](INTENT.md)。冻结原来两个选择，加载相同词模型、HIA 树与保护核，在 D 发出 1,593 条新请求。没有重新训练。先登记预测，后比对标注。又用原先的 B/C 目录冷读后签收 D 的 624 笔，干净退出，再次冷读核对前段，签收后 969 笔，最后在第三个进程重算。总计 67 个新批次，监督命令 35.806 秒。

## 从混合语句到主要为单意图的语句

D 用 AGIF 的 ATIS 和 SNIPS 标准 test。对六份旧文件的全部整句匹配，大小写折叠，合并空白。两种去重表均只保留 D 内第一次出现，“严格”还排除了作为任一旧输入的连续完整词序列出现过的语句。未用标签决定去重。样本来源仍有关联。单意图在混合集 C 为 143/828、450/2,199，在 D 升到 878/893、700/700。D 两行包含缺失的训练标签 `atis_day_name`，均保留为不可能命中的真值。

| 域与子样本 | 行数 | 原读出 | 恢复后发出 | 整体正确值头，带保护 | 始终取第一名 | 相对原读出改对 / 改错 |
|---|---:|---:|---:|---:|---:|---:|
| ATIS 全量 | 893 | 804 | 801 | 809 | 848 | 1 / 4 |
| 未见整句 | 705 | 649 | 646 | 654 | 678 | 1 / 4 |
| 严格 | 533 | 487 | 487 | 495 | 510 | 1 / 1 |
| SNIPS 全量 | 700 | 660 | 660 | 663 | 678 | 0 / 0 |
| 未见整句 | 242 | 235 | 235 | 238 | 238 | 0 / 0 |
| 严格 | 1 | 1 | 1 | 1 | 1 | 0 / 0 |

保持原有所有多意图输出，新增预订为零。原来错误的预订仍有一次，第一名有两次。ATIS 双意图准确数为原来 6、新版 7、整体值头 10、第一名 0。第一名对照没有遵守同一保护条件。给它套上相同保护、无效时回退到原读出，ATIS 和 SNIPS 仍有 826 和 668 次正确，优于当前发出的 801 和 660。SNIPS 严格只剩一行，不支持关于新来源的估计。

## 事后推导和逐行穷举

[计算](follow_limits.py) · [B、C、D 六份分解](follow_limits.json)

令 $A$ 是原集合，$Y$ 是真值。候选 $M$ 为原集合及排序前 0 到 4 项，$G(A)$ 是满足[逐行保护](PRESERVE_PLAN.md)的集合族。任一只在合法候选内选择的算法，整组正确数的上界为

$$
U=\sum_i {\bf1}\{Y_i\in M_i\cap G(A_i)\}.
$$

因为每次命中都要求真值是合法候选。一个允许逐行查看真值的选择器，在可达时取真值，在其余行取原集合，逐项达到等式。这个上界不保证任何看不到真值的模型能够达到。即使允许随机分支、集成、重复计算或者更强的改进器，只要集合与约束不变，期望正确数也受同一上界限制。

| D 域 | 当前正确 | 词表外 | 多意图固定 | 预订阻断 | 排序不可达 | 可达却选错 | $U$ | 允许任意词表内合法集合的上界 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ATIS | 801 | 2 | 41 | 0 | 17 | 32 | 833 | 850 |
| SNIPS | 660 | 0 | 13 | 0 | 19 | 8 | 668 | 687 |

错误按表从左至右首次命中归类，互斥且完整。若要严格超过第一名，必须在当前上界以外至少再覆盖 16、11 条正确集合。保持保护、仅扩大候选，ATIS 只允许在可达答案上再失误一次。如果能由外部任务契约**事先证明**某行只可能有一个意图，该行不用保护原输出中多个意图同时命中的情况。假设能完美识别所有这类行，保留预订约束和原菜单，上界变为 861、678，SNIPS 仍只能打平。这里使用真值计算信息上界，部署端无此输入。

## 工程实测边界

[源和去重](follow_source.py) · [出题后只读文本](follow_issue.py) · [事后评分](follow_score.py) · [Rust 扩展](follow_fixture.py) · [分段恢复](follow_host.py) · [中断复核](follow_replay.json)

- 输入模型用旧 `mixed_head.issue` 的无阈值提案模式，内部 API 名为 B。在此只计算备选，外层明确标为 D。最终发出版本由冷恢复决定。服务端再根据原 B/C 重建的选择、域、阶段和行号逐项复核。
- 在原 Rust 测试的临时副本追加 D 的域和范围，加上阶段隔离的测试。原 B/C 测试源保持不动。生成的程序通过 rustfmt 检查和全部 3 项自测。单个请求由受控 App Server 回送已发出的规范集合。Agentd 走原学习通路，按实际结果检查签名回执、顺序、账本事件和 Q32 得分。每批另有共同初始操作，不计入答题数。
- 推理、目标保管和运行来自同一研究团队。文本模型只读无标签输入，服务测试在同一宿主持有正确值作比对。保留的是完整性受校验的精简记录。临时签名宿主在每批后退出，没有恢复同一个生产进程的全部状态或承诺一般的外部副作用只发生一次。
- [42 个异常检查](follow_replay.py)在可丢弃的重建副本进行。已占用但缺回执的段拒绝自动再执行。截短、重复、换序、错阶段及错值等被拒绝。干净副本最后仍可冷读。保留未决标记可防止盲目重试，不能单靠标记解决跨服务未决操作的最终确认。

## 重算

沿用[原模型、读取器和输入](MIXED.md)、[签收目录](INTENT.md)与[带完整检查的构建](PLATFORM.md)。`OLD` 为混合集，`PRIOR` 为原 pair 模型目录，`AGIF` 为已具备两份 Git 对象的上游库。`PANEL` 放原四个压缩掩码，`LEDGER` 为原 B/C 留存目录。`D`、`OUT` 和临时测试文件初始不存在。`LAB`、`TESTS` 和其余目录都取绝对路径。

```bash
python3 -B -S follow_source.py "$AGIF" "$OLD" "$D" | cmp - follow_source.json
for d in MixATIS MixSNIPS
do
  python3 -B follow_issue.py "$STACK32" "$OLD" "$PRIOR" "$D/$d/free" "$d" "$D/$d/orders" | cmp - "follow_${d}_orders.json"
done
python3 -B -S follow_score.py "$D" "$PANEL/follow_d.z" | cmp - follow_score.json
python3 -B -S follow_limits.py "$D" "$OLD" | cmp - follow_limits.json
python3 -B -S follow_fixture.py "$TESTS/mixed_policy.rs" "$TESTS/mixed_follow.rs"
```

将原构建命令的测试名换成 `mixed_follow`。`BIN` 为新生成的可执行文件。受控测试还需要原开发配置的 CLI。测试使用相同的二进制目标布局，编译器、平台和机器不同可能导致不同二进制摘要。

```bash
python3 -B -S follow_host.py verify "$STACK32" "$PANEL" "$LEDGER" "$OUT" "$BIN" "$TESTS/mixed_follow.rs" | cmp - follow_live.json
python3 -B -S follow_replay.py "$STACK32" "$PANEL" "$PANEL/follow_d.z" "$LEDGER" "$TESTS/mixed_follow.rs" | cmp - follow_replay.json
```
