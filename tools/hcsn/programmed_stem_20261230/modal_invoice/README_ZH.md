# 从手写数字到两行票据小计

[invoice.mjs](invoice.mjs) 把两行各两位的手写整数先交给 [modal_joint](../modal_joint/README_ZH.md)，再用 [arithmetic_cell](../arithmetic_cell/README_ZH.md) 的 F32 权重逐位加减。运算符由调用方指定。输出为候选金额，带逐列进位或借位。可以单独重写一个数位、撤回结果或撤销更改。全程只读本地权重，不联网，不需要设备权限。

**本版预设的保留条件未通过。** 官方笔迹测试拆分组成 874 组模拟票据，默认 guarded 只算出 97 组，低于预设的 100 组。其中 10 组读错金额，算术头却给出完全符合已读金额的结果。研究接口保留冻结配置，便于复查失败。它不能核定真实票款或触发付款。

## 浏览器调用

```js
import {openInvoice} from './invoice.mjs'
import {examples} from '../modal_digits/examples.mjs' // 只用于演示
const reader = await openInvoice()
const doc = reader.create({op:'add',policy:'guarded'})
const pair = (a,b) => [...examples[a],
  ...examples[b].map(s => s.map(([x,y]) => [135+x,y]))]
const a = doc.putRow(0,pair(3,8),0)
const b = doc.putRow(1,pair(6,7),a.version)
console.log(b.amounts,b.answer,b.trace) // 38 + 67 → 105
const editing = doc.beginEdit(1,1,b.version)
console.log(editing.answer,editing.revoked) // null, 2
const revised = doc.replaceDigit(1,1,examples[2],editing.version)
console.log(revised.answer) // 100
const restored = doc.undo(revised.version)
console.log(restored.answer) // 105
doc.withdraw(restored.version)
```

- 笔迹按屏幕坐标提供，横向向右、纵向向下，每次抬笔后开始新的 [x,y] 点数组。putRow 固定要求两个分离的字，保留前导零。replaceDigit 只收一个字。两者可在版本号后传入 {orientation:'inverted'} 校正已知倒置，未知朝向用 unknown 拒判。行与列均从 0 开始。
- 文档初始版本为 0，每次有效写入都换新版本。先在落笔时调用 beginEdit，立即去掉旧答案及其进借位。再在完成输入后用同一行列提交 replaceDigit。这两次操作合为一次可撤销的编辑。也可直接提交完整的单字替换。内容无法识别时该位变成未知，旧答案仍然撤回。revoked 表示本次取代的、有答案的旧版本。
- 必须提供当前版本。过期输入、非法索引或与正在编辑的数位冲突时返回 rejected，不修改状态。可用 snapshot() 读取当前不可变快照。渲染器应只展示最新版本，替换时清空先前文本和轨迹。模块无法删除调用方已经保存的旧快照。
- undo 恢复较早的读出并重新执行，最多保留八次修改。内存历史只含读出的数位和理由。withdraw 清空文档和撤销历史。没有保留原始坐标、像素或指针事件。每个文档的运算符固定为 add 或 sub。
- status 为 hypothesis 时 answer 是规范十进制字符串，可能带负号。其余情况 answer 为 null。amounts 对应两行，slots 依次为首行十位、首行个位、次行十位、次行个位。authority 固定为 DENY_ALL，external_actions 固定为 0。

## 执行器对照

编译原行收缩版权重一次。每次计算通过 routeColumns 调用实际的 digit 读出，trace 顺序记录 pass、place、x、y、incoming、digit、outgoing 和 minMargin。38 加 67 时，个位读入 8、7、0，送出 5、1。十位接收 3、6、1，送出 0、1，得到 105。38 减 67 首轮末列有借位，交换操作数再算绝对值，得到 −29。第二轮标记为 magnitude。

[合成对照](SYNTHETIC.json) 对 00 到 99 的全部有序对执行两种运算。20,000 个答案与独立整数参考相同，共 49,900 次数位调用。把权重全清零后 20,000 个全部拒答。将加法最低比特整行反号后，10,000 个加法全错且最小绝对分数仍至少为 0.999。该值只衡量输出离符号边界的距离。实际文档绑定原权重，导出的 columns 供离线故障对照使用。

## 实笔测量的范围

先在 1,495 条旧开发输入上比较裕量，再锁定[三档读出、顺序和验收条件](PROTOCOL.json)。锁定后才载入 UCI 官方的 pendigits.tes，文件摘要和 pen_cell.py 的 TEST_SHA 一致。官方 3,498 条原生八点按历史笔迹直接头读出，2,990 条正确，整个预测序列的摘要与旧版 paired_literal 一致。旧任务曾公布这一原生测试结果。本轮接收门、双位组合和票据规则未用这些测试样本调参。

