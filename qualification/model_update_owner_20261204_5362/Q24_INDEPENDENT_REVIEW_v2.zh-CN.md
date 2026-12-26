# Q24 v2 独立复核补记：量化策略 P2 已闭合

本补记只复核上一份独审提出的 delta，不重跑脚本、Rust、HIA 或模型。原独审 SHA256 为 `a8b10e3b177ffe5045d6a22d6b70c587f9a5ba615711d966daa11c1974ee8442`，保留原文不覆盖。

## 本次固定版本

| 对象 | SHA256 |
|---|---|
| q24_retention_kernel_proof.py | 597cd04cadd548b819c6a9dca0e6fbdf1085ce95944f5925ad9b5afe273e59ca |
| q24_retention_kernel_proof_v2.json | c2693102788eeb222b5ed9d8c6aea805ac9de57a88e442f97a7e58fe926a9fd9 |
| Q24_EXACT_RETENTION_AND_HIA_BOUNDARIES.zh-CN.md | 36a65167b85305e164dc7b750718a9bfd61e32d72cf52a87b6d93f1882f5a9ac |

路径均在 `/tmp/hepta-agentd-native-recovery-5362/`。已实际读取并核对这些 SHA。

## 复核结果

**上一版的量化策略 P2 已闭合。** 新增 `nearest_ties_away` 使用精确 Fraction 的分子/分母计算最近值、半值远离零，正负符号处理正确。它模拟指定舍入规则，不能被泛化为任意非精确 FP64 输入与有理数完全相同。

新增 y1_q=1、y2_q=0、lambda=1、z1=z2=1 的 bias 子问题：第一轮精确半单位冻结为 1；第二轮从冻结状态得到 2/3，冻结仍为 1；两行合并一次求解得到 1/3，冻结为 0。脚本断言 `(first, sequential, pooled)=(1,1,0)`，新 JSON 记录一致。这些值处于合法 value 目标范围。

原 y1_q=3 的朝零状态冻结反例保留，并明确标记它不同于当前 ridge coefficient freezer。文档已区分原 `f64::round()` 参数冻结与推理最后朝零整数除法；明确没有声称生产已实现 RLS 或存在该 native 漏洞。文档亦补明数值通道保持不意味着新 head/generation/action digest 身份保持。

HIA row64 ABI、输出拒绝边界、整数零空间充分非必要、4096 维分解与 511/512 单累加界没有因本 delta 获得额外 native 资格。root 新 JSON 的约 0.269 秒只作为那次 Python witness 的既有计时；本审阅不将其作为训练、模型或 HIA 性能证据。
