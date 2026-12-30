# 把候选名称和缺证状态合成整句英语

[逐字母发音](../modal_voice/README_ZH.md)能拼出名称。这里让 Mira Lake、Amber Crown、Silver Mark 等候选直接按词发音。整句共享声源、发音动作和音高轮廓。运行中不取回录音，不拼接词语音频，也不以识别器或预训练模型产生波形。

**首轮外部测量中，限制在 33 条给定短语内，识别器读对 31 条。允许 88 个词任意排列时只读对 5 条。** 后一种情况下，前三个重点名称均未完整读对。没有盲听数据，不能据此判断人的听辨率或自然度。

## 接口

在上一级目录可直接调用。输入为 1 到 5 个登记的英语单词，单空格分隔，句末允许句号或问号，忽略大小写。限制为 80 个 ASCII 字符。37 词词表见 [HEAD.json](HEAD.json)。返回单声道 16 kHz PCM16 WAV 字节。

~~~python
from modal_words import Speaker

speaker = Speaker()
answer = speaker.say("Mira Lake")
question = speaker.say("What name?")
assert answer[:4] == question[:4] == b"RIFF"

record = dict(status="hypothesis", answer="Amber Crown",
              authority="DENY_ALL", external_actions=0)
assert speaker.from_answer(record)["spoken"] == "Maybe Amber Crown."
message = speaker.from_answer(record, payload=True)
assert "base64" in message
~~~

将 [事实单元](../fact_port/README_ZH.md)的 `cell.answer(question)` 交给 `from_answer`。登记的 14 个英文名称允许以 hypothesis 进入发音，前置 Maybe 表示候选。若上游不给名称，按下表选择。候选与拒答状态并存、登记外名称、权限字段异常均抛出 ValueError。消息含文字、音频规格、长度、摘要和拒绝执行标记，可选 base64。无设备播放或外部动作。调用者仍须核对上游来源和版本。

|空答状态|说出的内容|
|---|---|
|declined 或 unwitnessed|Not enough evidence.|
|conflict|Conflicting answers.|
|budget|Too many paths.|
|signature|Please repeat.|

此接口只覆盖受限的英文词表。中文、生词和同形异读词尚未解决。直接调用 say 可以重组词语，不验证句法、事实或授权，重组不扩大 from_answer 的候选域。

## 权重和连续声道

[直接编译](build.py)按词指定最多 12 个动作，每个动作含音素序号 6 位、5 毫秒为单位的时长 6 位、重音 2 位、进入动作的过渡宽度 2 位。宽度选项为 5、12、26、48 毫秒，两侧受相邻动作的半时长限制。发音由作者手填。设计时查看了外部 CMU 词典中若干词的标音，未按测得的识别分数调整参数。测试的声学模型独立，发音知识并非完全隔离。

[运行器](./__init__.py)将词面变成 7 位地址。12 个源脉冲各代表一个时间位置，第二拍给出地址。复用 [HCSN 单块](../stem_capacity/README_ZH.md)宽度 2,048、深度缩放参数 30 的配置，激活 1,536 个单元和 16 个输出行。按已知源矩阵的逆、目标符号和门的对角增益直接写出 98,304 字节的 F32 头。只存同样的符号位表需 3,072 字节。推理从双状态递推、查询门和物理长度点积得到每个符号，不读取发音程序表。

[合成器](tract.py)汇总整句控制量，再推进声道。没有逐词合成后的声波接缝。每毫秒用 HIA Q24 插值更新三个共振峰、两个增益、噪声中心与宽度、重音强度。句末延长，词间轻微收短，重音调制音高与强度，句末升调或降调。复用 [直接声源](../modal_voice/source.py)的分数脉冲时刻、宽带噪声和五对极点滤波。4 毫秒步幅、32 毫秒窗进行重叠合成。只在全句末尾统一压缩与归一。此处是离线时序设计，没有声道生理精度或连续会话的验证。

[内部复验](RESULTS.json)覆盖 33 个固定短语和 8 个登记外的组合。物理分支共用 171,808 次原生 Q24 标量操作。直接词表加主机整数插值也能生成 41/41 条逐字节相同的 WAV。删去首拍后 24,576 个控制位中 1,363 个符号出错。只将 Crown 的发音改到 Mark，144 个 F32 系数改变。4 条相关输出逐样本变为目标，13 条无关输出未变。其余 127 个地址保留全部符号，恢复原列后头字节一致。声道效果不能归因于物理实现的精度优势。

## 外部声学测量

