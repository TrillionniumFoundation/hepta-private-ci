# 冻结权重编辑的512世界确认实验

本实验已完成。原先在177个开发世界上同时满足两种 law、两个基线四预算的 full-support direct ray，在新生成的 pooled512 上仍优于 E6，但相对真正的零编辑解析父策略发生 CVaR 回归。匹配的 Adam endpoint 和 Adam ray 在 pooled512 上通过全部经验预算；OOD256 中没有任何冻结编辑候选同时通过全部条件。

完整失败、原始端点、全部 ray、两个父基线与固定 eta 教师均保留。没有利用本轮结果重新选择参数，也没有在运行中的交易模型应用参数。生成世界属于预声明模型分布，不是新增市场标签或 realized PnL。

## 设计与真实执行

模型为原 E6 checkpoint，SHA256 `da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d`。它和 pocket 设备上的 Laya321M 属于两个不同实验对象。

在唯一一次熵读取之前固定六个已有端点和它们各自的 maximum-NDU ray：root、teacher-support、去掉四个新增特征的 teacher-support，各包含直接求解与4096步 Adam。12个编辑标签与 E6、zero159、fixed-eta teacher 共15个标签。直接参数来自旧开发样本拟合，不在本轮重新拟合。

IID与OOD各256个独立 proposal，条件于固定的6480项历史排除集；接受的 peers 不进入排除集，遇到重复会保留。本次512个 proposals 均被接受，历史碰撞和 peer 碰撞均为零。这里没有实际覆盖碰撞分支。源码、协议、历史集合、参数族和原模型 qualification 在采样前绑定。单个保存的 entropy tape 为131072 bytes。

所有 public worlds 先保存，再生成完整图；所有动作先冻结，再计算 independent law 的完整 PMF。新增227656个物理状态，238473个费用增广状态；实际原 Actor 调用227656次，显式表示交叉检查同样227656次；单状态 residual forward 3100149次；完整 PMF 去重计算13966次。没有梯度更新。原177世界的76984状态 Actor qualification 先于熵执行，逐字节核对 hidden、outputs、masks、actions与scores。

主实验 CPU 366.369018314秒、wall 392.369385114秒、峰值RSS 170060KiB。使用此前已记录的 HeptaRuntime 云端 staging 失败之后的单线程本地CPU。资源上限为540/560 CPU秒和600 wall秒；本次第一次科学运行完成，未重抽或扩展预算。

## 主要结果

以下为 learned law 的 pooled512，CVaR越小越好，NDU定义为 `mean - CVaR95/4 - calls/100`。通过条件为 mean不降、CVaR不升、calls不升、NDU严格升，并同时比较 E6与zero159。完整15标签、两种law、三个cohort见独立报告。

| 冻结标签 | mean | CVaR95 | calls | NDU | 两基线四预算 |
|---|---:|---:|---:|---:|---|
| E6 | 0.2021919254 | 1.2410855593 | 4.4381629143 | −0.1524610936 | 参考 |
| zero159 | 0.2159962777 | 1.2146584226 | 4.6151441784 | −0.1338197698 | 参考 |
| 固定eta教师 | 0.3359960932 | 1.1913795284 | 4.7165304058 | −0.0090140929 | calls失败 |
| support direct endpoint | 0.1844604259 | 1.2097835756 | 3.7976648424 | −0.1559621164 | mean/NDU失败 |
| support direct ray | 0.2226421936 | 1.2180052362 | 4.4319858187 | −0.1261789736 | zero159 CVaR失败 |
| support Adam endpoint | 0.2196723401 | 1.2045744945 | 3.9298588910 | −0.1207698724 | 经验通过 |
| support Adam ray | 0.2279441020 | 1.2115135692 | 4.4274523180 | −0.1192088134 | 经验通过 |
| no-extra direct ray | 0.2213164363 | 1.2182642440 | 4.4287382675 | −0.1275370073 | zero159 CVaR失败 |

independent law 给出相同的 pooled512 通过标签。开发集中的 direct优于Adam排序没有延续到确认集。原开发拟合阶段的40.69倍时间比不能解释为端到端加速：加入旧开发ray搜索与评估，direct分支总计140.445742265 CPU秒，匹配Adam分支123.621140758 CPU秒，且两者未计共享准备、独立审计、原始评估或本轮确认成本。

## 统计结论

预声明96项单侧均值/调用比较：12候选×2laws×2baselines×2指标。原Hoeffding family界仅支持8项调用减少，全部来自损失mean质量的root端点；没有正的总体mean改善下界。完整世界PMF减少了轨迹模拟误差，但不能消除世界抽样误差。

4000次配对分层bootstrap使用相同重采样索引，记录95%描述性区间。direct-support ray相对zero159的learned mean改善为0.0066459，区间跨零；Adam-support ray为0.0119478，其描述性区间为[0.00183984,0.0224955]。这些区间不是96项同时保证，也不构成总体CVaR或NDU保证。

另行固定的次级经验Bernstein分析使96项下界全部变紧，但没有新增阳性比较；它不替换原预注册Hoeffding，也不把两个95% family联合冒称共同95%。详细公式和保守舍入见相邻 `structural_methods/FRESH_SECONDARY_DERIVATION.zh.md`。

## 独立复核

相邻 `action_independent_review/fresh512_report.public.md` 用完整CDF分位点和 `t+20E[(loss-t)+]` 独立重算风险，区别于原最坏5%质量截取实现。90个cohort/law/label分布、540个精确指标身份、240个原pooled预算、96个配对差值和192个Hoeffding数值身份全部一致；额外记录480项domain预算。

12个参数向量逐字节匹配开发期冻结权重并通过精确半径。复核用10.659357271 CPU秒，没有重跑Actor、图、PMF或bootstrap。保存的bootstrap数值及百分位点一致，重采样权重未保存，故未声称独立重放bootstrap采样过程。

原RESULT绑定family、qualification、statistics及bootstrap draws；部分顶层图/动作/PMF清单未直接进入原RESULT。独立复核检查所有成员pins，并记录读取时顶层摘要，保持这一来源边界。

## 复现入口与文件

`PROTOCOL.json`、`inputs.py`、`worlds.py`、`statistics.py`、`run.py`为原运行源码；`test_statistics.py`覆盖小型数值例子。`collect_public.py`在运行完成后提取仅含聚合结果、协议、计数与身份的 `RESULT.public.json`，不参与科学运行。

```sh
python -B run.py --inputs "${FROZEN_PRIVATE_INPUT_DESCRIPTOR:?set the source-bound descriptor}" --output "${NEW_PRIVATE_OUTPUT:?set a new directory}"
```

输入描述符指向已授权私有模型、固定源码闭包、资格fixture、开发拟合/搜索结果和历史签名集合。公开仓库不复制这些输入、完整PMF、world rows或原始权重。完整私有证据由所属工作区保留；仅取得同一固定输入者可以逐项重放。

协议SHA256：`cb10ed15dfca6256dae4dfa66985c95c5404a74f1f82cdb23feed8daddd7c36e`。原完成RESULT：`c3742cc298c26e6f03703746c5acfe78b07e03b4df72052b4dc6a4aaf4e409d9`。原STATISTICS_RESULT：`289ce6fed1b5d4841a77cdde5e27d4a5bd0401bc8769b56016d647b7b6e7d04e`。公开聚合结果：`e8959e04fc9e8e0e15f480f1518bc7c7f42a93dfdaae58465d0d0fa6ba05bb97`。
