# v2 独立问题：保留完整参考价值，再减少联合 head 修改

v1 已冻结、执行并封存。它解决“相对原父策略保值、最小化 head 修改”的问题。其范数减少 28.3791%，但相对先前 closest_highest 在两个设计世界根价值下降。v2 改变安全基线，因此是一个明确的新问题，不是对 v1 求解失败的重试，也不是根据 Fresh128 作修补。

## 不变项

- 只用同一 33 个已暴露设计世界和同一 13,452 个状态；不读取任何 test 或产生新随机世界。
- 相同 W1 charge 第 3 列清零、相同 hidden49、相同 196 个 head 参数族。
- 相对原父 head 半径 4、相对已冻结 reference 的每组 logit trust 半径 1。
- 相同严格 tanh 区间、余项系数 1/10、first-max tie 规则，以及 lower-ID unsafe 的 \(2^{-20}\) 正 margin。
- 不搜索或缩小 margin，不扩半径、不变更 W1、不改 law 或奖励费用。

## 改变的约束目标

两套固定 law 下，先对完整参考价值缓存 \(V_{\rm ref}^{\ell}\) 逐状态检查原动作的精确 Bellman 等式。用同一图和参考未来价值计算所有合法动作：
\[
 Q_{\rm ref}^{\ell}(s,a)=r^{\ell}(s,a)+
 \sum_{s'}P^{\ell}(s'|s,a)V_{\rm ref}^{\ell}(s').
\]
对 continuation，实际实现沿用原 fee 约定
\(\sum_{s'}p(s')\bigl(V_{\rm ref}(s')-\mathrm{fee}(s,a,s')\bigr)\)；不能把费用重复扣除。

定义
\[
 S_{\rm ref}(s)=\{a:\;Q_{\rm ref}^{\ell}(s,a)\ge
 V_{\rm ref}^{\ell}(s),\ \ell\in\{\mathrm{independent},\mathrm{learned}\}\, .
\]
每个相同 hidden/mask 组使用成员集合的交。固定 witness 取该组一致的 reference 实际获胜动作。若缓存显示组内 reference 动作不一致，预检停止并记录，不自动换任意标签。Reference 动作本身在每个状态满足 Bellman 等式；因此动作确实共同一致时，它必在共同安全集内。

只要求 witness 胜过新 unsafe 集。其他新 safe 动作获胜可以接受。实际新策略每个状态选出的动作都在 \(S_{\rm ref}\) 时，由有限 DAG 末端向前归纳：
\[
 V_{\rm new}^{\ell}(s)
 =T^{a_{\rm new}(s)}_\ell V_{\rm new}^{\ell}(s)
 \ge T^{a_{\rm new}(s)}_\ell V_{\rm ref}^{\ell}(s)
 \ge V_{\rm ref}^{\ell}(s).
\]
图的概率非负且规范化，费用和终端收益在比较中固定。这个证明保持参考已获得的全部设计状态价值；仍不是新分布保证。

安全交集为空只表示这种一步 policy-improvement 证书或相应共同动作约束不成立，不能直接排除所有允许未来改善补偿的策略。

## 预检边界

本阶段不调用 SLSQP 或任何其他优化器，不调用 Actor，不改变参数。唯一一次预检做：

1. 完整输入和源码身份核验。
2. 33 世界两套 law 全动作图合法性核验及 26,904 条参考 Bellman 等式检查。
3. 8,202 个组的共同 \(S_{\rm ref}\) 和 reference 动作一致性检查。
4. 复用已独立验证的曲率 compiler，编译新的固定 witness QCQP。
5. 用 Fraction 检查未修改 reference 自身是否满足固定强 margin、trust、半径；完整保留失败约束。

Reference 的原始 F64 argmax 可以是安全策略，但它不一定满足固定 \(2^{-20}\) 的加强 margin。预检中 reference 某些 margin 行为负，不证明 QCQP 不可行，也不允许自动改 margin。后续单次 SLSQP 可以从该参考点作不可行初值，但必须另行冻结求解源码、预算与接受门。

“候选 norm 不大于 reference”在后续仍作为明确工程接受标准：本轮希望保住全部既有价值同时减少修改。如果固定保守问题只能找到更大 norm，即使原价值门通过，也报告本轮工程目标未达成。这项标准在 reference 不满足加强 margin 时并非 QCQP 数学必然性质。

## 成本与未来单次求解计划

预检独立 process group 硬时限 60 秒、单 CPU 线程，磁盘余量门 256 MiB。超时或失败无自动重试。输入约 12.75 MB，预计新增中间证据不超过 30 MB。不需要 GPU，不申请新的云资源。

如果预检闭包成功且根任务确认，未来另冻结一次相同 SciPy SLSQP（worker 180 秒、整个科学阶段 300 秒、200 iter、ftol \(10^{-12}\)），仍需精确原约束和半径检查、近最优 gap 证书，然后候选先冻完整字节、只执行一次完整原 Actor 与两 law DAG。接受同时要求：

- 精确 QCQP 原约束、head 半径、trust 通过；
- 相对原父的 head norm 不大于固定 reference 的 head norm；
- 全部原始 F64 动作属于共同 \(S_{\rm ref}\)；
- 每个设计状态两 law 的完整价值不低于 reference。

本预检协议不授权该后续求解，也不授权任何独立新世界。v1 及其负结果原件不变。
