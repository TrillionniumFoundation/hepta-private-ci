# 固定主干增量：状态预算、保存 Bellman 权重与 NDU 接口

本次 H hosts/config 均返回 tunnel_client_not_seen，转入限定只读研究。actual main 固定 4a5867e73cb34d5ce532768e6c295c4739046b57，基线 ce800679007691fe0e30fcc3a5c36d68200af090。PR base 93bbb130433dc0a2579e82bfa99a7682cee342ec 实际落后基线805提交，不能当当前main。

ce800→4a586 ahead59，API恰返回300文件，不能据 too_large=null 声称完整。因此另核两个固定版本的目录身份：tools/hcsn 194→197直接条目，README及binary_stopping_field变化并新增三个模块；原binary九项身份保持，只增finite_observation.py和资格脚本；tools/parameter_field全部26项SHA不变；research/hcsn七项中README、CONSOLIDATION、DELIVERY变化。NDU/Cell研究按明确路径定向读取，未声称全仓逐行审完。

本包保存25份main/base原文，新增模型/Core/native、filter/reference、种子replay、bootstrap、拟合及provider science均为0。保存全文不等于独立重做全部证明；下文资格数字是原主干记录。

## 1. 状态：后验相同不等于有限未来相同

[finite_observation.py](sources/head/tools/hcsn/binary_stopping_field_20261231/finite_observation.py)保存(k,h)，分别为净符号数与剩余有效观察数。三角形含(H+1)(H+2)/2行及提前停止行的反事实后继。代码核V=S-cT、0≤T≤h；h=0时观察Q=null且mask=false。

解析推论：b=1/2、p=3/4、c=1/64时，h=0的V=1/2，h=1的V=47/64。若encoder把二者映成同一个z且价值头只读z，任意确定性权重编辑都输出同值，最大绝对误差至少15/128。这个条件性下界没有证明实际checkpoint已发生别名；另输入h或mask时前提不成立。应先核信息是否保留，再选读出或状态布局修改。

重基严格继承旧posterior及h，核完整条件未来的Q/mask/V/T/S、动作和后继；不能补回H。H=3经正负两观察虽回同posterior，仍只剩h=1。过去费用和原deadline留在owner。原资格53头/536行、6328检查通过；H=3仍为413/512，属于同预算一致性。枚举oracle限H≤3，H=6用scalar对照与归纳；保存/重读同进程。模型为静态隐态、IID观察，不包括hazard或未知参数。

来源：[理论](sources/head/research/hcsn_binary_stopping_field_20261231/FINITE_OBSERVATION_THEORY_ZH.md)、[原结果](sources/head/research/hcsn_binary_stopping_field_20261231/FINITE_OBSERVATION_RESULTS_ZH.md)。

## 2. 保存权重：构造、准入、执行的成本不同

新[32-bit field](sources/head/tools/hcsn/arbitrary_prior_stopping_20261231/field.py)在compile求策略，LoadedHead只重建轨道、核保存V/Q与边界、比较canonical内容，不调用solve/evaluate_policy；forward读取已验权重。admission仍有精确算术成本。

| profile | 格式及内部态上限 | loader |
| --- | --- | --- |
| 原64-bit binary | 有理整数对，64态 | 重构并重求解后比较 |
| 新32-bit stored-Bellman | 有理字符串，31态 | 重建轨道、核保存Bellman |
| finite terminal utility | 独立schema/runtime，1–16终止动作 | 自己的效用包络与Bellman资格 |

32-bit全停止初始化、严格继续改进，继续集合单调，至多N+1次策略求值；O(N²)指有理API数，不是位复杂度或墙钟保证。边界行的观察Q仍可能依赖内部值，不能一律以1-c替代。

这支持typed权重候选与独立验收：绑定模型律、目标、状态编码、数值profile、source，编辑后查完整Bellman与约束。它不是GPT任意读懂大矩阵的已测能力，也不是编辑优于训练的证据。stop_h0/stop_h1与交易Call/Put的行权/费用/收益需要另证映射。

来源：[profile对照](sources/head/research/cell_system_review_20261231/HCSN_STOPPING_PROFILE_RECONCILIATION_ZH.md)、[理论](sources/head/research/hcsn_arbitrary_prior_stopping_20261231/THEORY_ZH.md)。

## 3. 高hazard：下一观察与当前隐态不能替代

[PRED审查](sources/head/research/cell_system_review_20261231/PRED_CALIBRATION_GAP_REVIEW_ZH.md)确认原regime已有forecast与当前隐态两种读出，改名不会增加能力。设hypothesis权重w、条件隐态均值μ、γ=(2p-1)(1-2λ)、重抽样概率ρ，则cursor>0时：

2a_next-1 = [(1-ρ)E_wγ + ρE_πγ]E_wμ + (1-ρ)Cov_w(γ,μ)。

观察预测NLL与当前隐态分类/校准是不同目标。非零协方差可以正确，强制归零不是修复原则；首条观察要按源码单列。原bank参数错设可疑，但Dense64及renewal既有阴性结果已说明加密网格/加时钟不能自动关闭全部门。

