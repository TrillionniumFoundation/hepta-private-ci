# 第四种完成状态

前一提交中的 star_complete.py 在第二次评估提取时按预案停止，未进行打分。原仓库 README 列出三类完成状态，实际完整快照多了一条 DisconnectDuringQuestionnaire。[类别计数](star_levels.json)记录首次失败和后续仅统计结构的复核。修订只在可识别枚举中加入这个值，原 Complete 条件不变。保留全部文件的 full 为主，finished 同样仍只纳入 5,820 条 Complete。预测和判据均不变。

```sh
diff -u star_complete.py star_levels.py
python3 -IB star_levels.py "$ARCHIVE" > "$OUT/combined.json"
```
