# ACT40 后续：真实资源守卫定位与可识别的价值目标

本稿接续独立静态审计 `act40_source_closure_static_v1`，不修改其原件或原 ACT40 捕获提案。新增工作只有普通只读定位、完整源码审查和下面的数学/接口设计；没有运行守卫、取得 lease、调用 `--check-only`、捕获激活、加载模型、训练或变更服务。

## 一、资源守卫实际在什么位置

对两个已知 user unit 的只读状态观察均返回 active/running。随后读取对应 unit 文件：

- `heptatrader-laya-trainer.service`，1,445 字节，SHA `616f9fc8cdf8571b411ab8aa4a2f7a778a41de795ad86b3354661099a1edcdfb`。
- `heptatrader-laya-evaluator.service`，1,445 字节，SHA `7da4dc9978899952955f70314ce2d92b8e71751ba2409b1b8fedcd6da386bcf4`。

文件中的 ExecStart 为实际 Python `-B -m historical_training.resident_resource_guard --config .../3cc984bce6b81906810ff84bfdd33d4e8b756b7dbb750b49c5d754cf80fb2325.json --role trainer/evaluator`。PYTHONPATH 的首段是 release `5662989b3ad20f9f05f3d9aa5995286d64c4b416a55ebb3638fcf772e52b3743/guard`，因此定位到：

`/home/alex/.local/share/heptatrader/laya-resident/releases/5662989b3ad20f9f05f3d9aa5995286d64c4b416a55ebb3638fcf772e52b3743/guard/historical_training/resident_resource_guard.py`

完整源码 42,005 字节，SHA `ea7975279de41cbdbfe796844f0637322283437581d56b278a255deca4d797c5`，与 1,965 字节 wrapper 的 `guard_files_sha256` 精确相同。其余四个固定 guard 依赖也已完整读取并与 wrapper 全 SHA 相符：`common.py`、`resident_comgr_cache.py`、`resident_live_source.py`、`value_priority_admission.py`。第一次 value_priority 文件信息读取遇到 SSH 连接关闭，失败收据保留；后续完整普通读取成功，没有执行或重试任何科学程序。

wrapper 自身 SHA 等于文件名 `3cc984…`，指向完整 original config `3c84d73798023a82dd5957730d17ca1c62757581de9411bd0e777dfc3bb694fa.json`。后者 27,180 字节，SHA 同名，绑定的 runtime 仍是 release566。actual ACT job 的 runtime 是 release08082；它的 retained_registration_configs 中包含这个旧 original config，但这只是可核对的引用关系，**不是原 job 曾由这个 unit/guard 运行的充分证据**。正常查询 release08082 同位置返回 `FileNotFoundError: guard`，不能假造其内含同一 guard。

这次只读得到的是 unit 磁盘配置、对应完整源码和配置哈希；它不证明当前进程内存正在执行的代码字节，也没有运行 `verify_config` 对完整服务目录、period 或 value-priority 原件做新执行准入。

### 实际门的含义

完整 `resident_resource_guard.py` 只给 `Gate` 四种重任务角色：trainer、evaluator、value-predictor、owner-advisory。CLI 只给 trainer/evaluator 两种 supervisor 入口。没有 historical-ACT40-capture 角色。

每种重任务角色仍要求 MemAvailable 至少 8 GiB、full memory PSI avg10≤1.0/avg60≤0.1、无 manual hold、同一个非阻塞 heavy-worker lease；取得 lease 后再次核资源与优先级。forward_registration 的 2 GiB 是不取得 worker lease 的注册预检，输出明确 `worker_launch_authority=False`，不能借它启动大模型。

trainer 的历史数据资源路径不要求新鲜市场报价；它把历史数据的因果性/成熟标签检查交给原 resident step。evaluator 和 owner-advisory 则需要其原新鲜 source/continuity 路径，owner-advisory 使用 evaluator 优先级。`Gate.check`、`--check-only` 都会写 admission/denial 或刷新 source，故本次根本没有调用它们。新读取的一份已有 trainer-admission 为 9,758 字节 SHA `d03820daeea218b9754f10c54ed2891a11fda58e0d4adf536b574026139f9ab9`，记录时间 `1796281476018`，MemAvailable=6,786,560,000<8,589,934,592；它与较早 9,796 字节的记录不同，二者不能替换。该记录仍只是原 trainer 的一次观察，不是本研究捕获的现场准入结果。

unit 的 MemoryHigh/Max=6G、CPUQuota=150%、TasksMax=96、NoNewPrivileges 等约束与 host 空闲8GiB门是不同维度。没有理由从“0 optimizer”直接推出完整模型加载必然满足6G进程组内存限制；原16MiB staging 也从未是全峰值证明。

**工程结论：部署位置及 wrapper→五源→original config 的字节关系已经闭合；历史 ACT40 捕获权限/角色仍未建立。** 后续可用这套真实门评审明确的新只读研究入口，但不能冒充 train、伪造 future slot、替换 owner-advisory 的新鲜输入，或修改既有约束来运行当前提案。本稿不实现或授权新角色。

## 二、现有 ACT 数据究竟识别什么

