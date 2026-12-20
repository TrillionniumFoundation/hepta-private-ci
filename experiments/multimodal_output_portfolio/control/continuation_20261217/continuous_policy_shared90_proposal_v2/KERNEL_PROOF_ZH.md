# 共享90 v2：只替换数值kernel的等价性与固定对照

## 保留的科学问题

v1的全90参数域、两个目标、相同index3 binary64 seed、80iter/1e−12、32κ与24δγ、13×2端点与27个F32 head、三个profile、完整原目录均不变。v1已实际终止为资源限额前缀，没有已导出的候选；该事实不授权把第一目标已完成的向量拼入第二目标。本v2两次训练都从原共同seed重新执行新kernel，原v1原件保持。

v2改变NumPy归约与矩阵乘法的浮点运算顺序，因此允许数值末位及优化轨迹变化，不声称bitwise重放。所有新数值仍只是proposal，严格lower门保持。

## 73叶对9×5个q的稀疏Jacobian

每context的root STOP叶满足μ0=q0,4。其余叶 i 对应物理child n、root动作a、child动作b与chance s（STOP为1/2，refine为1/4）：

μi=s q0,a qn,b。

所以每行仅有两个非零导数：
∂μi/∂q0,a=s qn,b，∂μi/∂qn,b=s q0,a。

固定索引与chance预先按原path顺序产生。一次构造8×73×45的J；每个context的目标及三个质量模态的leaf influence作为4×73矩阵，相乘得到4×45的G。没有丢掉任何root-child product或physical chance。STOP行的child项准确置0，root项为1。

把G reshape成context×4个function×9节点×5动作，再逐节点应用同一33/32 sech²(t) p(G−p·G)链。state梯度为D转置乘原9×16 states，root offset取root行，child offset合计8个child行。结果按原五动作各18系数排列；24quality Jacobian仍按context后modality排列。

## 原56组与8根的批量R

每个context有六个9叶public组和一个18叶组。这由8个物理child的原public partition直接核验。56组补到18槽，填充的weight和child value都置0；0权重不改变任何归一化均值、中心方差或真实child梯度。填充位置的weight-gradient不用于实际叶映射。

每行仍计算 q=w/Σw、m=Σqx、V=Σq(x−m)²，而不是换成别的风险代理或删除variance。R输入仍为m−αV；mean/MV的逆直接除a。implicit仍为相同h(y)=y(a+b y²)的最多96轮二分：

- 初始[0,rhs/a]，high不足时向+∞移动1个binary64值；
- 每lane保留原mid==端点、polynomial==rhs的停止条件；
- 同一比较方向更新low/high；
- 最后选择polynomial残差较小端点，平局选low。

没有Newton、近似多项式、减少迭代上限或变更cubic系数。向量化对已停止lane仍可能计算不再使用的polynomial，单独记录所有batch midpoint elements与实际active tests，不把它们当作原scalar调用数。

normalized weight derivative仍是(influence−center)/(total*slope)。固定q floor与[0,1]值域保证本目录的denominator处在安全正区间，代码在每batch核2^(−20)≤denominator≤2，再直接除法。原scalar的frexp分解参考保持，六组对照覆盖此差异。

root把八个context各自的STOP与七个group值组成8×8批次。每个非STOP叶的最终sensitivity仍为outer weight-gradient加outer child-gradient乘inner normalized-weight-gradient。group全局索引和root局部group索引独立保留，不能跨context合并。

## 固定独立scalar对照

原v1 local_value、recursive_float的数学主体及逐叶G/共享gradient实现保留为reference；只增加记录local values和统计。固定两个point：

1. 原共同90维seed；
2. seed_j+(((7j+3) mod11)−5)/4096，j=0..89。

两点都精确核原box/hexagon。每点分别检查原mean、MV、implicit，共6对scalar/batch；没有按结果新增case。每对比较：

- 56个inner与8个root的全部64个local值及global值，绝对误差上限2e−12；
- 全90个目标梯度，逐项2e−11×max(1,|old|,|new|)；
- 全54个constraint值，逐项2e−12×max(1,|old|,|new|)；
- 全54×90=4860个constraint Jacobian元素，逐项2e−11×max(1,|old|,|new|)。

输出保存64值两版、90梯度两版、54约束两版、每一Jacobian行最大误差及全局最差位置/误差。以上容差只检查两种浮点实现的数值一致性，绝不放宽κ、δ、γ，也不代替严格law/NDU证书。

六对共12个完整cohort，其中6个scalar（384个local R值）及6个batch（384个local R值），全部真实计入原25CPU/40wall。原8条方向中心差分及其18个cohort仍完整运行。

## 完整计数、失败与边界

27个最终F32 head每个三个profile仍是81个cohort，3105词RNE与135个action lift不变。正常结束检查：

- reference_pairs=scalar_reference_cohorts=6；
- scalar_local_value_elements=384；
- scalar与batch元素之和=local_float_calls=64×cohorts；
- batch Python calls=2×(cohorts−6)；
- head_forward_calls=cohorts−54，head_node_evaluations=72×head_forward_calls。

这里local_float_calls沿用旧字段名，v2明确其单位是逻辑R节点数；批量Python函数调用单独计数。原cohort cap900、节点值57600、callback160等上限不提高，新增reference从同一上限与同一总CPU/wall预算中支出。

仅由上述代数等价、静态索引检查或预先规定对照，不能宣称新实现已运行通过。ROOT唯一启动后必须完整返回既定10产物及正常终态，才可称完整proposal。即使通过也仍不更新严格lower或声称global optimum/实际Torch通过。
