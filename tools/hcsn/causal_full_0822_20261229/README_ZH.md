# 主线 08224d23 的全量复扫和视频证据复算

按公开仓 TrillionniumFoundation/hepta-private-ci 的 08224d23147d45716c604c9da0f314483bba46b7 固定版本，相对 ececf3c5，根目录下仅 research 和 tools 子树改变，新增 106 个路径，无替换或删除。按不同 Git 对象读取 101 个正文共 2,489,538 字节，按路径累计 2,490,737 字节。扫描未执行被审仓代码。

沿用 [前一轮扫描](../causal_full_ecec_20261229) 的内容与方法，从最初归档重新读入。三版根树均按实际内容、路径和文件模式重建并通过检查。末版根号为 a4c55c3fabf4aeff11c530c5858dd8201ff84fa1，路径清单 SHA256 为 4c80f980b00e525352f8d208edce5f2a7fb807886d08f3e2c1f96970b750105b。第二次从头读取逐字节复现 MAIN.json。

| 口径 | ececf3c5 | 08224d23 |
|---|---:|---:|
| 路径数 | 24,583 | 24,689 |
| 累计字节 | 431,351,758 | 433,842,495 |
| 不同对象 | 23,114 | 23,207 |
| 不同 UTF-8 无 NUL 文本 | 22,424 | 22,515 |
| 文本行 | 5,807,232 | 5,875,369 |
| 路径或无 NUL 正文含 HCSN | 2,938 | 2,989 |
| 路径含 HCSN | 2,560 | 2,580 |
| HCSN 命中的不同文本 | 1,780 | 1,810 |
| HIA 或 .hepta 命中的不同文本 | 1,147 | 1,161 |

codex-rs 路径和 Rust 命中行号均未改变。静态计数不代表能力提升或生产采纳。PLUS.json 列出增量，TIP.json 固定根目录、非默认模式与一级目录计数。

## 两类新证据

[视频 V2](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/08224d23147d45716c604c9da0f314483bba46b7/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2) 采用残差预测，64 个空间单元分别处理四帧观测。复算 QUALIFICATION.json 与四个 TRAINING_RESULT.json，同 seed 两模型训练批次相同，均为 400 步。验证选择的 HCSN 步数为 400 和 200，MLP 均为 400。各 seed 内先按 6 个完整测试 capture 等权，再对两个 seed 取均值。

- HCSN 相对复制末帧的 MSE 差为 −0.00072091，在 6 个 capture 均改善。
- MLP 相对复制的差为 −0.00096176，在 5 个 capture 优于 HCSN。按对应 seed，HCSN 的梯度更新时间为 MLP 的 10.12 和 8.79 倍。
- 这些历史训练使用梯度。此次只复核记录，不计为当前直接赋权模型的新成绩。上游状态恢复发生在新模型对象内，不能代替跨进程验收。重叠窗口没有计作独立采样。

[Cell 图增益](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/08224d23147d45716c604c9da0f314483bba46b7/research/cell_system_review_20261229/continuation_7ecbb) 另有整数掩码实现和守卫版本的资格记录。57 条操作满足 64 条预算这一项，预算合格本身不能证明完整语义和安全条件。

## 重放

在同级保留 causal_full_main_20261229 和 causal_full_ecec_20261229。沿用前版的五个只读输入，最后增加 EXTRA106，其中按 Git blob 号存放本次 101 个对象。原始归档、视频和正文缓存不随此目录分发。本次使用 Python 3.14.4 标准库。

```sh
sha256sum -c SHA256SUMS
python3 -I -B tip.py "$BASE_ARCHIVE" "$DELTA_TREE" "$RECOVERY_OBJECTS" "$APPEND_OBJECTS" "$EXTRA460" "$EXTRA106"
python3 -I -B video_check.py "$EXTRA106" | cmp VIDEO.json -
```
