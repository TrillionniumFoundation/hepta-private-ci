# 第六组独立核验复算

配合此前六组相应源码包使用。只有保管端需要完整受控材料。环境变量 METAPILOT_HOME、META_SECOND_HOME、META_THIRD_HOME、META_FOURTH_HOME、META_FIFTH_HOME 分别指向对应源码及其准备好的输入索引。提交方前向程序不会在核验端执行。前三个核验步骤均在实际预测封存后才可运行。最后的报告渲染只需本包汇总。

```sh
SEAL=2fa08fa2525108b7156f60bf99135f5349e5b13f08d4de0661f42d9c05755f7b
PROGRAM=63acb140ff1289d3ecfe0b6ce88c4d26be50c48fe2bfa0aebb81ee67743f7ccd
OUTPUT=5dcab5cb7a8a19833199c09a3e70115bd6232c1c8bede64d5f7b6a43667bee99
PAIRS=self5/parent,self5/raw,self1/parent,self2/self1,self3/self2,self4/self3,self5/self4,self5/free,self5/shuffled,self5/capped,self5/roleonly

python3 -I -B sixth_score.py "$SOURCE" "$PINS" "$CATALOGUE" "$PREVIOUS" "$THIRD" "$FOURTH" "$FIFTH" "$EXPANDED" "$PUBLIC" "$OWNER" "$DICTIONARY" "$MANUAL" "$SUBMISSIONS" "$SEAL" "$PROGRAM" "$PAIRS" > score-replay.json
python3 -I -B sixth_verify.py "$SOURCE" "$PINS" "$CATALOGUE" "$PREVIOUS" "$THIRD" "$FOURTH" "$FIFTH" "$EXPANDED" "$OWNER" "$PUBLIC" "$MANUAL" "$SUBMISSIONS" score-replay.json "$SEAL" "$PROGRAM" "$OUTPUT" > verified-replay.json
python3 -I -B sixth_change.py "$SOURCE" "$PINS" "$CATALOGUE" "$PREVIOUS" "$THIRD" "$FOURTH" "$FIFTH" "$EXPANDED" "$OWNER" "$PUBLIC" "$MANUAL" "$SUBMISSIONS" score-replay.json verified-replay.json sixth_commit.json > change-replay.json
cmp score-replay.json sixth_scores.json
cmp verified-replay.json sixth_verified.json
cmp change-replay.json sixth_change.json
python3 -I -B sixth_render.py sixth_commit.json sixth_scores.json sixth_verified.json sixth_change.json > report-replay.md
cmp report-replay.md SIXTH_RESULTS_ZH.md
```

程序读取受控试题和标签时只解码第六组官方行。用于精确文本去重时还定位前四批已封存的问题首列。第五组只按原始音频数组和受控抽样凭据核对，不读取其测试文本、校准分组或答案。变化子集统计只由各臂提交值的差异定义，不标记无法从输出区分的内部调用。主结果、辅助读取对照、变化子集和块级配对始终分别报告。压缩包与 UTF-8 原包内容一致。
