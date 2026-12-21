# 精确功能KL内核开发

本目录为独立新增的功能分布保持推导和数值内核。首次源码提交时只完成语法解析；独立数学/代码审查与预登记合成检查尚未执行完毕。没有训练、模型forward、物理owner或HIA运行。原V1/V2/V3模型协议和结果保持原身份。

完整目标、联合行空间、可达性及Pareto折中见FUNCTIONAL_KL_BOUNDARY_ZH.md。functional_kl.py尚未集成到全路径概率求解器；直接沿用旧target-only行空间会改变新目标。
