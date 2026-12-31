# R11：固定金融场下的均值、方差与双观测局部识别

## 实际结果

唯一请求 hcsn-rate-variability-r11-20261231-v1 已执行一次，12 项冻结检查全部通过。科学执行 UUID 为 8a0b0201-0ab9-41a2-a4cb-fc9592e2377a；HeptaRuntime ROG 作业为 1a2cc6078cf-13a23-4bb6，正式终态 succeeded、exit 0。没有重跑原金融场、R8 或 R10 实验。

原件入口：

- [完整原始 RESULTS.json](run_v1/science/RESULTS.json)
- [有限显示摘要 COMPACT_RESULT.json](run_v1/COMPACT_RESULT.json)
- [原始归档身份核验 ARCHIVE_INSPECTION.json](run_v1/ARCHIVE_INSPECTION.json)
- [完整原始 ZIP](run_v1/RATE_VARIABILITY_R11_V1.zip)
- [实际资源与终态 WRAPPER_STATUS.json](run_v1/WRAPPER_STATUS.json)
- [云准入与实际执行 ROUTING_AND_EXECUTION.json](run_v1/ROUTING_AND_EXECUTION.json)

原始 RESULTS 为 179016 B，SHA256 为 3adad43f9fd0fddd808657c9c45320b4ec0b6b6ef095cc9a9d2b4cdf06f8f3fa。ZIP 为 4011107 B，SHA256 为 15750192e8026bb689d11daf117eae1371a3aff8ee8fa14195bcefe87408713a。ZIP 包含完整步残差记录、源与输入快照、成功及拒绝记录；不会用摘要替换原始误差包围。

## 冻结对象与结果解释

科学源固定于 e3dbd647dd360f94e43e20546a8a891bdef00724；实际包装器固定于 6cfe32e45411b6d7b7e9c7492ea76f368d882252。执行源清单 SHA256 为 d772fad8df7e9509a22dc7492d59057d549f84dfa3c5a38df2f21df76cae11f4。此前包装快照、AST 检查与运输失败均保留；最终源身份在科学进程前后相等。

固定 D=8/25、ε=1/10、L=16、reset 距离 a=17/20、不应期 h=1/5。金融场来自已保存并独立核验的 157 片 FIELD，其 SHA256 为 46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6。内域漂移为 b_c(x)=c+ε(g(x)−g(L))，外域为常数 c。没有在本面板重新求值 HX 或重新构建 FIELD。

沿用实际 R10 的 F64 参数字节。精确有理输入为：

- c = −1944656781398585 / 4503599627370496；
- 活动时钟 s = 1438649880965575 / 1125899906842624。

时钟只伸缩活动期，不伸缩物理不应期 h。令 m、v 分别为活动首达时间的均值、方差，则长期发放率 r=1/(h+s m)，长期计数 Fano 因子 F=s² v r²。本面板不把 F∞ 当成有限观测窗中样本 Fano 的精确值。

| 量 | 保存的 binary64 显示值 |
| --- | ---: |
| m | 1.8 |
| ∂c m | 3.9680565024300916 |
| v | 5.602621507737087 |
| ∂c v | 38.11192267573991 |
| r | 0.4 |
| F∞ | 1.4635984086878613 |
| ∂c r | −0.8112471071634855 |
| ∂s r | −0.28800000000000003 |
| ∂c F∞ | 4.019451776596638 |
| ∂s F∞ | 0.18326797465308875 |
| det D(c,s)(r,F∞) | 1.0089264973868026 |
| v/m² | 1.7292041690546567 |

表中是已保存浮点数的显示，不代替原件中的精确 Fraction 包围。为便于阅读，直接对原有理端点取向外十进制显示得到 J=m∂c v−2v∂c m ∈ [24.138423,24.138424]，v/m² ∈ [1.7292041690,1.7292041691]。两个 J 端点严格为正。由于 det D(c,s)(r,F∞)=s²r⁴J，这在固定输入处给出双参数局部逆函数定理所需的非零行列式。

单一 r 不能区分漂移与活动时钟；添加 F∞ 后可消去 s，得到 v/m²=F∞/(1−rh)²。这一结果只涉及本合同下的两个参数，不等价于所有金融坐标均可辨识。原面板只作点识别；相邻 finite_inverse 单位对同一原件做独立保存算术，使用自己的执行身份与有限邻域结果。不得把点 J 非零直接扩展成任意大盒唯一性。

