# SCAN 暴露 × 批次顺序完整执行包：独立静态审查

## 判定

**源码通过；实际科学准入仍为 false。** 本审查绑定完整交付树 `080afd39fa82f579a687a4e8e6b47258d59c04da` 与 SOURCE_FREEZE SHA256 `67e25feaec06d242c44b4c0412d378892b6b9261537a3cd2027c2550b533e1c2`。没有运行 worker、模型、NumPy/Torch、输入数组、H 或 native。没有改 Git refs。

完整六源、协议、模板和物化请求均已读取。24 个文本文件的 UTF-8 字节数和 SHA256 已核；14 个冻结成员及 freeze 自身与 metadata payload 内的15份 base64 正文逐字相同。请求中的 `-c` 代码正是冻结 materializer，stdin 与 payload 及声明 SHA 相同。这里核的是输入声明和源码；当前主机是否仍持有368项输入和原运行库，须由 Root 的新 metadata 真终态证明。

## 新旧计算关系

本次仅新增 E0/O0、E1/O1、E0/O1 三条300步轨迹，继承原已成功 E1/O0、lr=0.001、step300。E0 是固定、无标签依赖的 i mod65 gold 折叠，E1 使用原保存 teacher 数据。O1 仅倒序300个完整 batch，保留 batch 内顺序。相同 E 的 O0/O1 在 step300 使用相同样本多重集合；10/30/100 前缀没有这个等价性。

E 同时改变输入支持、标签来源和 gold 重加权。因此可以报告本 session 的固定干预差，不能称单独的教师标签质量效应。直接程序使用 logits、margin、centroid 等统计；硬标签 CE 不使用同一组中间统计，但这些量可由同一父模型与输入确定，不能误称信息论不可访问。各方法的实际成本和历史搜索仍不匹配。

原65训练行、原父模型、同一环境和257个可改F32位保持。新 wrapper 在任何训练前核旧实际结果与终态、9项环境/资源配置、旧主格257坐标复原的 canonical SHA；无旧主格 forward。原 SG.rebuild/seq_parity/token_loss、T.export_seq_params、NumPy forward/predict/metrics 保留。新增训练循环明确是 minibatch adapter，不冒称未改的官方 adam_checkpoints。

每个保存 snapshot 都逐 uint32 比较其余803718位，并复制导出数组以阻止后续更新别名污染。旧训练入口、seed、Adam参数、eval模式与主学习率一致。相同文件哈希和配置仍不能证明跨时点完整系统确定性。

## gold 与精确主统计

三条轨迹和12份快照、fit记录、计数及最终 seal 完整 fsync 后，才解码已有 gold NPZ。源代码不再构造 test_rows 或生成 teacher/schedule。文件预先哈希读取与训练用语义标签明确分开。公开 grammar 与先前结果已暴露，本次不能称前瞻未见泛化。

gold 需保留原 canonical identity、new2568/old1000次序、idx和48个OUT mask。原父/直接编辑/旧主格的保存预测按官方完整 readout 重新核原结果，不做旧模型 forward。主四格差直接从 np.count_nonzero 整数正确数构造 Fraction；不用浮点accuracy反推整数。所有12新检查点都报告，仅 step300 是主因子表，无测试择优。

## 成功控制流计划计数

| 项目 | 新增计划 |
|---|---:|
| 训练 forward / backward / Adam update | 各900 |
| 训练行槽位 | 58500 |
| checkpoint loss forward / 行 | 12 / 780 |
| parity Torch / NumPy forward | 各1，原65行 |
| Torch模型 forward / 行 | 913 / 59345 |
| NumPy forward / 行 | 49 / 42881 |
| 原CHUNK512内部块 | 97，按源码与返回行数推定 |
| 固定 snapshot | 12 |
| 新 NPZ | 20 |
| 梯度mask / 诊断F32词 | 2700 / 1542 |
| 明确的新NPZ读取 / 解码数组 | 5 / 22 |
| 额外整数评分数组 / 行 / 监督槽 | 30 / 53520 / 2568960 |

这些是成功控制流计划，不是本审查实际计算。parity和NumPy内部块不是独立插桩。失败时计数只保留已完成下界；manual_seed计数为成功返回次数；gradient持久计数只证明NPZ，不能推定随后范数和JSON完成。模型构造RNG draw未知，未记为零。官方load_instance内部I/O和所有准备/归档成本也未假装穷尽仪表。

## 生命周期和后续准入

单次owner保留创建命名空间、真实cgroup限制、单一Popen、信号屏蔽登记、WNOWAIT持有leader、PGID清理先于reap、收养子回收以及失败前缀。600/604/H605秒、4CPU/2GiB、子AS8GiB与CPU2400/2401、owner20/21不变；64MiB/4096最终文件门包含manifest与terminal，stdout/stderr各1MiB。prefix计时不冒端到端归档时间。失败不补跑、不续 UNKNOWN、不输出完整因子结论。

metadata限于新命名空间create-only物化、368原件逐SHA两遍核验、6次compile-only、原Python及distribution版本检查；60/62/H65秒，1CPU/512MiB。当前模板均false。Root必须先取得真实 metadata 外部exit0与持久receipt，再写独立true final admission及精确config，才能唯一派发科学。此审查主动保留 scientific_execution_admitted=false，不能直接满足 config_load。

详细机器证据见 INDEPENDENT_SOURCE_REVIEW.r2.json 和 REVIEWED_TEXT_BINDINGS.json。原7件component审查原字保留，本文件只增审完整owner接线与实际来源闭包。
