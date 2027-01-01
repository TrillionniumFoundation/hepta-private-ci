# 有限终端效用 HCSN：精确权重构造与目标变换

本目录保存一次已经完成的 CPU 资格执行。它把已知静态二元隐藏态、一个条件 IID 观测律和一至十六个有理终端效用动作，编译成持久 Q 权重与状态迁移表。新 schema 为 `hepta.finite-utility-stopping.v1`。

## 已完成结果

| 项目 | 实际记录 |
|---|---:|
| 生成权重头 | 15 |
| 直接编译 / 已存权重变换 | 13 / 2 |
| 保存状态行 / Q 标量 | 44 / 166 |
| 新独立稠密 Fraction 方程组 | 60 |
| 复用旧策略解的目标方程精确残差核验 | 16 |
| 成功 forward | 44 |
| 全部保存行的 observe 尝试 | 88 |
| 成功 observe / 终止态拒绝 | 14 / 74 |
| 显式负例拒绝 | 41 |
| 同进程 save/restore 对 | 15 |
| 正例策略求值 / 故意预算拒绝中的求值 | 9 / 1 |
| HIA native / Core VM / GPU / 自然任务样本 / 真正冷进程 | 全部 0 |

唯一执行退出码为 0；资格过程耗时 13.266269409 秒，外层进程记录 13.583527565 秒。单 CPU affinity、180 CPU 秒和 2 GiB 地址空间限制在候选导入前设置并记录，nice 为 19。运行环境为 Python 3.12.16。没有自动重试或旧参考系统重复求解。

源码运行时身份：`dbddc569026dd70299223ac8a9872a21e76842e94ce0feef7c3f3a3fd16efccb`。完整实际 RESULT 摘要：`e89e42ddb6937131fed29db9213764a8d21d0e82c8f5ce612477d837cfb049b7`。

## 权重如何得到

数学依据见 [有限终端效用扩展](../hcsn_arbitrary_prior_stopping_20261231/TERMINAL_UTILITY_EXTENSION_ZH.md)。利用完全信息上界与停止值之差，先精确求可能继续的有理区间，再在有限赔率格上求最优值。策略求值采用 Fraction 三对角系统；独立参考采用所有停止/继续策略的稠密高斯消元，保留全部原始 A、rhs、返回解与事件。

`LoadedHead` 对完整持久 payload 做身份、完整格点、Bellman 语义与规范字节准入；它不调用策略求解。准入后 `forward` 读取已存 Q，`observe` 沿已存 child 迁移。完整加载仍有代数验证成本。

两次直接编辑使用 `transform_objective`：令终端效用变为 `alpha*u[a,h]+v[h]`，所有观测费用乘以正数 `alpha`，将每个已存 Q 改写为 `alpha*Q+q*v[0]+(1-q)*v[1]`。编辑实际重写了保存权重并建立新 Task/head 身份；动作和迁移保持。两次编辑内部策略求解次数均为 0，同时仍执行完整父/子准入。

例如三终端动作的初态 Q 为 `[1/2, 1/2, 3/5, 5/8]`；常量负移后为 `[-3/2, -3/2, -7/5, -11/8]`；另一正仿射目标变换后为 `[1/2, 1/2, 7/10, 3/4]`。这里更换了目标，不能据此声称同目标收益提升。

## 复现材料与身份

模型源在 `tools/hcsn/finite_utility_stopping_20261231/field.py`。本目录的 oracle、qualify 和 rejections 与实际冻结源逐字节相同。完整冻结协议以原始 11,802 字节形式保存在 `evidence/qualification01.public.tar.xz` 的 `original/freeze01/source/PROTOCOL.json`；摘要为 `752ef1198f17377d88745c20e531a20c1bc5d37e5ee7efa2b19692f88f5380e4`。

公包包含全部 15 个 HEAD、REFERENCE、编译或编辑 trace、COMPLETE、入口事件、实际返回、原始 stdout/stderr/EXIT，以及冻结源、launcher、事前数学与源码审阅。唯一投影是将 RUN_INTENT 的本地解释器绝对路径移除并另命名；PUBLIC_PROJECTION 列出原始与派生摘要。完整原件另行保留，任何投影文件均不冒充原件。

事前审阅描述的是执行前状态；本 README 和原始 RESULT 描述已完成执行。独立的执行原件复核可在不导入候选、不重求解的条件下核对保存方程残差、权重与事件。读取旧记录不会增加模型执行数。

## 接入范围

这是可直接构造和编辑的有限决策权重模块，仍需已校准的观测律和明确效用。多个观测动作、动态隐藏态、reset、自然语言或图像编码器、外部任务结果、真实费用以及生产细胞接入均需要各自证明和实测。新源码和新 runtime 不能继承旧 HIA/Cell 的执行资格。
