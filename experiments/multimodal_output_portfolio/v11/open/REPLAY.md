# 复算与实际推理

所有命令从本目录执行。要完整重跑时先做独立副本。目录中的 .json 与 .jsonl 是证据，命令应把新输出写至副本。脚本要求 Python 3.10+，本次使用 Python 3.12.16、NumPy 2.3.5、Pillow 13.0.0、FFmpeg 7.1.6（含 flite、libx264、AAC）、ffprobe、Tesseract 5.5.0 英语、DejaVu Sans。PocketSphinx 接口针对 libpocketsphinx.so.3 与 libsphinxbase.so.3，不能直接替换为新版 ABI。不同程序版本可能改变字节、识别结果和浮点末位。

## 离线复算与单例

~~~sh
export OPENBLAS_NUM_THREADS=1
python3 -B -m unittest discover -v
python3 -B score.py > /tmp/open-results.json
python3 -B audit.py > /tmp/open-audit.json
python3 -B event.py > /tmp/open-fit.json
python3 -B repairs.py
python3 -B film.py /tmp/hepta-open-media draft edit location --only 8 9
python3 -B inspect_media.py /tmp/hepta-open-media draft edit location --only 8 9
~~~

单元测试用已归档识别文本与回执重算全部策略，并用 FFmpeg 和 Tesseract 实际重解码 009。另两条推理命令仅渲染与检查 008 和 009，目标路径中同一编号不得已存在。数字模型的实数预测可从 numerical.json 读取。event.py 独立重训全部模型，随机投影及标准化均由代码固定。后续分配只使用保留的连续预测与原始输入。

## 源数据与两个外部语音模型

[Gapminder](https://www.gapminder.org/data/documentation/) 数据经 [Vega](https://github.com/vega/vega-datasets/blob/main/data/gapminder.json) 取得。[语音诊断模型](https://github.com/cmusphinx/pocketsphinx/tree/main/model/en-us) 来自 CMU PocketSphinx，许可见该模型的 README 与 CMUdict 声明。这里仅保存可核验的识别结果和对象标识，不捆绑外部模型。本次通过 GitHub 连接器获取文件，逐个核验 Git 对象。下列等价下载入口供允许直接访问 GitHub API 的机器使用。

~~~sh
python3 -B fetch.py /tmp/hepta-open-sources
python3 -B corpus.py /tmp/hepta-open-sources/gapminder.json > /tmp/open-inputs.json
cmp inputs.json /tmp/open-inputs.json
~~~

另外按 [V10](../../v10/generation/README.md) 的 asr_build.py 与 second_asr.py 在两个空目录准备 whisper-cli 和 base.en.bin。这里复用了 Linux 主机上的该版本二进制和权重。英文权重 SHA-1 为 137c40403d78fd54d454da0f9bd998f78703390c。每组的 *_asr.jsonl 首行列出执行文件摘要，后续各行保存臂名、编号、转录与对应原始 WAV 的 SHA-256。解码器无提示、不使用答案词表。

## 从生成开始重放

如果只重建归档的多媒体，直接跳过两条 draft.py 命令。重新推理需要本地 Ollama 已载入 qwen3:8b 且摘要满足检查。第一次和第二次分别生成 60 条。drafts.jsonl、edits.jsonl 第一行分别记录模型与完整摘要，后续依次保存编号、文字、请求摘要、生成词元数、实测秒数与停止原因。请求为本地 HTTP，材料限于所列两期事实与先前生成文字。本次 Qwen 与 Whisper 位于 Linux 工作机，媒体及第二套识别器位于本地 CPU。未向外部推理服务发出请求。

~~~sh
python3 -B draft.py 0 60 draft > drafts.jsonl
python3 -B draft.py 0 60 edit > edits.jsonl
python3 -B event.py > numerical.json
~~~

在独立副本重跑。设置 OUT 至全新目录，MODEL 至 fetch.py 输出目录中的 model。对全部七组都可实际渲染再逐一解码。batch.py 使用排他性创建，先将该副本中的旧回执移入备份目录。这些命令只调用本地处理程序。

~~~sh
OUT=/tmp/hepta-all-media
MODEL=/tmp/hepta-open-sources/model
mkdir archived
mv *_media.jsonl *_aac.jsonl archived/
for P in draft template
do
  python3 -B film.py "$OUT" "$P"
  python3 -B inspect_media.py "$OUT" "$P" > "${P}_media.jsonl"
  python3 -B secondary.py "$MODEL" "$OUT" "$P" > "${P}_aac.jsonl"
done
python3 -B batch.py "$OUT" "$MODEL" edit
python3 -B batch.py "$OUT" "$MODEL" event exact
python3 -B batch.py "$OUT" "$MODEL" patch --cache edit
python3 -B batch.py "$OUT" "$MODEL" location --jobs 2
python3 -B repairs.py --render /tmp/open-final-three "$MODEL" > repair_media.jsonl
~~~

复用限定为同编号、同文字且四件文件的字节摘要全部通过。exact 中有 59 条复用了 event 的成片与对应压缩语音转录，patch 中有 56 条复用了 edit。解码器存在历史依赖的可能，复现实验时保持相同顺序与分组。每个 *_media.jsonl 记录四份 SHA-256、帧数、几何与音频校验结果、静帧及视频末帧 OCR。每个 *_aac.jsonl 绑定实际成片的 SHA-256、转录、组别及编号。

若重做 Whisper 转录，可在新的纯脚本副本中给出 CLI 与 WEIGHTS 的绝对路径。每次调用会新建 recognition 目录。以下使用独立工作目录，禁止复用现有输出目录。

~~~sh
for P in draft edit template event exact patch location diction
do
  D=$(mktemp -d)
  cp speech.py slots.py corpus.py inputs.json event.py numerical.json drafts.jsonl edits.jsonl "$D"/
  python3 -B "$D/speech.py" "$CLI" "$WEIGHTS" "$P" > "${P}_asr.jsonl"
done
python3 -B score.py > results.json
python3 -B audit.py > audit.json
python3 -B wording.py > wording.json
python3 -B repairs.py > repairs.json
~~~

若重新推理造成了不同的文本或媒体，需要完整重做回执与转录。不能将新的语音和旧文件的识别混合。按 [盲评指南](BLIND.md) 可继续生成线下评审包。
