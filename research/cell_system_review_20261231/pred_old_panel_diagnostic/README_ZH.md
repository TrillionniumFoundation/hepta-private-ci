# PRED 原失败族的联合状态诊断

## 当前执行状态

R1源码已通过root独立审读并启动唯一一次实际调用。初次工具返回和同会话第一次轮询均为running，随后执行器断连；目前**原外层退出码、完成行数和科学调用数均未知**。精确观察见[EXECUTION_OBSERVATION_R1.json](EXECUTION_OBSERVATION_R1.json)。不得将其改写为通过、失败、超时或零计算，也不得另起一次重复重放。

[STATUS.json](STATUS.json)、[PROTOCOL.json](PROTOCOL.json)、[R1_DELIVERY_MANIFEST.json](R1_DELIVERY_MANIFEST.json)和[R1_FROZEN_SOURCE.json](R1_FROZEN_SOURCE.json)是启动前冻结快照。其中0次执行及root_review_pending描述冻结时点；后续以[原执行观察](EXECUTION_OBSERVATION_R1.json)和[独立源码审查](ROOT_SOURCE_REVIEW_R1.json)接续，保留原字节。

## 诊断内容

完整选择两个原失败族markov_iid、markov_high_hazard的512条旧记录，即256个独立镜像对、32768个原观察。唯一重放原regime NPZ，保存全部逐步joint/log_joint、观察前预测、隐态读出与协方差分解；另有已知律Fraction oracle和不导入actor的保存态概率域reference。base/HCSN只用原保存终端score与累计观察NLL，不重造其原权重。

这是已见样本诊断。原十族采用门、候选、训练和新数据均不改变；oracle获得额外真实参数，不能当部署候选。没有原逐步latent标签，因此真实latent proper score只在保存终点计算。详细方法、容量与调用上限见[协议说明](PROTOCOL_ZH.md)。

## 预算与恢复

原限额保持CPU180秒、main截止240秒、外层245秒timeout和64MiB输出。R1在写完终态后再次检查同一main截止；内层耗时字段的测量截点早于最终回执写出，stdout仍在取消alarm后。计时字段与截止覆盖分别解释，不能把内层success JSON单独当最终成功。

恢复应先读取原调用的外层终态、stdout/stderr、FAILURE及完整原件，不能创建新目录或以已过墙钟时间推断实际超时。当前环境只妨碍取回原结果，没有授权重新执行。源码、原输入身份和R0原文已完整保留；本次Git发布新增科学/模型/provider调用为0。

## 恢复后的原件状态

2026-12-31 23:59:27 UTC 原身份只读恢复返回 unknown_process_id；原输出、外层回执及准备目录均已不存在。唯一启动仍为 launched-unobserved，actual calls/outer exit/完整行数/接受结果均未知。没有第二次执行，未把未知归为失败或0工作。原冻结协议不改；完整追加观察见 EXECUTION_OBSERVATION_R1.json，摘要见 RECOVERY_STATUS_R1.json。缺原成功终态与完整512条记录时，后验分析必须拒绝实证汇总。
