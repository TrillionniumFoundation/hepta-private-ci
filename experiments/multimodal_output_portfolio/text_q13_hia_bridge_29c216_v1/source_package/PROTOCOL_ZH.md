# 保存文本词到 Q13 Core 的固定资格 v1

## 当前状态与目的

本包在作者交接时仅完成源代码、原件复制、JSON 结构检查和 AST/compile-only。作者没有调用量化器、Core 解释器、数学资格、模型、codec、HIA 或远端进程。`core/text_q13.core.json` 是待正式服务准入的源文件，不是服务发出的 canonical Core、native artifact 或证明回执。

资格只消费原构造 v2 已保存的两个 development 行、四个位置、每位置 94 类。它不重算原 F64 前向，不读新目标，不替换任何 owner，不重新生成文本。根代理审完源码后，唯一入口为：

```
python -I -B <PACKAGE>/source/run_once.py <PACKAGE> <NEW_OUTPUT_DIRECTORY>
```

入口要求不存在的输出目录、已存在的父目录及至少 192 MiB 实际空闲空间。实际运行由根代理决定；本包不自启动，不自动重试。

## 固定输入与来源

`contracts/INPUT_LOCK.json` 列出 49 件完整输入：原 reference 的完整文件清单及所有成员、其原正常控制文件、四份已保存 RAW。参数 `T_weight.f64le` 为 48,128 B，`T_bias.f64le` 为 3,008 B，共 6,392 个 F64 词。资格将逐词验证两个行的 reference 请求确实使用这同一参数数组，且 feature/head/beta/label/position 与原 RAW 一致。

原 reference `RESULT.json` SHA256 为 `ed035ed239caa7b93693bd85d28a458c01ffc989db6d527e529b7902247abb58`；其已保存的“八项正确”不作为本次 Q13 的判定输入。新资格必须独立检查量化误差和全部竞争 margin。

原件复制只读已保存的数据；这里的标签已在既有 development 监督中释放。该范围与七个 prospective 视频及其目标完全分开。输入文件的本包路径可随整个包搬迁，原来源绝对路径仅作来源记录，不在运行时重新访问。

## 矩阵与成功路径计数

固定顺序为 row 0、row 1；每行 slot 0..3；每 slot 类 ASCII 33..126。完整路径包含：

| 保全边界 | 次数 | 内容 |
|---|---:|---|
| 保存输入准入 | 1 | 所有原件身份、参数词、reference/RAW 接线 |
| 类资格 | 752 | 完整请求、35 项精确舍入返回、误差、packed reference、Core 逐操作返回 |
| 全竞争 margin | 8 | 每组全部 93 个竞争类，共 744 项 |
| workload 制作 | 2 | 每份固定 376 cases，完整返回后再检查 |
| 合计顶层请求/返回 | 763 / 763 | 只有完整成功路径才达到此数 |

每类的 35 个舍入返回是 alpha、16 个 masked feature、16 个独立 weight、head、bias；合计 26,320 项，均在对应完整类返回中保留。每类本地 Core 参考包含 174 个 opcode 返回、1 次 entry 和 4 次 helper 调用，合计 130,848 个 opcode 返回及 3,760 个函数返回。这些是同一资格内的算术/保全数量，不称独立科学实验，也不是实际 HIA/native 调用。

任何准入、算术或后验检查失败，保存已经发生的完整返回和失败前缀，停止一次资格。不更换数据、q、舍入法、目标类、阈值或 Core；不依据预期结果硬编码八项通过。尚未产生的返回不会补造。硬终止或磁盘失败可能只保有已 fsync 的真实前缀，不能保证尚未写出的机器状态。

## 精确算术与误差检查

全部 F64 输入由其 little-endian 八字节按 IEEE binary64 位式解码为 Fraction。非有限词拒绝；signed zero 原字仍在请求中保留，实数计算按零解释。原 JSON float 必须重新编码后逐字等于参数/RAW 原字，禁止用 int 自动代替 float。

每个类实际检查 `beta=1`、每个非零 W 具有同一 alpha、`0<=alpha<=4`、`||f||1<2`、`|H|<=32`、`|bias|<=4`。零 W 对应的 feature 在该类的打包前置零，原 dot 不变；不能仅用 signmask 企图编码零 W。

`q=2^-13`，最近舍入、恰半取偶，误差 `delta=2^-14`。分别量化 alpha、每个 W、每个 masked feature、H、bias。独立量化的 W 必须等于 `sign(W)*alpha_Q13`。H 与 bias 分开舍入后做整数相加；不是先相加后舍入。

每类从同一原词重算 exact-affine，严格复核原 `real_output_of_rounded_candidate` 以及有符号 `F64_minus_real_output`，定义 epsilon 为其绝对值。量化误差界为

`B_c = delta*(||W_c||1+||f||1+2)+16*delta^2 <= 68*delta+16*delta^2`。

