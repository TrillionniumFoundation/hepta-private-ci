# 原文本流水线 v2：真实 Python 3.14 准备发现后的最小修复

v1 source-only 正常作业 `1a2b955db69-49c7-13b3` 退出 0，完整 stdout528 B、stderr329 B。stderr 两条 SyntaxWarning 来自 `execute_once.main` 和 `run_fixed.main` 的 finally 内 return。正式科学运行要求零 stderr，且 finally return 会吞未捕获异常，因此没有启动 v1 科学运行。

独立 v2 将这两个 return 移至 try/finally 之后，并使用独立 profile/root/key；其余145个source payload、94份继承源、37份保存输入、201/458计数、费用与资源预算保持原字。根核对两个函数 AST 恰为这两次 return 转置，完整149源、packet/gzip/ZIP、83 AST和安装器一致。仍须在真实 Python 3.14 准备及实际生成中验收；不抑制警告、不放宽 stderr 门。

本批同时保存 Q13 独立 source peer、固定四份188-case传输源码和原文本数学接线审阅。Q13 首次实际算术作业 `1a2b958b133-49c7-13ea` 已 succeeded/exit0，完整正常 stdout537 B、stderr0 B；运行器报告通过，完整4,244,045 B原ZIP正在另行完整读回，其结果不在本源码修复提交中冒充最终独立验收。

连续时钟研究并行推进受控 Poisson 动作的新profile，使用原两原子 law 的 E[ΔV] 和 E[(ΔV)^2]，进一步补动态方程与价值误差界。没有创建周期任务，也没有更改已曝光七窗口评价来改变既有负结果。
