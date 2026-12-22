# 保存见证的独立精确回读

只读取固定 v2 事件的原 X/y、四份完整 2560 行 CSV、精确 theta 和输出清单。逐项重算 Xᵀu、uᵀy、平方范数/L1、SSE/L∞ 下界、精确 theta 的残差上界和上下界 gap；不调用原生成脚本、NumPy、SciPy、SVD、QR、消元、模型、native law 或训练。行序沿原 example/time/Cell/9列。

固定源为 `/tmp/hepta-upper32-exact-collocation-d01ae8c518bc-v2`。FREEZE SHA4f5d1d8bcdd82b35f1ff3b86638061bd12f3f3ac64368f4026b42dc52cf09077，binary SHA114e1a3d463bbc22ec95525809fc8b919e971f01bf1e4689994c8096de8fa928，输出清单 SHA8717a6515a41539e48675836f2b128086771c5ca71ae4c8cf266133fe39cbb06，LAUNCH_RESULT SHAfc0efda73afaec64ffdb012885b149aaa779761711174b0d9a1d88fac2194e90。原 freeze 全10条和输出清单全13条在前后复核，不修改原事件。

本验证使用一个 CPU，nice15，地址空间512MiB，CPU60秒，分析alarm90秒，单文件4MiB；启动前64MiB可用盘。外层run120秒总超时，所有写入都只进入新的 create-only execution-v1。原 stdout/stderr/receipt单独读取并匹配SHA；对本验证不重复声称原科学成本。准确 Fraction 是结论；尤其保存 U−L 与 1−L/U，不把 binary64 ratio=1 写成精确相等。

结果成本先在 RESULT 写出前采样，外层另记录包含末尾落盘的总子进程CPU/wall。失败保留，不重试、不选择其他 witness。验证通过只证明保存的固定线性设计见证和上下界自洽，不将其扩展为自由回放质量、一般权重编辑或新的模型实验。