按固定种子打乱源顺序，取前 3,496 条，每四条组成一组，不重用，最后两条不参加主统计。每个字把纵坐标变为 100−y，作为一笔，第二位向右移 135 个单位。相同的 874 组分别测加、减与三档门。**真实来源只覆盖孤立笔迹**。双位行、算式及模拟更正均为研究构造，不能当作真实票据或真实用户交互。加减两次共享输入，不能合计为 1,748 组独立观测。

- joint 沿用原判决。
- guarded 要求笔顺首选支持该字且分差至少 2。普通匹配还要求图形分差至少 0.016。互补读出仍受原闭环和倒转双路约束。
- strict 仅保留原双路直接匹配，并要求笔顺分差至少 4，图形分差至少 0.016。

## 执行一致仍会出错

[原始汇总](REPLAY.json) 中每档的加减两臂逐一记录。下表每行以一次运算的 874 组为分母。两种运算的正确、错误和拒判数在此次组合上恰好相同。

|接收门|单字正确 / 错 / 拒|票据正确|票据总额错|拒判|覆盖率|已输出中总额错|
|---|---:|---:|---:|---:|---:|---:|
|joint|2361 / 141 / 994|180|43|651|25.51%|43/223，19.28%|
|guarded|1971 / 58 / 1467|87|10|777|11.10%|10/97，10.31%|
|strict|1583 / 30 / 1883|41|0|833|4.69%|0/41|

所有已输出答案都与已识别的两行金额算术一致。每个错误总额的执行分数也都至少达到 0.999。joint 的 43 例中 40 例错一位，3 例错两位。加法有 8 例改变了个位传向十位的进位，减法有 4 例改变该借位，另有 8 例改变正负号判定。guarded 仍有 3 例减法改变正负号判定。这里正负号指是否带负号，零归入非负。

保留 guarded 的条件是加、减各至少算出 100 组，且已输出中的总额错误率均低于 joint。只满足了第二项。strict 接受的 41 例里没有错误，但同批单字仍有 30 个错误被接受。不能把这次组合上的零错当成风险上界。

## 原始笔迹重写和撤销

只选**恰好一位与真值不同**的组，分别统计已经读错与单一拒判。评测程序用真值定位该位，从固定洗牌顺序中该组之后取第一条同标签原始笔迹，必要时回绕。没有根据识别结果挑选替换笔迹。每组只试一次。这个设置给了正确的目标位置和类别，无法反映用户能否自行发现错误。

|接收门|初始问题|尝试|替换后正确|替换后错误|替换后拒判|
|---|---|---:|---:|---:|---:|
|joint|单错|40|25|3|12|
|joint|单拒|308|188|17|103|
|guarded|单错|10|5|0|5|
|guarded|单拒|270|124|4|142|
|strict|单错|0|0|0|0|
|strict|单拒|171|65|1|105|

加减两臂都对每次更正先发出撤回状态，核对过期写入被拒绝，再提交替换，最后撤销。每次均恢复原来的金额、读出理由、状态、答案及进借位轨迹。原来的读出若有错，撤销也会恢复该错。撤销保证的是可复原性。

## 错误抵消的补充估计

主样本没有发生金额读错而总额碰巧相同的情况。另取每档在 3,496 个位置上实际得到的有符号误差分布，假设四个位独立有放回抽取。若任一位拒判则拒判全组。设四个已读数字的误差依次为 a、b、c、d，总额误差为 (10a+b) ± (10c+d)。用整数卷积计算所有有序重组的频数。

|接收门|已输出中加法错|已输出中减法错|加法抵消|减法抵消|
|---|---:|---:|---:|---:|
|joint|20.66%|20.61%|0.0488%|0.0949%|
|guarded|10.94%|10.92%|0.0099%|0.0312%|
|strict|7.23%|7.20%|0.0007%|0.0299%|

抵消率也是以已输出为分母。这是独立重组假设下的计算，沿用原位置的判断，未重新执行每种拼合，也未测量同一书写者的错误相关性。它仅用于检查总额比较可能遗漏的语义错误。

## 复算

```sh
node verify.mjs | cmp - SYNTHETIC.json
node verify.mjs "$PEN_TEST" | cmp - REPLAY.json
```

使用支持 ES 模块的现代 Node.js，需相邻的 modal_digits、modal_joint、arithmetic_cell。PEN_TEST 指向未经重排的 pendigits.tes。程序核对源文件与数据摘要，无下载步骤。运行时只输出合成示例和汇总统计。测试在 Node.js 中完成，未测试真实触屏、扫描票据或财务场景。

笔迹来源为 Alpaydin 与 Alimoglu 的 [UCI Pen-Based Recognition of Handwritten Digits](https://doi.org/10.24432/C5MG6K)，采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。复算取自[公开存档](https://github.com/rymc/n2d/blob/6c359365601f4389d1d23a28f1f43619187a4ece/data/pendigits/pendigits.tes)，未分发原始样本。
