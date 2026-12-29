# 三档事件表示接入已有 Cell 数值消费者

已用三档真实权重和原始费用补丁接入本仓另一个研究分支的 [runtime_contract.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/runtime_contract.py)。[同仓冻结副本](../../../tools/hcsn/evidence_consumer_20261228/runtime_contract.py)与原始 Git blob 2303d472a68b18dc50e44fdd0b39063a2499e050 字节一致。直接调用原始 Python 的共享读出、成员检索、表示、时钟、PhysicalMemoryBank、HeadBinding 和 export_cell_head。原始合同限于数值研究，未引入生产 owner 权限。

## 实际路径

每档首先用 CPU 完整前向 11 流 × 24 事件。4 条模拟流建立经验误差表，4 条同源独立模拟流做留出，3 条来自既有 GitHub transfer 面板前 24 条更新记录。各流独立初始化。隐藏宽度分别为 1,024、2,048、2,560，均不裁剪，经 SharedReadout 为每个事件的七个逻辑消费者提供同一个不可变 Q24 元组。

[本次桥接器](../../../tools/hcsn/evidence_consumer_20261228/consume.py)调用原代码的量化和类型检查。新的 Python 仿射计算按 [Rust CellHeadV1](../../../codex-rs/hepta-neuron/src/cell_head.rs#L143-L188) 的乘加、加偏置后向零截断规则生成七组读出。每行先证累加绝对上界小于 2⁶³；[独立检查器](../../../tools/hcsn/evidence_consumer_20261228/verify.py)用 Python 任意精度重算每个输出。PERC/PRED 进入原始 CellRepresentation，PRED 进入两个时间尺度的因果记忆，ACT/CTRL 进入原始建议接口。显式零分 hold 与风险弃权 defer 分开记录。

| 模型 | 执行读取张量数 | 全宽输出最大浮点差 | 逐元素精确整数一致 | 持续会话最大差 |
|---|---:|---:|---:|---:|
| 0.1B | 208 | 4.65e−6 | 14,112/14,112 | 8.95e−7 |
| 0.5B | 256 | 3.10e−6 | 14,112/14,112 | 1.55e−6 |
| 1B | 320 | 4.59e−6 | 14,112/14,112 | 4.00e−6 |

每档全宽测试将同一份已捕获 hidden 分别交给原头、编辑头和回退头，时钟按代次重建。每代 168 个评估事件，原始 96 个模拟校准事件不参与评分。每档另有一次 [24 步连续会话](../../../tools/hcsn/evidence_consumer_20261228/live.py)，先 6 步、实际采用补丁再运行 12 步、回退后再运行 6 步。模型在每段重新前向并承接上段状态，处于对应版本时将每步结果送入原始建议接口。会话 0/1/2 代显式映射到非零 Cell 合同 1/2/3 代。每档 24 个选择和完整回放对应位置一致。两个旧代输入当场被拒绝。未将重复前向计为新增样本。

每档三代各 9 项非法输入控制通过，包括非法成员、跨代与跨作用域使用、重复时钟、截断、重复成员、越界和已过期限。各档的五个受保护读出及因果记忆逐位保持，回退后全部七组整数输出和选择与原始结果一致。记忆独立积分最大差 1.12e−16 以内。四项单元测试通过。

## 真实记录与模拟决策

对缺少校准依据的每个请求，原始接口均按 no_calibration_artifact 弃权。三档分别在每代 72/72 个真实 GitHub 更新事件弃权。实际更新间隔驱动 PhysicalMemoryBank，使用上一时刻观测的保持值。此处没有将历史事件当作实时业务请求。

仅在模拟流中，另用 384 个预报与下一事件结果形成四个等宽预报区间的 RMSE 表。以拟选通道所在区间的 RMSE 作为诊断不确定性，超过 0.50 就弃权。该表是有限经验统计，不能作为生产权限或可信校准的证明。原始消费者不独立验证表的统计质量。

| 96 个留出事件，三档结果相同 | 通道建议 | 主动保持 | 风险弃权 | 每事件净收益 |
|---|---:|---:|---:|---:|
| 原始 | 45 | 27 | 24 | 0.067634 |
| 实际费用编辑 | 57 | 12 | 27 | 0.107318 |
| 回退 | 45 | 27 | 24 | 0.067634 |

编辑改变 26 次选择，4 条模拟流中 3 条改善、1 条恶化。原始和编辑头在移除误差门的数值对照中分别得到 0.195781 和 0.237654，均明显更高。该阈值拒绝了有用建议。三档使用相同样本和同一费用表，不能视为独立重复。收益未计计算与通信。真实外部执行次数为零。

## 限制与复现

当前环境没有 rustc、cargo、just 或 Torch，未运行 Rust owner、Torch 会话类或跨进程生产仲裁。所用部分为原模块中可直接执行的标准库函数。全宽导出走 shared_encoder_v1 的 4,096 上限，未改变旧版 infer-core 的 1,024→512 投影限制。全流程没有修改旧模块、生产路由或权限。

参见[预设方案](PROTOCOL.md)与[原始计数和逐步选择](RESULTS.json)。输入来自此前交付的 models 和 transfer 路径。完整配套数组可由下列命令生成。保存时间与环境有关，计算库差异也可能改变末位和原始校验摘要。

~~~bash
export OPENBLAS_NUM_THREADS=3
M=tools.hcsn.evidence_consumer_20261228
R=research/hcsn_evidence_20261228
D=$(mktemp -d)
python3 -B -m unittest "$M.test_consumer"
python3 -B -m "$M.prepare" models transfer "$D/saved" 0.1B 0.5B 1B
OPENBLAS_NUM_THREADS=1 python3 -B -m "$M.consume" "$D/saved" "$D/checked" 0.1B 0.5B 1B
OPENBLAS_NUM_THREADS=1 python3 -B -m "$M.verify" "$D/saved" "$D/checked" "$R/transfer_panel.json" "$D/verification" 0.1B 0.5B 1B
python3 -B -m "$M.live" models transfer "$D/saved" "$D/checked" "$D/live" 0.1B 0.5B 1B
~~~
