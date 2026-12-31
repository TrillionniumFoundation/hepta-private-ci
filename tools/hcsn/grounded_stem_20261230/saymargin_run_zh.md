# 说话人互斥和声学干扰的独立重放

依据[预注册](saymargin_protocol_zh.md)。先依[独立校准说明](saymargin_calibrate_zh.md)只用旧模板生成 weights 和 audit，保留并检查两者。复算时不修改旧模板或重新挑选校准项。预期 Node 22 实机摘要如下。

|输入|字节|SHA256|
|---|---:|---|
|weights|2669934|`9251bbfe5b1f5a30c7f0859d554c2c7bff71937f342268dd9a57479e803359d2`|
|audit|20853|`d63abb9759c76cc66c9cc88a4a6b6b3c7bf55a9f8a9158e508684b3cd0a275ec`|

## 准备与自检

Node.js 22 使用标准库，Python 3.12 使用标准库与既有的 HIA v9 运行时。先核对校准、代码及其依赖，单独执行自检。模型接收为本次试验封存的权重字节。运行时之间如双精度特征摘要不同，保留两份差异，不能自动替换原件。

```sh
sha256sum -c saymargin_panel.sha256
sha256sum -c saymargin_calibrate.sha256
sha256sum -c saymargin_run.sha256
node "$MATCH/saymargin_sensor.cjs" --selftest
python3 -IB "$GATE/saymargin_decide.py" "$VM_ROOT" --selftest
```

- MATCH 只放 saymargin_sensor.cjs、saymargin_core.cjs、sayroute_echo.cjs。自检对静音执行三种变换，另对重复 8 个整数边界的信号计算半幅与加噪结果。半幅 SHA256 为 `8cc4bd918a8c2f44847889cd178d62ca85460732b72d85c7aa3052b16078d1e8`，加噪为 `53132658373e5472d239b91898a2c45cb070b04131e1759b0825c266316a5317`。截幅 1,534 个样本。
- GATE 只放 saymargin_decide.py、audcard_gate.py、hia_draft.py、meta_source.py。VM_ROOT 沿用已封存的 hia-vm-sources.sha256 与 hepta 运行时。自检包括 589 次表比较、12 次排序和 24 次越界拒绝。新 HIA 函数对每个错误表项读入四个现有槽，遇到支配关系将相应槽改为 10，其他槽保持原值。把间隔加一后使用正整数分式交叉相乘，双零时取 1/1。单个代价不超过 2²⁶，每项乘积最多 2⁵⁴，小于 i64 上界。独立 Python 标量式使用原始有符号间隔复核。
- CUSTODY 放 saymargin_select.cjs、saymargin_custody.cjs、saymargin_judge.cjs、saymargin_panel.json、sayroute_panel.json、saycomp_panel.json。只有此处可读原始波形及清单。保留初次运行的失败或不一致。

## 原始包

按[历史保管入口](saycomp_run_zh.md)取得固定版本的 train.csv、val.csv、test.csv 及[选择器](saymargin_select.cjs)中 TREES 指定的十八份非递归 Git 子树 JSON。对应目录名加 .json 存放到 META。所需数字与既有拒识词同前，新增 yes、forward、digit、backward 四个子树。选择器使用 CSV 中所有类别验证新词排序。

按 [exam 的 216 个 Git blob](saymargin_panel.json) 查子树条目，原路径为 dataset、对应词目录和条目路径。GitHub fetch_file 以 base64 编码取回，去传输换行后解码并按小写 blob 标识保存到 BLOBS，不加扩展名。保管脚本复核 Git 字节身份、32,044 字节单声道 16 kHz PCM，按独立 SHA256 次序打散，然后用原有半带滤波转成匿名 8 kHz。新的查询包不能传回校准进程。

```sh
node "$CUSTODY/saymargin_select.cjs" "$META" | cmp - "$CUSTODY/saymargin_panel.json"
node "$CUSTODY/saymargin_custody.cjs" --pack "$BLOBS" > originals
node "$CUSTODY/saymargin_custody.cjs" --strip < originals > queries
sha256sum originals queries
wc -c originals queries
```

标准对象包和匿名包的大小分别应为 9,239,186 和 4,609,226 字节。只把匿名查询传给 MATCH，无需把任何保管材料传入 GATE。

## 匹配和决定

以下四个摘要分别绑定已校准模型、匿名查询、校准错误表和新声学结果。所有标准输出都使用单个 JSON 加 LF。声学文件和决定文件的摘要需要在评分前封存。

```sh
W=$(sha256sum weights | cut -d' ' -f1)
Q=$(sha256sum queries | cut -d' ' -f1)
T=$(node -e 'const t=JSON.parse(require("node:fs").readFileSync("audit","utf8")).front;console.log(JSON.stringify(t))' | sha256sum | cut -d' ' -f1)
cat weights queries | node "$MATCH/saymargin_sensor.cjs" "$W" "$Q" "$T" > acoustic
A=$(sha256sum acoustic | cut -d' ' -f1)
python3 -IB "$GATE/saymargin_decide.py" "$VM_ROOT" "$A" "$W" "$T" < acoustic > prediction
P=$(sha256sum prediction | cut -d' ' -f1)
sha256sum weights audit queries acoustic prediction
```

声学文件每档含 216 项 Q24 证据。noise 的每行依次是信号平方和、整数加噪后实际误差平方和、截幅样本数。按整批平方和之比的 10 倍常用对数计算实测信噪比。HIA 每条调用 rank 三次，静音另三次，合计 1,947 次。只有通过原正负门的证据才逐个读取校准表。每档七个候选都是整数离线提议，无授权，不能触发实际消费。

## 事后评分

在两份输出持久封存后由保管进程执行。下面 A 与 P 均使用此前的封存摘要。

```sh
node "$CUSTODY/saymargin_judge.cjs" audit acoustic prediction "$A" "$P" > report
sha256sum report
```

独立打分程序重算门控，检查 HIA 排序数、表比较数、各条件分母和拒绝包含关系。scores 中 total 和 groups 每组依次列数字正确、错槽、拒绝、已建模词误放及拒绝、新词误放及拒绝。coverage、falseKnown、falseNovel 给出分子和分母。failures 为匿名查询从零开始的下标。versusVeto 在同一条件内配对，versusClean 在同一方法间配对。weak 和 strict 按预案分别判断主比较与完整通过。三个条件共享 216 份录音，没有三倍独立样本。
