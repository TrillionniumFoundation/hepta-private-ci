# 双源盲测的本地运行顺序

先读[预案](audcard_protocol_zh.md)和[匿名源表](audcard_panel.json)。本组固定实现供独立实跑。V8 的纯算术核验检查了 8,000 种七位合法编码互异、十个七段图案以及十个双音信号在独立读出下逐个相同。未据此判定真实 Python 或语义任务已通过。

## 盲化边界

在隔离测试区新建若干空目录。只有资料保管进程能读取源包。PRED 目录仅放预测脚本和下表所列五份旧依赖，不放原始资料、标签、清单或评分脚本。建议提交前记录所有源文件和依赖的散列。固定的一行输入、输出都保留末尾 LF。若公开真值已进入预测进程，或任何预测由接触真值后的规则改写，此轮不能验收为盲测。

|进程|直接文件|Python 依赖|
|---|---|---|
|保管及事后计分|audcard_blind.py、audcard_judge.py、audcard_panel.json|标准库|
|盲推理|audcard_predict.py、human_digit.py、optical_bank.py、optical_weights.json、pen_motion_weights.json、pen_motion_v2_weights.json|NumPy|
|渲染|audcard_emit.py|标准库|
|独立收件|audcard_receive.py|Pillow，需支持 APNG|
|纯合成工件自检|audcard_check.py、audcard_emit.py、audcard_receive.py|Pillow|

建议 Python 3.12，NumPy 2.3.5 或同等版本，Pillow 10 以上。音频只调用旧版特征、动态时间规整和分组聚合，十类取最小代价，不调用含外部合成器的 Reader。无信号时拒绝。视觉从手工笔迹库渲染模板，对图像做部分居中，分别计算墨量、方向梯度和轮廓投影的归一化距离。各距离按 4096 取整，权重为 6、4、3，选择总距离最低的一个共同模板。空白则拒绝。此新读出未运行旧 optical_cell 的完整 HIA 或 θ 路径。重复输入在读出后复用同一提议。两项轮换试验重排对应列的实际读出。

## 合成自检和来源

```sh
sha256sum -c audcard_panel.sha256
sha256sum -c audcard.sha256
"$GUI_PY" -IB audcard_check.py
```

自检不读取源包，只在内存生成 40 对提交和撤销，共 320 个文件。用新建内存表测试 12 个拒绝例。图像文件为 156×36 灰度 PNG。动图为三个 250 ms 的 APNG 画面，显示前 2、5、7 个字符。WAV 为 8 kHz 单声道 16 位小端。每个数字 160 个声波采样和 40 个静音采样，频率按十进制数除以三的商和余数选择。接收器只用频带能量及笔画内采样、墨量、时长和文字格式恢复记录，不接触原声或图片标签。受控媒体不适用于通用不可信文件的防护。

使用 GitHub 连接器时，对固定 Git 树按对象号选取音频，再分别调用 fetch_file。简化取得过程如下，实际可分组取件。不得打印源包。用前先核对所有对象及大小。仅允许公开基准原件，不采集新语音。

```js
const catalog = await github.fetch({
  url: "https://api.github.com/repos/" + panel.audio.repo + "/git/trees/" + panel.audio.ref + "?recursive=1"
})
const tree = JSON.parse(catalog.content)
if (tree.truncated || tree.sha !== panel.audio.ref) throw Error("tree")
const paths = new Map(tree.tree.filter(v => v.path.startsWith("recordings/")).map(v => [v.sha,v.path]))
const source = {}
for (const row of [...panel.audio.rows, panel.image]) {
  const item = row === panel.image ? panel.image : panel.audio
  const file = await github.fetch_file({
    repository_full_name: item.repo, ref: item.ref,
    path: row.path || paths.get(row.sha), encoding: "base64"
  })
  if (file.sha !== row.sha || file.encoding !== "base64" || file.git_lfs_pointer) throw Error("blob")
  source[row.sha] = file.content.replace(/\s/g, "")
}
```

这里的 github 表示返回结构化正文的只读工具包装。源包为 JSON.stringify(source) 加一个换行。工具本身不联网。音频对象和图像包均留在隔离测试区，禁止将波形、盲化资料或名单加入研究分支。

## 正式试验

以下示例中每个目录变量都是访问隔离测试文件的绝对路径。记录所有退出码。遇到格式或运行失败应保存原因，不得跳过再换题。首次冻结后脚本若需修正，应保留旧版和失败原因，标明是否已经接触评分结果。

```sh
set -C
set -e
python3 -IB "$CUSTODY/audcard_blind.py" < "$SOURCE" > signal
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 "$NUM_PY" -IB "$PRED/audcard_predict.py" < signal > prediction
P=$(sha256sum prediction | cut -d' ' -f1)
python3 -IB "$EMIT/audcard_emit.py" "$P" < prediction > media
M=$(sha256sum media | cut -d' ' -f1)
"$GUI_PY" -IB "$READ/audcard_receive.py" "$P" "$M" < media > receipt
R=$(sha256sum receipt | cut -d' ' -f1)
printf '%s\n' "$P" "$M" "$R"
```

在计分前将三份摘要留在独立记录中，优先提交到指定分支。介质包只含合成的四类输出。该消费者对每题独立使用内存 SQLite 表，重复保存和撤回必须返回原记录，且不增加写入次数。正确性标签与应用身份无关。收到并成功撤销的错误语义仍计为错误投递。

```sh
cat prediction media receipt "$SOURCE" | python3 -IB "$CUSTODY/audcard_judge.py" "$P" "$M" "$R" > report
```

计分进程确认三份原件的摘要与前驱关系，重新生成匿名输入并确认其摘要，然后才读取测试类别。报告每臂 40 条，并列出失败序号与原因。缺件臂的 abstain 是预期行为。主臂任何拒绝、错误或恢复失败均阻止通过。跨进程传递与散列不能独自证明独立观察者或外部业务获益。
