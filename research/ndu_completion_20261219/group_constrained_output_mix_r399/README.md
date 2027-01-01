# 两模态约束组合的复现入口

主模块 group_output_mixture.py 依赖已固定的 output_mixture_optimizer V3 和 saved_output_point；二者位于相邻 saved_reconstruction_extractor_r399/source。将这两个目录加入 Python 模块搜索路径后即可导入主模块。

THEORY_ZH.md 给出可行区间、二维凹性、全矩形最优差距、固定 H 变换与成本语义。QUALIFICATION_ACTUAL.json 是两个独立闭式最优点的实际结果，0 模型调用；两例实际权重和最优差距均精确命中。

qualify_joint_interior.py 是本次原执行源码。其原路径布局为 group_constrained_output_mix_v1/、output_portfolio_optimizer_v1/output_mixture_optimizer.py、proof/saved_reconstruction_extractor_v1/source/saved_output_point.py，三个目录共享一个父目录。复现时按此布局复制上述精确源码，在新的空结果目录执行，避免覆盖原件。

本次闭式结果不代替真实保存输出实验。真实 curves 可用后，在 validation 选二维权重并冻结，再对 test 只做固定点评价。
