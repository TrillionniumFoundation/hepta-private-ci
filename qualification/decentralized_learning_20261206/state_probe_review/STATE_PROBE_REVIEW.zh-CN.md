# State probe positive ridge V2：独立存储证据复算

本复核覆盖原有 fit/fresh 两个 archive 中全部 **336 个 ridge 解、48 个候选选择、96 个 fresh 分数与 72 个 paired differences**。未重拟合、未改变候选、未重新运行模型物理 forward，未导入原实验程序。只用已存状态、映射、训练统计、权重、预测和目标独立重建计算。

## 身份与范围

原上游 commit：`951e6f06b6b5a0595a3714df7767426f8e71c546`。

| 原档案 | SHA256 |
|---|---|
| fit_checkpoint.tar.gz | `bc72c09f8726f5dedf8a1967065e7d6060aff585ae8be4739e0ac8a8d40ed113` |
| fresh_checkpoint.tar.gz | `c7ed90ef101f6e4d11841d920c7c5d314153ada5aa1f5fd6f7219cbd88ad2add` |

原 state_probe.py SHA256：`d84baf41546605d0e92fb2f6b93f47874a72ff33e3a5bb68916af064cf0dbb10`。候选 seal：`282df5aea5e7f8f402c2e9495ced96be2013906180ad8068a7c6b6ac83b843c9`。

核对了 fit manifest 中全部文件、fresh 对同一候选 seal 的绑定、四个本地源码、query 依赖源码、solver 源码、旧 graph archive 的完整引用 hash 与每个候选 graph。完整120文件 upstream snapshot 未重新下载，物理 forward 未重演；不把这次存储复算说成完整端到端重新实验。

## 复算结果

**6,266 项检查无失败**，包括训练期 normalizer、固定随机映射、每个 λ 的 stationarity 与奇异谱/秩、所有 FP32 权重的 cast、48次 first-argmin、96份存储预测到 MSE/A/B 分支误差的转换、72份 paired 统计、隔离门控和 probability 状态约束。

这是存储指标一致性与数值误差包络检查通过，**不是全部预测 bitwise 一致**。初版要求逐位一致的复算输出保留在 `INITIAL_STRICT_REPLAY.json`；复核没有更改原实验数值门槛，也没有为成功而重拟合。

当前机器上，85/336份 validation prediction 与36/96份 fresh prediction 末位不同。差异出现在58权重的 head；fresh最大绝对预测差为4.768371582e-7，初版记录的最大fresh MSE差约7.59e-10。存储预测直接复算的全部指标一致；本机重算仍给出同样48个λ选择。

每份存储预测与当前重算都独立落在同一 FP64 点积参考的标准 FP32 `gamma_n * sum(abs(D*w))` 舍入误差包络内。这里只能认定结果与正常点积舍入一致，未通过改变 BLAS 实现定位造成差异的具体机器因素。不能写成 bitwise 复现成功。

最大 precast stationarity 为5.337997e-11，低于原1e-7门槛。最大候选及已选权重绝对值均为33440.554688；这提示读出的数值放大需要关注，不能仅凭正ridge严格凸就断言部署扰动不敏感。

## 三个固定模板的平均 MSE

ID与OOD各模板均为1024 episode。OOD将A、B、target幅值放大1.5，不改变query与时序。Q<0为较早输入A，Q>0为较晚输入B。以下先在各模板计算均值，再对三个模板等权平均。

| 分布 | 图 | summary3 | state3 | summary_expand28 | state28 |
|---|---|---:|---:|---:|---:|
| ID | no_cross | 0.332076 | 0.332076 | 0.332076 | 0.332076 |
| ID | dense | 0.119691 | 0.157407 | 0.122537 | 0.062187 |
| ID | two_direct2 | 0.108996 | 0.168773 | 0.109791 | 0.058406 |
| ID | adaptive_swap16 | 0.113106 | 0.159617 | 0.115190 | 0.042950 |
| OOD | no_cross | 0.760280 | 0.760280 | 0.760280 | 0.760280 |
| OOD | dense | 0.245176 | 0.328165 | 0.248953 | 0.109045 |
| OOD | two_direct2 | 0.231231 | 0.376426 | 0.232554 | 0.118143 |
| OOD | adaptive_swap16 | 0.235052 | 0.347323 | 0.240117 | 0.079765 |

