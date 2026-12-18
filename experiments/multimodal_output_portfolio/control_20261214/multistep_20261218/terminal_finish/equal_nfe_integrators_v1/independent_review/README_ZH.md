# Euler8 / Heun4 保存产物的独立复核

## 范围与冻结顺序

本复核器只读取已保存的科学产物。生成源码固定为提交
63c8b045b4478c9899cd1198a450214af02670c4，六件源文件的 Git 对象、SHA256 和字节数写入 PROTOCOL.json。
复核源码和容差须先冻结发布，再由根代理绑定唯一真实运行的 manifest 与 SOURCE_BINDING 的 SHA256，执行一次。
这两个命令行摘要只选择不可变输入，不允许提供数值容差、修改方法或选择部分 cohort。
本复核器编写时没有读取新 Euler8 / Heun4 的输出数值；它复用已独立审过的标量质量计算模块。

根代理保留原模型运行的退出状态、日志、资源与传输记录。本复核器要求科学 RESULT 完整且没有失败，并检查其 source receipt；它不替代外层进程退出记录。
若原科学运行不完整，读入失败也必须保留，不能改为只审成功子集。

## 三类独立性

1. 轨迹计算使用 Python 标量与 struct 的 float32 舍入，不导入 Torch、FlowSampler、integrators、prefix_cursor 或生成端 metrics。
2. 质量计算使用逐元素平方、math.fsum 内积和标量范数；检索顺序由 Python 稳定排序重新确定。audit_metrics.py 与已冻结 FINISH 独立复核的模块逐字节相同。
3. 费用根据已冻结的原始模型形状与保存的逐调用轨迹重新计数；不能只信新 RESULT 的总费用。

保存的 192 个混合 CFG 速度场是轨迹重建的输入。复核器没有重新计算这些速度场，也没有再次读取实时模型权重。
因此通过结果支持“保存的速度场、状态、调用轨迹、费用和目标指标彼此一致”；不独立证明每个速度场就是权重重新前向计算的结果。
75 项权重哈希的核对属于保存记录之间的身份核对，实际模型前后哈希由原科学运行提供。

## 浮点路径推导

设 r(x) 为 IEEE-754 binary32 的最近偶数舍入。每个输入 float32 先精确转换成 Python binary64，随后每个对应的 float32 基本运算立即通过 struct 舍入一次。
当前协议的时钟均为二进制可精确表示的数，noise_scale=1，因此 alpha(u)=u、sigma(u)=1-u、tau(u)=u；alpha+sigma=1。
Euler8 的每步 h=1/8，Heun4 的每步 h=1/4。直接 v 分支在 u=1 不使用 1/(1-u)。

从原始噪声 z 开始，逐元素重建：

\[
 z_E=r(z+r(hv_1)),\qquad
 z_H=r\!\left(z+r\!\left(r(h\,r(v_1+v_2))\,\tfrac12\right)\right).
\]

Heun 的 v2 输入必须是独立重建的 z_E，并使用下一模型时钟；下个阶段的 v1 必须从独立重建的 z_H 重新进入真实调用轨迹。
不能把 v2 的预测点当成下一步接受状态，也不能用保存的接受状态替代独立递推的状态。
所有 144 个接受状态、24 个输出端点按完整 float32 字节比较，连有符号零也保留；48 个预测点校验其 SHA256。
每个场的两个分支都核对 call 编号、条件标记、输入形状与哈希、模型时钟、类别标签和 context 哈希。

这只重建已冻结的逐运算顺序。它没有重排 Heun 算式，也没有声称任意融合操作或其他精度实现逐字节相同。
复核环境固定 Linux little-endian Python3.12.16 / NumPy2.3.5；标量论证采用正常 IEEE 最近偶数与逐次舍入语义。若原运行的下溢/舍入模式导致不同字节，必须保留失败，不能放宽状态容差。
这里没有提供全局 ODE 误差界。48 个 embedded RMS 只是保存轨迹上的局部数值诊断，不是输出质量估计。

