# 浏览器离线英语词语音

speech.mjs 可以单独加载。把 modal_words 的合成声道和原 F32 权重带到 JS，在内存里从音素、动作时长和重音驱动 16 kHz 单声道语音。声源为合成脉冲和气流噪声，不使用录音、真人音色、训练模型、系统语音服务或网络。模块不播放声音。

在 V8 验证中，**41 / 41 条完整 WAV 的 SHA-256 与原版发布记录相同**。这说明波形复现成功。人能否听明白以及是否听清候选语气是另一个问题，应保留文字状态。

## 五个接口

```js
import {openSpeech, checkIntervention} from './speech.mjs'
const voice = await openSpeech()
const record = {
  status:'hypothesis', answer:'Mira Lake',
  authority:'DENY_ALL', external_actions:0
}
if (voice.canSpeak(record)) {
  const clip = voice.fromAnswer(record)
  console.log(clip.spoken, clip.sampleRate, clip.samples.length)
  // Maybe Mira Lake. 16000 23360
}
const test = voice.say('What name?')
```

1. `await openSpeech()` 初始化一次，加载字典和位型，展开 98,304 字节的 F32 小端输出头。每次加载核对校验和。有 Web Crypto 时还会核对词序与原头联合 SHA-256。verified 只表示这一步摘要校验成功。支持原生 ES 模块、BigInt 和类型化数组的 JS 环境即可。vocabulary 为 37 个可用词的冻结数组。
2. `voice.canSpeak(record)` 检查一条上游查询记录是否支持，不合规则返回 false。不会生成音频。
3. `voice.fromAnswer(record)` 保留原语音接口的授权门和有限名称集。必须有 authority 为 DENY_ALL 和 external_actions 为数值 0。可以把 web_organ 的 query 结果直接交给 canSpeak 后再调用。hypothesis 必须精确命中下列双词名，发音保留 Maybe。非候选还要求 answer 为 null，按下表发声。没有通过门的输入会抛出 RangeError，不会自动改读别的答案。
4. `voice.say(text)` 为独立语音测试，接受词表内一至五个词，忽略大小写，词间单空格，末尾可以加句号或问号。可以读组合词 Pine Crown，不能由此把组合词用作获准的事实输出。该方法不会自动加 Maybe。
5. `checkIntervention()` 在临时副本中把 Crown 的输出列换成 Mark，核对运动指令、波形与还原。只用于回归测试，正常发声不调用它。

两种发声方法均返回 spoken、sampleRate、samples、wav、q24Calls、authority 和 external_actions。wav 是 Uint8Array 的完整 PCM16 WAVE，samples 是按 32768 归一化的 Float32Array。调用是同步的。页面有较严格的响应时限时可以在模块型 Worker 内执行。每句话重新初始化，无前一句的声道历史。

|状态|发音文本|
|---|---|
|declined、unwitnessed|Not enough evidence.|
|conflict|Conflicting answers.|
|budget|Too many paths.|
|signature|Please repeat.|

支持的名称为 Mira Lake、Amber Crown、Silver Mark、Lark City、Cedar Centre、Lumen Works、North Harbor、Aurora Republic、Amber Mill、Silver Port、Cedar Union、Opal Handbook、Cloud Recorder 和 Pine Works。中文、未列出的英文答案、inactive、rejected 和 withdrawn 未纳入此语音协议。页面可以保留上游文字和独立的四轨状态标记。

## 生成过程

- 按原 16 × 12 × 128 排列存储 24,576 个 F32。实际仅有 19 种 32 位位型，字典索引可无损恢复。模型文件中没有 WAV、短语音频缓存或测试音频的散列表。
- 用双精度计算源事件和查询事件的边界、门控与投影。每个词至多十二个十六位控制字，分别给出音素、五毫秒单位的时长、重音和过渡宽度。末词延长，跨词连接不重置声道。
- 逐毫秒构建共振峰、增益、湍流和重音八维轨迹。Q24 插值的加权和不超过 2 的 48 次方，JS 数值可精确保存该整数。用 PCG64 顺序生成声门强度和两路高斯噪声，保持原种子和每句话的重置次序。
- 共振声道用三个随时间变化的共振峰和两个固定峰。对有声激励与湍流分别使用 512 采样窗、64 采样步长的频域滤波，重叠相加后整句压缩和量化。字表和声道参数来自原项目的手写代码，未进行训练。

## 对照与边界

从相邻 modal_words/RESULTS.json 读取 41 条既有长度和完整 WAV 摘要。范围是 14 个名称、14 个带 Maybe 的候选、5 条提示和 8 个未登记的词对组合。全部长度与摘要一致，合计 868,784 个采样、171,808 次 Q24 算术插值。每个 Float32 采样反算都与相应的 PCM16 一致。另核对 19 条获准记录、12 条无效记录和 8 个无效独立文本输入。

换列干预改变 144 个 F32，Amber Crown 的 WAV 逐字节变为 Amber Mark。其余 127 列的离散运动计划不变。还原后整个头逐字节相同。原矩阵绝对分数最小值向下取至百万分位为 0.945302。

原版 [逐句重新初始化的外部识别结果](../modal_words/FRESH.json) 中，限制短语的识别器读对 30 / 33，允许自由词序时只读对 6 / 33。前一种设置也曾把 Maybe Mira Lake 识别成 Mira Lake。这里沿用原始音频，没有新的识别器测试、真人听感或泛化证据。不应单靠这条语音传递不确定性或确认事实。

## 复算

运行时仅需 speech.mjs。复验另需同一项目的 modal_voice 和 modal_words 目录。在本目录执行。

```sh
node build.cjs
node verify.mjs | cmp - RESULTS.json
```

构建脚本先核对原始文件摘要，再由原头和手写参数重建数据段。缺省只核对，显式使用 --write 才更新 speech.mjs 的数据段。测试器从原发布记录取参考摘要，任何一条不符都会打印差异并失败。

本次在 V8 内存环境执行相同 JS 主体，测试器替代模块装载、文件、散列与解压接口。独立核对了原始头和每条 WAV 摘要。未直接运行 Node CLI、浏览器播放、原生 HIA 或原 Python 生成器。跨引擎的数学函数舍入可能改变少数 PCM 字节，应在目标环境重新执行摘要测试。
