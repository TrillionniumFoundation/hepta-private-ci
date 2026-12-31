# 两个独立来源包与八种提议

按[预案](saycomp_protocol_zh.md)先冻结规则和代码，再取得先前没有使用的 216 个阿拉伯语公开录音。禁用外部合成、用户材料、播放或设备动作。原始 WAV、PCM 和模板特征只在保管或隔离计算目录中临时使用。

## 取件与校准

[选择器](saycomp_select.cjs)需要[此前的保管区元数据](sayroute_run_zh.md)和额外四个词 ok、left、rotate、down 的非递归 Git 树。固定提交为 [72f3438](https://github.com/abdulkaderghandoura/arabic-speech-commands-dataset/tree/72f3438212ff6cf8fbe5ae8068361840646429bd)。选择器常量 TREES 给出每词的确切子树标识。通过 GitHub Git Trees API 获取相应 JSON，以词加 .json 保存在 META 目录。同目录还需原始 train.csv、val.csv、test.csv。旧 [sayroute_panel.json](sayroute_panel.json) 和选择器放在同一脚本目录。

[清单](saycomp_panel.json)有 calibration 和 exam 两列。对每个小写 Git blob 标识，按子树反查路径 dataset/词/条目路径，fetch_file 使用 base64 编码解码为原字节。校准前 60 项直接按 blob 从原 214 项包复用。其余校准 108 项、验证 108 项为两组互不重叠的新对象。存放在 BLOBS 下，文件名为 blob 号，不加扩展名。独立重组的两个原件 JSON 都按键升序、标准 Base64 值、紧凑单行、LF 结尾，大小为 7,186,034 和 4,619,594 字节。

```sh
sha256sum -c saycomp_panel.sha256
sha256sum -c saycomp.sha256
node saycomp_select.cjs "$META" | cmp - saycomp_panel.json
node saycomp_check.cjs --pack --cal "$BLOBS" > "$CAL_SOURCE"
node saycomp_check.cjs --pack --exam "$BLOBS" > "$EXAM_SOURCE"
node saycomp_check.cjs --selftest
node saycomp_check.cjs --blind --cal < "$CAL_SOURCE"
node saycomp_check.cjs --blind --exam < "$EXAM_SOURCE"
```

V8 合成检查覆盖 16,384 个联合边界、两个上限和缺失分支。保管进程和 V8 应独立给出相同的匿名信号摘要。前 60 份模板的去容器输入必须逐字节重建旧批摘要。由新校准库前 60 个特征重组旧权重文件后记录其摘要，另报是否与原版相同。

## 进程和输入边界

- CUSTODY 只放 saycomp_custody.py、saycomp_panel.json、saycomp_judge.py、sayroute_custody.py。
- CAL 只放 saycomp_calibrate.py 和 human_digit.py。
- PRED 只放 saycomp_infer.py、human_digit.py、audcard_gate.py、hia_draft.py、meta_source.py，使用已有 VM_ROOT。
- LAB 只放 saycomp_sql.py 和 sayroute_sql.py。按原有测试设施逐槽做临时 SQLite 加一、验证、撤销和无权拒绝。不接触模板、PCM 或元数据。只模拟本地许可，不授权真实操作。

沿用原 Python、NumPy 和 HIA 运行环境。保留每份源码与产物的字节数、摘要、运行时长和返回码。校准库固定后才运行推断，预测文件固定后才生成下游投影。全部工件与回执摘要持久封存后才运行最后的评分部分。各次计时只反映实际进程，不含取件和人工调度。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -IB "$CUSTODY/saycomp_custody.py" --cal < "$CAL_SOURCE" > templates
python3 -IB "$CUSTODY/saycomp_custody.py" --exam < "$EXAM_SOURCE" > queries
"$NUM_PY" -IB "$CAL/saycomp_calibrate.py" < templates > bank
W=$(sha256sum bank | cut -d' ' -f1)
cat bank queries | "$NUM_PY" -IB "$PRED/saycomp_infer.py" "$VM_ROOT" "$W" > prediction
P=$(sha256sum prediction | cut -d' ' -f1)
"$NUM_PY" -IB "$PRED/saycomp_infer.py" --project "$P" < prediction > offer
O=$(sha256sum offer | cut -d' ' -f1)
python3 -IB "$LAB/saycomp_sql.py" "$O" < offer > receipt
R=$(sha256sum receipt | cut -d' ' -f1)
```

封存后独立评分与复核。

```sh
cat prediction offer receipt "$EXAM_SOURCE" | python3 -IB "$CUSTODY/saycomp_judge.py" "$W" "$P" "$O" "$R" > report
node saycomp_check.cjs --check prediction receipt report < "$EXAM_SOURCE" > independent
```

复核脚本从固定证据重新计算静态与动态投影、四档正负竞争、两档无拒绝候选和每条 SQL 结果摘要。它不重复写入。每个数组依次为总数、数字正确、错槽、拒绝、非数字放行、严格正确。八臂使用完全相同的 108 份输入。864 条权限试验不可视为 864 个独立语音样本。