## 费用、时间与研究单位

24 条新路径各花费 16 批次 NFE，合计384；每批8图，所以样本 NFE 为3072。
192 个实际 field 各含条件与无条件两个调用。Heun 最后 u=1 处共24个真实 decoder 调用，Euler没有额外端点调用。
37 个 Linear 中，两个 context_proj 层只在条件分支执行：其调用数各192，其余35层各384。
根据原始权重形状乘以真实批量8得到13824次层调用、210788941824 Linear MAC。
类别 embedding 的二维权重不是 Linear，不把它当作第38个 Linear。

Natural36 的792、原 prefix 的600、FINISH 的72批次 NFE 单独保留为历史采集工作，不从新工作中扣除也不伪装成免费。
本轮四个预算/消费拒绝都必须为零新增调用。完整单路径成本与收集整个候选集的费用分别记录。
模型时间 u、计数 NFE、instrumented wall/CPU 是三种量；时间记录只检查有限非负与作用域嵌套，不作为硬件加速结论。
Linear MAC 不包括非 Linear 运算、encoder、CLIP、完整媒体解码或服务开销；读者本身的 CPU 时间另记。

这12个 cohort仍复用同一8图内容。每条动作序列控制整个 batch8；循环错配又连接同批内容。
192个新图像特征、多个seed与posterior不是192个独立内容任务。该轮是看过旧8图结果后的探索，不是新内容确认实验。

## 完整质量复核与固定门槛

全部24个新输出的336个指标数组、24个 generated 数组身份和264个 case 摘要字段均重算。
同时重新计算36个历史对照：prefix7+FINISH为16 NFE、完整uniform7 Euler为14 NFE、完整uniform25 Euler为50 NFE。
所有24个新质量行、36个历史行、72个配对差、30个分层汇总以及零输出/恒等输入两个诊断都和保存结果比较。
undefined cosine 保留 None/NaN 与定义掩码；离散排序、rank、布尔掩码和数组 dtype/shape 必须一致。

度量和 embedded RMS 的绝对容差固定为2e-10，与原 FINISH 独立标量复核相同；状态与 trace 没有近似容差。
1759项检查的类别计数在协议预先写死。每项立即写入、flush、fsync并关闭 CASES.jsonl，保留每个失败以及首次 fatal。
源代码、容差和输入摘要不能在看到失败后改写来重试；修正必须建立新版本并保留旧失败。

## 执行接口

根代理提供原科学 results 目录、原 SOURCE_BINDING 文件及其两个固定 SHA256；
original-root 是原 Natural36 三件 NPZ所在目录，prefix-bundle 为固定 SHA 的原 prefix archive，finish-outputs 为固定 SHA 的原 FINISH OUTPUTS.npz。
运行命令示意：

~~~bash
python -B audit_equal.py \
  --results SCIENCE_RESULTS \
  --manifest-sha256 FROZEN_MANIFEST_SHA256 \
  --source-binding SCIENCE_SOURCE_BINDING.json \
  --source-binding-sha256 FROZEN_BINDING_SHA256 \
  --original-root NATURAL36_RESULTS \
  --prefix-bundle PREFIX_ORIGINALS.zip \
  --finish-outputs FINISH_OUTPUTS.npz \
  --source-commit PUBLISHED_READER_COMMIT \
  --output NEW_EXCLUSIVE_REVIEW_DIRECTORY
~~~

外层执行器必须在启动前验证发布源的准确字节，并固定 BLAS线程1、210秒wall、180秒CPU、1GiB地址空间。
复核器自身在导入后限制180秒wall；外层捕获完整 stdout/stderr、开始/结束时间、退出码与所有部分产物。
通过与否不依赖新方法质量是否改善，也不闭合自适应策略、全局NDU最优性、全模态媒体输出或新内容泛化问题。
