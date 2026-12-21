# Anchored 恢复第二轮：具体准备与原任务状态

第二轮已固定从第一轮独立接收的半步 checkpoint d0827d… 开始，所有实际参数距离继续相对原 theta0 677d…。当前事实如下：

- 三份源码的最小差分、14 源依赖、INPUT 和 PROCESS 已完整固定并通过独立静态审阅。
- ROOT 的独占 byte stage 正常完成：15 个文件、437279 B；另完整核对 29 个只读依赖、28325417 B。ROOT 复核177项。
- 原科学请求仅提交一次，job为1a297693a1a-d253-2b53，请求摘要c0062359223ec9d3ac9017101b1e7ae3c757fe1b94abcb9757ad1c8b80d6b769，返回launch_unknown。
- 原身份的status/read未返回正常终态，不能把错误响应解释为未执行。原请求的退役操作也返回retirement_unknown，尚不能宣称原身份已被封存。
- 当前未收到第二轮科学RESULT、完整manifest或新checkpoint；没有以另一key重放科学请求。
- 接收器源及模板已完成静态审阅，但实际结果绑定尚空，因此未启动。

实际记录见ROOT_EXECUTION_OBSERVATION.json及ROOT_RETIREMENT_OBSERVATION.json。预备状态、原提交未知与真实科学成功严格分开；作者文件保留各自编制时状态。

## 固定科学工作

同一8个train context、原96质量位置、三分配律；重新计算48个VJP和2304项矩阵，最多一个LP，实际评价lambda=1、1/2、1/4的24棵完整四输出树。四个保护块、原始总半径1/8、文本等式、完整生成域和固定H/S排序保持。proxy flags不能省略真实端点评价。

第一轮正式结论仍是79/96、17项未通过、thetaF为空。最大约束缺口降低89.12%属于第一轮相对其历史锚的残差进展，不是第二轮结果，也不是语义模型能力增益。

## 文件

source/保存14个完整执行源；author/保留编制合同、最小差分和作者交付；peer/保存独立审阅；ROOT_*为本次真实准备和观察原件。独立接收器在相邻anchored_round2_receiver_v1目录，INPUT/PROCESS明确为不可直接执行的模板。

当前需要沿原身份完成权威对账；任何后续恢复都要先核原任务和输出，保留未知历史及已有文件。源码中的独占actual_one保护不会被删除或绕过。
