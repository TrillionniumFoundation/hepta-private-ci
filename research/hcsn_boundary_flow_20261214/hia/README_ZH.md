# HIA 恢复力原语：Q24 标量原生核

本实验把本轮新模型的一个具体子算子实现成 HIA 原生机器码，并以独立整数 oracle 核对实际返回值。它只覆盖 `confinement.py` 中的加性恢复力 `C(x)`；Call/Put 场、自由边界、SSPRK3、损失、自动微分和完整训练仍不在这个 HIA 原语内。

## 冻结的数学对象与 ABI

实数参考为

\[
C(x)=4\left[S\!\left(\frac{-0.12-x}{0.88}\right)-S\!\left(\frac{x-0.2}{0.1}\right)\right],
\qquad
S(t)=\begin{cases}0&t\leq0,\\3t^2-2t^3&0<t<1,\\1&t\geq1.\end{cases}
\]

因此实数函数在保护核心 `[-0.12, 0.2]` 上严格为零，在外侧饱和为 `+4/-4`，连接点值与一阶导数连续。原生 ABI 是 `restoring_q24(i64) -> i64`，输入和输出均以 `2^24` 为比例。量化后的整数函数是该实数函数的有限精度近似；这里没有把整数运算当成可自动微分的实数运算。

输入采用 nearest/ties-to-even 量化。原生代码先将任何合法 i64 输入钳位到量化区间 `[-1,0.3]`，再做差值和乘法。左右 ramp 各自按 `t=delta*2^24//width`、`square=t*t//2^24`、`cube=square*t//2^24`、`clip(3*square-2*cube,0,2^24)` 的顺序求值。最终输出为两个 ramp 差的四倍。保护核心仍严格为零；这不是用小正数代替零的方案。

| 常量 | Q24 整数 | 解码值 | 绝对量化误差 |
|---|---:|---:|---:|
| 外侧左端 `-1` | -16777216 | -1 | 0 |
| 核心左端 `-0.12` | -2013266 | -0.12000000476837158 | 4.768371586e-9 |
| 核心右端 `0.2` | 3355443 | 0.19999998807907104 | 1.192092897e-8 |
| 外侧右端 `0.3` | 5033165 | 0.30000001192092896 | 1.192092897e-8 |
| 强度 `4` | 67108864 | 4 | 0 |

钳位后 `t/square/cube` 均位于 `[0,2^24]`，宽乘积不超过 `2^48`；最终输出位于 `[-2^26,2^26]`，因此设计避免了 i64 溢出。这个范围推导说明实现的运算界限，不能代替机器后端的全输入 refinement 证明。冻结 Core 一共 49 个操作，使用当前工具实际声明的 signed checked integer、compare 和 select 指令。

## 独立 oracle 与实际原生执行

`prepare_restoring_q24.py` 在构造候选前冻结了 `workload.json` 的每一项 `expected`。整数 oracle 使用 Python 任意精度整数逐步实现上述运算顺序；实数 oracle 调用被 SHA256 固定的 `confinement.restoring`。测试集合包含 257 个确定性网格点，加上接触点、核心端点附近的四分之一/一个量化单位、核心内部点与两个 ramp 中点，去重后为 298 个实数点，再加 i64 最小值/最大值，共 300 项。

这次新原语没有旧优化版本，故 HIA evaluate 的 baseline 与 candidate 指向同一个原生 artifact，工具给出的 `unchanged` 只表示同一产物之间没有优化改进。正确性证据来自**实际机器码返回值与先冻结的独立 expected 的逐项比较**，并非同一程序与自身相比。

`native_measurements.json` 保留工具测量中的完整 `native_runs` 对象；`verify_native.py` 对两次实际原生运行分别执行以下核对：workload SHA、机器产物 SHA、300 个状态与整数返回值，以及 298 个解码返回值与独立实数参考。`native_qualification.json` 记录的结果为：

| 检查 | 实测结果 |
|---|---:|
| baseline 位置实际返回值 vs 独立整数 oracle | 300/300，0 个 bit mismatch |
| candidate 位置实际返回值 vs 独立整数 oracle | 300/300，0 个 bit mismatch |
| 相对原始实数输入的最大绝对值误差 | 1.430511471278706e-6 |
| 相对解码后输入的最大绝对值误差 | 7.829532049363763e-7 |
| 测试集合最大输入量化误差 | 2.682209016002801e-8 |
| 预先固定的采样误差门限 | 5e-6，通过 |
| 保护核心采样 | 全部精确为零 |

最坏采样点为 `x=0.2210937500000001`，输入整数 3709338，原生输出整数 -7698264，解码值 -0.45885229110717773，实数参考 -0.45885086059570646。这些结果是有限集合的实际验证，**不构成所有实数上的统一误差定理**。

