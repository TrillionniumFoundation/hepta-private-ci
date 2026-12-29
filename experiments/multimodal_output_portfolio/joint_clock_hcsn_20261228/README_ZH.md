# HCSN 同时多输出服务分配原型

本目录把共同资源分配接入四个可训练 HCSN 特征生成过程。任意非空模态子集可以同时作为输入；
五维 actor 分配 text/audio/image/video/idle 服务份额，四个 rates head 均读取共同更新前状态，
再同时推进各自局部 renewal 时钟。输出为四组特征向量，原始媒体 encoder 和自然 decoder 另行接入。

## 执行语义

`observed_features[B,4,D]` 与布尔 `observed_mask[B,4]` 分开提供。未观测位置不进入 encoder adapter，可填 NaN。
标签只传给 `joint_feature_cost()`；模态适配器、初值、rates、actor 和 readout 都保留梯度。
固定 H 和预算 B0，单步 cap=B0/H，模态局部时间为 `cap*q_m*(.05+.75*sigmoid(time_pre))`。
idle 留在账本，不能使后续区间超出原 cap。正形式 ledger 与实际 spent 分别记录，资格报告两者加总的浮点残差。
极小预算、正服务或时钟落入不支持的 subnormal 范围会显式拒绝；容许的 simplex 浮点误差不构成严格机器级预算证明。

每一步仍计算四个 rates head，逻辑服务不是 MAC、能耗、显存或墙钟成本。固定 H 内没有 categorical draw、STOP、first-passage 或 reset。
`forced_allocations` 用于对照；正常反馈使用五维 softmax。

## 联合目标

`joint_feature_cost()` 按固定 target mask 聚合模态内平方特征误差，再加入显式服务价格。
当前资格固定同时评价四种输出；更一般的请求条件、输出义务和跨模态评价需要相应状态/目标合同。
没有把不同 encoder 的坐标直接当成可相互平均的媒体。

对明确声明的均匀有限输入集合，`finite_input_root_cost()` 计算 `log(mean(exp(eta*C)))/eta`，eta=0 则为均值。
完整微分经过初值、反馈分配和四个过程；该确定性 profile 没有离散 law score。
随机 minibatch 的有限样本 root 梯度通常有偏；加入真实停止或随机事件后须重新推导执行 law。

[THEORY_ZH.md](THEORY_ZH.md) 给出状态盒、服务账本、四模态联合终端目标和条件性内点最优的完整证明。
均分与随机只选一个输出过程产生不同终态；在更长时域和常系数下轮流执行可达到相同终态，不能据此泛化性能优势。

## 复现

从仓库根目录运行，需要 Python 3 与 PyTorch：

```bash
python -m experiments.multimodal_output_portfolio.joint_clock_hcsn_20261228.qualify
```

资格检查独立矩阵指数、全部15种非空输入mask、隐藏数据隔离、预算边界、每个参数张量方向导数、冻结分配消融和解析联合目标。
两种子各25次SGD诊断保留全部迭代、上升步和最终是否改善；它使用明确的合成训练集合，不提供 held-out 或自然模型质量结果。
源码hash、环境、完整结果和实际耗时写入 `QUALIFICATION.json`。

## 已完成的 Colab 执行

HeptaRuntime Colab CPU 实际执行一次，Python 3.13.18、PyTorch 2.14.1+cpu、F64、单线程。
两份科学源及两个上游依赖逐字节匹配；原始归档/日志另由 `CLOUD_VERIFICATION.json` 核对。

| 核验对象 | 实际结果 |
|---|---:|
| H=1/5/64，各15种观测mask的独立矩阵指数对照 | 最大状态差 3.44169e-15 |
| 正账本 + 实际服务支出与总预算的残差 | 最大 1.77636e-15 |
| 隐藏输入替换成NaN/大值，及隐藏输入梯度 | 输出/状态/份额不变；梯度严格0 |
| eta=0、1e-8、1，各29个参数张量的一个方向 | 87个方向核验，最大五点差分误差 1.97157e-11 |
| 冻结分配重放的错误消融 | 前向相同；正确actor梯度范数0.0345427，错误版本actor梯度消失 |
| 四种非法合同、三种下溢合同 | 全部明确拒绝；极大eta=0归约也明确拒绝 |
| 四均分解析终态的均值误差 | 0 |
| 任一one-hot及random-one-hot误差 | 0.002047915005 |
| 有限softmax份额(.2475×4,.01)的误差 | 7.90517e-8，实际服务0.99 |

两个预先固定种子各执行25次全参数SGD，每一步29个参数张量都有有限梯度：

| 种子 | 初始root成本 | 最终root成本 | 单步上升数 |
|---|---:|---:|---:|
| 281606 | 0.801154482 | 0.656124146 | 0 |
| 281607 | 0.729008755 | 0.646534804 | 0 |

这里共同训练 initializer、rates、readout 和 actor，不能把下降单独归因于分配策略。
结果来自15个合成训练输入，不是未见数据或自然模型质量结果；52个迭代观测全部保留，没有按结果选择种子。
资格内部14.75908秒，外部子进程19.32202秒，plan/execute/collect合计114.40596秒。
任务已收集并释放，runtime/kernel/science/release均一次提交；
原件见 [JOINT_CLOCK_PUBLIC_EXECUTION_RECEIPT.json](../../../research/ndu_portfolio_audit_20261228/JOINT_CLOCK_PUBLIC_EXECUTION_RECEIPT.json)。
stderr保留一条校准断言将requires-grad张量转为标量的UserWarning，它不在训练loss构造中，资格exit0。
没有为清除该诊断文字修改已经执行的冻结源码。

## 解析服务价格图

![解析服务组合](analytic_service_portfolio.png)

该图来自 `THEORY_ZH.md` 第7.3节，B=1、H=1、401个价格点。
代码均值误差尺度的临界价格为0.001780827184937865。
端点为闭simplex的边界极限；有限五维softmax对应内部。
`plot_analytic.py` 与逐行绑定理论来源的 `analytic_service_portfolio.csv` 可复现该解析图；图不是自然任务实验。
