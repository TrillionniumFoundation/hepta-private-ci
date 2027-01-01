# 精确状态、HIA 投影与 NDU 价值头的完整查询接线

本次把已资格的两种 HIA 数值程序接到同一个完整权重对象：精确整数状态经原生 Q30 投影后，由原生 Q24 alpha 程序评分。查询结果不会回写递归状态。host 仍负责完整归档准入、返回商的不等式检查与 Fraction 误差报告；尚未成为全 HIA 生产 Cell。

## 实际执行与独立复核

新资格执行 40 次原生调用：20 次投影、18 次价值评分、2 次精确递推；其中有 2 次预定原始输入拒绝、1 次独立冷进程的两阶段查询。11 项机械测试、24 项调用前拒绝通过。既有 113 步轨迹与旧投影资格没有重跑。冻结协议与运行时见 RESULT.json。

主线程独立审查全部 80 个返回缓冲区引用、55 个独立载荷、5 个实际 image/closure，以及 18 个决策的完整系数、整数分数、误差区间和两次递推。独立程序不导入候选绑定、编译器、原生封装或其 oracle；复核新增执行为零。ROOT_REVIEW.json 的 passed 表示这项复核通过，不表示任务收益已验证。

直接编辑观察成本 gene 从 1/64 到 1，按固定模型和 Bellman 语义编译 11,784 个 F32 字，其中 10,241 字改变。同一初态 h=2 的动作由观察变为终止，原生值由 47/64 变为 1/2；重新准入原始完整归档后原决策恢复。该编辑没有使用梯度、优化器或数据拟合，也没有改动生产 active pointer。

## 复核资料

CELL_PROJECTION_PUBLIC_EVIDENCE.zip 包含冻结协议、全数值记录、完整概率权重与价值头、原生源码和 image、独立复核结果。服务回执只删除内部 artifact.id 与 artifact.uri；每个派生文件带原 SHA、原长度和明确删除清单，PUBLIC_DERIVATIONS.json 汇总这些变换。原 FROZEN.json 是原执行来源记录，含私有原始包的项目；它不是派生 ZIP 的成员清单。公开成员以 PUBLIC_MANIFEST.json 为准。

完整原始源快照、历史输入捕获、服务日志及原 FROZEN 所有成员另存 Library：HCSN_Exact_Cell_HIA_Projection_Alpha_Run01_20261231_56618.zip（SHA 8ab9ab118fd16c881b557b5483a713ea5ea92fa954803ad0dfec65ab6042829a）；独立复核完整包 HCSN_Exact_Cell_Projection_Root_Review_20261231_56618.zip（SHA 9a03a12d1c8d758d24d607c80a7e58a0659d8c59c53db39b4ed195b1f857cdea）。研究代码见 tools/hcsn/exact_integer_cell_projection_20261231 与 research/exact_cell_projection_review_20261231。

## 后续任务回合

当前接口返回一次查询的 child_rows。完整任务回合还需固定 head/model/runtime 与根策略，成功提交观测后选择对应子分支、递减 horizon，并记录实际费用。重复使用默认 h=2 不等于执行同一个有限两步策略。本次没有外部设备动作、新科学样本、完整回合收益或生产采用；旧 R2 源码保持原字节。
