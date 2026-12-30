# 第三组评分复算

此增量不包含任何训练或试题的原句、答案、声学向量、逐题预测或顺序种子。配套文件沿用前两组 MetaQA 核验包、训练模板包、独立第三组抽样协议与 observer_third 评分包。预先将 METAPILOT_HOME 和 META_SECOND_HOME 设为第一、第二组独立复核代码所在目录。先在复核端提供相同的已校验公开输入、原始顺序承诺、缓存区和封存的提交文件，再依次运行。

```sh
SEAL_SHA=224f8fb25544609e961c15c403aebf41286d6d5a3ddbc192206f0dcceca12707
PROGRAM_SHA=0bec51a188b298aed404b398d4022d2968804104baf8b20728898964044ceee1
PRIMARY_SHA=12c6667652b7c57460ac40d487d42518247e892d01080df475665d1d451ac1f1

python3 -I -B observer_audit.py --synthetic-only
python3 -I -B observer_third.py "$SOURCE" "$PINS" "$CATALOGUE" "$PREVIOUS" "$EXPANDED" "$PUBLIC" "$OWNER" "$DICTIONARY" "$MANUAL" "$SUBMISSIONS" "$SEAL_SHA" "$PROGRAM_SHA" > primary-replay.json
python3 -I -B observer_audit.py "$SOURCE" "$PINS" "$CATALOGUE" "$PREVIOUS" "$EXPANDED" "$PUBLIC" "$OWNER" "$MANUAL" "$SUBMISSIONS" primary-replay.json "$SEAL_SHA" "$PRIMARY_SHA" > secondary-replay.json
cmp primary-replay.json third_scores.json
cmp secondary-replay.json third_audit.json
python3 -I -B third_report.py third_scores.json third_audit.json > report-replay.md
cmp report-replay.md THIRD_RESULTS_ZH.md
```

前三个命令中的核验程序不会执行提交方预测代码。仅凭本增量即可复算最后的报告。正式评分先按预登记独立复跑两次，结果字节完全一致，再由另一套脚本重建两组顺序、复查官方成员长度和 CRC、以独立关系和图遍历实现结合集合交并差核对每项成对增益、损失及跨代连续保留。两组核验同用作者公开索引和数据源，并非独立语料。
