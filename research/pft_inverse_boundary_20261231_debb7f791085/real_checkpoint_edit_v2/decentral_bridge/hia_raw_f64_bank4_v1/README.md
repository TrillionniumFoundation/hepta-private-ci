# 原始 F64 字节 + 双四字银行：完成一次资格与真实块成本实验

本版完成一个新 ABI 的一次冻结四阶段实验。72 项原生资格和 20 项 host 拒绝检查全部通过；两个真实父版本的输出与同源历史整数结果逐值及规范序列化相同。**完整未缓存路径仍慢于同轮最强 Python 大整数基线：1.5121 倍和 1.4464 倍。** 本目录保留负结果，不以核心调用减少或旧版本差值宣称加速。

## 真实执行范围

| 阶段 | 本版工作 | 原生调用 | 精确 Python Gram |
|---|---|---:|---:|
| prepare | 固定 26 个有效 oracle、46 个拒绝 fixture | 0 | 26 |
| build | 固定 HIA 编译闭包的一个新 Linux x86-64 SO | 0 | 0 |
| qualify | 26 有效 + 46 拒绝，另 20 个 host 拒绝 | 72 | 0 |
| actual | 两父各 1 次 warmup + 4 次 measured；同轮两强基线 | 10 | 20 |
| 合计 | 四阶段各一次 | **82** | **46** |

四阶段均取得正常 HeptaRuntime 进程完成、持久输出、exit 0 和内层唯一 reap 终态。递归被监督进程 CPU 合计 **2.425675 秒**；编译、阶段初始化、source checks 与原始产物写入单独列在阶段成本。后续 ZIP 打包另计。没有加载模型、模型 forward、训练或重复此前 trigram / Unit9 / CSE 的科学调用。

本版在正常已授权研究主机上执行，不是 Colab 准入。固定工具链仍为 Hepta commit **4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05** 的原 55 文件闭包；byte-wrapper 使用实际观测的 hosted Python reference owner，**不是 self-hosted 编译器资格**。没有因主分支更新自动替换工具链。

## 相同输入、相同输出、完整路径比较

| 父版本 | 新原生总 wall 中位数 | Python rowwise | Python columnsum | 原生 / 最强 Python |
|---|---:|---:|---:|---:|
| configured_parent | 2.206547 ms | 1.459249 ms | 1.5896585 ms | **1.5121113669** |
| latest_retained | 2.173074 ms | 1.5023595 ms | 1.695757 ms | **1.4464407487** |

主指标按预声明使用每种方法 **4 次 measured 的 including-serialization wall 中位数**。全部 24 条 measured 与 6 条 warmup 记录见 [COST_SAMPLES.csv](COST_SAMPLES.csv) 和 [RETAINED_RECEIPT_REVIEW.json](RETAINED_RECEIPT_REVIEW.json)。四轮顺序交错，未覆盖三方法的全部六种排列，不提供统计显著性推断。不少极短 CPU 字段为 0 或出现约毫秒量级跳变，不能解释为序列化零 CPU 成本。

三条方法每次都从同一 immutable 原始 F64 字节出发，没有方法专有的 decoded / packed / intermediate cache。Python 入口的 unpack、ldexp、域检查和 int 转换包括在其路径计时内；原生入口包括 header、allocation、完整输入/输出 guard、FFI、canonical decode。三者都使用同一 host-wide decimal JSON 序列化，其成本既单列也加入总量。原始数据文件 I/O、动态装载和产物归档属于阶段成本，不冒充每次调用已计入的部分。

## 实际来源与数学域

两个 8208 字节输入由已封存的原始 B[768,224] 的前 32 行、前 32 列 C-order F64 字节直接复制，加上两个 LE64 维度；不是从旧 lifted 整数反造浮点。准备程序核对两份原 NPZ、原 basis array identity、全部 344064 个 B 元素有限性，以及 2048 个所选值与原 E=124 lift 的精确相等。该来源准备没有重做 SVD、模型或 Gram。

唯一公开入口为 pft_unit_f64_bytes_gram9(readbuf, mutbuf)，单位权，1≤m≤32、1≤k≤33。接受有限 |x|<1 且 2^124 x 为整数的原始 IEEE754 binary64；正负零均接受。输出保持 signed 九个 radix-31 limb 的既有语义，Gram 分母为 2^248。它不支持任意 124 位整数或任意权重，也不替代 Typed 原始来源验收。

新原始字节准入在第一次 workspace 写入之前完成；helpers 保持私有，只允许主入口建立其前置条件。每项积小于 2^248，32 行正、负四字银行分别小于 2^253，最后一次相减并转换为规范九 limb。原始完整理论、冻结前协议、recipe、driver、Core 与 observer 均原样保留；文件中的 source-only 是该文件冻结时状态，执行状态由本目录新结果说明。

## 成本结论与下一步边界

现存计时可分出 FFI、公共序列化和其余 host。FFI 均值约占总量 59%–61%；该窗口包含 ctypes、byte-wrapper、整个 raw 准入、银行累加和终结，**没有独立的 ABI / admission / accumulation 子计时**。详见 [COST_ANALYSIS_ZH.md](COST_ANALYSIS_ZH.md)。

仅去除 odd 规范化的静态工作约为银行 helper source value ops 的 0.9%，不足以据此判断总差距闭合。本版不实施、不编译、不测量任何后继优化。不能把旧 CSE 与本版在不同轮次下的比值变化归因为单项改动，也不能将这些块调用比值称为训练或分布式速度。

## 证据完整性及未取回部分

[verify_saved_receipts.py](verify_saved_receipts.py) 对现已返回的原始 JSON 字节核 SHA，并复核四阶段、23 个来源 pin、原生/基线计数、样本顺序、全部中位数与比值。该脚本本次新增 **0 Gram / native / model**。原 H 请求、账户/主机回执、原 F64/NPZ/lift payload 保留在私有 Library，不入此公开白名单。

完整远程 ZIP 的后续归档请求在 tunnel 断连时返回未知，保持原身份且未重放。目前 Library 已保存完整冻结源码和全部已取得回执。164 个 allocation 原始二进制、26 个 oracle 二进制及新 SO 尚未取回到当前本地归档。因此本目录没有将 harness 中已通过的 guard/oracle 检查冒充为后来独立的全 allocation 字节复核。四阶段科学终态已在断连前取得，归档 UNKNOWN 不等同科学运行 UNKNOWN。

这些结果只闭合本版有限原生资格和两个 32×32 块的成本比较，不代表完整 768×224 物理先验、总体独立数据泛化、权重编辑闭环或去中心化训练目标已完成。
