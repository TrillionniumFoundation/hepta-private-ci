# v1 执行审阅：记录层失败，数值结果不可核验

日期：2026-12-27。固定科学源为 c44d85c5fbc85df8d17e4d86fff071e0f9d00b48，协议 SHA-256 为 9dfd10681d08b4a4ff32efe0f923e27e44b96aeacd5aa4ffb2b5380ff86b45b9。本次获明确 GO 后仅启动一次进程；未改目标、阈值、循环或预算，未重跑。

## 1. 实际发生了什么

外层标准库监督器核对了冻结 Git blob、工作副本和预定摘要，复制五个程序/协议文件及原 fixture，生成匹配 GO。子进程在最终序列化输出时退出，返回码为 **1**：

    TypeError: Object of type bool is not JSON serializable

错误栈止于冻结 qualify.py 的 encode_json(output)。原始 [stderr.txt](stderr.txt) 保持不变，stdout 是零字节。外层 [SUPERVISOR_RECEIPT.json](SUPERVISOR_RECEIPT.json) 中 launch_count=1；监督器自身 error=null 表示其记录流程没有异常，不代表子进程或科学资格成功。

本次属于记录层程序缺陷，不是已经观察到的数学不收敛。反过来，运行到输出阶段也不能证明所有数值检查通过：脚本会将检查结果收集后再序列化，而进程中的这些值没有保存下来。

## 2. 哪些科学结果不能报告

outputs 目录已由入口建立，但为空。FROZEN_INPUTS.json、RESULTS.json、SOURCE_HASHES.json、内部 MEASURE.json 均未写出。冻结入口先在内存准备这些 JSON，然后写盘；此次在第二个编码动作失败，连已经在内存完成编码的 fixture 也没有保存。

| 项目 | 已保存的实际证据 |
|---|---|
| 正常例最终目标和保护残差 | 无，不能用预期值或公式重建后冒充本次观测 |
| 驻点例实际返回状态与目标残差 | 无，协议预期不等于本次结果 |
| 强读出基线的秩、残差、改动与时间 | 无，不能报告它通过或失败 |
| JVP/VJP、Armijo、法向校正的具体检查值 | 无 |
| 实际完成案例数、具名检查总数及通过数 | 无；不从源码静态数量推定 |
| 分阶段 oracle 调用账目 | 无；不能从循环上限推定实际次数 |
| 内部 BLAS、库版本和进程峰值记录 | 内部 MEASURE 未写出 |

[UNPERSISTED_CHECK_INVENTORY.json](UNPERSISTED_CHECK_INVENTORY.json) 只从冻结 audit.py 静态列出具名检查，并把 observed_value 标为 null。它不证明某项被执行或通过。[EXECUTION_FAILURE_SUMMARY.json](EXECUTION_FAILURE_SUMMARY.json) 同样将未知数值明确保留为 null，没有生成替代 RESULTS.json。

## 3. 可以报告的真实外层成本

以下数字均来自外层收据，没有包含任何预期数值：

| 项目 | 实际记录 |
|---|---:|
| 进程启动次数 | 1 |
| 子进程退出码 | 1 |
| 冻结源与输入 staging 字节 | 93,855 bytes |
| staging 总 wall | 0.0477628120 s |
| 其中 Git blob 读取 | 0.0282654790 s |
| 其中工作副本读取 | 0.0016775390 s |
| 其中源/输入 SHA-256 | 0.0002153860 s |
| 其中源/输入写入与 fsync | 0.0145581200 s |
| 子进程启动至退出 wall | 0.3692750980 s |
| 子进程 user CPU | 0.243064 s |
| 子进程 system CPU | 0.113413 s |
| 退出后工件摘要 wall | 0.0064966750 s |
| 监督器至收据准备完成 wall | 0.4250253160 s |
| 累计 children 峰值 RSS | 27,224 KiB |

staging 总量包括各组件和元数据写入，不能再把分项重复加上。children 峰值还覆盖 staging 的 git 子进程，不能冒称科学子进程独占峰值；本次没有它应生成的内部 RSS 记录。监督器总时间不包含自身解释器启动、收据最后写入及此前交互式源码审阅，具体边界保留于收据。

外层明确设置了单线程环境，并启动固定的 threadpoolctl 限制逻辑。执行失败后读取的同环境安装元数据为 NumPy 2.3.5、threadpoolctl 3.6.0；这属于后续环境核对，不替代缺失的内部 MEASURE。上述时间是一次失败进程的成本，不能用来比较求解器与强读出基线，更不能外推训练或网络加速。

## 4. 定位与后续修复身份

冻结 [audit.py](staged_sources/audit.py) 对顶层 checks 显式转换了 bool，但 accepted_step_independent_checks 的部分比较直接保留 NumPy 布尔，尤其 tangent_pass 和 true_projected_residual_pass。冻结 [qualify.py](staged_sources/qualify.py) 使用标准 JSON 编码且没有 NumPy 标量转换。错误栈和这条输出路径相符。

修复只改父目录 qualify.py 的 encode_json：JSON default 仅接受 NumPy scalar 并调用 item() 转为内建 scalar；其他未知类型仍报错，allow_nan=False 继续生效。没有更改 adapter、solver、audit、协议、数值目标、阈值、循环或预算。

完整修复 diff 和静态 AST/摘要核对在父目录的 ENCODING_FIX.diff、ENCODING_FIX_REVIEW.json。删除 encode_json 函数节点后，修复前后模块 AST 完全相同；其余四个程序/协议文件字节与本次 staged_sources 一致。修复稿尚未执行，须新的 Git 冻结和明确 GO 才可运行 v2。

v1 的失败保留为失败，不计科学成功。后续相同两例的重放用于验证记录层修复，不能当成新的独立样本。此审阅没有重新计算 witness、目标、模型输出或任何原资格数值。
