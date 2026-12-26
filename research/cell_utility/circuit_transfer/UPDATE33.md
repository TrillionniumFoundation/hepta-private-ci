# 共享表示能达到多少收益

截至 2026-12-26 14:15 UTC 的主线复核。[上一组](UPDATE31.md)之后两次提交都只新增 research 内容，重建 Git 根分别与目标相同。最新有 20,392 个路径。[树 32](main32.json) · [树 33](main33.json)

[7a4777d0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7a4777d032b05034905dcdb11497b83e3b24b279)增加了固定表示下可达价值的界。状态被同一程序观测混在一起时，要求它们选同一动作。对有限有向无环图放宽动作及占用约束可得策略上界，必须覆盖每个合法策略实际可能到达的位置。旧策略占用不能充当通用上界。静态 CVaR 还需要完整损失支持，不能仅取某一个阈值。

[独立程序](wsp33_review.py)重验固定人工样例、原始占用与对偶，见[精确结果](wsp33_review.json)。两个根各占一半，答对得 1，各自正确动作不同。每次调用扣 0.01，最差 5% 损失按四分之一加权。只能选同一动作时，真实最优为 0.49。能区分时为 1.24。对两个阈值分别核对，采用每个根真实上限 1/2 的松弛给出 0.49，换成 1 的宽松上限给出 1.24，差 0.75。缺掉一个阈值、删除对偶项、错误设为零占用都在负测被拒绝。源码收据注明静态读过一次 checkpoint，未在真实完整状态图计算此界，未训练。我们独立验证的是人工例和记录绑定，没有加载 E6。

[3e58ae23](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3e58ae23c938c2e1cee4e65f210edb512cc5cb00)是在隔离目录提供 threadpoolctl 3.6.0 的依赖附录。重核协议和主机驱动摘要及 27 项科学源数量。此提交的供应后导入验证仍待执行，不能按有新模型记录。

Chain 主线仍为 [660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。并行资料的[432 引用复查](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0e23d9bb0046e3e12fc2da27100dc589154eee95/qualification/trajectory-useful-learning/public_fit_next.md)多出 44 个路径和对象对，合计 305,144，独立位置上限仍为 31/60。Hepta 并行线新增[三种计价比较代码](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/688ab1acc7b81592a05b72a47488393135a1bda4)和[按到账时刻计算周转量](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9b1e9aaa14e6629b2d1cd9d4085794db3bff4477)。所查改动包含计价和余额逻辑，未据此认定实际有人使用或付费。

## 直接用于失败转交的特例

对每个首次失败位置 s，给定可见类 C 和可选重试者 j。记 $w_{sj}$ 为通过位或预先声明的扣费后收益。一轮重试后终止，没有下游动作改变占用。相同可见类必须共用动作，则所有此类程序的总收益至多

$$\sum_C\max_{j\in A_C}\sum_{s\in C} w_{sj}.$$

每类选一个最大化的 j 就可实现，所以在不限制表大小和共享容量时界是紧的。类内随机化只能得到加权平均。细化类不会降低最优值，但实际从另一组任务学到的表可能退步。若一个对端的总接单数有约束，就不能直接独立最大化各类。

[Chain 对十对配置的独立重算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0118e55f182ad7567ded92bb84aca1230e156144/qualification/trajectory-useful-learning/circuit_transfer/HANDOFF.md)按初始配置划类，分别得到 431 和 491 的事后上限，逐题解开分别为 732 和 836。两个训练图均被同入度控制集里的其他图严格支配。此特例没有隐藏状态转移或动态 NDU 风险。

W32 指向第 32 个主线快照的 literature/fixed_representation_bound。W33 指向第 33 个快照的 safe_action_margin_v6/execution_dependency。W30、W31 见[原先定义](UPDATE31.md)。

~~~sh
python3 -B wsp33_review.py "$W32" "$W33" "$W30" "$W31" | cmp - wsp33_review.json
python3 -B -m unittest test_wsp33
~~~
