# 从尺度诊断、最终 Q24 误差界到真实 Reader 收益

## 结果

`T1_schur_moment_ridge_v1` 已在独立 V2 的 151 个窗口上完成父模型与候选模型配对验证。
实际 HeptaRuntime job 为 `1a2ac76453b-d253-25008`：6 个顺序 owned_chunk，302 次普通 Reader，0 个新 native、0 个新 solver、0 次 E 读取。所有预测完整落盘后只读一次 V2 标签，原精确门保持不变。

| 原固定指标 | 原亲本 | 新候选 | 变化 |
|---|---:|---:|---:|
| subject/class-balanced Brier | 0.25000231079856844 | 0.24717996602520115 | 改善 0.0028223447733673047 |
| balanced accuracy | 0.4956245779440029 | 0.6817004636122799 | 提高 0.18607588566827699 |

Brier 改善严格超过 1/512，准确率没有下降。六个 subject/class 组共 151 窗口、三个 subject；根使用原指标分数独立重算组平均与阈值，没有重读标签。候选已被记录为 `CANDIDATE_SELECTED_FOR_SCIENCE_ONLY`。实际选中 head 的全部 1151 字节与数值核验候选相等。

## 方法为什么改变

此前均匀 ridge 候选在 V1 被原门拒绝。对真实 T1 的 256 行进行 Reader/native 特征恒等诊断后，新的惩罚按特征的 Schur 尺度构造：

\[
A=\frac1n\sum_i z_i z_i^\top,\quad \mu=\frac1n\sum_i z_i,\quad
S=A-\frac{\mu\mu^\top}{1+\lambda_b},\quad
\eta=\frac{\operatorname{tr}S}{24},\quad
\lambda_w=\eta/1024,\quad\lambda_b=1/1024.
\]

在本 T1 上，η 约为 6.9445660×10^-7，非 bias ridge 约为 6.7818028×10^-10。尺度只取自原 T1 特征；不选择验证集上的倍率，不改变 Q/K、编码、输入几何或原坐标 box。新目标仍是带 box 的强凸最小二乘：

\[
J(\theta)=\frac1{2n}\|\Phi\theta-y\|^2+
\frac12(\theta-p)^\top D(\theta-p).
\]

新方法只实际求解一次。原浮点返回成功，但 V3 的旧误差上界较松，原结果保留 `FAILED_NO_CANDIDATE`。没有将求解器返回的 success 当成数值门通过。

## 最终 Q24 点的误差界

对唯一原始 raw 按原最近偶数 Q24 舍入与原 box 裁剪得到 q。在 q 上重算精确梯度 g，并取合法 box normal n，使 r=g+n。由于 Hessian H≽D≻0，对任意可行 y 有

\[
J(y)\ge J(q)+r^\top(y-q)+\tfrac12(y-q)^\top D(y-q)
\ge J(q)-\tfrac12r^\top D^{-1}r.
\]

因此

\[
0\le J(q)-J^*\le\frac12\sum_j r_j^2/D_j.
\]

下边界用 min(g_j,0)，上边界用 max(g_j,0)，内点用 g_j。该界直接作用于最终量化点，保留各方向实际 ridge，不依赖 active_mask 或人为边界容差。实际两个 raw 坐标极接近 -1 但仍为内点；Q24 后恰为边界，normal cone 随最终点改变。这解释了旧合法界为什么可能过松。

新冷核验使用 exact Fraction，界约 2.58907033×10^-13，低于原固定 2^-30≈9.31322575×10^-10。它未调用 solver、Reader 或 native；真正的 binary64 增广目标一致性与 exact D 目标界分开核验。完整推导和执行源码见 source/moment_q24_post_result_v1。

## 来源与调用顺序

1. 原 V3 实际单次 solve 的失败结果、原 raw 和实际 solver input 保持原样。
2. 新 post-result 数值核验建立唯一候选，绑定旧失败与原方法；数值门没有改阈值。
3. V2 的新 GO、完整95源清单和独立预算在运行前冻结。原90成员不变，新增5个评价源文件。
4. 两侧各64/64/23次真实 Reader。完整预测文件及父目录 fsync 后，再保存 label-open intent，然后读取标签一次。
5. 原 exact_metrics 进行固定门判断，保留真实 selected owner/current/head。实际 outer exit 0、完整 durable 日志与 witness 均已收集。

source 中冻结前的 STATIC/NOT_EXECUTED 字段是原始交付状态，未被事后改写；actual 中独立记录真正执行。ORIGINAL_INDEX.json 逐件绑定已保留原字节。大体积 T1、完整 fit、精确 bounds 与原 Reader 逐次原件仍位于索引及原结果引用的实际 HeptaRuntime 路径，不用缺失原件拼装替代。

## 成本与后续门

新 V2 从 prospective 起点至最后记录采样，wall 为 121.044073555 秒，整个原 cgroup 的 CPU 增量为 104.14356 秒，内存峰值 222322688 字节，末次采样 unit 留存为 15231016 字节。结果写入和 supervisor exit 的尾部不包含在这些内部样本里；实际 outer 已 exit 0，stdout/stderr 都是完整0字节。physical bytes_written 仍为 null，报告没有把它算成零或声称全部历史成本已经闭合。

本次结果支持固定表示与 box 内的研究候选在 V2 配对验证中改善。它尚未证明不同任务、不同分布或多代自改进；这里也没有BP速度对照、全局NDU提升或真正RSI证据。原 V1 与新 V2 是不同集合，不能把两次 gain 相除当作同任务改进倍率。

下一工作是实际 selected owner 的后续普通调用，以及 native 参数更新→持久化 owner→普通 Reader/managed target 的连接。E 仍未打开，原56-unit/112-generation StudyChain 没有被本次独立评价冒充关闭。参数链路的另一个产品片已推到77db76adc3fde321d5b21cd4d3daac2f619e5225，并通过593项测试；该功能验证与此处科学收益各保留自己的范围。
