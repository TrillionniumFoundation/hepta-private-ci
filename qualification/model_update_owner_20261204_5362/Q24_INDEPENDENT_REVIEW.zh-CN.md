# Q24 / HIA 数学材料独立复核

## 固定审阅对象

审阅者：独立 chain_audit agent。本次只读源码、IR 结构、数学脚本和既有 JSON；**未重跑 Python witness、Rust、HIA、模型或训练**。

| 对象 | SHA256 |
|---|---|
| Q24_EXACT_RETENTION_AND_HIA_BOUNDARIES.zh-CN.md | 9a2366b608e2f6d94ffa93dcba2addddfce4ed4cee0c42ee6513afad23475800 |
| q24_retention_kernel_proof.py | b31c0bad3961326020d79048068ff70a2966d5ce174b60fa753b91163a10cb08 |
| q24_retention_kernel_proof.json | ada8721f82e4ae11a122f08a28b555a1bbd847f7ed3f2daa6a342ed39d6974cb |
| HIA_RETAINED_CANDIDATE.json，62,490 bytes | 63c158690f57842b5a0474961ba0f03a73ea0fee00903a24899e6a1de4774c80 |

四件原文位于 `/tmp/hepta-agentd-native-recovery-5362/`。引用固定 Rust 源 commit 为 `7b43fe820cd4c4498faf31cbe0d0b3a69c7d37d4`；关键 blob：`cell_head.rs=262a6c05683efccb30f416cda614493c39a5bec8`，`cell_head_ridge.rs=cf02e265626b5677796f86f569d16b6558987222`。未来修改文档/脚本须记录新哈希，不能把本审阅当作未见新版本的确认。

## 结论

未发现使核心代数、范围界或保留 IR 接口分析失效的 P0/P1。保留一项**量化策略需要区分**的 P2 建议，见下文。此结论不是 native 正确性、性能或生产授权资格。

1. **整数零空间条件正确且仅充分。** 增广向量包含 bias 坐标 Q。若量化后的整数 delta 与所有保护列零内积，则原 accumulator S 不变，数值 logits/value/uncertainty 不变。文档同时列出朝零截断各正/零/负输出的完整整数区间，正确说明不同 S 也可能得到相同输出。满秩仅排除非零 accumulator-preserving delta，不能据此排除所有 quantized-output-preserving 更新。这里的“输出不变”指数值通道；新 head/generation/action digest 不会因此自动保持旧身份，也不赋予采用权力。

2. **固定 bias 的可行解和损失正确。** 原两行 slope ±3/4，候选 slope 0，bias 3/4、1/4。六行训练 SSE 分别 159/16 和 15/4；A retention 均 1/8，B 从 2 到 1/8。lambda=2 的参数变化代价为 9/4，总目标为 6。H_slope,slope=7/2、delta RHS=±21/8，因此固定 bias 子问题最优 delta 为 ±3/4。整数条件只保护 A；B 的改善依赖显式重放，文档没有把它升级为未知用户保证。

3. **递推公式正确。** 固定原先验、固定 lambda 的 Sherman–Morrison/RLS 递推，在精确算术下等于合并样本的一次求解；中途舍弃参数的量化残差会改变后续迭代。脚本的 y1_q=3、y2_q=0、z1=z2=1 是合法实值/value 目标，不是假 one-hot 标签。它可嵌入零 feature 的 bias 子问题；不是声称本仓库已有这样一个生产 RLS 调用。

4. **i64 界正确。** 乘积 |p|≤2^54；floor quotient 的绝对值≤2^30。4096 项加 bias 的 quotient-sum 界为 4,398,180,728,832；余数和上界 68,719,472,640，carry 及最后朝零修正仍远离 i64 边界。负数必须用 arithmetic shift / 非负 remainder，并在负、非整除时加 1。单 raw accumulator 加最大 bias 的 511 项可保证安全，512 项可溢出；不能把完整 4096 维 Cell 的 i128 直接换为 i64。

5. **HIA 原件接口分析准确。** 已直接解析同 SHA 原件：row2 是 5 参数；row64 是 64 feature 加 bias 共 65 参数，64 次乘法的 weight 都取自 IR 常量；其绝对值和为 2,365,587,484。没有把它说成动态 64-weight ABI，也没有把该 candidate 的 specialization 限制归于整个语言。

6. **行核与完整 Cell 语义有清楚区分。** row2 的合法最大 operands 得到 136Q；固定 row64 的符号对齐输入得到 19,058,917,600，均超过完整 Cell 的 ±8Q 输出界。原 IR 只含 operand guards 与数值返回，完整 Cell 源另拒绝输出越界、负 uncertainty 并绑定身份。这可以是合法的内部行算术接口；不能单凭这点称 native HIA 漏洞。当前报告亦未宣称 native emit 成功或速度优势。模型解释器的 sampled case 数不是全域证明，4096 域结论来自代数界。

## P2：参数冻结与最终推理除法不能混用

**状态：待 root 补充独立 v2 材料。** 保留 v1 原件，不覆盖；收到新的文档、脚本和结果哈希后，只复核这一量化策略 delta。

固定 `cell_head_ridge.rs` 的系数冻结使用 `(coefficient * Q24).round()`（最近值，半值远离零）；`CellHeadV1::evaluate` 的最终整数除法才朝零截断。脚本 `trunc_div` 反例明确研究的是**每步朝零冻结状态**，该数学反例本身正确。

但 y1_q=3、y2_q=0 在最近值冻结下，两种策略都得到最终 1，不是当前 native freezer 策略的反例。建议保留它并明确上述策略边界，或追加最近值策略的简单反例：

- lambda=1、W0=0、z1=z2=1，合法 value 目标 y1_q=1、y2_q=0。
- 首次 exact 状态为 1/2 Q24 单位，最近值冻结为 1。
- 使用已冻结状态做第二次递推，得到 2/3，最终冻结为 1。
- 两行合并后一次求解为 1/3，最终冻结为 0。

这仍只反驳“任意中途量化都与一次性求解相同”的假设，不能被写成现有 native RLS 缺陷或模型性能结果。修改或追加后应保存新脚本/JSON/文档哈希。

## 资源与可信范围

本审阅只做 bounded 文件读取、SHA256 和 IR 结构检查；没有重发 UNKNOWN emit，没有编译、训练、模型调用、授权签发或增加后台任务。0.270 秒仅为被审既有 Python witness 的记录，不是审阅者新跑出的计时，也不应作为 HIA 对 Rust、权重编辑对 BP 的速度证据。
