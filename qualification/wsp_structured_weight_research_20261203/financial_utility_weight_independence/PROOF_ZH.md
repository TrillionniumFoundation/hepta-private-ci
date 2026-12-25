# 固定数据下，当前货币价值头的 native utility 请求与头部权重无关

## 结论与精确范围

在原 actual ACT08082 job 绑定的 `financial_value_train.py` 中，固定数据集、数值运行 profile 和 native 二进制时，`run` 提交给 `NativePorts.call(op="utility")` 的完整请求不含新货币头参数或预测。该请求因此不随可接受的头部参数 θ 改变。对固定 native 数值函数，记这条调用返回的 utility 为 U_native，则

\[
U_{\mathrm{native}}(D,\theta)=U_{\mathrm{native}}(D),\qquad
U_{\mathrm{native}}(D,\theta')-U_{\mathrm{native}}(D,\theta)=0.
\]

在将 θ 看作实参数的延拓中，偏导同样为零。对实际离散存储权重，更直接的陈述是：任意两个仍能到达该调用的合法头部，只要 D/profile 保持不变，完整请求字节相同。这里不把运行时错误、计时或进程元数据当作 utility，也不声称任意无效权重都能通过前面的有限性/范数门。

这只针对这一个调用及其数据流。它不证明整个系统的 NDU 都是常数，不涉及 PRICE Brier 那条不同路径，也不意味着完整 candidate ID 不随权重改变。

## 原源码身份和完整调用

源文件为原 job 指定的 release08082 `learn/laya_cell/financial_value_train.py`，完整 12,916 字节，SHA-256：

`785958e293e0b522f4f3b1db98b3f18b382176d67fca1f76d6d9649bf286d74f`

本目录同时保存该完整原文件、`financial_value_data.py` 完整原文件，以及 `SOURCE_CONTEXT.json` 中的完整 `train_head`、`features_from_laya`、`run` 函数原文。没有执行这些函数。

`run` 先读取并验证固定 dataset，令 `rows = data['rows']`，重新核对当前已保存标签，构造冻结 Laya 特征和标签张量，再调用：

```python
head,diagnostic=train_head(features,target)
```

随后提交的请求原文为：

```python
utility=native.call({'op':'utility','dataset_digest':digest(data),'objective_digest':digest(PROFILE),
  'outcome_digest':digest([r['reward_id'] for r in rows]),
  'events':[{'instant':r['target_scaled']/len(rows),'discount':1.,'event_digest':r['reward_id']} for r in rows]})
```

`head(features)`、`head.state_dict()`、候选 tensor hash 和训练损失都没有进入此请求。数据中的 `target_scaled` 来自原已观察 net USD 的标签；它不是该头的预测。`rows` 的顺序、数量、标签与 reward IDs 在固定 D 时都固定。这里不需要假设该 native utility 恰好是无限精度均值；无论固定数值 profile 内如何量化或递推，输入都没有 θ。

## 证明

把请求构造记为 B(D,θ)。其四类输入仅为：数据集规范摘要、固定 PROFILE 摘要、原 reward IDs 摘要，以及按固定行顺序构造的事件 `(PythonDiv(target_scaled,n), 1, reward_id)`。每一项都是 D 与固定 profile 的函数，所以 B(D,θ)=B(D)。完整规范序列化也相等。

令 G 为同一冻结 native 数值 profile 对这个请求的计算，便有 U_native(D,θ)=G(B(D))。常值函数的有限差分为零，定义域内的实参数偏导为零。即使把实际外部进程可能发生的技术失败单列，至少仍有无条件的请求级结论：没有任何候选预测或参数信号通过该 payload 进入 utility。

这不是根据训练前后几个样本相同而猜测平坦，而是由完整请求依赖关系推出。它同样不证明整个训练产物不依赖 θ：源代码后续保存的 `diagnostic`、`head_tensor_sha256`、`candidate_id` 等确实可以变化。

## 真正驱动参数更新的目标

`train_head` 的实际实现是独立 768→1 线性货币头，参数数目 769，零初始化。原 `run` 不传 centered profile，使用该默认分支。训练循环为 16 步 SGD、学习率 0.05，以 `smooth_l1_loss(head(features), targets)` 为损失，另有梯度范数与头部范数限制。反向传播来自这条 Huber 监督损失，不来自后面那份 native utility receipt。

因此该 receipt 可以记录所绑定数据的已观察经济结果，不能单独衡量新头预测是否变好，更不能证明 ACT 策略增加了收益。训练集 Huber 下降即使实际发生，也只属于训练拟合；未来预测或策略价值必须另验。本次没有运行这 16 步、读取或比较新的模型预测。

## 两条可实施的后续接口

**冻结留出集的预测评分。** 单独绑定 candidate/baseline 完整头部字节、固定 encoder/feature profile、输入特征及原请求身份、训练/留出划分、标签货币与行为范围。由独立预测 verifier 产生 θ 依赖的预测词，再按预先固定 Huber/MSE/校准指标比较。完整保存所有行、失败与候选，不根据留出结果重选标签/范围。该门只认证此行为范围内的留出预测质量，不能自动授予新策略经济效力。

**策略价值验证。** 必须进一步绑定联合对象 `(instrument, objective, candidate model, original input, logging behavior policy, chosen action, observed reward, episode, event timing)`，并具备经过验证的转移/奖励 law，或适用的可识别评估条件。若采用 propensity 路径，还需一致性、可交换性/随机化依据、所需动作的 overlap、完整成本和终止/时间语义；知道一个概率字段本身不够。缺失反事实支持时，门应返回确切的 unbound 原因，不能把旧行为奖励总和改名成新模型提升。

当前唯一只读观察发现 5 个保存 episode 全为 BTC.USD，原金融价值头 profile 却限定 EUR.USD/25,000；3 个开仓输入未绑定，2 个仅有原 producer 的绑定声明，保存执行对象没有事件时间。本轮仍未重新核原请求前缀或 join ACT40。具体原件与成本见独立 reward observation 证据；这些事实说明后续接口目前哪些前件缺失，并不改变本证明的源级 θ 不变性。
