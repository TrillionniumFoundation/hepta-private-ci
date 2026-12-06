# 步幅匹配读出：fresh独立复核与带宽结论的边界

**6,623项独立检查全部通过，240份fresh prediction全部bitwise复算一致。** 本轮结果支持：在这个固定小型HCSN任务中，用development数据按部署消息步幅校准head，可以消除大部分陈旧消息导致的读出工作区偏移；4步消息间隔下有可用的质量/逻辑payload折中。它不支持任意减频、无条件保留B能力、或真实WAN系统已经得到验证。

复核使用已经发布的fit `2d29eb9b16916ced738e873e4640cc3de0044298`，候选manifest SHA256为 `eab70d3d9c75f661a7e13614b26047874300fe10188f1bf27723b0cac768061f`。没有模型forward、adjoint、求解或重拟合，也没有根据fresh改变任何选择。

## head匹配解释了很大部分通信退化

`stride1_frozen_head` 与 `budget_frozen_head` 的hidden参数都相同，只是后者在相应stride的development特征上重新拟合head。独立检查48对fresh的features与design均逐位相同；stride1时两者的12对prediction也逐位相同。由此排除了baseline控制的物理路径变化。

| 六模板平均MSE | stride 1 | stride 2 | stride 4 | stride 8 |
|---|---:|---:|---:|---:|
| ID：未匹配head | 0.090302 | 12.405568 | 102.426953 | 520.454757 |
| ID：stride匹配baseline head | 0.090302 | 0.091628 | 0.089060 | 0.141912 |
| OOD：未匹配head | 0.158887 | 12.399579 | 100.054389 | 507.365849 |
| OOD：stride匹配baseline head | 0.158887 | 0.167789 | 0.156817 | 0.260543 |

stride2/4/8的全部36个template/distribution比较均因匹配head而改善；stride1的12个对照为精确相同。这与前一轮事后代数诊断所见的巨大分支均值漂移一致，但本轮没有使用前一轮fresh均值作修正。所有head来自原128训练样本，选择只看原64validation样本，评价使用独立197xxx/207xxx新fresh。

## 缓存hidden池的结果

| 六模板平均MSE | stride 1 | stride 2 | stride 4 | stride 8 |
|---|---:|---:|---:|---:|
| ID program16 | 0.007649 | 0.007657 | 0.007069 | 0.099001 |
| ID random16 | 0.010267 | 0.009990 | 0.008309 | 0.083223 |
| ID adjoint16 | 0.007801 | 0.007063 | 0.007331 | 0.107503 |
| OOD program16 | 0.015733 | 0.014808 | 0.015184 | 0.186537 |
| OOD random16 | 0.020557 | 0.019926 | 0.020430 | 0.161373 |
| OOD adjoint16 | 0.013330 | 0.011297 | 0.012687 | 0.200707 |

program池在stride4把逻辑cross-cell payload从每episode 960 bytes降为240 bytes，减少75%，其六模板平均combined MSE在ID/OOD下均略低于自身stride1策略。逐模板看，ID为5/6改善，OOD为4/6改善。

这里比较的是**每个通信预算下预先选出的策略**。head按stride校准，hidden也允许在同一封存池中重新选择。只读比较fit实际参数后，program stride4有4/6模板的hidden与自身stride1完全相同，另2/6不同；random池为5/6相同；adjoint池为0/6相同。所有baseline的hidden始终相同。不能把均值表格说成同一套固定权重在所有预算下完全等价。

`CROSS_BUDGET_PARAMETERS.json`保留72组fit选择之间的真实参数字节比较。不同stride的artifact文件名本来就不同；不能用文件名不同直接推断hidden不同。

## B能力仍有跨预算退化

先区分两种参照。

第一种是本轮开发选择规则对应的参照：相同template/distribution/stride的budget_frozen_head。144个edited-arm fresh比较中，B超过该baseline+0.005的情况有7项，分布为stride1=3、stride2=0、stride4=2、stride8=2。这是实际fresh结果，没有用于重选。

第二种是通信折中的参照：每个arm自身stride1策略。program stride4在平均combined误差不升的同时，仍有ID 1/6、OOD 2/6的B误差增加超过0.005：

| 模板/分布 | B MSE增量（stride4减stride1） | combined MSE增量 |
|---|---:|---:|
| 65209 / ID | 0.0053213 | 0.0006549 |
| 65209 / OOD | 0.0072247 | 0.0024022 |
| 65311 / OOD | 0.0051040 | 0.0059883 |

所以不能把平均误差略降表述为每个模板、每项旧能力均无损。B参照必须说清是同stride baseline，还是自身stride1，两者回答不同问题。

stride8进一步降到120 bytes后，program在ID和OOD的全部6个模板combined误差都变差；平均误差分别约为自身stride1的12.94倍和11.86倍。不存在“间隔越大越好”的证据。

## 审计与成本

已核对fit完整seal、fresh完整seal、全部12份数据的随机生成与OOD缩放、240个正确head/候选映射、保存features→FP32 design→head预测、全部指标、状态摘要门槛与操作计数。保留144个同stride保留性结果、180个跨预算比较和48个baseline head匹配比较。

本轮fresh完整wall为121.451633594秒，CPU user+system为120.491009秒；240次FP32 forward、245760个episode、0head fit、0backward。原1176个head校准完整wall另为198.897079644秒，原hidden池的父搜索还需另计65.127324447秒。计数包含那些重复baseline控制；它们是验证成本。机器上可能同时运行其他研究，wall数据不是生产吞吐或精确硬件性能预测。

本轮是固定hold stride的本地NumPy模拟，logical payload不含消息信封、路由、认证、重传、共识和同步；没有验证动态网络时延、抖动、丢包或多进程节点。训练得到预算对应head还需要部署版本与通信预算匹配，不能随意改变调度而继续使用原head。

统计复本只有6个模板。全部per-template结果、先前3/新增3/all6均值均保留，没有把共享的1024个episode误当作1024个独立模型。该结果没有解决真实外部agent轨迹、模型规模扩展或原生owner/adoption路径。

完整检查见 `COMMUNICATION_FRESH_AUDIT.json.gz`；解压后SHA256由 `AUDIT_SUMMARY.json`绑定。CSV提供所有分数、同stride保留、跨预算A/B/combined差异与head匹配效果。所有未通过保留性的结果均保留。
