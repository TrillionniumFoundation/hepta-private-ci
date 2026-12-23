# USPS 全 2007 输入的根层 CE 汇总协议

本协议在 root 尚未读取 USPS 结果时固定；实验为已确定的三件原 bias 候选的补充描述，不修改原三道验收门、不训练、不重新选候选。

## 目标与数学

对每 seed、固定均匀输入分布以及 eta=5，取 J=-log(mean_i exp(-5 C_i))/5，其中 C_i 是该输入原完整 q+ 路径的条件净 CE。由指数的单调性和区间包含，原 C_i 的严格区间经 exp、加权和与 -log/5 后给出 J 的严格区间。该计算等于在输入与路径联合分布上求 CE。原 mean_i C_i 独立保留。

对配对条件差有 min_i Delta C_i <= Delta J <= max_i Delta C_i。证明是逐输入平移上下界、指数反向单调与 -log 的反向单调。取各差的区间下端最小值、上端最大值给出有效 envelope；与直接根差区间相交时若空则立即失败。Jensen 仅作相容性检查，不以重叠当作新的定理证明。

## 固定范围

- 原生产 H 为 1a2a491e5af-d253-1595b。原任务实际 exit0、child0、完整/持久/终态确认及输出已关闭是输入前置条件。
- 固定三个 seed 7103/8207/9301。每个 seed 全部 2007 行，原 ID 3000000 至 3002006，原顺序，无缺行、无额外行。
- 只读取原已保存 RESULT、DRIVER_RESULT、INPUT_ORDER、三个 SUMMARY、ROLE_OBSERVATIONS 与 CE_INTERVALS.jsonl.gz，共 13 件。完整 SHA/字节绑定在原任务结束后生成；绝不在原文件还写入时分析。
- 原 512 训练域拟合/拒绝状态不变；USPS 原 mean conditional CE / quality / pixel gates 不变。根层 CE 作为独立补充指标，不能让原失败变成功。
- 全部 6021 条配对 CE 保存到三个逐 seed 文件，负结果与原 negative_counts 全部保留。
- 0 模型、0 解码原 USPS 图片、0 拟合、0 梯度、0 q+ 重编、0 新叶评分；实际 12042 次 exp 区间、6 次根 CE，完整 wall/CPU 单列。
- 数学核心 aggregate.py 与 interval_math.py 均逐字复用先前冻结且实际资格通过的实现；新适配器只改变输入读取、2007 行合同与原字段映射。
- 180 秒分析窗口、240 秒外层 H，CPU 100%、512 MiB 内存，输出 create-only。失败保留原始 traceback 与已写内容；不重试、不扩大阈值，不声称总体泛化或四模态完成。