对原保存 target 与其全部 93 个竞争类要求

`saved_margin(t,c) > B_t+B_c+epsilon_t+epsilon_c`。

同时保留精确量化后的 signed-Q26 margin 与 first-maximum 结果。该充分界不通过，即使 argmax 偶然没变，也不宣称本桥资格通过。这里证明的是这 752 个已保存类值及八次选择；不是任意未来 feature 的精度覆盖。

## 整数 ABI 与正式源

前四个 u64 各含四个 offset-binary16 feature：`raw=t+32768`，低 lane 对应较小坐标。第五字仅低 16 位是负号；零权重已把 feature 置零且符号规范为正。第六字低 16 位为 unsigned alpha_Q13，高接 20 位是 `(bias_Q13+head_Q13)` 的 two's-complement，余高位为零。

输出是 Q26 整数的 u64 residue；先按 signed i64 解释，再用于排序或除 `2^26`。不能按 raw u64 排序，也不能把 alpha_Q13=32768 当 signed16。理论范围小于 `2^32` 的绝对值，因此 i64 唯一有符号解释足够；它不是 i32 范围承诺。

Core 两个单块函数为 `sum4` 与唯一显式 export `text_q13`。entry block params 与函数 params 同名、同类型、同序。const 用 `attrs.value`，call 用 `attrs.function`，select 为 `(condition,true,false)`；全加减乘均 u64 wrap。源共 63 ops，4 个 call sites；按含 call 节点的保守展开计 174 ops。右移使用实际 v9 `int.shr.checked`，因此两函数都显式声明 `effects:["trap"]`。固定常量移位都小于 64；仍不能从此手算取代服务 Core 准入。

exports 字符串列表由已保存的真实上游 `test_hia_safe_core_calls.py`（Git blob `4866c6ae5c44f92da3b24ecc9a486ca6bea429c4`）确认。该上游示例不被冒充为当前安装 checker 的相同源码 SHA。正式 artifact 仍由根调用服务获得并绑定。

本地资格另用两条算术路径：独立 unpack 后的直接整数点积，以及逐条读取本包正式 Core JSON 的小型 Python 整数参考。后者完整保留每条 opcode 输出与函数入参/返回，但它不是官方 Core VM，也不产生 `lowering_refinement` 回执。

## workload 与 u64 运输

每行产生 `WORKLOAD_ROW0.v1.json` 或 `WORKLOAD_ROW1.v1.json`，schema 为 `hepta.hia.agent.workload.v1`，376 cases，warmup 0、repetitions 1。每 case 只有 function、六个 arguments 和 returned/u64 expected，满足实际 schema 的每份 512 案上限。

由 Python int 直接写完整十进制 JSON 整数，不能经 JavaScript Number 解析再序列化。同步输出同一完整 JSON 的 base64 文本以及十进制字符串映射供安全运输和人工复核。字符串映射不能冒充要求 integer 的正式 workload；正式上传使用原 JSON bytes 或其 base64 原字。全包成功回执之前不得消费某个提前写出的部分 workload。

## 资源与保全

固定 child CPU soft/hard 60/75 秒、AS 512 MiB、wall 90 秒；parent CPU 20/30 秒、AS 512 MiB，完整 wrapper wall 135 秒。CPU 是两个进程各自限制，不称 75 秒合计。fork 前 parent hard CPU 保持 75，fork 后仅 parent 降为 30，避免 child 需要非法提高继承 hard limit。

科学目录总量 64 MiB，单文件 2 MiB、至多 4,096 件；普通返回预留 1 MiB 给失败报告。stdout/stderr 通过 1 MiB 成功门，并有 child 单文件 2 MiB OS 上限。完整 raw inventory 80 MiB、最多 5,000 件，ZIP 上限 80 MiB。归档流式写入，逐成员 SHA/完整 EOF/CRC 回读，再核整档 SHA。保全失败使外层失败，不能只凭 child exit0 标完成。

源码、输入和所有原返回进入完整 ZIP；侧文件 `ARCHIVE_READBACK.json` 与 `RECEIPT.json` 记录实际结果。未知资源耗用不填估计为实测。预算是硬上限，不保证任一 host 都能在上限内完成。

## HIA 后续边界

根以后须对同一 Core/机器 artifact 分别取得真实准入、发行/构建及显式 scalar-call `lowering_refinement` 回执，再按真实环境允许的 evaluate/执行合同处理。这一独立证明 profile 的 return/abort 范围与另外显式管理员选择的 `scalar-call-loaded-execution-v1` 空 effect 范围不同。当前保存 manifest 的默认 hia-direct 选择不能被静默替换成后者，也不能用后者的限制去假称当前默认服务已经拒绝或已经通过。本包不选择管理员 profile、不发 HIA 工具调用、不预报任何验证或加载结果。
