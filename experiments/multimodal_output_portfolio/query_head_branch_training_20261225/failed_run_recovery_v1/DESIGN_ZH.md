# 首训练失败后的只读恢复与最小日志修补

本目录是一个独立的恢复版本。原 source `3391ae7a6b68a5fb95dc193a25498b4149265d59`、c6e6 科学清单、888b 执行器、首训练退出1及其完整原档全部保留。本版不会重跑任何训练、forward、head、reverse、implicit solver、原资格或旧数据采样。源码发布前，本版两个入口均不执行。

## 已保存的事实与尚缺的尾部

原程序已完成两臂各16次迭代和全部96次候选试探。原文件检查确认546个完整注册算子返回及330个显式数组、876个NPZ全部存在，32个iteration和五项完整菜单已持久保存。四账本 entered=completed，没有返回保全失败。失败发生于原 `select` 的第二次日志调用：继承 `Sink.event` 已添加 `scope="menu"`，调用方又传同名关键字，Python 在进入 `Store.event` 前抛出 TypeError。

原 `complete_menu_before_selection` 存在。原 `selection_sealed`、最终 RESULT 和事后完整联合律汇总不存在。因此不得称原进程通过，也不得伪造这些不存在的原记录。新结果的状态固定为 `RECOVERED_AFTER_ORIGINAL_FAILURE`；新选择记录明确由本次只读恢复产生。原科学 wall 没有最终记录，保持 null，已有失败 PROCESS/EXECUTION wall 原样单列。

## 修补与纯日志资格

`maintenance/hq_training.patched.py` 相对保留原字仅将一个日志字段 `scope` 改名为 `evaluation_scope`。数值参数、选择规则、步骤、阈值、顺序和费用都不变。此为独立维护候选；不会改动或执行旧 frozen source。

`qualify_log_interface.py` 用 AST 从原/新文件仅提取 `select` 函数和固定 MENU，对五项虚拟标量记录运行三例：原重复字段错误、修复后可选菜单、修复后空可行域。它不导入 NumPy 或任何模型模块，不读取训练数据，不调用优化器。保留调用前记录、全部返回/异常和下游实际收到的参数，再断言预定1/2/2次store调用。

## 原件准入与数值恢复范围

唯一数据输入是 SHA 44b596… 的完整首失败 ZIP。恢复器先核整个ZIP身份、所有1456 payload、CRC、路径/解压上限，再核内嵌科学/source/executor/首次资格清单。847模型字、两个context、3个联合目标假设、hard CE全部来自原已保存ANCHOR，不调用fixture或重建初始化公式。

每个NPZ由标准库读取原NPY数组，严格检查C顺序、形状、dtype、长度及有限F64；不加载pickle、不导入保存对象的Python类。typed tree只恢复数据结构，不实例化原模型。

恢复器将99份已完成评分按原scope、事件标签和journal先后组成原返回组。每个terminal的output必须逐字匹配所属head返回。96个trial head seal与评分记录、32个accepted state和原selected_trial、32个完整梯度及其显式保存副本都逐字绑定。仅复核原固定选择函数在已保存值上的结论；没有重新投影、更新参数或重算梯度。SHA不是参数来源真实性证明，但此处限定为本任务已保留原档的一致性证明。

五项候选各自完整积分：static为2×3×10=60原子；query为2×2×3×10=120原子，总420。事件概率、目标后验、categorical概率、image和target difference都读取保存的terminal/Bayes返回。隐藏目标相关性保留在同一target索引下。没有把argmax token代替categorical law，没有将逐目标CE先平均。

独立外部CE为
$
-\tfrac14\log\left(\tfrac12\sum_{i,e,y,k}
  P(e\mid i)\,\beta_{i,e,y}\,\pi_{i,e,k}
  \exp[-4(\tfrac12 1_{k=y_{token}}+\tfrac12(1-MSE_{i,e,y})-.0005\cdot work)]\right).
$
本次只对已保存差分做标量求和，不重新解码。static路径work19，query路径37。query NDU从原已返回的隐式Step.value减当前19price，再作原等权root pooling；Step内18price已包含，不再扣第二次，也不调用隐式求解器。沿用原3e−14联合律门，并分别报告浮点差与原值；不从失败后结果调整容差。

## 同预算对照与费用

原共享前向准备和全部候选原费用保持。按实际保存算子计算
$
2(encoder+controller+channel+qvi\_step+2\cdot head)
=2(2+1+1+64+2\cdot148)=728.
$
这包括实际缓存准备及所有已执行候选head，不能将其称免费训练。99次decoder evaluation、128个tick examples及80次reverse注册调用分别保留。推理完整费用仍是static19/query37，训练缓存不减推理收费。

本次原件读取、数据校验、420原子矩/池化、原菜单重组和纯logger资格另记实际wall/bytes；新物理/head/反向/优化/隐式求解次数均为0。没有给非Ledger工作编造独立算子counter。

当前保存值表明query臂16次均在外部CE恢复阶段，未进入可行后的NDU改善；static对照16次处可行阶段。读回不把查询头未恢复可行性改写为成功，也不把同批development指标称独立泛化。新的可行性或表示能力方法论必须另行固定源与实验。

## 实际执行与失败保全

先以同源、同环境执行一次 `logger` 角色。`finalize` 必须核验其完整FILE_MANIFEST、RESULT、PROCESS及ADMISSION原字身份：RESULT确为同源logger成功；PROCESS为PASSED、error为null且finalization_errors为空；manifest的finalization_errors也为空，且不存在FAILURE.json。ADMISSION必须绑定同一源、角色、CPython版本与二进制、实际可执行文件、请求/实测limits、四个线程变量及单CPU affinity（不要求两次任务落在同一个CPU编号）。这些控制记录先保存后作语义断言。仅内层材料不能证明外层进程退出值；主审仍须直接核对权威h终态exit0、完整原档和成功保全回执，才授权一次 `finalize`。实际监督器在发布前已列入执行清单，Popen紧前重新核期限，独立进程组、零自动重试。90秒child等待、120秒外层deadline accounting、150秒h envelope；父文件I/O和调度并非硬实时。

每份新文件采用完整write循环、fsync、读回一致。异常后PROCESS、manifest、EXECUTION、完整ZIP与receipt分别尽力执行，不因前一保全失败跳过后续；成功需要原件与最终化全部无错。整个failed ZIP由父监督器按原字加入新输入快照，所以新档包含原失败证据，而非只保留推导摘要。任何权限/磁盘/强杀失败只能保全实际可得前缀，不能声称未完成文件存在。