## 有界数值方法与检查

四状态反向方程同时传播 R=m_x、Z=∂c m_x、W=v_x、T=∂c v_x。固定阶数多项式的真实残差完整检查至 64 次；不把 R²、RZ 的高阶残差截掉。每一步先建立全步 R/Z 误差，再传播 W/T，保存全部误差项。理想金融场与存储多项式的差异分别按一核和三核正 Green 积分外包传播；J 用四个实际有误差的矩区间相减，允许不能分离零时失败。

原 12 项检查覆盖：

- 源、资源、固定已保存参数和输入身份准入；
- 三个常漂移的四状态闭式控制及物理观测闭式控制；
- 19 个非法输入均在科学调用前拒绝；
- 人工退化 J 对照拒绝；
- 真实金融数值误差与理想矩误差门；
- R8 同输入均值/敏感度的已存身份复用；
- 点 J 严格分离；
- rate/Fano Jacobian 与消去时钟的恒等式；
- 全部调用数、源/输入前后身份、180 秒内部时限。

实际工作量为 4 次 solve、349 个步骤、13 次 query、4 次 observables；三常场各 64 步加金融场 157 步。计数为 field_transform_terms=51051、coefficient_rounds=44672、recurrence_products=1013496、residual_products=1727550。独立闭式参考为 12 次矩参考、3 次观测参考。新原始 HX 求值、field jet、随机路径、有限差分、联合求根、优化器和参数写入均为 0。

## 平台、资源与成本

先正常发现并尝试正式 Colab/Kaggle 准入。Colab 在提交前返回 COLAB_SOURCE_LIMIT_EXCEEDED；Kaggle 在提交前返回 NO_READY_ACCOUNT / HTTP 401。两者均为 0 科学 execute、0 分配。Kaggle 的 refresh 状态带 remote_effect_unknown，表示该发现调用的远程效果未确定，不能把它说成科学任务已经提交。没有声称释放未取得的云资源。

按事前授权，唯一科学执行使用 HeptaRuntime ROG CPU fallback。ROG payload 为 1908320 B，SHA256 为 91dba3ae8e02b62c0795176eba7ce7926c1a9e7dd91ae687ae4ab0374ee7554e；相对原云 payload 仅运输 provider 标签不同，科学源、输入与资源门不变。

| 成本或限制 | 实际记录 |
| --- | ---: |
| 科学计算及最终检查 | 7.418750707001891 s |
| worker 含 preflight | 7.435851068003103 s |
| wrapper 含 ZIP 归档 | 7.8711800029850565 s |
| worker 用户 CPU | 6.524345 s |
| worker 系统 CPU | 0.080991 s |
| worker 峰值 RSS | 53391360 B |
| 父进程 RLIMIT_AS | 256 MiB |
| worker RLIMIT_AS | 768 MiB |
| 两者地址空间限制总和 | 1 GiB |
| 父与 worker CPU affinity | 同一逻辑 CPU 0 |

外层 H unit 的 MemoryMax=4864 MiB 是调度硬上限，不是实际内存消耗；内层两个进程的 1 GiB 限制实际设置并读回。worker 的 CPU 限制为 200/210 s，文件大小限制为 64 MiB。父身份、创建返回、PGID/start ticks、PR_GET_PDEATHSIG=15 和唯一 gate 均有记录。实际 worker 已回收，源与输入 postflight 通过，终态日志完整。

## 独立保存原件检查与边界

冻结 inspect_saved.py 后执行一次纯标准库存储检查，UUID 为 66a8f51e-b912-4e01-b219-c7f0e7b4334a。它验证完整 ZIP、所有成员与输入/源码快照、SUMMARY 和 RESULTS 的共同执行身份、科学收据及外部终态绑定，5 项全部通过。耗时 0.04673453699797392 s，单 CPU、256 MiB，峰值 RSS 23400448 B；新科学、ODE、金融求值均为 0。它检查保存事实，不冒充独立重算四状态 ODE。

这里建立的是固定金融场、固定 reset/不应期、负尾漂移下的长期再生观测与局部双参数识别。没有运行新的联合目标编辑，没有证明所有状态依赖时钟或层间耦合情形具有同一闭式，也没有给出语义学习、全模态训练或相对 Transformer 的性能结论。