## 早 A 与晚 B 分支

| 分布 | 图 | summary3 A | state28 A | summary3 B | state28 B |
|---|---|---:|---:|---:|---:|
| ID | dense | 0.221176 | 0.120247 | 0.014199 | 0.002282 |
| ID | two_direct2 | 0.198309 | 0.113085 | 0.016054 | 0.001868 |
| ID | adaptive_swap16 | 0.203203 | 0.082670 | 0.019497 | 0.001845 |
| OOD | dense | 0.470746 | 0.213787 | 0.018624 | 0.004416 |
| OOD | two_direct2 | 0.439427 | 0.232903 | 0.021776 | 0.003502 |
| OOD | adaptive_swap16 | 0.440307 | 0.156103 | 0.029045 | 0.003422 |

所有18个有连接的 template/graph/distribution 组合中，state28 都比summary3、state3、summary_expand28的MSE低；对应54份 paired differences 的描述性normal 95%区间上界均小于0。这些区间刻画固定模板内的episode变动，三个模板不足以建立跨初始化总体的普遍显著性。

no_cross的四类读出完全相同，没有因扩大readout而凭空恢复源信息。连接存在时，summary_expand28与summary3近似，state28有稳定改善，支持“28维本地状态保留了三维summary未充分暴露的信息”。这不意味着全部28坐标都应该跨Cell传输；原实验的跨Cell消息仍为三维。

早A并未在所有sink状态中完全丢失。state28仍有明显模板差异：65201的adaptive图ID A MSE约0.1503，65203约0.08135，65209约0.01634；因此一部分问题是动态状态形成与保存，另一部分是summary/readout可访问性。现有结果不能把问题只归因于连接图或只归因于源gain。

## 容量与成本

- summary3/state3均有8个拟合head权重；summary_expand28/state28均有58个。
- summary_expand28另有112个固定随机系数和6个训练输入normalizer标量；state3有84个固定随机投影系数。等最终维度只控制部分容量因素，不代表同一假设类。
- 原fit：39次forward、2424 episode、336次head solve、0 hidden update、0 gradient。
- 原fresh：24次forward、24576 episode、0 fit。
- 原fit整体wall 2.321798秒，CPU user+system 2.300175秒；原fresh整体wall 12.519433秒，CPU user+system 12.466991秒。均单线程、无GPU。

这些秒数是原记录中的实验运行成本，不含开发、调试、早先失败V1、源下载、先前graph搜索或此次复核成本；不能用于声称系统端到端训练成本已解决。

## 对下一轮隐藏权重实验的约束

固定8cell/28state/3维消息/8参数query head的ingress gain编辑，是检验能否改善低维通路可读性的合理下一步。需要共同冻结train-only normalizer、训练目标、λ、可编辑hidden坐标、16次验证选择预算及fresh seeds；比较对象必须包含相同head拟合的原始hidden基线。

若两种方法都闭式拟合head，并冻结normalizer，正ridge的精确head最优值可用envelope gradient优化hidden。先做中心有限差分核查，再比较同一hidden空间的projected Adam；训练计算量不同应逐项计入，不能称等wall比较。

直接gain重标定加固定source bias shift属于利用已知结构的有限程序选择；它不是完整WeightCode方法复现，也不证明GPT已自主识别任意神经电路。source bias会改变动力学运行区与tanh饱和度，需要保留真实drive诊断。

## 文件

- `audit_state_probe.py`：独立复算程序，无refit或model forward。
- `STATE_PROBE_AUDIT.json`：完整身份、6266检查、每个候选诊断、每个fresh指标、每份paired结果与原始资源回执。
- `fresh_scores.csv`、`paired_differences.csv`、`fit_diagnostics.csv`：可直接分析的完整表。
- `initial_strict_replay.py`、`INITIAL_STRICT_REPLAY.json`：保留最初严格逐位检查及观察到的不一致；这些结果未被删除或伪装。
