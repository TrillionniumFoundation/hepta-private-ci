# 保持单调的 HIA Q28 Call / Risk 候选

此目录为 `hia_channels_v1` 的独立后续版本，保留旧候选的全部原始记录。它用有序 Bernstein 系数和整数 de Casteljau 递推，使 Call 在全部允许整数输入上非减、Risk 非增，同时保留明确的绝对误差和无溢出界。目标仍限于 `C(s)=s+exp(-s)-1`、`P(s)=(1+s)exp(-s)`，固定 `lambda=gain=1`、`s∈[0,4]`。

这里保存可提交 Core JSON、真实格式的功能 workload、完整算术证明和本地开发数据。尚未凭本目录的本地数据宣称 HIA 准入、实际机器码运行或加速。当前 native 全输入 refinement profile 只允许 64 个操作，本候选超出限制；单函数、无环和 unsigned ABI 不会改变这一事实。

## 已建立的性质

| 性质 | Call | Risk |
| --- | --- | --- |
| Bernstein 次数 | 20 | 21 |
| 编码输入 | u64，0≤S≤4·2^28 | 同左 |
| 全编码域形状 | 非减 | 非增 |
| 编码输出范围 | 0≤output≤S | 0≤output≤2^28 |
| 含最近输入量化的全域误差 | <1.643138015e-7 | <5.123699124e-7 |
| 凸组合节点数 | 210 | 231 |
| checked 算术数 | 841 | 925 |
| 最大乘积/分子界 | 869970272474628096 | 288230376151711744 |

单调性来自输入和系数索引的联合归纳；误差按递推深度累计，不是按全部节点数累计；所有常数和系数次序由精确有理数计算核查。见 [ARITHMETIC_PROOF_ZH.md](ARITHMETIC_PROOF_ZH.md) 和 `generated/analytic_bounds.json`。最大分子甚至小于 signed i64 上限。

上游最近网格编码条件是 `|s-S/2^28|≤1/(2·2^28)`，该编码器未在 Core 内实现。合法 ABI 中 S>4Q 会在算术之前 trap；负数及超出 u64 的值属于 ABI 类型错误，不能伪装成 VM trap 结果。

## 开发检查与旧反例

`WORKLOAD_PROTOCOL.json` 定义固定用例、误差门槛和开发种子。两份实际 workload 各 **92 条**：90 个合法返回输入，加上 4Q+1、2^64-1 两个 trap 输入，均验证通过保留的真实 workload schema。它们每例执行一次、无 warmup，用于功能检查。

本次开发保留 **301 个不同合法输入**，包括预声明的网格、随机中心、原工作负载和后继整数。生成 JSON 的独立本地解释结果全部等于整数参考；检查范围和观察到的排序均通过。所有非法域输入在执行整数算术前 trap，非 u64 值被本地 ABI 检查拒绝。

| 旧版本反例 | 旧输出 | 新输出 |
| --- | --- | --- |
| Call 输入15→16 | 15→0，反向下降 | 0→0 |
| Risk 输入67108864→67108865 | 261322172→261322173，反向上升 | 261322169→261322167 |

这些回归点不替代全域归纳证明。原始旧输出和源码身份仍位于旧目录证据中，未被删除或重新标记为通过。

开发样本相对 80 位 Decimal 经验参考的最大绝对误差为 Call `7.123861949e-8`、Risk `3.636436781e-7`，均在 S=4Q 观察到。算术参考共执行 531,566 次操作。脚本内部墙钟 `56.361792925 s`，含依赖加载等启动成本的完整子进程墙钟 `69.473685072 s`。这些包含本地解释、参考计算和文件输出，不能作为原生内核时间，也不能与旧版本不同样本数的开发墙钟作速度比较。

## 文件、身份与使用方式

源文件 `monotone.py` 是整数参考；`proof.py` 验证精确系数、误差和区间；`build_core.py` 生成两个独立单函数模块；`local_core.py` 只解释所用标量子集，不授予 HIA 准入；`develop.py` 保留全部开发原始数据。`evidence/` 保存摘要、计时、原始压缩档案与每个文件的身份。独立代理审阅另存独立文件和 `review_evidence/`。

在本目录执行，输出目录必须是新目录：

```bash
python build_core.py /absolute/path/new-bundle
python develop.py /absolute/path/new-development /absolute/path/retained-contracts
```

| 生成原件 | 字节 SHA-256 |
| --- | --- |
| `generated/call_program.json` | `cfd9837585b0ce0648529dc7fc04beddcaa26dbe1e17b2e006cc8086dff2ecd7` |
| `generated/risk_program.json` | `492002e0714aa39fd62a2f37284f39963b34a02d85aa46d61bae6a7ea39d0c9c` |
| `generated/call_workload.json` | `ae13f38e2202e5e4138d4bef739f3fd83b96a2cd17b9b557d9af211336614898` |
| `generated/risk_workload.json` | `f18c7dcdad03814c7af6ebe6689fe475ecab03666608fcfa3a6627e5ccc56675` |

这些标识属于保留的格式化 JSON 字节；真实 HIA 正规化后产生的候选身份应单独保存。尤其应直接传递大整数原始字节，避免经 JavaScript Number 等非精确数字格式重编码 u64 上限。

当前候选不实现 BP、QVI 自由边界求解、动态群体、无界裕量尾部或任意 lambda/gain；整数单调性也不会使整数函数拥有连续导数。它提供的是更完整的局部推理算术性质，承担比缩放 Horner 原型更高的操作量，实际硬件表现仍须独立测量。
