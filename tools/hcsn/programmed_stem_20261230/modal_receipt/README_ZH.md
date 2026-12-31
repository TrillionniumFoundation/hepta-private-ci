# 手写小计的同步票面和英语读音

[receipt.mjs](receipt.mjs) 从两行手写数字出发，以整数百分位相加或相减，再生成带小数点的小计、英语合成 WAV 和逐字高亮的 SVG 时序。手写 38 和 67 时展示 0.38 + 0.67 = 1.05。读音为 “Maybe, zero point three eight, plus zero point six seven, equals one point zero five, maybe”。每个数字单独发音。这里的两位输入均表示 0.00 至 0.99，单位固定，未处理币种或任意小数精度。

[原票据程序](../modal_invoice/README_ZH.md) 已支持两位整数、进借位、更正和撤销。[原预览](../modal_preview/preview.mjs) 提供字形、状态与机器音码。[整词语音](../modal_speech/speech.mjs) 的有限词表缺少数字。本模块新增小数语义、数字读音、同一采样时钟和按版本撤回媒体。输出全部为候选或提示，不能据此核定票款。

## 在本地生成可播放样例

```sh
node example.mjs sample
```

指定一个不存在的输出目录。程序使用自绘合成曲线，写入 subtotal.wav、poster.svg、31 张 SVG 帧与 timeline.json。WAV 为 16 kHz、单声道、PCM16，时长 9.505 秒。时间表含 16 个发音区间和 15 个间隔。样例不会自动播放。导出的副本脱离了会话，后续撤回无法删除这些文件。

## 浏览器调用

```js
import {openReceipt,bindPlayer} from './receipt.mjs'
import {examples} from '../modal_digits/examples.mjs'
const reader = await openReceipt()
const q = reader.create({op:'add',policy:'guarded'})
const pair = (a,b) => [...examples[a],
  ...examples[b].map(s => s.map(([x,y]) => [x+135,y]))]
const a = q.putRow(0,pair(3,8),0)
const b = q.putRow(1,pair(6,7),a.version)
const handle = q.lease()
console.log(b.answer,handle.length) // 0.38+0.67=1.05，152080 个样本
const block = handle.slice(0,1024)
const copy = handle.exportCopy()
console.log(block.active,handle.checkCopy(copy)) // 0，true
const edit = q.beginEdit(1,1,b.version)
console.log(edit.status,handle.slice(1024,1024)) // withdrawn，null
const revised = q.replaceDigit(1,1,examples[2],edit.version)
console.log(revised.answer) // 0.38+0.62=1.00
const gone = q.withdrawVersion(revised.version)
console.log(gone.version,gone.sequence,gone.answer) // 4，5，null
```

- 输入沿用 modal_invoice 的屏幕坐标与分行要求。每次抬笔另开点数组，每行正好两位。支持 add 和 sub，保留原有的 joint、guarded、strict 三种策略。默认 guarded 在原票据实笔实验中未过保留线。数位有拒判时只给重写提示，不展示部分金额。
- 页面可调用 `const dispose = bindPlayer(q,img,audio)` 绑定已有的图片元素和带 controls 的音频元素。用户手动播放。换版时先暂停旧音频并释放旧 URL，再生成新画面。页面销毁时调用 `dispose()`。浏览器绘制受刷新率和音频时钟精度限制。
- 无 DOM 的调用者可用 `handle.frame(sample)` 取得对应 SVG，或用 `handle.slice(start,limit)` 取得 Float32 样本、SVG 和实际起止位置。区间左闭右开，以样本数为单位。每块最多到下一个图像切换点，下一块从返回的 end 开始。active 为 −1 表示静默间隔。
- version 对应票据内容版本，sequence 对应每次展示状态变更。beginEdit 在重写开始时撤销旧展示，replaceDigit 后产生新版本。withdrawVersion 仅撤回指定当前版本的媒体，保留票据内容及编辑历史。它保持 version、增加 sequence，重复撤回同一版本不重复生成。withdraw 则清空票据及撤销历史。undo 重新计算并产生新版本。
- 状态变更后，旧句柄不再给帧、音频块或副本，checkCopy 也不再通过。此前已交付的音频样本、已复制的旧快照或其他独立播放器无法远程收回。调用方应检查 current() 并在修改时清空自己的缓冲。当前版本检查只比较本地生成结果，不能认证外部来源。
- 运行时只需要本目录的 receipt、view、voice、weights 四个 ES 模块及相邻的 modal_invoice、modal_joint、modal_digits、arithmetic_cell、modal_preview。浏览器无需 Python、服务端语音或录音。authority 固定为 DENY_ALL，external_actions 固定为 0。

## 真实权重与同步方式

