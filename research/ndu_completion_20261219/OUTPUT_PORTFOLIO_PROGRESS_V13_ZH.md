# NDU输出组合进度V13

用户日期：2026-12-22（America/New_York）。本件接续V12。研究分支 research/ndu-completion-control-20261219-ec2b，PR #8660 open／未合并。主干直接ref仍为c85ff8b89a7111f5deb37e0c42434ab78dac2026；Final Native V3 ca4bf923d0be4ce3679f4a067134b1d0a81513c3保持保护。

## 一、两个实际任务已经完成

mixed96端点H 1a2a8170478-d253-1c559及真实子进程均exit0，完整、持久、已确认终态，stdout837B／stderr0B／双EOF。16次候选尝试，13次均值pixel门拒绝，3次实际通过原五门；选中7103/k4、8207/k5、9301/k4。候选包含两个参数块共96维，不能作历史同候选速度比较。

| seed | 根CE增益（显示近似） | CE严格负输入/512 | quality下降 | pixel上升 | MAC上升 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 7103 | 2.2882004604705461e-10 | 395 | 371 | 246 | 80 |
| 8207 | 9.024915278874094e-11 | 440 | 413 | 268 | 42 |
| 9301 | 1.9645638072418098e-10 | 400 | 386 | 273 | 79 |

判定以原160-bit外向区间为准。增益量级很小，逐输入退化仍普遍；不外推为泛化、逐点改善或全局最优。实际新forward MAC 6,290,280,448，注册调用9,888，新reverse API 0；上游9,216次reverse另列。复用6,656基线输入，另1,536个实际源基线。新exp43,008、CE/log6,150。1,620.800427612s是collector至最终文件窗口，不是纯训练时间。

完整输出730件／1,782,439,182B，父端全件身份及结果归并完成；Root全文核对并上传14件核心，尚未逐件上传全1.78GB，原件继续保留。[实际结果与全清单](e96_reference_projection_20261222/endpoint_actual_v1/README_ZH.md)，提交dae163e02bf9480905435b6854c24aee3eeb2eb3。

旧64候选的新保存NPZ诊断H 1a2a82eb6d0-d253-1c94a实际exit0，完整持久终态、stdout499B／stderr0B／双EOF；全部新nominal值、负项与原SUMMARY精确相同。固定集合Pε=(511/512)uniform+(1/512)simplex、η=5；不是TV球、未见域或任意逐时刻对手。

| seed/k | nominal根CE增益（约） | CE负输入 | 鲁棒root下界（约） | quality | pixel | MAC |
| --- | ---: | ---: | ---: | --- | --- | --- |
| 7103/4 | 2.1653257280027536e-10 | 396/512 | 1.461585795304294e-10 | 通过 | 失败 | 失败 |
| 8207/5 | 8.89202610786027e-11 | 440/512 | 5.6051634035058864e-11 | 通过 | 失败 | 失败 |
| 9301/4 | 1.8913771118417927e-10 | 402/512 | 1.2689905769373313e-10 | 通过 | 失败 | 失败 |

pixel最坏索引均153／ID1516，MAC均472／ID164；精确支持值为正，给出真实违反顶点，all_four全false。坏方向d的支持值为(511Σd+512max d)/262144。moment包络的最大顶点比值r_U给统一下界(1-r_U)/5，不增log。独立BigInt核对全部1536比值、9个512维向量及保存区间恒等式，全部相等。首次触及算术cap的失败和等价优化后的实际结果均保留。

新CE实际exp43,008、CE/log6,150、interval primitive15,786,147、robust Fraction返回12,345；模型／AD／LP均0。全部18原件10,750,391B已由Root全文核SHA并按原字节发布，含重组工具。新行没有恢复旧TRACE，旧history门未释放，新Armijo／五门仍null。[完整原件](staged_saved_npz_diagnostic_20261222/new_ce_actual_v1/README_ZH.md)与[独立核对](staged_saved_npz_diagnostic_20261222/new_ce_actual_v1/independent/REVIEW_ZH.md)，最终提交c6a1c829bebc96d4bc698589726ecfcf86e88c2d。

## 二、方法修复正在落实

每项硬门必须覆盖全部512顶点，共1536行，另512条entropic root改善行，保留uniform root主目标。基线全部delta为零，全部顶点一阶活跃；只约束旧153/472两个最坏输入没有依据。[推导与精确行构造器](fixed_contamination_direction_20261222/source_v1/DIRECTION_REPAIR_ZH.md)已发布dc410a5049324b88a81560c16e1bb227b8ca867d，尚未执行LP或证明非零可行方向。

旧E96已保存每seed gradients(512,3,96)、moments(512,3)、hidden(512,10,32)，三项为moment／quality／pixel。原锚定MAC逐输入导数可由保存因子分组补齐，新增forward／AD可为0；必须精确核均值回到原aggregate。该代数源码正在准备。[覆盖证据](e96_reference_projection_20261222/derivative_coverage_v1/COVERAGE_ZH.md)提交d29729a1be7278f1f9a1fdb4e9d97c744f0a35b9。

新96鲁棒诊断的18件源已交付等待审查，计划直接读取48份TRACE和48份CE_TRACE的真实差值／moment，0新增NPZ、模型、AD、LP、exp/log。当前尚未执行，不能沿用旧64结果；实际F64候选、paired误差、完整分离、真实门仍需各自通过。

## 三、HIA与四模态实际接缝

HIA96字事务已完成21角色119864B模型副本、192次word Native加2次准入及完整恢复，564原件归档已推；模型forward为0。最新Runtime固定4e0225bf4d426743ee800189d326e4d68fed0a59已有finite_binary64整数Core算术，可以复用；公开supplied-ELF SafeCore仍未覆盖其循环、移位、多函数与数组，原lowering_refinement未闭合。165810资格案例常量未当作实际PASS。[最新能力](hia_f64_forward_20261222/latest_capability_v1/REVIEW_ZH.md)。

正在准备真实encoder.0的128→32仿射层：4096乘、4096累加、32bias加；固定真实模型和输入，保留原helpers、中间非有限拒绝和完整输出发布。尚无新Native结果，不宣称BLAS位级等价或完整机器精化。

主干共享encoder／联合律、研究completion owner、Final Native V3 JointPortfolioHost的decide/confirm均存在，三者不是已部署同一树，owner不派decoder或认证媒体。视频时序及容器完成链仍缺。Dream编码提取补丁45行增删已发布但未应用，原generate保持no_grad及sampler；初态tensor还须绑定原输入、对齐、canvas／step、completion、预算和版本。[四模态审计及补丁](omni_joint_interface_20261222/source_v1/AUDIT_ZH.md)，提交01a09f677883cdefce498b784b6783b9f2fa2926。ba1f失败、USPS已暴露开发域拒绝继续保留。

## 四、尚未闭合的原目标

新96全部鲁棒门；逐输入MAC及完整矩阵的实际身份／费用门；非零方向与真实端点改善；一般递归NDU和共享参数的全局最优条件；HIA真实数值前向与适用机器精化；同一checkpoint／codec／owner的自然四模态真实请求；预声明未用域与完整总费用对照；mixed96全1.78GB轨迹的完整异地保存。上述任务不因本轮exit0而自动完成。

Colab原操作5e92790d-ceae-4cf4-b47e-47f96a344d76仍UNKNOWN，Kaggle原授权状态未闭合，不改key、换账户或取消重放。当前保存值代数使用已授权ROG，未动pocket4训练或x230。没有创建小时续研自动化，也不把实验墙钟当作持续研究时长。继续按源码、审阅、冻结、实际执行和负项反馈推进。
