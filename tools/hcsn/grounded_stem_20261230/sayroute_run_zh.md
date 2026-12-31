# 隔离获取与复算

使用[预案](sayroute_protocol_zh.md)的来源和分母。程序提交前没有获取阿拉伯语 WAV，先锁定代码，再提取真实文件。仅保存必要摘要、去标识汇总、全体失败记录。所有音频和声学特征材料仅用于隔离计算。遇到失败保留首轮记录，不换题。

## 公共对象与目录

按[清单](sayroute_panel.json)中的两个固定提交，通过 GitHub Git Trees API 读目录。阿拉伯语的 train.csv、val.csv、test.csv 三份原文保存到本地 META 目录。取根树 dataset 条目的子树，再取 zero、one、two、three、four、five、six、seven、eight、nine、cancel、no、stop、undo 十四个条目指向的非递归 Git 树，完整 JSON 分别保存为 META 下对应的单词加 .json。递归读取英语仓的 recordings 即可。按两套树中的 Git blob 反查清单路径，逐项用 fetch_file 的 base64 编码读取。去掉传输换行再解码，原始字节在 BLOBS 下以小写 Git blob 号为文件名，无扩展名。英语 40 个对象也可按散列从此前已验证的 audcard 包中复用。不得把原始文件名交给识别进程。

```sh
sha256sum -c sayroute_panel.sha256
sha256sum -c sayroute.sha256
node sayroute_select.cjs "$META" | cmp - sayroute_panel.json
node sayroute_check.cjs --pack "$BLOBS" > "$SOURCE"
node sayroute_check.cjs --selftest
node sayroute_check.cjs --blind < "$SOURCE"
```

源包是以 214 个 Git blob 为键的标准 Base64 紧凑 JSON，键排序，行尾 LF。内容完全相同时，V8 和 Python 应给出相同校准与测试信号摘要。V8 的合成测试覆盖 8,000 个滤波采样点和 8,196 个阈值边界，滤波后 PCM 的 SHA256 为 `76218124981332163f26eac41892f24176943085c11a909ae3961c510e67a34f`。

## 四个区域

|区域|文件|允许接收|
|---|---|---|
|CUSTODY|sayroute_panel.json、sayroute_custody.py、sayroute_judge.py|原始材料，评分时再接收封存后的输出|
|CAL|sayroute_calibrate.py、human_digit.py|60 条校准 PCM|
|PRED|sayroute_infer.py、human_digit.py、audcard_gate.py、hia_draft.py、meta_source.py|固定特征库、164 条匿名测试 PCM、已有 VM_ROOT|
|LAB|sayroute_sql.py|预测摘要与限定的动作提议，不接收录音、声学特征、类别或许可来源|

沿用 Python 3.12 与已有 NumPy 版本，其余为 Python 标准库和锁定的 HIA v9 源码。无需蒸馏、在线模型、外部合成器、图形界面或设备。各进程从不同临时目录运行，保持标准输入边界。目录分离不等同于操作系统强制权限隔离。测试许可由 LAB 内部生成，只能用于内存表。即使识别器返回正确数字，也不具备授权真实操作的能力。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -IB "$CUSTODY/sayroute_custody.py" --cal < "$SOURCE" > templates
python3 -IB "$CUSTODY/sayroute_custody.py" --exam < "$SOURCE" > queries
"$NUM_PY" -IB "$CAL/sayroute_calibrate.py" < templates > bank
W=$(sha256sum bank | cut -d' ' -f1)
cat bank queries | "$NUM_PY" -IB "$PRED/sayroute_infer.py" "$VM_ROOT" "$W" > prediction
P=$(sha256sum prediction | cut -d' ' -f1)
"$NUM_PY" -IB "$PRED/sayroute_infer.py" --project "$P" < prediction > offer
O=$(sha256sum offer | cut -d' ' -f1)
python3 -IB "$LAB/sayroute_sql.py" "$O" < offer > receipt
R=$(sha256sum receipt | cut -d' ' -f1)
```

先持久封存源包、输入、校准库、预测、投影和回执的摘要，再启动评分。消费过程中如有拒绝路径造成副作用、写错位置、未恢复或重放生效，立即失败，不产生伪成功回执。保留程序失败本身。

```sh
cat prediction offer receipt "$SOURCE" | python3 -IB "$CUSTODY/sayroute_judge.py" "$W" "$P" "$O" "$R" > report
node sayroute_check.cjs --check prediction receipt report < "$SOURCE" > independent
```

复算器解析独立的 RIFF 块，对称系数按成对相加，再按 SHA256 重排。它从提议中的模板索引核对静态与动态最近邻的类别投影，并从十个 Q24 代价重新核对两档投票和整数放行条件。它不另算音频特征或动态时间规整。它也重建每条实验许可、写入后十槽状态和撤销后的完整表摘要，再逐个核对分组计数与失败位置。每个精简数组依次为总样本、数字正确、数字错投、拒绝、未知词或静音错误放行、严格正确。只有原始 SQLite 进程实际写入测试表。后续回执核对不触发新操作。