定义每行原目标为

\[Y_i=\mathbf1\{\operatorname{firstargmax}(p_i^{parent,raw})=y_i^{price}\}.\]

原40行包含真实历史 quote state、固定问题、价格区间标签、父 raw 概率、Y、时间与原 prediction/outcome 文件摘要。选择后的40行有20个Y=1、20个Y=0；这是已复用的原审计，不是本次重新扫描。源码中40行不含实际 ACT/ESCALATE 的执行分支、升级模型的答案、模型调用费用、升级耗时、仓位、成交价或实际费用。

原文件 pin 允许以后读取对应 price outcome 的 MID 回报，但价格回报仍不是该 ACT 决策造成的现金流。原40行上的全部模型隐藏表示也没有持久化；已有42行不与之重合。因此尚不能报告当前头在这40行的实际新分数，更不能将父正确标签直接换成当前候选正确标签。

| 目标/量 | 当前可识别范围 | 仍缺的内容 |
|---|---|---|
| 原父答案是否正确 | 每个固定已观察行的Y及父预测身份 | 未来总体条件概率；当前表示上的实际输出 |
| 规范化分类损失 | 给定新固定输出后，可算40行 CE/Brier/给定代价的经验风险 | 独立留出、自然样本分布与概率校准 |
| 当前校准答案是否正确 | 原证书可给部分条件排除；完整需当前实际输出 | 尚未捕获的40行当前 logits/校准输出 |
| 升级是否改善答案 | 当前40行不能识别 | 同一输入升级 route/model/version、答案、真实完成时间与成本 |
| 等待/再读信息的 continuation value | 当前40行不能识别 | 合法动作、状态转移、剩余预算/时间、后续观测与固定后续策略 |
| ACT 对实际交易净收益的影响 | 当前40行不能识别 | 动作到订单的绑定、真实fill/fee/settlement、仓位和完整flat-to-flat episode |
| reset/renewal 对后续价值的影响 | 不能由独立300秒价格标签识别 | 明确定义的重置事件、重置后状态/信息/资源、费用、终止/删失规则 |

### 原3与0.5能推导阈值，但不是测出的经济价格

若声明一个独立的研究效用合同：父答案正确时 ACT 损失0、错误时损失3，ESCALATE 一律损失0.5且立即结束这个问题，则

\[C_A(p)=3(1-p),\qquad C_E(p)=0.5,\qquad A\text{优于或等于}E\iff p\ge5/6.\]

这恰解释原 research recommendation 的5/6阈值；它是明示偏好下的分类决策规则。0.5并不是当前40行测出的美元调用费，且常数ESCALATE损失隐含该分支后续质量/成本已被这个合同整体约定。原 code 只输出研究建议，没有在这里真实调用升级模型或下单。

这40行按标签配对并进行时间匹配。无额外抽样机制假设，不能把平衡样本上的CE最优概率当作自然流量的正确概率。标准 case-control odds 校正还需要已知抽样比例且选择在给定Y后与X独立；当前少数类 chronology + nearest-opposite 选择并不提供该条件。冻结温度来自训练行p90 margin，也不等同独立概率校准。

可以在固定40行上实现这一**原代理目标**的同数据比较，并单列经验代价；不能把它命名为已识别的交易经济 NDU 目标。

## 三、为什么不能从这些标签反推出经济 Q

即使40个Y和所有原PRICE预测完整不变，仍可构造两个与这些观察完全一致的经济环境：在环境M1中，升级能获得高质量答案且成本很小；在M2中升级不能改善答案且耗时/费用很大。两者的父正确性数据相同，而 ACT与ESCALATE的最优选择相反。由于40行从未观察升级分支的结果，这种差别无法由任何权重修改、监督算法或更强模型消除。

同样，即使某个其他行为策略有真实成交净收益，若当前ACT策略/动作从未被执行且缺少覆盖/propensity或可信结构模型，两个反事实环境可在所有已执行动作上给出相同回报，在未执行动作上给出不同回报。行为收益可用于该行为的价值估计，不能直接当另一个ACT策略的政策梯度或反事实收益标签。

这不是参数不可达性证书，而是数据与目标的不可识别性：先要固定“ACT到底采取什么动作、ESCALATE调用谁、价值以何单位、后续如何继续”，再决定能否监督或做安全约束。原 cce6 的有限CTMC/First-Passage/reset数学结构不能自动充当真实市场或 Laya 升级流程的状态转移律。

## 四、真实经济证据已有独立路径，范围必须保留

本次另外完整读取并核 actual08082 job pin 的 `resident_rewards.py`（10,887字节，SHA711dbc8a…）与 `financial_value_train.py`（12,916字节，SHA785958e2…）。这两者给出了可复用的实际数据契约，而没有把当前 ACT 分类目标改成经济目标。

`resident_rewards.financial_episodes` 用原生经济回放中的真实executions，按 Decimal 累积持仓/现金/实际USD手续费，只有回到flat才结束episode。未分拆的跨零成交、未结算命令、缺失/冲突实际费用、原开仓input未绑定都会阻止模型学习信用；真实亏损仍保留为会计观察。完整记录明确 `laya_on_policy=False`、`policy_gradient_allowed=False`，并列出未涵盖的融资/税/未上报非执行费用。

