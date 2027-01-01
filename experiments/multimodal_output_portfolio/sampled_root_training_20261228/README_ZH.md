# R3：不枚举完整路径的 root 风险训练原语

本目录提供固定有限 H、新鲜 on-policy 样本上的通用统计原语。
它分别说明梯度公式、有限样本偏差、随机计算成本和数值范围，并用独立 oracle 验证。
实际 HCSN 计算图接线是独立资格任务；本目录不替代自然全模态训练或模型更新后的部署覆盖。

## 已完成

- `sampled_root.py`：路径导数与全状态链 score、无偏指数矩梯度、有限批次 SN root 梯度及明确的固定批次误差界。
- 独立 numerator 与 randomized reciprocal：实数无偏 root 梯度、几何工作量、精确二阶矩、硬截止偏差。
- `SAMPLE_TRAINING_ZH.md`：全部条件、证明、autodiff surrogate、不可交换微分的反例与 Hepta/HCSN 接口要求。
- `test_sampled_root.py`：8 项测试，包括独立枚举/有限差分、反馈 score、有限批次方向反转、reciprocal 一级/二级矩及数值拒绝。
- `experiment.py`：H=4/64/256 的 15 个样本条件、3 个 RR 条件、8 个完整 toy 优化运行。

固定输入 law、eta 和外部目标下，最小化指数矩 Z 与 root 风险成本 L 有相同极小点。
可直接使用无偏 grad Z 优化；若要求 g=grad L 本身无偏，随机 reciprocal 是带计算代价的选项。
有限批次 SN 比值通常有偏，固定 score baseline 不能消除该比值偏差。
理论文档另给固定 baseline 的范围推论，b=1 可去除原始上界的小 eta 发散；当前冻结实验使用未加 baseline 的 profile。

四组资格结果图见 [sampling_qualification.png](sampling_qualification.png)，矢量版为
[sampling_qualification.svg](sampling_qualification.svg)，由 `plot_results.py` 直接读取保存的结果生成。

## 实际资格与保留的局限

冻结入口已本地运行，8 项测试与完整实验均 exit 0，完整资格耗时 13.4443 秒。
证据为 `qualification_local.json`、`tests_local.log`、`experiment_local.log`、`results_local.json`。
同一 v2 冻结入口已在实际 Colab public600 执行，8 项测试及完整实验均 exit 0，资格耗时 10.9726 秒，产物已回收并释放 runtime。
云端原始证据为 results_colab.json、qualification_colab.json、tests_colab.log、experiment_colab.log；逐字段比较为 cloud_comparison.json。
本地 Python 3.12.16 / NumPy 2.3.5，Colab Python 3.13.18 / NumPy 2.4.6。
固定 theta 的 SN/RR 字段通过 rtol=atol=2e-12 的 isclose 检查；自适应训练轨迹不逐步一致，355 个字段未通过该检查，全部差异保留。
例如 seed=281314 的末端真实 loss，本地为 .09911438、Colab 为 .09012087；相同种子不能保证跨版本逐比特重现。

独立审阅隔离运行最终 8 项通过，逐字节确认源未变。
早期试运行使用不同源码，其记录保留在私有 staging；最终资格重新执行完整入口，没有重标旧结果。

H=64 的真 root 梯度约 .0434465，n=1 比值估计的精确期望约 −.0274967，遗漏 score 的总体梯度约 −.0305830。
这些误差能改变更新方向。H 从 4 增至 256 时，批次 4096 的梯度标准差从 .00831 增至 .07766；通用误差界远大于实际误差。
RR 无截止、单分子样本的精确标准差约 2.54999；无偏性没有消除方差。
硬截止 K=2、8 分子样本的精确偏差约 −.00643675，完整数据保留该代价。

两端各 4 个完整梯度 toy 运行的末端 loss 均改善，保留各运行 2、0、1、4 次单步上升；
本地末端范围 .08764–.09911，Colab 为 .08764–.09012。图优先读取实际 Colab 结果。
遗漏 score 的 4 个消融运行末端 loss 比初值更高，保留全部 60 步。
这些是两个固定输入、二项充分统计量模型的结果，没有 H 次自然 decoder 调用或自然数据泛化结论。

理论要求邻域内共同支持、微分交换、成本/导数统一界；有界 state 不足以提供这些条件。
数值入口要求 eta>=1e-6、eta*(u-l)<=30，拒绝不可表示的返回值与级数；没有机器级精确无偏或有向舍入保证。
返回梯度溢出和 reciprocal 矩可行域/大 c 溢出反例均已加入回归；当前资格绑定重新执行的 v2 冻结入口。

## 复现

需要 Python 3 与 NumPy，在本目录运行：

    python -m unittest -v test_sampled_root.py
    python experiment.py

新运行写 `results.json`，不覆盖冻结资格副本。
重复嵌入源码的云端 runner 位于私有 staging，不纳入 canonical 源交付。