随后完成的[全域有理证明](Q24_UNIFORM_ERROR_ZH.md)与[独立审阅](Q24_INDEPENDENT_REVIEW_ZH.md)补上了这个数值缺口：同一 Core 对所有可合法量化为 i64 的实数输入，函数值误差统一不超过 `3.57627868719e-6`；直接以 `k/2^24` 为参考输入时不超过 `1.78813934393e-6`。全部 49 操作的有向整数区间均在 i64 范围内，最大算术中间界为 `2^48`，全核心输出严格为零。八项精确算术检查全部通过，原 Core 与 native 原件保持不变。这些结论针对原二进制常数定义的实数函数与 Core 算术语义；机器后端全输入精化和梯度误差仍需分别验证。

## 工具、源码和机器产物身份

实际构建与执行发生在 HeptaRuntime 的 `x230` Linux x86-64 主机。安装目录中遗留的 `worker-state-mac` 字符串不是本轮使用 Mac 的证据；构建回执的 host、ELF64/x86-64 机器类型和 linker 命令明确指向 Linux。没有修改 HIA 分支、全局 alias 或采用新 baseline，也没有调用 adoption。

完整调用及请求/响应链保存在 `hia_operations.json`；当前合同在 `contracts.json`。`build_receipt.sanitized.json` 只对 home 路径做了脱敏，其原始 artifact 引用及 SHA 保留。

原始 retained measurement 已通过 20 个固定 artifact 游标页完整取回，共 **1,129,001 bytes**，全文 SHA256 与服务器声明的 `a7b69f5f…edf4ccbb3` 完全一致。原始字节以 `measurements.retained.json.gz` 保留（24,307 bytes）；压缩文件 SHA 为 `6e6c8c616e2560aeebe679ade4deeb1417cc7f2cef7442bdf206286be61492ba`。`artifact_integrity.json` 记录各页长度、末游标终止与完整校验。`verify_native.py` 先解压并核对全文 SHA，再确认其中的 `native_runs` 与已提取实际返回值完全相同，最后执行独立 oracle 核对。只读传输中的连接关闭与外层未知记录未被抹去，恢复过程中没有重复编译或执行候选。

| 对象 | SHA256 |
|---|---|
| 上传 Core 文件，包含末尾换行 | `d7cc7266a5cabd8e564fa2a2d060c10607cdb3df5f3258cbc1345ee133cadc06` |
| 工具规范化 Core | `60f61e53c118ea49dc2e877fe2e241ee5ff10e0d4a08150a9e8165d40301cf70` |
| 冻结 workload | `7d0884d897cc23fe7a6b474f9a7af5597a1da622cad5cf02317aa1e06aa3af67` |
| 原生共享库 | `5a7aa0116f014cdd3705f3a32440926cbc34216af15606c4829d2697e8a72528` |
| 原生 object | `dc3d45d517831ab731dc63719a0a203fcbecddbefbef804c9fa48ed0835426d1` |
| `.text` 字节 | `081c30ddb30275a416a5e08843d75f7dc9153a98ecaf79a7441b1f92ad05d3fa` |
| 测量 retained artifact | `a7b69f5f30044878908a9309d980789ab68e06e6bef36cf1cb19fd2edf4ccbb3` |
| HIA catalog | `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8` |
| 实际 backend 源 | `929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe` |
| 实际 worker | `7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642` |

上传和规范化 Core 的差异只是末尾换行，语义内容相同。工具按直接机器码路径构造原生 object，再用 GNU ld 2.42 链接；未调用 C/Rust/LLVM codegen 或 assembler，回执也未声称 self-hosted。共享库 13720 bytes，`.text` 1944 bytes，栈帧 464 bytes；外部 unresolved import 为 `abort`。

Core admission 表示当前 checker 接受这段 Core；encoding_check 表示同实现发射与编码身份关系的检查。两者都不自动证明整个语言 soundness 或机器后端 refinement。本候选的 signed i64 乘除也超出当前 unsigned Safe Core 独立原生 refinement 子集，因此没有把相应名称扩张成未获证明的结论。

## 成本范围

原生测量有 2 次 warmup、5 个 repetitions，每个位置共 1500 次标量调用。baseline 位置总计 3,043,923 ns，平均 2029.282 ns/次；candidate 位置总计 2,021,064 ns，平均 1347.376 ns/次。两个位置执行的是相同机器 artifact，时序和缓存可能不同；这些数值不能生成“候选快了多少”的结论。测量包含 ctypes 标量 FFI，不能代表批处理张量吞吐。

`cost_observation.json` 的当前 context 评估前 server tool 时间为 726,738,425 ns。单独编译耗时没有可分离字段；全部外部发现、模型时间与 token 成本也未完整取得。工具 retained cost ledger 包含历史 context-free 操作，不能将历史记录全算到本原语头上。没有据此宣布净优化收益。

## 对后续 HCSN 的具体作用

这个实验闭合了“当前整数 ABI 能否承载新恢复力子算子，并且真正在机器码执行后与独立参考一致”的窄问题。HIA 可作为参数/程序身份、代码生成、结果与成本回执的可审计载体。将完整模型放到 HIA，还需要另外实现并验证实数特殊函数或逼近、张量布局、边界求解、JVP/VJP、时间积分及相应误差预算。当前结果不替代 BP，也不证明完整 HCSN、SNN 或 Transformer 的训练加速。
