# 可见continuation policy拟合与冻结格式

`fit_visible_policy.py`消费一个冻结run的`run_summary.json`、`checkpoint.npz`、`critic_fit.npz`和`validation.npz`。不打开原1797例归档，不读取confirmation。真实执行须在源码发布后；已经执行的资格仅用人工随机数组和固定native teacher，没有benchmark样本或模型更新。

每个QVI run固定7个候选：static d0/d16/d32/d64，以及ridge 0.1/1/10的3个dynamic政策。Direct run仅原direct基线。所有候选按η=4、实际categorical token与uint8图joint原子及完整费用评价；conditioned_eta0模型也采用相同评价口径，训练差异留在metadata。

动态在stage j、depth d终止的完整work为4+d+j：encode1、tick d、decode2、controller j+1，即4/21/38/71。Static为3/19/35/67，direct为4。硬预算71，Advance reserve=3包含最终controller和decoder。415特征从真实400维State、readout、held input和预算重新构造，并与export逐项核对。

每个ridge从depth64向0拟合；d64仅Emit，其余Emit/Continue。Emit target为该出口真实joint moment；Continue target依**已固定child政策的可见选择**索引真实全路径回报，不在含label的future回报上取最佳出口。每层保存包含model SHA、depth、ridge与child参数身份的`target_policy_id`。

统一target为E[exp(−4(R−L))]，L=−.0355、U=1；center/scale仅来自critic_fit，ridge后clip到[exp(−4×1.0355),1]。最小moment等价最大CE。终点Emit也调用并计费。报告sample-target residual，不把它当作uniform误差或泛化证明。

validation排序按真实量化joint root CE；完全相等时较低mean work优先，再固定candidate index。每个候选的完整ten-token law、终止出口和费用写入`validation_candidate_laws.npz`。选择完整政策，不按标签逐样本选static路线。包含所有static保证validation经验最优至少等于其static经验最优；这不是总体或confirmation改善保证。

## Checkpoint

每个dynamic候选一个`policy_ridge_0p1.npz`、`policy_ridge_1.npz`或`policy_ridge_10.npz`；禁用pickle。

- 标量schema为`hepta.visible-moment-policy.v1`，eta=4、reward_low=−.0355、reward_high=1、ridge、budget_cap=71、maximum_steps=64。
- depths=[0,16,32,64]；model_checkpoint_sha256绑定完整模型文件。
- 每个depth d有center_d{d}[415]、scale_d{d}[415]、coefficients_d{d}[416,K]；d64 K=1，其他K=2。
- target_policy_id_d{d}及action_names_d{d}；顺序Emit、Continue，d64仅Emit。

预测`[1,(features-center)/scale] @ coefficients`后clip。独立`infer_qvi_policy.load_policy`已实测加载、核验模型身份并复现资格决策。

selection.json保留model_checkpoint_sha256、candidates数组、selected_candidate_id。候选含candidate_id、kind、static_depth或policy_path/policy_sha256以及validation指标；另外保留best static、全部残差、时间、输入export SHA及源码SHA。推理必须核对对应model和policy文件。

## 已完成资格与使用

人工24-row拟合、13-row评价的3个ridge均完成checkpoint→独立loader→lazy inference→完整轨迹对照，输出最大误差0，费用及实际tick计数一致；总墙钟0.16230421500040393秒，没有读取digits数据。该检查验证序列化、数据流与费用，不证明实际任务改善。

源码发布后执行：

```sh
python3 fit_visible_policy.py --run /path/to/frozen_model_run --output /path/to/new_policy_directory
```

已有output目录拒绝覆盖。confirmation单独运行，不据其结果重新选择ridge、出口或模型。
