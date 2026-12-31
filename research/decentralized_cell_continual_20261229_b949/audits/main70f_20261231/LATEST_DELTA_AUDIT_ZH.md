# 主线 70f93f43：完整增量与研究进度

审计快照：2026-12-31 00:23 America/New_York（05:23 UTC）。Hepta 固定主线为 [70f93f43c4935dae9f8cd9477c18f974f9a02642](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/70f93f43c4935dae9f8cd9477c18f974f9a02642)，基线为 50e89500d0c1b33963646dd19b5f794614865ff4。Chain 同时读到的 main 为 660e56ddb933c9a30740599d86ea932d07dc6f5e。本报告固定于这些身份，后来源码及测试另记。

## 完整性和实际审查

GitHub compare 的 105 提交结果只返回 300 文件。根审计改用完整根树、变化子树及 NDU 新组比较，取得 **475 个变更 blob、6,806,623 字节**，在本地执行环境离线前逐件核验长度及 Git blob。其余根目录及 NDU 旧组的子树身份相同。完整清单和实际身份检查回执在 FULL_DELTA_INVENTORY.json。

范围包括六份 Bellman Rust 文件、七个 HCSN 目录的 82 文件、十份 PFT 文件，以及 NDU 三个新组的 377 文件。根完整读取 PFT 方法/实现/测试、Rust history adapter、critic core/contract 和 CTMC V2 证明；独立代理审查七个 HCSN 目录的实现、数学及原件。清单不等于全仓所有历史分支逐行证明。

本次审计不重跑 Rust、模型、ODE、训练或 HIA。根 NDU 复核只读取 manifest、日志和原序列化字段；HCSN 复核还读取原归档和只读 SQLite 副本。科学原执行次数与这次原件读回分开。

## NDU：真实有限规划接口与导数

新增 solve_research_moment_history_controlled_v1 将两次决策和终端层转换成既有 stochastic finite NDU 图。每个动作/观察历史单独保留；同一 context 或 label 不使不同历史合并。菜单最多四项，图最多145节点、68动作、144结果，终端128项上限包含零质量结果。组图和完整递归求解共享工作计数、期限与取消对象。费率由求解器乘 delta 一次，输出保持 DENY_ALL。

**原 crate 测试130/130通过、0 skipped，含七项新增测试。** 根核对130条PASS、Summary、原日志摘要及六份源码；随后原 scoped just fix --locked 成功且源码未变。本轮没有重新测试。信息价值 -1/8、盲选 -9/32 和半时间步 -7/12 属于解析夹具，不是自然任务收益。该接口尚未认证自然观察、驱动 encoder/decoder、结算物理费用或启用真实策略。

Trainable42 原始执行为 **32候选调用：10返回、22预期拒绝；另10独立参考调用**。根直接比对60聚合有理字段、19分支的76字段，以及质量/概率多项式的常数和一阶系数，全部一致，没有重算参考。正质量分支已包含显式 critic 方向 q·r 和 2v·q·r，零质量支撑出生另行处理。P02 的均值方向1/2、二阶矩方向-2、方差方向0验证有限公式，不提供自然训练质量证据。

三组 publication manifest 的84、24、272项身份相符。critic 的134科学原文件、97/31封存条目、133终态条目均核对；211科学/运输原成员已公开保留。**14份旧审计过程附件仍为ACCESS_GAP**。12,205次候选Work与10,970个参考算术步骤属于不同计数合同；真实费用、物理校准、验证Fraction原语成本仍未知。详见 NDU_ROOT_READBACK_REVIEW.json 与主线原目录。

## CTMC：组合语义与完整策略误差

V2区分“随机路由后只实现一个分支”和“同一随机情景中真实实现aᵀX”。固定分支条件律及仿射费率下，前者的NDU均值减风险目标对路由概率凸，因此存在单一顶点最优；后者的协方差风险给出另一个凹优化，可有内部解。独立分类精度不能任意相加后套用后一种语义。

有限可观察CTMC的比较、反馈取得和收缩保留rho>lambda、beta·M<=1、共同不变盒[-M,0]、退出率及费用条件。2e+epsilon_plan策略界同时要求最优递推和实际完整策略的统一误差，并固定网格内保持控制的执行方式。自然条件律、观察时钟、费用和全数值误差没有自动识别。

固定count精度不能使delta无限细分后自动收敛；稀有跳转被舍为零的反例保留。这一组是数学/源码审阅，没有新增实际CTMC科学运行。

## PFT：直接解的对象与信息边界

十份文件形成三个有限问题，源代码和测试均已读。

