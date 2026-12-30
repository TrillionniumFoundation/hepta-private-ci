# HCSN 的 Q48/Q61 原语进入真实 HIA native 执行

本阶段已经完成一个严格限定的执行闭环：**guarded mac32** 从已确认的HIA
语言/后端契约，经过Core准入、独立 supplied-ELF refinement，到实际执行
471个唯一输入的baseline/candidate两侧，共942次native调用全部符合独立
大整数oracle。完整151元素buffer聚合仍保留为待实现接口；本阶段的组合
遍历、carry提取、符号处理与最终舍入保留在host。

代码与原始证据位于 `tools/hcsn/hia_weighted_aggregate_20261229_r2/`。
输入仓库固定为 `036e737ce7c5ba3c811ff5eaef6444c1569acd3a`。没有改动生产
槽位，没有adopt新候选，也没有重新拟合上一轮151项正权重。

## 数学接口与当前可用域

设 `B=2**32`。native入口接受4个u64参数，先分别用checked subtraction
检查参数不超过 `B-1`，再计算 `a*b+c+d`。合法域的精确上界为
`(B-1)**2+2*(B-1)=B**2-1`。所以经过guard后的wrapping u64乘法与两个
checked additions等于自然数计算；非法limb必须abort。

这使原Q48权重与完整 `abs(X)<=2**64` 状态域能够按32位limb组合。每次
学校式乘法的carry仍小于B；正负项分别累加再相减。正性及整数总质量
`sum(q)=2**48` 保证任一部分和不超过 `2**112`。最终最近、ties-to-even
舍入的Q61反量化误差不超过 `2**-62`。这些结论依赖声明的输入域，不是
对任意随机神经元路径的无条件有界性证明。

当前Agent独立模型仍限定一 unsigned scalar acyclic 函数、最多6个ABI
word/64个operation、无borrowed或foreign入口。模型支持wrapping multiply；
checked multiply、division/shift与完整buffer循环不在本阶段采用的证明域。
本程序使用1个函数、1个block、4个参数、8个operation，符合真实支持范围。

## 原始字节与证据链

| 对象 | 字节数 | SHA256 |
|---|---:|---|
| authored Core JSON | 3,720 | `2d94c3c51323ad64f967d3b7dfb4499ce103d9dfcda5d081f99f06655a0b86cf` |
| canonical Core | 1,236 | `12f0821d720e642b989720a45c3da6fb81592bfc50292f15832d4dcf8323931c` |
| 实际ELF object | 1,208 | `03cc2ad99439640e4b4a2135e0f3df78c4a280e120e8f2fb4214e9141307a8e8` |
| 实际shared ELF | 13,712 | `02e82c8ecaf3bb37104365e00a4938e165c05ffa9c218b7dcddf7d4759f02171` |
| 完整measurement | 1,823,804 | `43be2f491e44d05a6c6168faf257c7817bcdd2b8f0f5e3c0ee5a35ca058f143b` |
| 完整cost ledger | 1,535,447 | `de90d92a025226e1b37629789796d4a27db6cdab4c32c6ae7343a6bf9783c709` |

上述实际字节均已取回并本地重算SHA。authored与canonical Core解析后的
对象完全一致。measurement与ledger在仓库中另提供完整、可解压核验的
gzip，保留原始字节。`audit_receipts.py` 对每一条观测重新与Python大整数
oracle比较，覆盖u64最大返回值，避免JavaScript number造成精度损失。

HIA生成了426字节machine text，frame为192字节；只有GNU ld 2.42参与链接，
没有C/Rust/LLVM codegen或外部assembler。服务控制面仍为CPython。

独立validator `hepta.hia_safe_core.validate_safe_core_artifact` 直接消费
保留的Core/object/final ELF，没有重新生成证明输入。Z3 4.15.4的5项义务
依次得到SAT、UNSAT、UNSAT、UNSAT、UNSAT，分别对应非空caller域、内存界、
SysV状态保持、终止性和Core到实际ELF的return/abort一致性。独立证明耗时
0.242906253秒；模型含7条terminal path、75条decoded instruction，最大
观察stack为272字节。证明仍依赖记录的Python模型、solver、caller/loader
与硬件假设；它没有变成完整ISA或整个HIA语言的kernel-checked定理。

## 实际执行与成本

原执行身份为 `x230/1a2c4b75038-49c7-1c0c0`；原request key为
`hcsn-20261229-r2-mac32-evaluate-v1`。完成回执与process终态均已保留，
`planned_workload_complete/report_complete/termination_confirmed` 均为true。

每侧463个正常输入全部返回正确结果，8个非法limb输入全部以returncode
`-6`终止；两侧合计926次正常调用、16次确认abort。正常调用各在一个child
中批量运行，8个trap各有独立child，总计18个native children。

| 成本范围 | 秒 |
|---|---:|
| native children完整wall | 3.740757682 |
| 参考VM wall，属于evaluation组成部分 | 2.696817657 |
| evaluation截至报告的完整wall | 7.143482853 |
| 同一context在evaluation前的4项工具成本 | 3.634847514 |
| 上述context工具与evaluation已知wall之和 | 10.778330367 |

两侧正常调用的ctypes/FFI内计时分别为1.026595ms、1.005231ms；它们属于
验证观测，不是新实现比旧实现的提速。baseline与candidate是同一ELF，
outcome为unchanged。完整ledger含6,924条历史记录，只有4条前置工具记录
可直接归属本context；`COST_SCOPED.v1.json`明确过滤了6,920条其他历史记录。
模型、发现阶段及部分外部成本仍未知，`full_search_cost_complete`和
`net_optimization_benefit_proved`均为false。

读取过程的网络失败均在原artifact/cursor身份下恢复，没有重复运行native
实验。一次本地append组装没有通过完整性检查，已从保留的同一组页面按
独立分块重新组装，随后两份原始文件的完整SHA均匹配服务回执。

## 对HCSN方法论增加的结果

host组合通过172个151维向量和918个乘积边界，与独立Fraction点积及精确
有理数舍入一致，包含259,720次参考limb调用。此计数没有混入native计数。
新增一个精确反例说明量化门限必须带状态域：Q48原门限作用于系数L1。
在反量化状态盒 `[-8,8]**151` 上，合法端点向量使输出偏差恰为
`8*L1=1.0220349737801633e-12`，且没有最终舍入误差。

若另要求该整个状态盒上的输出误差小于 `1e-12`，当前固定权重的Q49精确
界为 `5.677977232869529e-13`；使用事先的通用系数上界时Q51足以保证。
该诊断没有改动已资格化的Q48权重或native workload。

HIA在这里承担精确低层算子的生成、独立验证、执行观测与成本审计。参数
编辑后的模型质量、自由边界反馈的数学稳定性及全模态训练优势仍需各自的
证明和实验。编译器优化的Core等价与有意改变模型行为的权重编辑需要不同
验收目标；本阶段的整数执行验证也没有验证反向传播或梯度误差。

尚待关闭的接口包括：151元素borrowed-buffer/循环的独立证明与runtime
授权，carry提取/符号/舍入的host-free实现，以及真实HCSN时序算子集成和
端到端训练/推理成本。不能用本阶段的scalar原语通过代替这些结果。

原收据审阅入口逐字保留于 `archive_v1/audit_receipts.py`。当前入口默认只读
核验并向 stdout 报告；可指定一个尚不存在的 `--output-dir` 保存新的结果。
这样后续复核不会覆盖已保存的 v1 结果或 gzip。入口加固只重新读取已存在的
942 次原始调用观测，没有再次执行 native workload。