[新增old-panel诊断](sources/head/research/cell_system_review_20261231/pred_old_panel_diagnostic/README_ZH.md)只涉及原2560行中的两个Markov族512行，不是本任务1536行fresh panel。它计划保存逐步joint、forecast、latent readout及已知律oracle。R1已派发，断连后process unknown、原件未恢复，状态为launched-unobserved；调用数、完成行数和终态未知，不能当0执行、完整失败或成功，也不能自动重放。

可复用的是诊断问题，不是不存在的实测答案。已知律oracle获得actor没有的生成参数，只能诊断；新机制候选仍须独立冻结、保持全部原门。有限IID停止头的成功不覆盖高hazard阴性结果。

## 4. 原生桥与真实Reset/owner

新[bridge.py](sources/head/tools/hcsn/finite_observation_native_bridge_20261231/bridge.py)限h≤3、精确Q16 emission、hazard=0、discount=1、单位分类奖励、不剪枝。它绑定完整头/行，构造原整数ABI并核保留树的质量、Q、动作、后继；分母含Qw*S_h*M总质量。buffer自洽不证明实际native执行或当前owner。

原R0/R1是主机合成buffer检查；R1日志丢失后仅保留工具观察层级。没有新增native/compiler/CoreVM/provider资格。本任务native10原字匹配也只是文件身份，不替代实际ABI或shadow资格。

[owner/clock审查](sources/head/research/cell_system_review_20261231/FINITE_OBSERVATION_OWNER_BUDGET_CLOCK_REVIEW_ZH.md)区分有效观察h、真实尝试A、认证费用C、未决R/P、绝对deadline D。付费失败可无符号；未知不能退款或换ID重做。原AuthBus/Control/Cell已有预算恢复，尚缺有限头与“原尝试—有效符号—原状态”的持久化接受关系。

重基与First-Passage/Reset的共同要求是保持物理年龄/预算/时钟，坐标归零不能变成过程重新开始。有限头没有模拟首达、refractory或真实市场跳变。WSP应附着原owner保存候选、输入前驱、实际修改、验证与回滚，不新建可清空未决义务的第二个活writer。

## 5. NDU V6：新交付与开放连接

[V6控制架构](sources/head/research/ndu_portfolio_continuation_20261229/CONTROL_ARCHITECTURE_V2_ZH.md)相对ce800新增82行、删除4行，已把TV24和普通测试更新为实际发布，不能沿用旧pending描述。

- TV24原记录：24候选调用、10正常/14拒绝、10独立参考；189成员ZIP为578295B。所读CHILD_EXIT及TERMINAL_GATE记录入口返回、passed、子树静止。本次没有重验完整ZIP；通过域是固定有限律CDF，不是耦合非线性NDU或自然质量。
- two-moment与TV104→P256各原8/8测试通过。51/21个API位置、4/266次原语是源码计划，不冒新增动态计量。
- 仿射CTMC生成元/费用的连续反馈可在资源多面体顶点最优；固定整槽exp(dQ^a)不通常仿射，不能删除整槽内部动作。最终组合a^T X又是另一种风险结构。
- 有号gap必须保留U0-L内层误差；同点、同完整P0的value/gradient和合法目录是前提，不能把旧证书转给新权重。
- 原四模态执行器已有不同目标的实际组；新objective只读选择接口仍是source-reviewed，6项synthetic测试及capture未执行。它给conditional_frozen_family_gap，global_policy_gap仍None。
- Gap22、Natural46没有已完成科学资格；自然校准、共同语义输入、新目标真实闭环仍开放，不能接管已有cloud assignment补owner。

若H36目标只依赖进度/费用/未完成罚值而不依赖decoder内容，对内容参数的导数为零；直接编辑同样无法从此目标辨别语义改善。需先定义内容质量叶值与联合模型。V6的受限线性残差头凹子问题，不构成完整encoder/HCSN/decoder及策略共同训练的全局保证。

来源：[TV24](sources/head/research/ndu_portfolio_continuation_20261229/tv24_actual_v1/README_ZH.md)、[原终态](sources/head/research/ndu_portfolio_continuation_20261229/tv24_actual_v1/originals/actual/TERMINAL_GATE.json)、[普通测试](sources/head/research/ndu_portfolio_continuation_20261229/ordinary_two_moment_tv104_actual_v1/README_ZH.md)、[gap源审](sources/head/research/cell_system_review_20261231/NDU_V5_GAP_SOURCE_REVIEW_ZH.md)。

## 6. 当前工作线

可复用的是完整状态、保存Bellman语义、同目标gap和原owner事务。尚需实际checkpoint状态充分性、金融Call/Put映射、未暴露保持质量、真实有限精度消费及恢复证据。H失败没有提供新的Pocket内存/训练状态或Colab/Kaggle所有权；本次未降8GiB/PSI守卫、未改profile、未传Laya base、未派170-forward。原v5 strict失败与独立保存数值资格保持各自证据层级。

