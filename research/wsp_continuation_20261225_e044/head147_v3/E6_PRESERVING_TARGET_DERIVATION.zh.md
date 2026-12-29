# 保留原 E6 解码器的真实147参数编辑：推导，尚未拟合

## 为什么另立此问题

已冻结v1/v2的159残差子系统有明确的zero159消融；零残差已改变原E6 terminal decoder。因此这些结果不能写成“仅修改原E6网络的若干权重”。本页给出另一条可检验路线，既不修改已冻结v2，也不据v1测试调参。当前只有数学推导，没有新模型候选、训练或泛化结果。

原E6为48维hidden、4个输出：前三行是WAIT/READ/REPAIR score，第四行为sigmoid posterior的logit。拟议可编辑域严格限定前三行w2和对应b2，即3×(48+1)=147个**已有参数**。w1、b1、posterior输出行、表、状态及所有原decoder代码固定。零编辑必须在原Actor上逐位等于原E6，不只是收益相同。

## 同一terminal winner下的Bellman编译

对每个费用增广状态s，原Actor的三个terminal score为s_0=0、s_4=1−2sigmoid(o_3)、s_5=2sigmoid(o_3)−1。以原F64计算和最低索引tie选t(s)，记其score为m(s)。因为这三个score不受147个Q权重影响，t(s)在整个参数域内固定。

用自己的learned-law posterior计算t(s)在原风险合同下的精确terminal效用U_t(s)，其中包含已累计环境费用f及固定eta风险hinge，尚未减当前调用价。令c_lambda=.01+lambda，teacher只允许当前固定terminal t以及原合法continuation动作：

V_lambda(s)=max{U_t(s)−c_lambda, max_a[E V_lambda(s′)−c_lambda]}。

取任意固定正尺度A(s)>0，例如原risk.terms的scale；定义三个continuation目标score：

y_a(s)=m(s)+(E V_lambda(s′)−U_t(s))/A(s)。

那么y_a−m的符号与该continuation相对terminal的Bellman优势相同；任意两个continuation的score差也与Bellman值差同号。所有其余terminal score≤m。因此若读出恰好实现y，整体argmax实现此受限teacher。当前调用价c_lambda抵消，未来调用价保留于V_lambda；这与v2影子价推导一致。

此证明针对实数score。实际F64 score、最低索引tie和舍入必须另外按原Actor执行核验。它也不保证147个共享线性参数可以表达所有状态上的y。

## 与直接修改原权重的一致性

拟合变量可表示为delta_w2前三行和delta_b2前三项，特征仅[hidden48,1]。对冻结样本编译同Gram/RHS/共同球，再比较有证书的谱求解和相同二次目标Adam。原模型输出q_old加delta·feature只是拟合用的仿射表达；保存参数必须执行真实F64加法：w2_new=fl(w2_old+delta_w2)、b2_new=fl(b2_old+delta_b2)。

最终预算应针对保存后的真实差值而非计划delta，逐词提升为精确有理数验证sum(actual_difference²)≤R²。完整checkpoint写回后需运行原Actor，因为原矩阵乘加顺序与“旧输出+残差”不保证逐位相同，接近动作边界时也可能改变argmax。可以共用已核验hidden以减少计算，但必须有真实checkpoint Actor的位级资格；参数0、3号belief行及全部非编辑张量保持原词。

## 可闭合和仍未闭合的内容

该参数类包含原E6，因此fallback和零编辑边界比zero159更明确；也能直接交付实际原checkpoint的147个参数修改。但它没有原159头显式fee/remaining/risk附加坐标，表示能力可能更弱。原w1累计fee列全零意味着部分路径风险信息可能不能通过这一小头恢复；应在之后独立实验中与159子系统分开报告，不能把不同维度/decoder对照混成同支持比较。

teacher仍是固定terminal类中的任意状态最优控制，不一定可由147参数表示。固定eta、lambda菜单也不是一般NDU全局最优。三预算、独立law及新IID外评依然必需。若后续实施，须另立源码/协议/新train-select-test和成本账，不能复用已曝光v1/v2测试作为盲测，也不能在尚未运行时声称原权重缺陷已修复。
