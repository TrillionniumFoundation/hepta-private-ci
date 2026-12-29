# NDU 硬输出概率梯度：Colab 实际运行与独立复核

## 结果

本包包含一次真实 HeptaRuntime → Colab 执行、完整输入输出、一般有限 DAG 推导、四路径特例证明和根端独立 saved-reader。根端验证 **903 个关系**，没有导入或重跑作者的科学入口、作者复核程序。

数学源为 b2cd2b2bb71e7cf4ce62b5974edeab3cc9697bce7953a1c6ae518573f4b86c3e；Colab 承载源为 5752dab3ee4e05392fe306d530a47199d98eca935496d335f30166cb92fa168b。实际 Colab 任务为 8c21d999-b852-4758-86c8-abc0b91a6cc2，账户 tomas，状态 COLLECTED。

一次 scientific entry；四条完整路径；287 次有界有理多项式环操作；0 次随机抽样；0 次模型、codec 或 native kernel 调用。入口墙钟 0.05120292500009782 秒，CPU 0.01975678 秒。分配的 runtime 与 kernel 已释放，原始回执齐全。

## 理论结论

固定离散 payload 的硬分不需要对字节求导。参数通过输出概率进入递归 CE/C0 时，梯度由条件值敏感度、概率 score、路径伴随权重与直接项共同组成。共享参数在各节点的贡献必须累加；推导不假设共享参数控制集可以逐状态独立选择。

四路径例子中，同一参数同时改变上层 minus/plus 概率与下层字节 0/1 概率。固定硬分是 minus 的 0/1 与 plus 的 0/0；terminal fee 为 1/32，current fee 为 1/2000，净 Stop 值为 1/32。

C0 使用 F(y)=17y/16+y³/32，风险项为 tanh²。保留概率变化引起的 Brownian increment 链式项后，四条路径估计器按精确概率 3/8、3/8、1/8、1/8 加权，逐 monomial 等于从原隐式方程独立求得的导数。

遗漏 moving-increment 项会产生严格非零差。普通 hard-reward REINFORCE 给出 3/32，而真实 NDU 梯度严格小于 3/34。证明还给出扣除两项费用后 active 严格超过 Stop 的邻域，因此该导数属于这个有限例子的局部 selected 分支。

精确环只使用有理系数和 s²=3，没有数值求 exp/log/tanh。真实函数解释、正分母和符号界由随包 FINITE_CASE_ZH.md 支持。独立 reader 重新构造所有保存的多项式、全四路径加权和与五条有理不等式。

## 完整复核与资源

ACTUAL_AND_SOURCE.zip 含完整 104 个成员：51 个实际控制/输出文件及其 manifest、25 个数学源文件及其 manifest、10 个 Colab 源文件及其 manifest、私有输入传输与作者静态自审。展开总计 808374 字节，ZIP 为 289882 字节。

ROOT_READBACK.zip 含根端复核代码、903 项完整检查记录、预执行源码审阅和两条 reader 字段语义修正记录。复核覆盖五个控制任务的完整 normal request、首次启动、终态、双日志字节范围和 EOF；十份远端输出的完整内容与单文件版本；源码和三个私有输入的前后身份；资源限制；完整入口输出；所有多项式、费用与 Stop 关系。

初始 queued 与 runtime_ready 回执分别保留，后续 run、bind、release 回执单独核验。未将初始提交或资源分配误当成运行终态。

实际子进程 CPU soft/hard 550/560 秒、AS 16 GiB、文件 4 MiB、单 CPU affinity、nice 15；父运行器墙钟上限 600 秒。该范围是进程级限制，原件明确未宣称 cgroup 聚合配额。入口实际用时如上。

## 与主研究的连接

该结果闭合离散硬分通过输出 law 概率导数进入非线性 NDU 的有限推导和实际符号验证。完整多模态接线仍需同点条件值、raw CE 归一化导数、moving increments、完整噪声/路径概率，以及旧付费硬目标的独立验收。

此包没有修改旧 IEEE 硬 codec 目标，没有训练 encoder 或 foundation model，也未宣称原模型硬目标提升、完整多模态 DAG 已合格或全局最优。机器记录保留相应 null/false 字段，后续实际实验独立记录。

## 文件

- ACTUAL_AND_SOURCE.zip：完整实际运行、证明与冻结源。
- ROOT_READBACK.zip：根端独立复核和完整关系记录。
- MANIFEST.json：文件身份、任务和结论范围。
