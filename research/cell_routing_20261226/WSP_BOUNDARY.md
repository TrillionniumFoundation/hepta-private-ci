# WSP 在什么情况下能修好且不破坏

[事前定义](WSP_BOUNDARY_PLAN.md) · [新网格实现](wsp_boundary.py) · [有理数检查](test_wsp_boundary.py) · [复跑记录](wsp_check.json) · [网格记录](wsp_grid.json)

## 先核对主线

Hepta [新增实验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d2760e51a39fd20a5e80d8f9bf9ef291d8ec3bf4/research/wsp_continuation_20261226_29b5/official_solver)绑定了 [WSP4VLA 的求解器](https://github.com/DSBA-Lab/WSP4VLA/blob/d3696207de5e49d9a8e63f15f443beb96e433306/wsp4vla/edit.py)。逐文件核对本次主线的 11 个 Git 对象后，另取官方 edit.py。其 SHA-256 与清单相符，Git 对象为 6e5e3a4730c500676c1315a85e486408efe9817a。使用另一台设备、Python 3.12.3、Torch 2.7.1+cpu、NumPy 2.3.5、单线程和未修改的主线脚本重跑原 20 个调用。原记录为 Python 3.11.15、Torch 2.9.1+cpu。

- 恢复任务的完整决策、身份与冲突试验同主线结果相等。默认软保护的反例仍恢复 4 条同时丢掉旧的 4 条。六种目标和保护组合相对增广最小二乘的最大偏差约 1.39×10⁻¹⁵，最大平稳残差约 5.31×10⁻¹⁴。
- 两个任务分别编辑后简单平均与共同拟合的最大差约为 0.05530。次序与正交变换对照约为 2.22×10⁻¹⁶ 和 1.67×10⁻¹⁶。20 个输出张量中有 11 个字节摘要不同。实现验证用独立目标、容差和逐条决策。跨设备一致性另设整数复乘。此次没有分离库版本与硬件差别的因果作用。
- 本次复跑核心用时约 0.031 秒，进程含导入约 11.59 秒。单次 CPU 复现不用于比较训练速度。没有机器人运行、交易模型部署或新用户轨迹。

## 固定程序的 672 次新增调用

用 336 个一维和 336 个二维参数组合匹配精确有理数解。每次原版 fit 都只做软保护，单独按硬约束求一次解析对照。原版最大系数偏差 2.34×10⁻¹⁵ 以内，所有父权重检验不变。计数是网格上的组合数。

| 一维结果 | 数量 | 对旧任务的意义 |
|---|---:|---|
| 干净正确，受扰错误 | 230 | 保留旧能力但未修复 |
| 干净错误，受扰正确 | 97 | 以丢掉旧能力换取恢复 |
| 两种都打平 | 9 | 对称标签下任一固定平局规则只会对一半 |

一维没有任何严格双通过。理论打平的 9 项，浮点计算得到 2 个微正、3 个微负和 4 个正好为零的干净方向。所有格点中理论打平处的最大绝对残差约 1.78×10⁻¹⁵。应明确处理不能稳定决定的样本。

| 二维下的软保护 | 硬约束双通过 | 硬约束受扰错误 | 硬约束受扰打平 |
|---|---:|---:|---:|
| 双通过 | 91 | 41 | 4 |
| 只保留旧能力 | 0 | 148 | 0 |
| 只修复受扰 | 0 | 51 | 0 |
| 两种都打平 | 0 | 1 | 0 |

硬约束把干净投影固定在原值，旧任务的 margin 不变。软保护可缩小 margin，因而有额外 45 项在刚好分类正确的标准下达标，另有 51 项丢失旧任务。受此差别影响，不能用其中一条标准替代另一条。再把第二列改变量限制到 6，168 项存在严格可行解。其中默认硬保护岭拟合仅 89 项同时符合全部要求，73 项受扰出错，4 项打平，2 项分类正确但超过预算。因为在 e>0 时整个区间 (a/e,6] 中任一数都可行，可取中点构造可行证人。此过程用到真实干净与受扰的已知关系，不能从任意两条 Agent 轨迹自动得到配对。

## 研究对照和工程含义

[WSP4VLA](https://arxiv.org/abs/2612.41035)区分复用更新规则与搬用一次求出的参数。[Looped WSP](https://arxiv.org/abs/2612.41432)研究能被明确编码的重复算法。[WSP as Knowledge Editing](https://arxiv.org/abs/2612.36214)考察代理在小网络中执行知识编辑的机制。三者都值得尝试，不能据此取消对长期训练、旧任务、跨分布表现和端到端费用的评估。Hepta 首先可直接更新低维读出或可逆小适配器。出现相反方向冲突时优先增加能区分上下文的输入，或在可观测路由条件下隔离读出。单纯提高惩罚无法解除一维矛盾。链上验收需要新旧决策的联合证据。

## 复算

设 bench 指向上述 Hepta 固定版本的 official_solver 目录，src 指向 WSP4VLA 固定版本源码，out 为空目录。验证环境采用 CPU，与文件开头的第二套版本一致。本目录不收录第三方源码。

~~~sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B "$bench/wsp4vla_solver_qualification.py" --source-root "$src" --manifest "$bench/wsp4vla_source_manifest.json" --output "$out/check.json"
python3 -B test_wsp_boundary.py "$bench/wsp4vla_solver_result.json" "$out/check.json"
python3 -B wsp_boundary.py "$src/wsp4vla/edit.py" "$out/grid.json"
python3 -B -m unittest test_wsp_boundary
~~~

比较器打印字节摘要不同的调用名。重新运行的时间和部分浮点摘要允许变化。用网格输出中的 exact_rows 和 regimes 核对有理数部分，所有实际函数调用都逐组检查系数误差及非平局符号。
