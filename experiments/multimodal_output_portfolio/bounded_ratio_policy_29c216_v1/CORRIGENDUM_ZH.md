# RATIO-C01：相同可见特征合并还要求相同 routing 温度

本更正绑定原包 `ndu_bounded_ratio_policy_v1`，SOURCE_MANIFEST SHA256 `4d8e6c125e72bcb54eb4294844e739684d8440df6c4a99362c3170e853fa7ce6`。原全部源码、主稿和固定资格保持原字。本片只补必要前提；没有执行 solver、资格、exp/log、模型或 H。

## 纠正的精确范围

THEORY §7 第一句及 INTERFACE 的同观测说明应读为：同一个确定性 critic 在相同 owner、相同完整 features、相同允许支持、**相同 inverse_temperature alpha** 及其他相同 routing 上下文下，输出相同策略。alpha 是 `visible_modal_critic.soft_policy` 的独立输入，不能只由 features/owner/support 相同推出它相同。

反例取 critic 输出 m=(0,1/4)。alpha=1 与 alpha=2 分别给两动作概率比 exp(-1/4) 与 exp(-1/2)，不相同。这里只用 exp 的严格单调性作解析证明；没有执行超越函数。

`collapse_identical_features` 实现的是“强制这些行采用同一概率”的精确代数合并；调用者若把它作为真实 actor 的必要限制，必须事先验证上述所有 routing 条件。库当前没有 alpha 参数、也不会检查或猜测它。若 alpha 不同，不可仅凭特征相同就把行合并；可以分组或拒绝这一必要性主张。加入 alpha 后的完整条件下，原加权 A/B、组权重与 min ratio 的代数完全不变。

原实际 GC `gc_forward.generate_row` 对每行显式调用 `inverse_temperature=4.0`，因此当另外几项同点条件确实成立时，本缺项可由实际来源逐项补齐；并非声称实际两个开发输入已经具有相同 features。B05 是预声明共同 routing 温度的有限解析反例，九组资格及所有枚举次数不变。

§8 的共享参数判据已经使用一个共同 alpha；如要推广成 alpha_i，必须将每行公式改为除以 alpha_i，并保留共享参数/box 判断。本包不新增这种推广。

## 保留的边界

相同 alpha 不提供任务状态充分性，也不证明任意不同特征行的自由 LP 策略可由115词共享 sigmoid 网络实现。ratio LP 的原始/对偶最优性、包含界和每节点递归改进定理仍只在原声明条件下成立。本更正不把 source-only 包升级成实际模型或资格通过。
