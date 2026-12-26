# 新地名复核的重放

本目录独立执行测试，避免将本组 1952 至 2007 的年份词法扩展带回旧实验。先读[冻结范围](PROTOCOL.md)，再按[上一级复现环境](../REPLAY.md)准备 Python 依赖、FFmpeg 与字体、OCR、两个外部语音模型。检查清单既包含本目录的输入和程序，也包含当时使用的上一级程序。

~~~sh
sha256sum -c LOCK.sha256
OPENBLAS_NUM_THREADS=1 python3 -B -m unittest discover -v
python3 -B check.py > /tmp/hepta-fresh-recomputed.json
~~~

如果需要复查来源，取 [Gapminder 公开表](https://github.com/jennybc/gapminder/blob/main/inst/extdata/gapminder.tsv) 的原始 TSV，保持换行与编码。trial.py 按 Git 对象号验证字节。文件与旧语料不共用年份。只取人口，所有题按绝对相对变化最近整数报告。

~~~sh
python3 -B trial.py /tmp/gapminder.tsv > /tmp/hepta-fresh-inputs.json
cmp holdout.json /tmp/hepta-fresh-inputs.json
~~~

重新渲染须在独立副本执行，保留上一级目录及程序结构。输入与已冻结文件保持不动。两个模板下的静帧相同，因句子长度不同，动画进度以各自波形总长度的比例计算。MODEL 指向上一级 fetch.py 获取的 model 目录，CLI 与 WEIGHTS 分别指向 whisper-cli 和 base.en.bin 绝对路径。每条语音由同一 Flite 声线重新合成，只有 WAV 字节与成片回执一致才允许进入汇总。

~~~sh
export OPENBLAS_NUM_THREADS=1
OUT=/tmp/hepta-fresh-films
for P in year place
do
  python3 -B media.py "$OUT" "$MODEL" "$P" 2 > "${P}_media.jsonl"
  python3 -B oral.py "$CLI" "$WEIGHTS" "$P" > "${P}_asr.jsonl"
done
python3 -B delivery.py "$OUT" > delivery.json
python3 -B check.py > results.json
~~~

media.py 在未使用的输出目录生成四件套。读取视频解码灰度帧，测量两根条形的运动，用 Tesseract 分别读静帧与末帧，用解码波形与原 WAV 对照。两个相互独立的 PocketSphinx 实例按相同样本顺序分别接收原始 PCM 与解码 PCM，不按当前行提供语义提示。oral.py 按组新建 readback-year 或 readback-place 目录。与扩充数据同样，两个模型的转录用同一规则评分。

结果里的 slot_hits 四行依次为文字、Whisper 原 WAV、PocketSphinx 原 WAV、PocketSphinx 解码成片，五列依次为地点、指标、年份顺序、方向、百分比。pairs 中四个数字依次表示相应两个识别检查均过、仅左项过、仅右项过、均不过。通过表示恢复事实，不要求两份文字逐字相同。