[外部读回器](ear.py)调用本地 PocketSphinx CPU 库。使用 [固定版声学模型和词典](https://github.com/cmusphinx/pocketsphinx/tree/f20ff1b7a5db64c5e892a798479e20df86e79a35/model/en-us)，未随本目录发布。只给识别器 PCM 和同一套候选语法。每条均无预期答案、词界、单独候选名单或预期词数。短语模式把 14 个名称、14 个带 Maybe 的名称和 5 条状态或提示放在同一张语法内。词模式允许 37 个词和 51 个干扰词的任意非空序列。两者都限制词汇，没有测开放听写。

[首轮逐句记录](ASR.json)包含 33 句、82 个参考词。精确匹配忽略大小写和句尾标点。词级编辑数是按词计算的插入、删除、替换次数之和，可能超过参考词数。

|条件|短语匹配 / 33|短语模式词编辑|自由词序匹配 / 33|自由词序词编辑|
|---|---:|---:|---:|---:|
|主版|31|5|5|60|
|固定音高和重音|30|7|4|59|
|关闭动作间插值|19|35|0|69|
|速度系数 0.86|28|12|4|69|
|整个波形反转|0|82|0|125|

主版短语模式的两个失败都是 Opal Handbook，带或不带 Maybe 均空输出。自由词序只正确识别 Lark City、Cedar Centre、Lumen Works、Not enough evidence 和 Conflicting answers。Mira Lake 被听成 the no the，Amber Crown 成了 amber try home，Silver Mark 成了 silver water。14 条含 Maybe 的候选无一整句读对，不能依靠这条语音保真传达不确定性。两种模式的纯静音均无输出。

**读回器有状态。** 首轮在同一解码实例上按固定顺序测五种条件，然后逆序重放主版。两种语法分别有 1 条、3 条转写不同，不能把这些次序差异当成声源改进。发现差异后，[逐句新建解码器](fresh.py)，声源和语法不动。[分开测量](FRESH.json)如下。

|条件|独立解码的短语匹配 / 33|独立解码的自由词序匹配 / 33|
|---|---:|---:|
|主版|30|6|
|固定音高和重音|30|4|
|关闭动作间插值|17|1|

此时限制短语表仍会把 Maybe Mira Lake 读成 Mira Lake，改变候选的肯定程度。保留上游文字状态和其他证据很重要，语音轨不能独立承担验证。

**放开名称搭配。** [另一个事后诊断](pairs.py)把 11 个首词与 13 个尾词自由配对，Maybe 可选，再并入 5 个状态或提示，共 291 种可能。仍在同一解码实例上按固定顺序处理。[原 33 条完整识别 30 条](PAIRS.json)，其中 Maybe Mira Lake 变成 Maybe Mira Mill。另 129 个未登记的词对只发裸名称，86 条完整识别，12 条空输出，31 条被听成其他词对。这些是同一批词的穷举重组。只用作声学实验，不代表上游事实或新词泛化。

## 复验

生成和内部复验需要 Linux x86-64、Python 3.12、NumPy、相邻 stem_capacity、modal_voice 及 [HIA 原生算子](../HIA_THETA_ZH.md)的同一检出。在本目录执行。

~~~sh
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -I -B build.py | cmp - HEAD.json
python3 -I -B check.py | cmp - RESULTS.json
~~~

外部测量另需 `libpocketsphinx.so.3` 与 `libsphinxbase.so.3` 的旧版 C 接口，其他主版本不兼容。使用同一份库时，二进制 SHA256 分别为 `2ada8b4176f7c518612e60b67d26446ceaa5a516e3ef7c4d5d50ee55d00d93d1` 与 `161d35cd30128e31f6caf59cdc0a3b26e55b2d121e0043d5152521aca1e8774f`。换库或数值环境可能改变转写。评测脚本核对八个模型和词典文件的 SHA256，不下载文件，也不把音频交给远端服务。将 PS 设为已检出的 PocketSphinx 仓库，执行下列命令从固定提交取出评测所需文件。

~~~sh
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
rev=f20ff1b7a5db64c5e892a798479e20df86e79a35
w=$(mktemp -d)
mkdir "$w/hmm"
git -C "$PS" show "$rev:model/en-us/cmudict-en-us.dict" > "$w/cmudict-en-us.dict"
for f in feat.params mdef means noisedict sendump transition_matrices variances
do
    git -C "$PS" show "$rev:model/en-us/en-us/$f" > "$w/hmm/$f"
done
python3 -I -B assess.py "$w" | cmp - ASR.json
python3 -I -B fresh.py "$w" | cmp - FRESH.json
python3 -I -B pairs.py "$w" | cmp - PAIRS.json
~~~