1. [编译程序](compile.py) 先由原程序重新编译 [modal_voice 的 49,152 字节 F32 头](../modal_voice/HEAD.json)，要求与原件完全相同。再向七个原来未发声的地址直接写入 maybe、point、plus、minus、equals、retry、withdrawn。只改变 568 个系数。原有 dash 保留，减法及负号使用新的 minus 地址。128 个地址中其他 121 列的全部控制位保持原值。
2. [发声程序](voice.mjs) 展开 [数值权重](weights.mjs)，按原双状态源脉冲、七位查询门与 12 行输出恢复音素和时长。每个程序至多八段，持续时间以 5 毫秒计。随后用 Q24 插值、带分数相位的声带脉冲、程序噪声和时变共振滤波合成声音。浏览器用 JavaScript 实现同一数值语义。没有真人录音或预存单词片段。
3. 候选语音首尾各有一个 maybe，对应预览头的首尾候选标记。负数带正负号读音。拒判只读 retry，撤回只读 withdrawn。语音控制符 @、.、+、~、=、!、% 依次对应七个新增发音。机器音码没有混入人声。
4. [票面](view.mjs) 从原预览头的墨迹字流取出金额、标点和首尾状态的实际路径，按小数点对齐。主机负责版面、中文提示及当前发音的高亮。每一发音区间由该段生成的 PCM 长度决定，发音之间留 1,920 个零样本。时序帧显示当前符号和音频能量条。符号高亮覆盖整段声源程序，其内部仍含短时闭塞或静音。票面显示的是模型输出，原手写坐标不会画回图中。

## 核验及失败

[同步测试](RESULTS.json) 逐样本比对 1,315,440 个 Float32 流样本与完整 WAV 的 PCM16 数据，检查 137 个发音区间和 260 张帧。票面金额经过独立的单字符墨迹表逐帧读回。调换音频或画面、截短 WAV、偏移一拍和回放撤回前版本等 18 个异常均未通过本地副本检查。10 个过期句柄全部失效。中途编辑 67 为 62 后，金额从 1.05 变为 1.00，撤销可恢复原波形，但原版本仍失效。单独将小数点列替换成加号列，改动 66 个 F32 后，1.05 的波形变成原来的 1+05。

[独立声学复验](CROSS.json) 使用原 Python 声源、完整 HCSN 前向和 HIA 原生 Q24。24 个不同输入的 WAV 与 JavaScript 逐字节相同，125 段时标和 219,674 次标量插值均对齐。十个隔离数字和完整十位串还与未编辑的原程序一致。未提供段数的能量切分器在 24 个输入上均得到相同段数。此项不验证切界精度或内容。

|有真实切界的数字读回|隔离数字|票据中的数字|
|---|---:|---:|
|旧版谐波合成模板，十选一|10/10|54/54|
|旧版真实录音权重 audio_cell，十选一|6/10|42/54|

后一个读头把票据内的 7 误读成 6 四次，2 误读成 4 四次，1 和 9 各误读成 5 两次。两个读头共享该项目已有的建模经验。票据数字有重复，且切界由评测提供。没有独立识别英语提示、小数点、运算词或否定状态，也没有人耳听辨数据。不能将程序一致等同于语音可懂。

[实栅格检查](RASTER.json) 用 librsvg 和 Cairo 渲染五张 SVG，核对加号、小数点、负号的高亮区域，以及撤回后金额色消失。播放器用事件和媒体元素替身检查，两个音频 URL 均释放。未验证真实浏览器播放、触控事件、声音硬件或屏幕逐帧同步。

**语义反例**来自自绘变体。joint 将目标 38 中的 8 读成 0。整条链条随即一致地显示和合成 0.30 + 0.67 = 0.97，真实目标为 1.05。即使每一个声画检查都通过，也可能忠实地传递错误输入。

## 复算

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B compile.py | cmp - weights.mjs
node verify.mjs | cmp - RESULTS.json
python3 -B cross.py | cmp - CROSS.json
python3 -B raster.py | cmp - RASTER.json
```

测试使用现代 Node.js、Python 3.12 和 NumPy。编译依赖相邻 modal_voice、stem_capacity 与原 HIA 模块。声学对照另需 voice_output、audio_cell.py 及已有的 audio_weights.json 和 AUDIO_LOCK.json。两份读头文件在其他位置时，用 --audio-root 指向所在目录。复验先核对这两个文件的摘要。原生 HIA 路径需项目已有的 Linux x86-64 Q24 支持。栅格检查需 Linux 共享库 librsvg、Cairo 和 GObject。中文显示建议安装思源黑体或 Noto Sans CJK。程序不下载依赖，材料只包含代码、合成输出权重和结果摘要。
