# Coupled selected OCE：九次固定训练协议候选

本协议与 `train_coupled.py` / `coupled_training_step.py` 仅 SOURCE ONLY。没有导入科学模块、读取训练数组、运行资格或训练。来源冻结、固定环境、唯一外层实际执行及原件保存均待 root 审阅、发布回读和另行授权；不因未看到收益而增加更新或更换臂。

## 1. 不变的目标与比较

固定原 512 个训练输入及原 generator/actor 初始化，critic 结构与初始化方法、gamma=5、18k 部署预算和原完整回报/费用均不变。encoder、token 生成、confidence→actor 以及连续载荷的模型部分梯度保留；critic 是独立参数块。
三个 arm 为 `iid_loo`（原 multinomial、K=4、原 IID LOO），`iid_zero`（Q=2^52 midpoint quantile、K=4、零额外 score baseline），`lhs_zero`（同格点随机 LHS、K=4、零额外 score baseline）。LHS 不使用 IID LOO；全部仍复用原 OCE 模型/critic 分离语义。
主比较固定 `lhs_zero − iid_zero`；另外完整报告两者相对 `iid_loo` 的差。有限格点和 CDF 舍入缺陷不被修正，不宣称对原 softmax law 精确无偏或逐字等价。没有加入 IS、改变目标、调整风险厌恶参数或引入新的 preference 学习。
每输入的四条训练路径是同一单请求目标的 Monte Carlo 估计；不是部署时执行四个候选后 best-of-four 的新目标。训练端共享一次确定性 draft，部署每条路径费用仍包含该路径的 draft。

## 2. 固定预算和配对

固定 seeds 7103/8207/9301，3 arms × 3 seeds × 600 更新，共 9 fits / 5400 更新 / 691200 条完成训练路径。batch=32，draw=4，使用 `np.random.default_rng(seed).integers(0,512,(600,32),dtype=int64)`；同 seed 三臂共享整个保存的批次表。
复用原 `initialization`：模型由原数组恢复，独立 critic 用该 seed 初始化，sampling Generator=seed+10000；Adam 参数组 lr 分别 θ=1e−4、actor=3e−4、critic=1e−3，foreach=False/fused=False，全部 F64 CPU，单 Torch 线程、确定性算法。
三个 seed 的运行次序轮换为 `(iid_loo,iid_zero,lhs_zero)`、`(iid_zero,lhs_zero,iid_loo)`、`(lhs_zero,iid_loo,iid_zero)`。同 seed 初始参数、固定坐标、优化器契约、批次表及 RNG 摘要实际比较；不要求不同 arm 的采样路径或结束 RNG 相同。
固定第 300 步和第 600 步保存完整参数/Adam/sampling/batch checkpoint；只将第 600 步作为结果。初始 Adam 状态确为空，单独初始快照诚实保存空状态契约，不虚构零时钟的已创建 moments。没有按端点评分早停或选 checkpoint。

## 3. 前置门与失败

首先必须取得唯一资格的真实外层退出 0、完整原件及 root 的独立训练授权。训练程序本身核资格内部 RESULT、全部保存 manifest、原 38 + 新 7 通过及资格 source/input 首末身份；资格集合必须逐字包含在训练冻结集合中，三输入必须全部存在。新增训练脚本/文稿另经审阅和冻结，记录两个不同 freeze 及新增文件，不能因此改动已取得资格的公共模型代码。这不冒充程序已经观察外部 H 终态；真实上游退出由已记录授权请求绑定。
每次更新仅调用 selected-only batch，临时模型视图的完整树方法立即失败。未访问的参数梯度显式补零，22 个模型/critic Adam 时钟统一推进且每步核对，记录全部 unused 名称；不把 `grad=None` 当作跳过 optimizer。
首个异常不自动补跑。更新内失败保存首次参数、已存在 moments/梯度、RNG 首末、批次及可取得的 batch/PathFailure 张量；如果 batch 尚未返回，不虚构其完整路径或 Work。完整 traceback 和已经写出的日志保留。初始化/诊断/文件系统故障由外层失败记录覆盖，不声称每一种失败都有 FIRST_FAILURE.npz。
第 600 步 checkpoint 在最终诊断之前保存，避免诊断失败丢失已完成的参数状态。任何失败或来源变化都不能将整 run 标为完成；真实 tool/child 退出与内部完成字段分别保留。

## 4. 计算与记录

每步记录 model/critic loss、采样回报、全部路线数、各参数梯度 max/unused/Adam clocks、actual generator+actor forward MAC、critic forward MAC、每路径部署费用、RNG/leaf hash。
独立计时包括 uniform 表生成、categorical choice、其余 forward（含 feature/账本/目标等，非纯神经算子）、backward、梯度检查、optimizer、参数状态检查、draw 序列化、journal 和 checkpoint。嵌套时间不重复求和；完整 loop wall/CPU 包含未被分项覆盖的索引、哈希、时间记录与文件关闭开销。
每步保存 gzip 的真实 batch indices、leaf/route/费用、reward 与原 logp 的 F64 hex、完整 RNG before/after；两个 quantile arm 另保存全部 cell。日志费用进入实际 loop，不以相同步数推断相同计算量或速度。
所有 18 次初末诊断复用原完整树 evaluate，覆盖同一 512 个训练输入的 stochastic/greedy CE0/CE5、stochastic quality 和 critic gap。诊断通过实际函数返回观察计数，单独记录 wall/CPU/forward MAC；它们不参与 selected 更新，也不是新 holdout。
当前固定架构诊断每输入每模式 646432 generator+actor MAC；18 次总计 11915034624 此类 MAC，另 38043648 critic MAC。记录实际值并拒绝计数变化。训练 generator+actor MAC 上界为 7017062400，critic 为 713318400；实际前者由被选择路径决定，不用上界冒充实测。
反向 MAC 未核算，字段为 null；只保留真实 backward 时间。三对 shared-host 耗时不能支持大模型普适加速结论，其他作者和系统负载无法由本实验完全控制。

## 5. 完整交付与解释

每 fit 保留 INITIAL_STATE、初末诊断、updates/attempts/timings/draws 日志、step300/600、导出的 generator/actor/critic、最终 global Torch RNG、全参数初末变化、RESULT 和逐成员 MANIFEST。根结果保留 9 fits、9 个逐 seed 三臂比较、所有负差及完整输入身份。
主指标固定最终 stochastic CE5；同时完整报告其他 CE、quality、critic gap 和逐 seed 差，不能由一个有利指标覆盖不利结果。只有 3 个训练 seed，不作未预注册的显著性/泛化声明。
本轮没有重新估计全坐标梯度协方差，`empirical_variance_measured=False`。训练终点改善不证明梯度降方差，理论同边际也不保证 LHS 对完整交互目标降方差；既有 parity 负例保留。

