# 可更新压力下的 HCSN 终点信用

本目录将整段固定的共同压力扩为保留/刷新的隐状态。保留概率 α 对应连续时间刷新率 ν 的 α=exp(−νΔt)。在两个“当前符号是否等于终点标签”的状态上递推，仍只观察 X、候选符号 d 和最终 Y。

- renewal.py：似然、前后向后验、解析梯度、缓存 Cholesky 的完整 EM。
- check.py：12 个解析概率、384 条有效全隐路径、静态/独立极限、四类 EM 单调性及非法参数。
- torch_check.py：同一有限节点似然的独立 PyTorch 自动微分对照。
- fit.py：预先固定的 12 组数据、4 种方法，共 48 次拟合。
- PROOF_ZH.md：递推、EM、连续时间关系、识别反例与复杂度。
- CHECKS_MAIN.json / EXECUTION_MAIN.json：实际基础检查及来源记录。

## 完整结果

已完成48次拟合。解析和自动微分同解，但本轮解析略慢，EM更慢且12个动态面板全部未达门槛。见 [RESULTS_ZH.md](RESULTS_ZH.md)、[原始结果](validated_cpu/results) 和 [汇总](validated_cpu/SUMMARY_CPU.json)。

## 运行

保留相邻 correlated_credit_20261225/model.py。需要 NumPy、SciPy；自动微分和完整面板另需 PyTorch。在此目录执行：

    export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
    python check.py
    python torch_check.py
    python fit.py --out results
    python summary.py results SUMMARY.json

结果目录必须尚不存在。计划和源码摘要在拟合前保存。

## 固定比较

4 个种子 × 保留概率 0、0.5、0.9；每组训练 512、验证 512、测试 2048；8 个候选时刻、8 维特征。造数采用连续高斯刷新；训练使用64节点、评估128节点，并在选定点的64个测试样本上做128→256似然/梯度诊断。

所有方法从零权重、κ=0.25开始；动态模型α=0.5，静态模型固定α=1，均不知道真实κ和α。对照为静态完整EM、动态完整EM、动态解析梯度L-BFGS-B、动态自动微分L-BFGS-B。三个动态方法使用同一模型和信息；静态对照还包含模型假设变化。

最大32次迭代，按含初值的最优验证NLL选择。oracle验证门槛仅记录首次达标，不参与更新、早停或选模。所有种子和未达标记录保留。

计时包含构造、更新和共同的前向训练/验证监控，不包含最终测试。监控不计算不需要的后验矩。Torch对照包含eager图和SciPy桥接成本，不能据此推断GPU或编译图速度。

## 解释范围

数学检查验证固定正权离散模型；连续高斯准确性需要额外积分诊断。EM单调性不保证全局最优。两步零输入只识别α·arcsin(ρ)，不能把可执行联合估计解释为所有监督设计都可唯一恢复参数。

本模块接续HCSN最后写入研究，尚未覆盖任意反馈压力、多因子积分、全模态主干或生产模型采用。后向概率消息仍需计算；M步避免的是权重更新的序列自动微分图。