1. **QR摘要运输**保留压缩右端和正交残差。若原观察上H_new=H_old T，重新压缩RT并补入丢失残差可保留整个二次目标，分片合并与运输在目标层面交换。H T+U Vᵀ需要原联合[H,U]信息，旧摘要通常缺少HᵀU、UᵀU、UᵀD。非线性下秩一权重更新可产生满秩特征漂移。外供漂移上界和普通NumPy诊断不是总体或区间包含保证。
2. **单query硬目标**在固定W、h、目标、margin和保护空间下有logit活跃集投影与最小范数权重解。保护空间占满可编辑方向时可能不可行，接近保护空间时修改成本可发散。实现检查实际F64存储变化的范数及保护误差，不用理想delta替代实际更新。未知输入和其他存储格式仍需验证。
3. **多query completion**要求固定未绑权重的backbone、tokenizer/cache和真实目标前缀特征。所有目标token与终止条件的正margin才能通过归纳连接到确定性greedy结果。实现先选各query的logit displacement，再做联合插值；最小范数仅针对这些已选displacement，**不是全部margin-feasible解的全局最优**。满行秩是该构造的门，拒绝不等于所有margin问题不可行。三token toy不能计成实际LLM生成验证。

源中声明12个transport、12个margin、7个completion顶层测试，含120小QP及40个equality oracle。**本轮没有执行这些测试，也没有在这475文件增量中取得对应新执行回执**，因此这里只登记源码覆盖。固定特征局部解、编辑可行性和摘要充分性，不等于自然表示学习或任意权重的识别。

## HCSN：新增实际能力和未完成面板

完整独审见 [七目录原件审计](../main70f_hcsn_20261230/INDEPENDENT_HCSN_AUDIT_ZH.md)，包括全部源身份、失败历史和只读对账回执。

| 方向 | 原实际证据 | 保留的范围 |
| --- | --- | --- |
| Clock owner | 单SQLite、152检查、116 core返回；三恢复路径完整state及25条receipt一致 | Python单库事务，不是Rust bundle/state两owner联合采用 |
| 可辨识性 | 理想完整解析观察族条件证明、13项有限核验 | 不是少量自然轨迹对通用神经权重的识别 |
| 有限窗口逆界 | 九个半径全部保留；最大通过缩放半径1e-10 | 盒极小；尚无实际含噪系统的可靠反演证据 |
| HIA Gaussian | 两个真实ELF，每函数59 service case和8,138数值调用 | 同ELF的baseline/candidate；artifact_bytes为unchanged、改进0 |
| 连续伴随 | 4 adjoint+4 variational+92 forward，共100次调用 | 短程反向模式导数；原主面板adjoint较慢，没有长程结果 |
| 完整周期轨道 | 仅预注册协议 | 没有新shooting或完整耦合周期轨道结果 |
| task_edit | 5机械检查、58 core calls、注册面板seed=0 | 已有train/calibration/heldout协议，尚无留出收益 |

Clock原53成员归档与三份只读SQLite对账相符；它没有调用生产Rust两个owner、Memory或外部CURRENT。HIA证明了限定primitive实际执行，exp/log/sqrt、边界、ODE、state及读出仍有宿主路径。伴随属于反向模式/广义BP，不能作为无梯度训练的证据。

独审发现task_edit两类公共输入缺口：F64转F32后未复验finite；部分helper在complex前验之前已转float64。原注册生成器使用有限实数，不能据此宣称原58次机械调用已错。最小修复正在独立分支准备，原结果保留。

## 与原目标的距离

可持续推进的路线仍是：授权可见agent/MCP行为和结果进入有身份的原观察；共同坐标与固定目标下的Cell提出更新；实际存储权重、新任务结果和全成本决定是否采用；来源撤回、失败成本、当前选择与持久恢复分别闭合。重复样本、错误教师、漂移、选择偏差和验证成本不会因用户或Cell增加自动消失。

本会话已补充共同收缩/不变域下的联合编辑射线精确步长，以及固定二次surrogate下任意发布顺序边际非减的充要条件。生产端还要完成bundle日志、Cell state adoption、联合CURRENT、原observation冷重载和下一请求的完整连接。

自然文本旧对照仍未显示affine直接编辑全面胜过BP。ROG二次扩展实际在2941的train-cache身份门停止：100次前向、0次fit；新旧hidden数组未留存，不能从摘要推出误差或历史原因。数学子问题、机械用例和native primitive数量均不能累加成基础模型泛化证据。本文没有将未执行面板、附件缺口、编译失败或条件定理标为所有blocker已闭合。
