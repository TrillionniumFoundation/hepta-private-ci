# 保存结果独立审计的读身份修正

第一次 after-only 审计（1a29f43ae5b-d253-c650）退出1，在原数据文件读取身份检查处停止，尚未重算动作或 PMF 汇总。原谓词比较完整 stat_result，误将读取自身可能更新的 atime 也要求不变。独立只读诊断（1a29f457a94-d253-c67b）确认文件完整 SHA、大小、device、inode、mtime_ns 和 ctime_ns 均相同，仅 atime 改变。

r2 仅改为核 mode、inode、device、nlink、uid、gid、size、mtime_ns、ctime_ns 与完整 SHA；没有改变科学输入、算法、指标、样本或端点。原失败源码和成本保留。r2 原事件 1a29f47aa3a-d253-c6b6 exit0，以已保存分数重算307936个动作、76984行交互、1770份已保存端点/世界PMF的均值/调用/风险及全部负世界摘要。CPU 0.654652824秒，wall 0.669577502秒；无新增 Actor、hidden、图、PMF传播、梯度或求解。
