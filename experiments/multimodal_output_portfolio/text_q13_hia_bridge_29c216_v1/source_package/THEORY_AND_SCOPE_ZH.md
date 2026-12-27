# Q13 正式源与冻结 bridge 的接线补充

本稿继承 `read_documents/BRIDGE_THEORY.original.md` 的实数与整数证明。原 bridge 是设计层 37+26 操作清单；本包补正式 v9 JSON、固定数据准入和一次有限资格，不改原构造候选、参数盒、标签、价格或任何生成图。

## 一、量化到 exact-affine

设每类 `W_j=alpha*s_j`，`s_j∈{-1,0,1}`，`g_j=f_j` 当 `W_j≠0`，否则 `g_j=0`。于是 `W·g=W·f`，且 `||g||1<=||f||1<2`。取 `delta=2^-14`，各最近舍入误差绝对值不超过 delta。由逐项展开，

`|(W+e_W)·(g+e_g)-W·g| <= delta||W||1+delta||g||1+16delta²`。

再加 H、bias 两项各 delta，得到本包实际使用的稍宽界 `delta(||W||1+||f||1+2)+16delta²`。alpha 的共同量化与每个 W 的独立量化一致，来自 ties-to-even 的奇对称性与零值的精确性；资格仍逐词实查，不把前提假定成已满足。

原 saved F64 output 的残差不是机器全图误差假设。它是固定同一 feature/head/beta/参数词下的已保存输出与 exact-affine 之差，其 epsilon 由这组词直接计算。三角不等式给每类 `|Lq-savedL|<=B+epsilon`。因此 target 对任意竞争类的保存 margin 大于双方误差和时，Q13 的对应 signed margin 严格正。93 个竞争类都必须满足该条件；证明不只检查另一行目标或原 runner-up。

## 二、整数环与范围

一 lane 编码为 `raw=t+32768`。正号时选 raw，负号时选 `65536-raw`；两者均可写成 `32768+s*t`。特别 raw=0 且负号时值为 65536，不能在该步骤重新截成 16 位。四项和减 131072，在模 `2^64` 中等于这四项 signed feature 之和。重复四次后得到完整 `sum(s_j*t_j)` 的 residue。

base 的 low20 two's-complement 用 `(raw_base xor 524288)-524288` wrap 解释。其非负 raw 高位为0时返回原值，为1时返回减 `2^20` 的 residue。主函数的 wrap 乘加遂与整数

`N = alpha_Q13 * sum(s_j*feature_Q13_j) + (bias_Q13+head_Q13)*8192`

模 `2^64` 严格相等。由于 `||f||1<2`，`sum|feature_Q13| < 2*8192+8`，`alpha_Q13<=4*8192`，`|head_Q13+bias_Q13|<=36*8192`，可用保守界 `|N|<=44*2^26+2^18<2^32<2^63`。所以 returned u64 的 signed-i64 解释正是 N。

即使不使用这个文本域，只要求六个 u64 输入，bitmask 和 lane 抽取仍给有限的直接整数表达，并且不会因本代码的常数右移触发非法 shift。更广域的代数说明不能代替文本前提，也不能变成 HIA 全输入机器证明；真实机器字节与 Core 的联系仍由独立服务验证。

## 三、正式 JSON 的 effect 修正

旧 bridge 的 `OPERATION_PLAN.json` 明确是未准入设计数据，保留原字。实际 opcode catalog 把 `int.shr.checked` 声明为 trap effect；所以本包正式两函数都使用 `effects:["trap"]`。常数移位小于 64 能说明本算术路径不触发移位 trap，不能免除语言所需 effect 声明。

显式 export 为字符串列表 `['text_q13']`，helper 不导出。原型 2–4 函数、每函数最多六参数、总源 ops≤64、展开 ops≤256 的边界由 37+26=63、四调用与保守 174 展开满足。此处是静态源码计数，不是服务的正式 acceptance。

独立 scalar-call proof 使用现有 `validation_scalar_calls` profile、`claims=['lowering_refinement']`、`base_program=null`、实际 retained shared image/build receipt。不能把一般 examples 中的旧单函数 validation profile代入。另一个管理员显式 loaded-execution profile 的 empty-effects 规则不被本包改变；根须依实际选中的服务合同决定能否执行。

## 四、本包结论的终点

本次唯一纯资格即使实际成功，也只说明固定保存数据上的精确量化桥与本地整数参考相符。它不说明 HIA 已导入/证明/执行，不说明构造候选已接完整 owner、生成、codec 或 NDU，不说明对七个 prospective 视频成立，也不说明整数化带来实际速度收益。

原软件引用中的完整文本与 transport/display 的额外换行分开保全。准备阶段曾两次因对完整 SHA 的严门而停止：一次 guide 第二页展示文本多一个 LF，一次 GitHub source 展示副本多一个 LF。后续独立准备脚本仅从已经保存的工具原 `content` 提取正确原字；这两次都是 source preparation，不是量化或候选运行，原失败记录没有删除或改成成功。
