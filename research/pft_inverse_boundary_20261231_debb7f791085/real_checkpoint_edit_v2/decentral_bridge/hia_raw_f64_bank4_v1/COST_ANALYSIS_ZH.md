# 原始 F64 + bank4：已有样本的成本归因

## 1. 可由现有字段支持的结论

所有数据来自本版一次已完成 actual 的固定四样本，没有追加计时。先报告协议主指标：原生 / 同轮 rowwise 中位数为 **1.5121113668743305 / 1.4464407487022912**。以下均值只用于加法一致的分解，不替换协议中位数。

| 四样本均值 | configured_parent | latest_retained |
|---|---:|---:|
| 原生完整路径 | 2.3059205 ms | 2.1922075 ms |
| FFI window | 1.359445 ms | 1.334205 ms |
| 公共序列化 | 0.18807675 ms | 0.1807755 ms |
| 其余 host，不含序列化 | 0.75839875 ms | 0.677227 ms |
| 同轮最佳 Python 完整路径 | 1.4657615 ms | 1.54894175 ms |
| 均值差距 | 0.840159 ms | 0.64326575 ms |

FFI 占 **58.9545% / 60.8613%**，序列化占 **8.1563% / 8.2463%**，其余 host 占约 **32.89% / 30.89%**。序列化单独全部消失也不足以覆盖现有差距。

native_wall_ns 的起止围住一次完整 ctypes 入口调用，包含 byte-wrapper、全部 raw F64 准入、缓存编码、16,896 次乘积银行 helper 和输出终结。它不是“纯 ABI 时间”，也不是累加独占时间。其余 host 合并了 header / allocation / guard / canonical decode；当前字段没有逐项子计时，不能仅凭总量给这些子项分配占比。

保持当前非 FFI 均值不变时，要追平同轮 Python，FFI 预算分别为 **0.519286 / 0.69093925 ms**，即 FFI 要降低 **61.8016% / 48.2134%**，相当于 **2.6179 / 1.9310 倍**。这只是由已存样本推导的反事实预算，不是优化速度预测、因果分解或显著性结论。新原生总值和 Python 值的跨版本变化不可用来孤立归因。

## 2. 原 Core 和真实输入的只读路径计数

inspect_static_cost.py 只读取并核对本版 Core 和两份原始 raw bytes；仅解析 exponent / trailing-zero，枚举索引与预期成功分支，没有计算源值乘积、Gram、native 或模型。用的是 Core 的 value-op 数量，**不是机器指令、内存总流量或硬件 profiler 结果**。本次检查本身 CPU 0.229800369 s、wall 0.248666751 s，单独计费。

| 数量 | configured_parent | latest_retained |
|---|---:|---:|
| 非零原始输入值 | 1024 | 1024 |
| 当前 odd 化右移步数 | 1023 | 977 |
| 可消除规范化 source value ops | 20530 | 20065 |
| 原 raw 准入 source value ops | 25603 | 25603 |
| 非零银行 helper 次数 | 16896 | 16896 |
| 银行 helper 成功路径 source value ops | 2229020 | 2229464 |
| 规范化 / 银行 helper ops | 0.9210% | 0.9000% |
| 53×53 位乘法的 u64 子乘法 | 67584 | 67584 |
| 银行 helper 显式 word 读写 | 202752 | 202752 |
| main 每 pair 的显式 word 读取 | 101376 | 101376 |
| 最终输出项/终结次数 | 528 | 528 |

该计数未执行 Core。branch、SSA 边传参、栈 spill、checked 地址计算、byte-wrapper 以及后端 lowering 的成本不等于一个 source value op，因此不能据此计算 cycle 或速度。当前新 SO 的完整机器字节尚未取回，不将旧 SO 的静态统计套给本版。

## 3. 可证明但很小的规范化候选

令二进制浮点非零有效数为 M=2^52+fraction，偏置 exponent 为 E。执行准入已经证明：

- E≥951 时，取 a=M、s=E−951，有 a<2^53、0≤s≤71。
- E<951 时，准入证明 M 被 2^(951−E) 整除，取 a=M>>(951−E)、s=0。

两者均严格表示同一 Z=sign·a·2^s。四字银行乘法只需要 a<2^53 和移位耦合界；算术本身不依赖 a 为奇数。因此未来独立版本可以在保留外部 F64 全量准入后，令 large/small exponent 两分支直接写入缓存，不做 odd 循环和由该循环引入的高 shift 检查。零仍由原独立分支处理。

该候选必须显式修改私有 helper 的 producer 前提，不能通过外部入口绕过原检查。新 s≤71，pair shift≤142；旧高移位一般域与新 raw-F64 producer 域应分别说明。本次没有实施该候选。其 source op 占比小，不把它当作闭合 1.45–1.51 倍总差距的方案。

## 4. 主要后继研究位置

当前每个非零 pair 在 main 中读左右 sign、quotient、remainder，helper 再读左右各两个 32+21 位 word，随后进行固定四字银行读、加、写。两父均有 16,896 个非零 pair，因此这里的循环次数远大于 1,024 次输入准入。

一个只读工作量候选是在每个外层 j 保存左侧 sign、quotient、remainder、lo、hi，在 ell 内复用：理想可少 5×(16896−1024)=79360 次显式 word 读取。它只是 source 级读数上界；新增 SSA 参数、栈 frame、spill 或重复 address checks 可能抵消收益，尚未生成新 Core 或执行。

更实质的候选应证明如何按 product 的 whole-word shift 和 bit remainder 只处理可能非零的 2–3 个 word，同时正确向更高银行字传播 carry。低于 whole-word shift 的既有银行字应保持原值而不写；可跳过的是零增量，不能清除既有字，也不能丢弃可能到达最高第 3 字的进位；正/负银行的 <2^253 前缀界与最终规范化仍须保持。后续需独立 Core、逐路径证明和静态工作差异，再决定是否有必要一次新资格实验。本报告不将这一研究设想写成已得到的加速。

## 5. 可复核证据与范围

RETAINED_RECEIPT_REVIEW.json 保存全部 30 条记录、其各自 FFI 配对及分解；COST_SAMPLES.csv 为同一记录的表格视图。STATIC_BYTE_COST_SCOPE.json 保存实际输入聚合统计和所有 source block 的 op 数；原始 source 数组仍私有。两项只读程序都记录新增 native/Gram/model 为 0。

四阶段原运行 recursive CPU 合计 2.425675 s；后续本地回执审查和 ZIP 打包分别记录，不混入科学计时。完整 remote archive UNKNOWN 与尚未独立复核原 allocation 的限制见 README。正性能、独立泛化、总体训练吞吐或去中心化网络速度均未建立。
