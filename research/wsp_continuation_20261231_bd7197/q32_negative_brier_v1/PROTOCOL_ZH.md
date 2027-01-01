# Q32 negative-Brier 组件：一次执行协议 v1

## 固定目标与身份

execution_id = negative-brier-q32-component-bd719729-v1。新目录独立于所有原 Rust/HIA/SDK store、Pocket 权重与原研究 actual_once；不读取它们。源冻结后 Root 独立审查并 create-only 写真实 SOURCE_REVIEW.json、ROOT_ADMISSION.json，模板保持 false。唯一入口 source/check_once.py，CLI 只接收 admission 原字 SHA。

四份 original_source 文件作为只读来源材料，不导入、不编译 Rust、不执行 Python producer。source/q32_component.py 是独立标准库整数/有理数组件，使用原算法结构的手写 signed RNE，与 Python round(Fraction(...)) 对照。

## 有限病例与预定计数

CASE_SPEC.json 的内容必须与源中的封闭字典完全相同：

- N=1..512：512 个 ceiling 包络、容量及 clamp margin 检查。
- 同样 512 个 N：仅本机字面量最大 loss 2.00001 的除法、JSON 往返、二次幂尺度和 ties-even 入口检查。
- N∈[1,2,3,7,64,512] 与 D∈[Q,0,Q/2,Q−1] 的笛卡尔积，共 24 条确定性路径。每项 I_i=-floor(((i mod 5)+1) B_N/6)。
- signed word∈[-5,-3,-1,1,3,5] 与 D=Q/2，共 6 个恰半取偶检查。
- N=1 的 -Q、0、-2Q 三条路径，构成第 5 节目标区别；不随机抽样、不数值求根。

成功预期：27 路径、2359 Q32 steps、2365 手写 RNE 与独立 Fraction round 比较、2359 精确线性递推步骤、2332 非末项误差界递推、2386 完整状态行、6 tie。另有 512 次 host float round。records 共 3444 行。完整 I/D/W 向量和每个位置精确 Fraction v、误差、加权/均匀界都保存；大整数统一为带符号 hex，分数保存 numerator_hex/denominator_hex。

记录计数分 started/completed、调用尝试/返回；发生异常时，已经完成的计数只提供前缀/下界，不据它们猜失败中的未完成工作。没有运行到的后续病例不计完成。expected 表只作成功门，不能替代实际观察。

## 资源与生命周期

单个 Python 进程；入口没有 Popen、SDK、原生 target、模型、forward、梯度、拟合、RNG 算法或网络调用。

| 项目 | 固定限制 |
|---|---:|
| 成功及全部组件墙时 | 10 秒 |
| CPU soft/hard | 5 / 6 秒 |
| CPU affinity | 实际允许集合中的一个 CPU |
| 地址空间 | 256 MiB |
| 单个输出文件 | 4 MiB |
| 单个 JSONL record | 128 KiB |
| record chunk 目标上限 | 1 MiB |
| 全输出目录 | 32 MiB、64 个普通文件 |
| 单个已有输入文件读取 | 32 MiB |
| 显式应用读取累计 | 128 MiB |

Root 另用外部 timeout --signal=KILL 10s 包住完整 Python 启动。没有额外失败宽限，也不通过外层重试补跑。内部 timer 从首个 time.monotonic 快照起算；外层覆盖解释器启动与内部异常失控的边界。CPU 上限在进程启动后按进程 CPU 累计安装。sigalarm/softCPU 均转异常，仅在起点后 10 秒尚有余量时尝试保存失败前缀；硬杀可能没有终态，必须保留 UNKNOWN 或实际 kill 信息。

输出目录 actual_once 必须原先不存在，所有文件 O_EXCL/O_NOFOLLOW。每个完成 record 都 fsync；每 chunk 完成后保存 SHA。成功前将全部 chunk 原字读回核 SHA，并复核所有 frozen 输入和实际运行库 key。最后目录 stat 上限包含 manifest 和 terminal。任何写出的 TERMINAL.exit_code=0 都必须与真实外部 exit0、无 timeout/kill、最终资源门共同解释；不能覆盖最终失败。

发生一次实际失败不自动重试。若需改变 source、fixture、限额或执行身份，保留该次全部原件后另行冻结审查；不得就地重写 actual_once 或 Root admission。

## 运行环境和读取边界

ENVIRONMENT.json 绑定实际 CPython 版本、名义 sys.executable、字节序、机器类型与关键运行库原字。解释器的内容 descriptor 使用真实 regular python3.12，名义 python3 路径单列，避免 O_NOFOLLOW 拒绝 leaf symlink。其他运行库 descriptor 同样只接受普通 leaf。

选定运行库 key 不是完整 loader/libc/FENV 闭包，不声称已经验证完整 binary64/JSON/Rust 部署条件。目标原文件只读作为来源；仅本包 q32_component 新模块在真实 admission 后加载一次。audit 禁止 NumPy/Torch/SDK/原 producer/network/subprocess/ctypes/SQL/随机算法，并限制路径；这是非敌对冻结组件的边界，不是恶意 Python 的 OS 沙箱。

输入全部为公开源和固定数学 case，没有原业务行、checkpoint、行情或私有候选。生成结果仍仅是组件机制核验，不能外推为负 Brier checkpoint、交易收益或完整 NDU 的实验结果。

## 成本报告

结果中的 wall/CPU 是明确结束于最终 fsync 之前的 prefix。最终外部工具 wall、进程 exit、timeout/kill 必须另保存；不相加重叠区间。prepare/source/下载成本单列 reported_measurements_only，end_to_end_total=null，不用部分可测时间冒总时间。

显式读取/写入计数仅覆盖本入口包装的调用；不包括解释器启动、动态 loader 或标准库全部物理 IO。Python 的内部 hash seed/系统熵不声称为零；源码显式 RNG 算法调用为零。Fraction round 比较 2365 次并非全部 Fraction 算术次数。标准库 C 实现不是这里声明的 Rust/HIA target invocation。

## 不变的权限边界

source review schema: hepta.negative-brier-q32.source-review.v1；
root admission schema: hepta.negative-brier-q32.root-admission.v1。
成功仅允许 component_execution_admitted；Rust_HIA_SDK_execution_admitted、model_execution_admitted、production_adoption_admitted 一律 false。Root 控制唯一执行，作者不为自己的源码签发独立通过。
