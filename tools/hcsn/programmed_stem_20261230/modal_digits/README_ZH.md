# 单个手写数字的离线浏览器识别核

digits.mjs 接受一至八笔、合计不超过 4,096 点的一个阿拉伯数字。它用同一份输入分别检查笔顺和静态形状，二者一致且通过分数门才给出 0 至 9 的候选。没有采集控件、联网、持久化或在线学习，也不缓存上次输入。浏览器运行只需这一个 ES 模块。

## 调用

```js
import {openDigits} from './digits.mjs'
const p = await openDigits()
const strokes = [[[10,9],[94,9],[31,154]]]
const result = p.read(strokes)
console.log(result.status, result.digit, result.pen, result.optic)
// hypothesis 7 7 7
```

初始化时在内存里由手写权重规则复建两组头。请复用 p。read 同步运行，每点为有限数值 [x,y]，横轴向右、纵轴向下，抬笔另开一组。输入只需同一坐标系，无须自行压缩至八点。模块无 DOM 依赖，可在 Worker 中使用。每次只读一位，不拆分多位数。

- status 为 hypothesis 时 digit 是数值候选。检查 `digit !== null` 可保留零。unknown 表示拒判，digit 为 null。authority 固定为 DENY_ALL，external_actions 固定为 0。
- pen 和 optic 分别是两种读出的首选数字，无法计算时为 null。penMargin 和 opticMargin 是首选分数减次选分数。两者量纲不同，也不是后验概率。
- reason 取 match、disagree、weak、shape 或 invalid，依次表示通过、一致性不足、分数不足、几何不适用或输入格式无效。空画布、点、横线或越界数据都不能产生数字。可提示用户重写，不要自动确认。
- 另有对照接口 `p.pen8(xy)` 与 `p.optic8(image)`。前者只接收八个已经归一到 [−1,1] 的点，纵轴向上。后者接收 64 个按行排列、范围 0 至 16 的块计数，纵轴向下。两者返回 digit、score 和 margin，未经过交互层的一致性检查。

## 权重来源和交互适配

1. 从 pen_cell.py 的 STROKES 和 EXTRA 直接读取作者既有的网格路径。按原规则为环形笔画变换起点和方向，并展开倾斜与速度，得到 810 个原型。每个时刻输入位置、速度、对角投影和切向量。正负两路分别递推，保留边界、准备度和 27 模态正谱记忆，扣除边界通道的上一步传播。有限八步的记忆用八个脉冲响应系数展开。计算采用双精度。
2. 每个原型的 192 维中心 h 写成 2h 和偏置 −‖h‖²，取各类的最大仿射分数。启动时无需读取二进制文件。对照时把全部 155,520 个系数及偏置和 [paired_literal.npz](../weights/paired_literal.npz) 核对，最大绝对差分别为 1.71×10⁻¹⁴ 和 4.98×10⁻¹⁴ 以内，所有标签一致。
3. 静态支路复用 [光学直接头](../optical/transfer.py) 的 literal_clock_seed。由同一套原始轨迹各作两种笔宽布局，以 32×32 个子像素计算 8×8 块计数。水平与竖直扫描都经过成对递推，拼成单位化的 384 维向量，对 1,620 个原型作最大内积读出。该支路没有加载使用 3,823 张支持图的图扩散权重。两路共享作者几何和同一手势，不能当成独立的身份证据。
4. 屏幕输入去掉笔内连续重复点。笔顺支路按总弧长重采样八点，抬笔间的位移仍计入这条路径。极窄的竖笔用线性横向坐标，避免把指针噪声放大至整个格子。形状支路按真实线段长度取重心，保持抬笔的空白，笔高取 6.6，横向最多占 4.6。静态图笔尖半径 0.675。两个分支都不存储输入。
5. 两类首选必须相同。还要求形状余弦分数至少 0.55，笔迹平方距离至多 80，首二分差分别至少 0.1 和 0.002。这些是固定的交互筛选条件。无额外样本拟合。

## 实测与边界

|输入|数量|笔迹单独正确|形状单独正确|合并正确|合并错误|拒判|
|---|---:|---:|---:|---:|---:|---:|
|独立画出的两套屏幕曲线|20|19|20|19|0|1|
|倾斜、宽高比、点密度和扰动变体|240|221|222|202|1|37|
|反转笔顺与笔内方向|20|5|20|5|0|15|
|原笔迹开发集转屏幕单笔|1,495|1,267|1,178|1,032|40|423|

屏幕适配的实笔数据中，覆盖 1,072 / 1,495，已接受结果正确 1,032 / 1,072。最难的是 9，143 条中仅 34 条接受且正确，5 条错、104 条拒判。数字 4 有 13 条误接收。闭合方框会被当成 0。合成变体来自同一批画法，开发集也曾用于旧头的人工修订，不能据此估计新用户的准确率。实笔样本只给八个位置，转屏幕时按一笔处理，未提供原始按下与抬起事件。

两个固定对照另按原数据格式执行。笔迹八点直读在 1,495 例中正确 1,284，全部预测的 SHA-256 与 [PEN_DEV.json](../PEN_DEV.json) 的 paired_literal 相同。真实光学对照在 1,797 例中正确 1,217，全部预测的摘要与 [光学原报告](../optical/RESULTS.json) 的 literal_clock_seed 相同。静态图像中 6 仅识对 21 条。这些是对已有算法的复算，未把仅有图像的样本伪造为笔顺输入。

## 复算

```sh
node verify.mjs | cmp - SYNTHETIC.json
python3 -B check.py "$DEVELOPMENT" | cmp - REPLAY.json
```

第一行只用 Node.js 内置模块。第二行需 NumPy、原项目的 pen_cell.py、weights/paired_literal.npz 和已验证的 development_inputs.bin。DEVELOPMENT 指向项目原笔迹开发夹具。程序先核对输入与权重指纹，再把临时数组经管道交给 Node。可通过 --pen-source、--weights 指定原件位置。默认从本机 scikit-learn 数据目录解压 digits.csv.gz，也可通过 --optic 指定 optdigits.tes。程序不下载任何数据。两个结果中 byDigit 按 0 至 9 排列，每行是正确、错误和拒判。不同数学库可能在极小误差项的末位上有差异。

本次在 Node.js 与 Python 环境实际运行。未采集用户笔迹，也没有运行浏览器页面的指针事件或触屏实测。输出只含手写合成示例和汇总统计。实笔与图像对照分别来自 Alpaydin 与 Alimoglu 的 [UCI Pen-Based Recognition of Handwritten Digits](https://doi.org/10.24432/C5MG6K) 和 Alpaydin 与 Kaynak 的 [UCI Optical Recognition of Handwritten Digits](https://doi.org/10.24432/C50P49)，两者采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。
