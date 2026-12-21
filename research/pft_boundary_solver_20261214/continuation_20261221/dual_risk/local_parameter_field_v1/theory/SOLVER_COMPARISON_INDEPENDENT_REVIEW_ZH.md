# 冻结 33 变量求解对照：独立复核

本次审阅未发现改变三个方法共同问题的公式错误。独立重算保存终点与原记录最大差 2.78e-17，未调用优化器、模型或新面板，也未修改 FIELD。

## 数学问题及下界

固定 q_i>0、s_i、alpha，令 d_i=sqrt(q_i)、b_i=a_i/d_i。目标 E=||b||²/2，约束 L=sum softplus(s_i-d_i b_i)<=alpha 与 b>=0。两 SLSQP 使用同一零初值、界、ftol、最大迭代数及缓存策略；导数差异为解析梯度与 33 个系数上的 PyTorch AD。

任意 lambda>=0，H=E+lambda(L-alpha) 的 Hessian>=I。因此
LB=E+lambda(L-alpha)-||b-lambda d sigma(s-db)||²/2
是实数数学中的有效下界；对整个实空间取下界仍适用于 b>=0 可行集。事后最小二乘选择非负 lambda 不改 b。F64 实现没有有向误差包围，故是浮点下界诊断。

q 是保存的 F64 normalizer，不自动等于精确中心范数。机器 sqrt(q) 平方相对 q 最大偏差为 1.1750029448289722e-16。三个终点统一由相同保存 d 的 b 坐标公式评估，不宣称机器变换与原 a/q 公式逐位相同。

## 严格可行与计时

| 方法 | 求解墙钟秒 | E | L-alpha | 严格保存 F64 可行 | 驻点残差无穷范数 |
|---|---:|---:|---:|---|---:|
| 单调对偶 | .026851126 | .1412469127753224 | 0 | 是 | 4.1633e-16 |
| SLSQP 解析 | .005757084 | .14124691277531073 | 2.58335e-14 | 否 | 8.04735e-8 |
| SLSQP 系数 AD | .014240514 | .14124691277531073 | 2.58613e-14 | 否 | 8.04735e-8 |

两个 SLSQP 通过预注册数值比较门，严格 alpha 门失败，必须保留。它们的能量不能当严格可行问题的原始上界，极小 gap 不能当严格可行解的最优性证明。alpha=.05024120643674679 含设计 .951 的额外储备；概率仍大于 .951 不覆盖严格 alpha 失败。对偶浮点 gap=0 也不是精确实数解的区间证明。

各方法一次、固定顺序；对偶较慢但达到更小残差，不能宣称同一达到精度上的统计加速。两 SLSQP 各 56 迭代、106 个目标/约束点；AD 为目标和约束各 106 次，共 212 次，另一次独立 warmup，总 213 次，网络 BP=0。两 SLSQP 系数最大差 9.94e-15。对偶 216480 个标量二分步。

导入/线程设置墙钟 .71498 秒，程序记录窗口总 .77178 秒。窗口在标准库导入后开始、最终 JSON 落盘前结束，不是完整进程启动到退出耗时。不能外推全网络训练速度。

## 绑定与一次只读复算

原来源提交 5126a34485228b69a817f1d0bdf54dc993bc9b84。
source manifest SHA256：3dbe27e7c6f17b7fce46e6286cf33caedc5f10fe327a285ed66d7d3cd9d4ed52。
原结果 SHA256：9a85eaa9f663e82cbbe42f41372130fc7e80e25330ef56da96f0f51a35fde7f0。
FIELD SHA256：14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c。

独立源码 [recompute_saved.py](solver_comparison_review_v1/recompute_saved.py)，SHA256 0cfa8bc50b413f2600429b5752c4211cfa922ec8dc95d2ae6c7ddce9a8f8d8ed；完整结果 [RECOMPUTE.json](solver_comparison_review_v1/RECOMPUTE.json)。唯一只读 job 1a299672980-d253-466d，ROG authoritative succeeded / exit 0 / stdout 完整 / stderr 0；内部墙钟 .0042954211 秒。没有重新运行优化或替换科学候选，不提升先前 provider/post-input 状态。