`financial_value_train` 是另一个冻结Laya上的768→1货币 readout；其输入是原行为prompt的 masked-mean/L2表示，不是ACT的772→256头输入。源码要求同一 behavior_model_id/producer manifest、EUR.USD/固定quantity/currency scope、原reward重新验证；不更新scorer或ACT adapter。它记录货币目标的native utility，并仍标成未经未来验证的独立行为价值候选。本次没有查询当前可用reward数量，也没有训练这个路径，所以不声称当前经济数据已足够、已属于ACT40或可直接迁移权重。

原ACT job中的NDU值则是32个PRICE训练Brier的后处理。一个是预测误差效用、一个是行为绑定货币效用，不能因都调用同名原生utility接口而把单位、因果对象或验证证据混起来。

## 五、建议的可实现目标合同

建议先采用一个版本化的带标签联合体 `ActValueObjectiveV1`，不要用一个含义不明的浮点reward字段兼容全部目标。以下是待审实现设计，没有新增产品接口或执行能力。

1. **ParentCorrectnessProxy**：固定 answer_source=父ID/raw输入profile/first-index tie；明确单位为研究损失；完整损失矩阵和温度/阈值；绑定原40行选择规则与训练/留出范围。允许CE、Brier及这张明示损失表上的经验比较，不允许输出 economic_profit_proven。
2. **InformationAcquisitionValue**：固定 ACT要使用的答案身份、每个ESCALATE/WAIT/READ实际route、预算/截止时间、观测可得时间、耗时和费用单位、失败/超时/删失、后续策略ID与状态转移证据。未观察的分支用 UNKNOWN 或经过证明的区间，不能填0。只有证据支持的同输入分支比较、有效覆盖的行为估计或已资格结构律，才可构造continuation Q。
3. **BehaviorBoundExecutionValue**：复用原reward_id/input_id/forecast_id/behavior_model_id/producer manifest、command/execution/settlement/fee链，固定货币、quantity、episode边界及排除项。只允许对同一已绑定行为scope作价值估计；跨策略比较必须另有可检验的因果识别前件。

所有模式共同固定 model/adapter/runtime/encoder-word identity、state schema、action legality、时间语义、单位、terminal/reset语义、objective/native-profile digest 和证据来源。实际NDU递归或风险聚合器的profile必须显式绑定；不能从“有一个utility值”反推出相同的Bellman加性、风险偏好或ratio分母。

### 可以先落地的验证规则

- 每个数值同时有单位、观察/假设/推导类别和原证据摘要；未观测字段保持缺失，拒绝把分类cost常数或报价回报转成已成交美元净收益。
- ACT40只接收原父正确性模式，除非另一个完整协议明确更换目标并保留旧对照。当前raw PRICE置信输入和外部校准输出分别绑定。
- 经济模式要求同一动作定义、后续policy和时钟。若 `ESCALATE` 继续决策，则Q包括其真实后续价值；不得同时把它当常数0.5终止动作。
- reset要声明是“新问题开始”“预算补充”“物理renewal”还是“故障修复”；每一种的状态转移和成本独立，禁止用同一个reset布尔值抹平。
- 候选参数编辑与质量验收分别绑定。神经表征捕获、原球/保护域、实际存储词前向、目标值证据都成立后，才能谈该目标下采纳；没有证据的收益目标不进入fitter。

## 六、与 Weight-Space Programming 的严格连接

若以后有固定状态/动作及完整已验证的单调DAG价值算子，可以复用本项目的结构化编辑思路。给定地板L和合法动作a，要求该动作对所有允许模型/成本的最坏Bellman残差非负：

\[\inf_{M\in\mathcal U_s}\{T_a^M L(s)-L(s)\}\ge0.\]

在终端边界成立且算子单调、有限拓扑已证的前提下，选择这些动作的策略保持V≥L。再把“赢家属于已证安全动作集”转成固定H上的得分半空间或保留必要析取，并保留原参数球和实际浮点门。这一步需要真实\(\mathcal U_s\)或已固定律；40个父正确标签本身不能提供它。

对单步且只剩确定损失矩阵的代理目标，可以直接把动作比较化为头部margin约束；这是固定样本上的经验政策目标，不是未来经济保证。对多步经济目标，只有一条标量NDU receipt不足以定位每状态的安全动作或梯度方向，必须保留可重建的逐事件价值/成本/继续关系。

在尚缺分支结果时，最有信息量的工程工作是补齐真实来源与contract，保留可识别的原代理对照。继续用同一40标签训练一个名为economic的头，只会把缺失信息隐藏进权重，并不会闭合端到端收益问题。

## 七、接续边界

本稿关闭了外部guard部署定位和资源规则源码来源；没有关闭当前ACT40捕获执行准入。它也给出可实现的目标类型和拒绝错误单位/反事实信用的必要条件；没有创建新目标数据、修改原研究、产生候选或授权服务操作。下一步全sampling-law完成性证明独立推进，不据此放宽Fresh18输入或统计门。
