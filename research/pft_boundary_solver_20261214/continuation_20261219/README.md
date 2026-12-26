# PFT 端点逆求解与分片训练：2026-12-19 实际推进

已知 input/output 可以定义逆向训练目标；给定 checkpoint、编辑空间、保持条件和正则项，可在适当子问题中求一组明确的参数修正。端点本身既不唯一确定原模型权重，也不免除一般非线性优化与验证成本。本目录落实的是有限场控制及固定特征输出头的可核验组件。

## 本轮实际新增

| 组件 | 已完成的证据 | 接受范围 |
|---|---|---|
| D-range SPD bridge | 9 项测试；Colab 实际执行，40 阶段、120 RHS | 已知两组存档的完整二次值函数和116维动作 |
| 真实双主机列分片 | 两个 owner、四个成功任务；10 阶段、30 RHS | 实际 Gram、dual、动作传输和原方程组合正确性 |
| Observed Riccati adapter | 9 项测试；全时域 KKT 及完整噪声树；从存档构造的80阶段、400 RHS | 时变 E/target、四维loss/momentum、drift/noise的有限线性模型 |
| FP32安装诊断 | 原九组候选的缓存计算完成、输入身份不变 | 固定缓存目标的条件误差界，无新CE/模型/final调用 |
| 保持约束 | 完整词表margin半空间；固定方向区间实现；21项测试及96个Fraction对照 | 一维浮点可行性诊断，无新模型质量结论 |
| 精确自有kernel生命周期 | 新helper及22项本地测试，独立修复完成状态与回执边界 | 新源码只有本地mock资格，实际清理仍被一个未知归属连接阻塞 |

## 数值与执行结果

Colab使用HeptaRuntime适配器、标准CPU、Python3.13.18/NumPy2.4.6，原任务一次派发成功，进程已停止，完整结果已取回并校验。原方程最大相对残差为6.755913835676162e-16，完整存档策略/值函数最大绝对差2.6645352591003757e-15。测试加回放0.475038秒仅是payload范围。

双主机使用相同Python标准库owner实现，各持有58个参数列。协调端使用实际回传Gram求解，随后使用实际回传动作重算完整原方程。最大相对残差7.268991218763525e-16。唯一应用输入79,425字节、输出88,142字节；四个启动工具往返1.409/4.031/2.298/4.648秒。owner数值wall相加0.012550秒不等于关键路径，也不能据此报告训练加速。它复用存档P_next，未执行分布式Riccati反向递推。

新observed adapter从同一存档新构造F4/D4/Q4，并使用常数及预先固定的时变目标。16种配置与原版116维dense oracle比较，最大K绝对差7.105427357601002e-15。独立KKT检查保留全部状态和控制，一次解整个时域；相关噪声216叶树也直接枚举。原field_spd.py冻结字节不变。

FP32九组已记录目标增量均低于其Taylor诊断界。原选中N的安装误差Frobenius范数2.725639617520395e-7，条件固定目标gap诊断界1.4569319954778943e-10。较小目标扰动不等同于安装点满足原梯度停止规则；也不建立真实最终质量。

## 推导与实现入口

设a>0、P半正定、D=UΣVᵀ，R=UΣ，q=Pμ+ell，则

```
S = a I + R.T P R
u* = -V solve(S, R.T q)
```

S真正对称正定；aI+PDDᵀ一般不对称。任意候选必须回到未截断D检查g=au+Dᵀ(q+PDu)。强凸性给出动作误差≤‖g‖/a，但这里浮点代入是诊断，不是严格误差包络。

对参数列owner，DDᵀ=ΣDiDiᵀ，局部动作ui=-Diᵀdual。精确代数等价需要统一checkpoint、场、目标、effort与分片覆盖；它不自动提供开放参与者的数据真实性、异步容错、实际安装或收益结算。

保持约束使用固定hidden和完整parent logits：h(delta_j-delta_c)≤margin_j−2epsilon−tau。固定方向delta=alpha*delta0时，正斜率产生上界，负斜率产生下界。全部不可写竞品共享更新系数，可以取最大父logit代表，但必须排除winner自身。epsilon必须覆盖整个alpha域；旧候选安装误差不能转给新alpha。

## 保留的失败和未知项

- 原四臂模型评估的D/C保持top1变化为3/128，超过允许1；不能据此报告整体质量门通过。
- 原CE基线未收敛并回退parent；搜索耗时比不是等质量训练加速比。
- 原Newton final身份保持retired_unobserved；历史最终结果与成本未知，未换身份重放。
- 新保持组件尚未读取真实校准缓存；当前文件元数据请求遇到SSH原期限，历史schema不能代替新读回。
- Colab专属kernel最后确认为idle且connections=1，归属未识别。whole-runtime release原拒绝保留；DELETE次数为0。后续只读进程探测另有launch_unknown原身份，未重新派发。
- 新kernel helper与初版live记录绑定不同源码；初版计划对新helper会被HELPER_HASH_MISMATCH拒绝，不能把旧live观察当成新源码资格。
- HIA原生执行、模型独立留出收益、多参与者完整成本及生产准入均未由这些数值结果建立。

## 文件导航

- [数值桥、运行方式与范围](field_spd/README.md)
- [Colab聚合](field_spd/COLAB_AGGREGATE.json)与[初始回执](field_spd/COLAB_RECEIPT_INITIAL.json)、[后续资源回执](field_spd/COLAB_RECEIPT.json)
- [真实双主机实验](two_owner_replay/README.zh-CN.md)及[传输成本](two_owner_replay/TRANSFER_ACCOUNTING.json)
- [Observed adapter独立审阅](field_spd/OBSERVED_RICCATI_REVIEW.md)及[计算前冻结协议](field_spd/OBSERVED_RICCATI_CHECK_PROTOCOL.json)
- [完整词表保持推导](field_spd/PRESERVATION_CONSTRAINTS.md)、[缓存可用性](field_spd/PRESERVATION_CACHE_INVENTORY.json)、[区间API](field_spd/PRESERVATION_INTERVAL_README.md)
- [FP32缓存诊断公开投影](../continuation_20261217/fresh_model/newton_supplement/fp32_bound/reanalysis_20261219/FP32_INSTALLATION_BOUND_PUBLIC.json)
- [kernel生命周期独立审阅](field_spd/KERNEL_CLEANUP_INDEPENDENT_REVIEW.md)

公开材料包含源码、聚合结果、固定来源摘要与适用范围。原矩阵、主机私有路径、账号与云端端点保留在授权的私有证据中。结果不把实验预算或计划时长计作已完成的连续研究时间。
