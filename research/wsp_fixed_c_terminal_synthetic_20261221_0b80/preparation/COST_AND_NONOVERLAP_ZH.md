# 成本、接口与原 UNKNOWN 事件的严格边界

## 已完成的准备

只读取两个已存完整归档的 BUNDLE_MANIFEST、EVALUATION_INPUT_MANIFEST，以及既有 305 case 轴元数据。完整归档 SHA 也重新核对。没有解码任何 world、动作向量或 PMF，没有调用固定路径遍历器、LP 或模型。

这次 metadata 准备 CPU 为 0.311090439 秒、wall 为 0.31374436798796523 秒。新接口含 305 case、既有 134211 个状态的元数据，candidate 引用 2440 个逻辑成员，evaluation 引用 2745 个逻辑成员。不是一次实际支持规模测量。

两个完整来源：

- fixed241：60,317,117 B，SHA 6187668bfe2542863ececf386aaa4d7326e8300d863e0a71af0cabb593335466。
- confirmation64：21,623,124 B，SHA 360598408e5a1cdff01e97eb2cb732018da15f0035178656a32ed8c1a3a77382。

对应 Library ID、所有原成员/object/字节数/SHA 都在 DATA_INTERFACE_PLAN.json。它只含 metadata，尚未把这些成员解码为新实验输入。

## 允许构造与评价读取

candidate 只读 ALLOWED_WORLD、C_RAW_OWN_GRAPH、joint_C/e6/r3 动作，以及三者的 learned-law COMPLETE_PMF。预算只由两个 nominal 基线 PMF 产生，不能由 independent 数值产生。

evaluation 需要原含两 law 的世界、原 C graph identity/Bellman witness 和两 law 的 E6/R3/C PMF。它只能在全部 305 个 candidate 结果封存后运行。构造进程应只挂载新白名单包，不能直接挂载整个旧归档；目前只完成了接口/算法源码，尚未生成这种运行封套或派发 cloud job。

## 新科学计算的范围与数量上界

每个世界只沿固定 C 路径做前向到达量，不调用 Bellman 最大化。源码给至多 121 个固定路径前缀、27 个终点、81 个 eta，均含零概率形式分支。

建议的严谨执行包括：一个主 own-law 前向收集器；评价时用另一个显式历史枚举器重核 own 和 independent 两 law。最多 915 次固定策略前向计算、110715 个前缀访问。它们是新的数值工作，不能因 0 Actor/0 maxDP 就称为零计算。

最大 305×81=24705 个单约束 box LP。每个 eta 至多 27 项，系数构造与精确原始/对偶核验是 O(T)，排序是 O(T log T)，所有结果保留 Fraction 上限。原始 LP 源码只对最终选中的策略构造一次完整 PMF，不为每个 eta 重复排序尾部分布；逐 eta 风险可行性由直接 hinge 资源和对偶等式核验。

每个构造 case 至多新增一次完整选中策略 PMF。评价还需原 C 和新策略的两 law PMF，与缓存比较。每个被实际读入的缓存 PMF 的身份/算术核验、source/hash I/O、压缩、核验和归档均应分别计时计数。旧 C 建图和 maxDP 是既有依赖成本，不能伪装成零发现成本或与本轮新 CPU 重复记账。

## 拟议资源封套，不是已执行预算

RESOURCE_PLAN_METADATA.json 暂按连续 16 case 一批，共 20 个构造批和 20 个评价批。分批由固定 case 轴与文件大小决定，不由收益或尾风险决定。每阶段全部 case 必须保留。

按原对象大小、ZIP_STORED 成员开销与 128 KiB manifest 预留，上界最大的 candidate 输入包为 358285 B，evaluation 输入包为 471791 B，均小于 Colab 单私有输入文件 4 MiB 限制。这些仅为 metadata 算术上界；尚未生成实际包，更没有读取数值后缩小样本。

拟沿正式 Colab 私有 CPU 合同：每批 CPU soft/hard 为 45/46 秒，child wall 60 秒，地址空间 1 GiB，1 CPU、nice=15，单文件 4 MiB，输出 3.5 MiB；源/协议/私有包总输入也必须满足 16 文件、8 MiB 限制。评价还将加入本批已封存 candidate 输出，须重新核完整输入上限。

40 个科学 child 的名义累计 soft CPU 上限为 1800 秒、hard CPU 上限 1840 秒、顺序 child wall 上界 2400 秒、总输出帽 146800640 B。它们不是预计耗时、不是已消费费用，也不包括 provider/router/control 等待；后者应另记。实际批次大小和封套仍待 root 源码/协议审阅，不能据此自行创建运行实例。

资源耗尽保留已完成 eta 的可行下界和未完成状态；不把 partial 当 infeasible/optimal，不删失败 case，不为达标提升预算后沿用同一事件身份。

新增固定 STOP、own 零概率默认和两 law 接口尚未做本方法 synthetic 资格。root 旧终点 16-case 通过以及全 DAG 16+6-case 通过提供数学/工程依据，但不是本批新源已执行的替代记录。真正科学执行前需独立 synthetic 资格和最终 controller/read-boundary 审查；当前仅提交源审阅包。

## 为什么不是重试旧 preflight

原请求为 wsp0b80-risk-support-preflight-305-tomas-v1，job 952a45d1-418c-466a-a8ae-fbf79072039e，唯一 execute 后为 UNKNOWN。其目标是全合法动作费用支持/eta 规模预检；原科学 wrapper 未达，原状态不作手工终结。

本方案目标是一个固定 C 收集/停止策略上的条件终点风险配置；输入需要额外的 joint_C 动作和同 epoch PMF，输出是保留概率、有限 eta 最优值和单约束 LP 原始/对偶核验。它不计算所有动作下的费用支持，不完成旧预检，也不把这个受限族的最优值冒称全 DAG 最优。

本准备过程没有调用旧请求的 execute、inspect、collect、cancel、release，没有切换账户补跑旧请求，没有改 registry、ledger、安装源或控制合同。将来若执行新研究事件，必须另有明确的新身份、资源所有权、源/输入 freeze 和 root 授权；当前没有选定账户、分配 runtime 或任何云派发。

## 接纳与实际价格

研究门只在原任务价格和新增控制边际价格为零时解释。每个原 C 提交终点最多新增一次控制调用，另计一次可能的分数 Bernoulli；原 C 的收集次数和停止时刻保持。

按实际到达率给均值 break-even；若新增价格不为零，需把价格加到相应终点的每个支付原子，不能只从风险中扣一个平均费用。库/规划/模型成本、真实外部价格和实际 NDU driver 没有在本方案中变成已知。

任何 root 级研究门通过，也不等于此前的 all-state 门、生产 NDU、Pocket4 活跃模型更新或模型权重质量对照已闭合。
