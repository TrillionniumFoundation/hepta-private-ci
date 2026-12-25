# Raw-F64 actor：B 组有限 fixture 与独立数学参考候选

本组增加 `vector_cases.py`、`vector_reference.py`；只写源码并做 AST／静态常数算术检查。尚未 import 候选、生成 fixture、解码 profile、构造 Core、编译或调用 native。A 组三源和协议保持不变。下面是预声明计划，不是实际通过结果。

## 1. 固定调用全集

六个诊断配置是三 arm × s20/s24；十八个融合配置仅来自原固定 prepared manifest（两 family × 三 seed × 三 arm）。每个配置完整使用相应 arm/scale 的数学向量，再加本入口的 owned-buffer 集。新的训练权重不进入本协议。不重复旧 scalar 全指数网格或旧十八 actor 的资格执行。

| 数学分组 | confidence | state | blind | 构造与覆盖 |
|---|---:|---:|---:|---|
| anchors | 30 | 30 | 3 | 十个合法 hot 位置 × 三种 used；blind 只有三种 used；共同覆盖 +0 |
| lane_boundaries | 864 | 864 | 864 | 96 字段 × 9 位模式：−0、±最小次正规数、±1 及两侧相邻位；被消融非零也在其中 |
| nonfinite | 384 | 384 | 384 | 每字段 +inf、−inf、quiet NaN、signaling NaN |
| midpoints | 12 | 12 | 12 | 0.5/1.5 的缩放格点 × 三邻位 × 两符号；整向量同时检查可见连续字段 |
| tiny_normals | 4 | 4 | 4 | 最小正规数及 r=54 最大尾数，正／负 h/r；非负字段保持正幅值 |
| dense_dyadics | 8 | 8 | 8 | 固定整数公式的精确 dyadic 向量，无 RNG、样本或数据读取 |
| structure | 6 | 6 | 3 | used 两项同时为 1／左右分数；非 blind 再加零 hot／两个 hot／十个 hot |
| remaining | 10 | 10 | 10 | ±1024 和内外邻位、±最大有限值、±2²⁰ |
| priority | 11 | 11 | 7 | 5 类错误所有两两组合加全坏；blind 无 one-hot 类，故 4 类 |
| 数学小计 | **1329** | **1329** | **1295** | 固定输入位模式；不是独立统计样本 |

每个诊断再加 24 个 buffer 调用，故分别 1353/1353/1319；两个尺度合计 **8050**。每个融合配置再加 26 个 buffer 调用，故分别 1355/1355/1321；每 arm 六个 profile，合计 **24186**。总计划 **32236 次**，其中数学 31624、buffer 612。所有配置均执行完整计划；首失败立即停，不更改格式或案例并自动重试。

lane 测试文本字段时把 hot 放在另一字段，使 ±0 保持合法、插入正一明确触发 two-hot；正零无需对每个已为零的字段重复同一输入。midpoint 负号只施加到可为负的 h/r，image/confidence 用正幅值，隐藏字段仍为零。三 arm 的输入域不同，不能用 blind 全零输入替代其它两 arm 的一 hot。

## 2. 预声明状态分布

| 数学返回 | confidence | state | blind |
|---|---:|---:|---:|
| 0 | 461 | 452 | 137 |
| 12：非有限 | 389 | 389 | 388 |
| 13：连续域 | 430 | 439 | 756 |
| 14：used | 9 | 9 | 8 |
| 15：one-hot | 34 | 34 | 0 |
| 16：合法 r 快域外 | 6 | 6 | 6 |

每配置数学部分完全相同，不受 kind 影响。24 个通用 buffer 的分布为：0×4、10×4、11×5、ABI1×4、ABI2×3、ABI4×4。融合额外两个合法 extent 但错误 output 长度，均为 11。整个计划的完整 u64 分布为：0=8496、10=96、11=156、12=9328、13=13000、14=208、15=544、16=144、`1<<32`=96、`2<<32`=72、`4<<32`=96；成功 8496，预声明拒绝 23740。正式 worker 必须独立累加并与这些数逐项相同，不能只比较总和。

这些数来自分组及字段域的静态推导。例：lane_boundaries 的成功为 403/394/106；used 分数错误各 4；非 blind one-hot 错误各 30；其余连续域错误为 427/436/754。priority 非 blind 的 12/13/14/15 数为 5/3/2/1，blind 的 12/13/14 数为 4/2/1。尚未运行生成器以“测出”这些计数。

## 3. 独立参考与所有权合同

参考只导入标准库 Fraction。它从 u64 的 sign/exponent/fraction 构造精确有理数，以有号 floor 和非负余数实现 ties-to-even，不调用新 codegen、原 scalar reference、原 formatter 或原整数 oracle。融合点积直接使用已经合法绑定的 profile 整数 A/c，按 i 再 j 独立求和并核每个前缀界；profile 的原 F64 参数不参与参考运算。输出逐项编码为 signed-i64 little-endian，不能只核三个分数相等而跳过诊断 96 项 q。

后继 OwnedBuffers 必须自行分配完整 2048B 对象：separate/unaligned 两份，其它布局一份；始终保留所有对象至返回。偏移固定为 separate=(src0@32,out1@32)、unaligned=(0@33,1@35)、adjacent_forward=(0@32,0@800)、adjacent_reverse=(0@(32+nominal_output),0@32)、same=(0@32,0@32)、overlap_forward=(0@32,0@33)、overlap_reverse=(0@33,0@32)。先填 sentinel，再写完整 768B 输入，随后保存全部分配的 before bytes。请求长度 769 也实际落在已分配范围；不得伪造未分配指针。null 只用明确的空指针。所有输出错误／域拒绝／ABI拒绝必须保持所有分配逐字节不变；成功也只允许 nominal output 区域改变，source、guards 和其它字节保持不变。

ABI 按 source 再 output 检查，每个范围依次 extent、非空 null，再检查 alias；故 input-null 与 output-over 同现应是 ABI2，source-over 与 source-null 同现是 ABI1。空 input 加 output-over 是 ABI1，不能提前视为 Core10。reference 从分配编号和偏移独立判交集，再判 Core 长度和数学域；完整 u64 和高低字段都保存。受控 owned 分配不制造地址溢出，因此不声称覆盖 ABI3。新 worker 要比对实际布局、全部 before/after bytes 和参考输出，不能只比活动视图。

## 4. 执行、费用及后继门

正式 outer/worker 尚未实现和冻结。本组没有授权执行。后继须绑定 A/B 源、固定编译器/linker、原 scalar 与十八 actor 的真实完整终态、全部 profile 身份；先发布后唯一运行。每次调用先保存 attempted，再保存完整返回和所有 owned bytes，保留首失败、真实退出和 owner ECHILD 收尾。每个配置须有完整 group/status 总计，且 24 配置总和相符。

诊断转换不计 Linear MAC；成功融合每次 288，预声明输入/ABI拒绝发生在 dot 前。计划成功融合 6372 次，对应 1835136 个逻辑 Linear MAC；这只是组件资格计划。FFI、96 内部调用、位转换、字段检查、分配、参考、日志和非 Linear 工作均真实发生，单独保留完整窗口及 ctypes 调用窗口，不以零 MAC 暗示零开销。异常完成未知时不能计作已确认无成本。没有质量、softmax、NDU 或加速结论。后继实际 caller 的576预留、6368 admission、完整账本及回退责任保持原合同，不能由本组件通过自行降低。
