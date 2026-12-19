# 固定 152 特征冲突时，head0 单块修复的条件性障碍

状态：纯静态推导；实际零列/冲突结果尚未知，未执行模型、solver、AST、H 或 ref。
Q2 单个失败候选的范数不是无解证明。

## 1. 两个不同条件

M5619316db09fa2d7ae4e907d5b47ad8d66a55568 的 advance 输入为 h16、action5、observation16、budget3、mask4。
flow1_w[:,21:37] 恰是32×16个观察系数。初始化清零不证明本次保存权重仍零。
若 seed 的512个数值词全零，则精确实数 forward 满足 H(h,a,o,r,m)=H(h,a,0,r,m)。
实际F32的h/p原字是否相同仍按保存字段对照；history摘要不同不证明h不同，head相同也不证明h相同。
一个context的创新视图共享同一目标；忽略创新反馈本身不产生不同标签冲突。
跨context的initial adapter仍可能提供区分。因此“512个零”单独不能证明head无解或joint等于static。

## 2. 真正的固定域排除

固定槽p，两视图i,k的目标a≠b且互为合法竞争者，private16加bias1分别为z_i,z_k。
若每条精确margin至少m>0，则
(B_a−B_b)·z_i≥m，(B_b−B_a)·z_k≥m，
故(B_a−B_b)·(z_i−z_k)≥2m。
若z_i=z_k（精确dyadic数值），任何仿射head都不可行，与R8、步长、迭代数无关。
若只知参数盒|B|≤4，则必要条件为2m≤8||z_i−z_k||_1；严格违反就排除整个盒。
bias分量在差中为零；m=1/256需要L1距离至少1/1024，m=1/128至少1/512。
这些是必要条件，未找到冲突不证明全部418171条约束可同时满足。

实际F32门gamma=1/256在另证全候选域每logit误差E≤1/8192后，才推出必要m≥15/4096，
配对右端为15/2048。本轮backend未认证，actual_F32_infeasibility继续null。
若另有private逐原词相同、同一确定head/decoder计算事实，则相同完整logits的target-free decoder
只会产生同一bytes，不能同时等于两个不同完整目标。dyadic数值相同本身不授予原词/内核确定性，例如±0不同。

## 3. 最小接口取决于冲突位置

A. 固定z只改head0：扩大R或换优化器不能解除上述矛盾；也不能改标签、放宽门或更换accepted基线。

B. 冲突位于h1，父公开输入相同而实际observation不同：
最小既有参数接口是advance(...,observation,...)内的512个flow1_w[:,21:37]。
解冻该块不增加张量维度；它只是允许观察进入状态的候选空间扩展，不保证可分。
flow2、tanh、F32舍入或feedback压缩仍可能消除差异，必须实际核新private与最终margin。
若完整合法可见输入本就相同，任何确定的同输入接口都不能凭空恢复不同答案标签。

C. 冲突已位于h0：advance不在根head路径上，解冻观察列不能修复根冲突。
可考虑现有initial(embedding,mask)的adapter，或独立冻结的private-conditioning新版本。
新条件只能来自真实部署可用的encoder/context/公开历史值，不得注入目标bytes或隐藏答案ID。
仅增加innovation符号也未必有用：符号相同的冲突视图没有获得新的区分信息。

D. 原history bytes不同而feedback16相同：只解冻观察列仍不能利用已丢失的信息。
需先定义并绑定真实bytes到更有区分力反馈的接口；身份digest不是其数值替代品。
这必须独立版本化，不回写当前Q2。

## 4. 候选与接受边界

原T a7a224d1490d709f61f760cd1213bbcb05403793先head→bytes→decode→feedback，
再advance(h0,a,observation,1,mask)得到h1，目标只在完整树建好后进入evaluate_tree。
adapter/flow/private-conditioning变化会改变实际h和可能的bytes、policy p、counts或合法菜单。
固定115个policy权重不等于固定phi(h)输出；不能继承head0-only的h/p/count不变性。
所以旧152保存状态只作诊断/训练锚，不能充当新生成器的完整验收集合。

最小后继须先固定允许改动块、真实输入、train候选规则和资源；
在新权重下重建完整train树及private视图，保存可核feature/margin/bytes。
实际接受继续针对最新accepted ef11，在同初态/费用/eta下执行严格CE∧原B；否则HOLD。
fixed-mu质量不能靠policy重分配伪造，eval只能后验观察；新增weighted floor须事前冻结并在新law重核。
本文不给新实验授权，也不预言盒/R8/计算预算内存在可接受解。

## 来源与待值

源码范围：上述M的initialized/initial/head/advance，T的emission/build_tree；未广扫其它仓库源。
必要界沿5706ecbb81a5efed9fa5b144214befdde1b51cdc；F32条件沿1a2181a74baf747a098c07471e5abf185e119e66。
固定数据程序5db706b5955e7fc3baf5a828eb421877dbd7bc14，最新准备包93e49cbca6746a1820447fbcb2609991454aadca。
actual_zero_columns、actual_conflicting_views、actual_box_exclusion、actual_backend_E、new_candidate全部待值。
