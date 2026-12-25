# v3 有限未来概率引导：独立数学审阅

2026-12-19。对照原件为 `INDEPENDENT_MATH_REVIEW.json`，其中绑定实际审阅的 `lookahead.py` 与 `guided_adapter.py` SHA256。本次检查只使用手工小字母表和固定随机数种子的合成概率，没有读取目标、已训练权重或云状态。主机没有 Torch/Transformers，实际 tensor 边界保留给云运行中的专门检查。

## 执行分布的准确含义

设 Qwen 当前 token logits 为 ℓ，温度 T=0.7，已提交 ASCII 字节为 y。候选 token a 的已验证字节载荷为 b_a；公开 mask 的剩余约束在有限二阶字符模型 g 下的概率为

\[
h_g(j,c)=P_g(\text{剩余公开 mask 合法}\mid\text{字节位置 }j,\text{末两个字符 }c).
\]

代码先用既有 FSA 保留有合法完成路径的 token，再加 `T log h_g`。Transformers 4.51.3 将自定义 processor 合并后，才加入温度、top-k 和 top-p 算子；已核验其官方 [generation/utils.py](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/generation/utils.py)，Git blob 为 `95d211cd5e31d79d4c926f78452fb5662f5125cf`。

因此在 top-k/top-p 截断之前，实际权重为

\[
\widetilde q_g(a\mid y)\propto
\mathbf1_{a\in\mathcal A_{\rm FSA}(y)}
\exp\{\ell(a)/T\}\,
h_g(|yb_a|,\operatorname{tail}_2(yb_a)).
\]

top-k/top-p 再按这一组引导后权重选择支持并重新归一化。直接加 `log h` 而不乘 T 会产生 `h^(1/T)`，与本计划不同。

h_g 是有限字符模型的未来公开合法概率。它不是 Qwen 在其原始 token 律、EOS 规律和抽样截断下的精确未来概率，也不是语义回报的 continuation value。即使 guide 来自有限 NDU 训练，该训练目标也没有直接优化这里的 Qwen 混合抽样律。当前运行只使用冻结权重做推理，不更新 Qwen 或三个 guide。

## 核查的关键边界

1. **跨字节长度使用绝对 log h。** 实现直接在 log 空间反向求和，没有借用 `bridge.partition` 的逐位置归一化 beta。候选 token 可跨 1、2、3、4 字节，因此各位置的任意缩放常数不能相互消去。
2. **状态包含实际已生成内容。** 候选的每个字节均进入末两字符更新，包括已知字符和空格；同一字节串采用不同 token 分段得到同一个引导值。重复字节载荷的不同 token 保留其原 Qwen logits，并得到相同 h。
3. **已知未来字符仍贡献概率。** 硬约束只规定这些字符必须出现，不能把其模型转移概率改成 1。hole 与 FSA 同样排除空格和下划线。
4. **终止按固定有限字符模型解释。** 到达完整字节长度时 `log h=0`，只有 FSA 允许的 EOS 可被选择。该 h 没有额外估计 Qwen 自然生成 EOS 的概率。
5. **现有 h 近似误差界有适用范围。** 在固定支持内归一化的误差界不能直接跨越 top-k/top-p 支持切换；本次没有声称已测得相对 Qwen 真正 h 的统一误差。

## 独立小模型核验

对字母表 `a,b,空格`、六个不同公开 mask 的所有合法前缀，直接枚举剩余合法字符串并相乘求和，与实际 `BackwardLookahead` 对照，共 49 个检查。最大绝对 log 概率差为 `4.440892098500626e-16`。另核对跨长度候选、token 分段等价、重复载荷、终端 EOS，以及三个非法/篡改前缀的拒绝。

一个能辨别绝对尺度错误的例子：mask 为 `_a`，模型在首字符 a/b 后生成末尾 a 的概率分别为 0.9/0.1。候选 token 字节为 a、b、ba，其绝对 h 为 `[0.9,0.1,1]`。同 logits 下引导权重归一化为 `[0.45,0.05,0.5]`。误用逐位置归一化 beta `[1.8,0.2,1]` 则变成 `[0.6,0.0666667,0.3333333]`。实际 v3 返回前一组绝对值。

上述两个模块身份下未发现数学阻断。随后完成的执行前核对另存 `INDEPENDENT_CLOUD_REVIEW.json`：85,203 字节冻结源 SHA256 为 `4d5e68da1ae3a2d70647915e61f2a1ce2f9a84ad622e78280daa47e4158b26f4`，嵌入模块及 PLAN/INPUTS 与原件一致；96 个输入与 v2 逐字节相同，三个固定 guide 对应 288 个唯一调用，输出 token 总上界 5352。费用记录包含 h 构造与生成中的引导时间，未知中断费用没有记作零。该源身份下未发现执行前阻断；实际 Torch 边界和完整云运行仍需以运行后原件核对，本页不把尚未发生的执行列为通过。
