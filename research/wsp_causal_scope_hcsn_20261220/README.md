# Hepta Neuron Weight-Space Programming：实际权重审计、受控实验与 HIA 实现

审计日期：2026-12-20（America/New_York）。训练状态、行情时效和云端可用性为本次读取时的快照。

## 1. 实际结论与交付

直接编辑权重适合作为 Hepta 的一个受约束求解工具；本轮尚未得到“GPT 已理解完整电路并修复六模块、提高全局 NDU”的证据。实际执行得到四个决定后续开发方向的结果：

1. pocket4 的实际对象是 Laya/mmBERT 加低秩 adapter，没有源码证据将其等同于六个 Hepta Neuron 模块组成的统一 checkpoint。驻留训练器当时无运行任务，等待新成熟标签。
2. 两个真实 HCSNQ001 checkpoint 的固定 body 七臂对照全部完成。12 个非零候选的官方划分准确率都低于原模型，已全部拒绝。闭式解降低代理 logit MSE，却恶化了分类、交叉熵与概率 Brier。
3. 已实现并实际执行原生 HIA 因果作用域内核，配套真实模型上下文绑定与缓存失效规划。它能提前拒绝“修改无法影响所声称指标”的方案。完整生产 owner/MCP 接线仍需完成。
4. 固定b87源码的原owner完整成员投影已在真实历史patch/restore归档上执行通过；它复用原读回与inverse校验路径。该功能验证独立于模型质量和生产服务部署。

运行时成果已发布为 [hepta-runtime 提交 a08e56c0504d621a0bfaa639565f02d10d331b0c](https://github.com/TrillionniumFoundation/hepta-runtime/commit/a08e56c0504d621a0bfaa639565f02d10d331b0c)，分支 research/wsp-causal-scope-20261220-ef9a。参见[完整组件与重建入口](https://github.com/TrillionniumFoundation/hepta-runtime/tree/a08e56c0504d621a0bfaa639565f02d10d331b0c/experiments/weight/hia_causal_scope_20261220)。

本目录保留科学协议、全部候选冻结身份、负结果和复现入口。主证据：[PROTOCOL.json](study/PROTOCOL.json)、[TEST_RESULT.json](study/TEST_RESULT.json)、[DECISION_RECEIPT.json](study/DECISION_RECEIPT.json)、[REPRODUCE.md](study/REPRODUCE.md)。拒绝候选是研究验收决定，没有激活线上权重，不能据此声称生产原子回滚已执行。

## 2. pocket4 的实际模型和可写范围

### 2.1 驻留状态

读取记录为 RUNNING=0、ADMITTED=0、COMPLETED=114、FAILED=2，状态 WAITING_FOR_NEW_MATURE_LABELS；成熟与新增可用行均为0，24个探测均为 INPUT_UNAVAILABLE。最近权威行情为2026-11-03 23:59:12.990 EST，在权重审计时陈旧约46.845天；最近候选checkpoint为2026-11-04 17:17:07.075 EST。

episode使用固定父checkpoint，不是114次连续累积更新。历史完成数不能证明当前仍持续吸收新数据。最先阻断新质量证据的是行情、历史覆盖、端点与路径覆盖，以及成熟标签供应。各子快照不是原子读取，精确时间和出处见[STATUS_PUBLIC.json](pocket4/STATUS_PUBLIC.json)。

### 2.2 模型与参数

| 对象 | 实际结果 |
| --- | --- |
| 模型 | convaiinnovations/laya-multilingual |
| 编码器 | jhu-clsp/mmBERT-base；22层ModernBERT，hidden=768 |
| 主文件 | 643,835,514字节，170个tensor |
| 标量数 | 321,908,998，其中3个是temperature buffer；源码参数数321,908,995 |
| adapter | 9,988字节；6个F32 tensor；2,379个因子系数，全部有限 |
| 主模型SHA256 | 9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204 |
| adapter SHA256 | 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0 |

6个tensor其实是三组低秩A/B，不能一一对应六个研究模块：

| Tensor组 | A / B形状 | 作用 |
| --- | --- | --- |
| model.scorer.1 | 2×768 / 4×2 | PRICE |
| model.scorer.3 | 1×768 / 1×1 | PRICE |
| model.act_head.2 | 1×64 / 2×1 | ACT |

2,379个因子系数影响3,968个有效矩阵坐标；ACT的66个因子系数影响128个有效坐标。参数数量不代表独立语义机制数量。

历史PRICE使用32行、64步：Brier为0.9836789630→0.9829791058，CE为2.3527059890→2.3504293710。该CE也是PRICE指标，不能误标ACT。ACT使用40行、80步，但上述PRICE指标不能证明ACT独立提升。候选仍要求独立未来评估。

### 2.3 真实前向依赖与目标错位

本次读回并绑定9个实际源码文件。模型源码提交a4a8921afebfd852bba0000475cfb6ab737a124c；common.py SHA256为09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f。

- raw PRICE概率作为ACT的confidence输入。detach仅阻断自动微分，不阻断前向依赖。
- ACT-only修改不能影响raw PRICE，因而在固定数据/上下文中不能改善raw PRICE Brier。
- 当前固定PRICE校准在forward之后，校准结果不再反馈ACT。
- 外部原生Neuron只进入另一条冻结32→16→2、562参数的bootstrap比较器，没有进入Laya raw PRICE支路的已证实连边。

校准为
$$
p_{\mathrm{served}}=\pi+w(p_{\mathrm{raw}}-\bar p),\quad
w=0.0397510467570488.
$$
如果重新拟合profile，raw PRICE会影响profile，必须换用新的依赖绑定。固定profile下输出变化不能直接归入raw Brier改善。

当前predictive utility接收raw Brier的负损失事件instant=-loss/n，折扣exp(-Δanchor_ms/3600000)。该指标不能直接解释为实际交易利润或完整NDU效用。

主模型的F32 temperature=[1,1,1] buffer不参与此forward；独立ACT temperature=2688.9150390625实际用于float64 softmax。不能仅凭大logits诊断“缺温度”。

来源和完整图见[已发布Laya绑定](https://github.com/TrillionniumFoundation/hepta-runtime/tree/a08e56c0504d621a0bfaa639565f02d10d331b0c/experiments/weight/hia_causal_scope_20261220/laya)。

### 2.4 后续追溯：历史输入身份、Reset 与 ACT 语义

进一步只读核验了冻结dataset（6,280,109字节、512行）与历史capture的6,241个payload文件（30,615,774字节），全部SHA一致。32条PRICE训练选择和480条capture的输入身份/类别均可重建；这两组不相交。40条ACT训练行与capture的重合仍未验证，480条又已用于历史研究，因此不称为全体训练独立或新的heldout。

Laya单行网络没有跨行循环状态，但quote→row确有Reset：超过30秒断点则保留最近连续后缀，选点至少相隔10秒，最多24点，构造行至少6点，live末报价要求5秒内。该输入窗口法则不等同于外部Hepta Neuron的First-Passage/Reset。

ACT在这里是ACT/ESCALATE的父模型答案处理判定，不是BUY/SELL或交易许可。PRICE标签使用300秒horizon、限定结果时间与七类bps边界；没有据此建立完整交易收益法则。

五类身份已有真实源码、tokenizer、数据和部分执行记录；历史capture未记录完整autocast、确定性算法、attention/backend及相关实现依赖。不能把11月4日训练、12月20日capture和当前live环境拼成一个完整运行上下文，也没有据此强行生成可准入的BehaviorContext。

证据：[IDENTITY_GROUNDING_REVIEW.md](pocket4/IDENTITY_GROUNDING_REVIEW.md)、[IDENTITY_GROUNDING_PUBLIC.json](pocket4/IDENTITY_GROUNDING_PUBLIC.json)、[历史字节核验](pocket4/HISTORICAL_DATA_READBACK_PUBLIC.json)。

## 3. 最新论文支持的方法和边界

本次核验到的一手新增工作主要到12月17日。检索中的12月18—20日页面更新时间不能当论文提交日期。下表多数是近期预印本、作者项目或原型，不能视为已充分独立复现的结论。

| 工作 | 可复用内容 | 对Hepta的重要限制 |
| --- | --- | --- |
| [Sparks of WSP](https://rikiyat.github.io/blog/weight-space-programming/) | 矩阵与程序语义、有限反馈、确定性编辑 | 小任务成功不能推到任意大型模型的未知分布电路 |
| [WeightCode](https://github.com/Gen-Verse/WeightCode) | 编辑程序p(W,I)、重新读模型、跨目标复用 | 严格主协议排除标签驱动求解器拟合；本轮ridge不属该主设定 |
| [From Diagnosis to Repair](https://arxiv.org/abs/2612.14947)，12月9日 | bias-only、no-bias、相同可写层训练对照 | 146/147个接受编辑集中在输出层，不能据此认定body成因已修复 |
| [WSP Needs a Standard Library](https://arxiv.org/abs/2612.22773)，12月14日 | 静态代数、inspect、低秩修改、编辑检查 | 工具内部没有forward不代表整条流程没有forward或试错成本 |
| [AstraForge](https://arxiv.org/abs/2612.21586)，12月14日、16日更新 | 构造新能力、修复行为、保护已有能力 | 仍需反馈和独立重置评估；本轮未复现其环境成绩 |
| [Can WSP Replace GRPO?](https://arxiv.org/abs/2612.25872)，12月16日 | 区分格式/终止修复和推理提升 | 需要解析成功基线、约束解码与迁移对照 |
| [Tool Use and Reasoning are Key](https://arxiv.org/abs/2612.27474)，12月16日 | 带工具的推理、结构化权重检查 | 14个开放权重模型没有一个全面胜任全部任务 |
| [Knowledge or Memorisation?](https://arxiv.org/abs/2612.26234)，12月16日 | named/blind、规则、logistic和蒸馏对照 | 语义先验、拟合与生成成本需分开 |
| [Reusable Neural Representations for HAR](https://arxiv.org/abs/2612.28354)，12月17日 | 确定性公式构造encoder，探针评价 | encoder无预训练不代表最终分类器无需拟合；代码下载本次未完全核验 |
| [Beyond Training in HAR](https://arxiv.org/abs/2612.29121)，12月17日 | 与小数据预算常规训练对照 | 四个所测数据集上10%数据训练仍优于WSP |
| [WISP](https://arxiv.org/abs/2612.29333)，12月17日 | 图像/传感器反馈、小型闭环控制器直接编写 | [作者页](https://um-arm-lab.github.io/wisp/)当时仍标代码待发布，不能称机器人结果已复现 |

另核验了12月15日的KAN编程初始化与12月16日的Weight-Space Response Oracles，补充了结构化参数、编程后拟合以及执行语义与权重解释的区分；详见[LITERATURE_UPDATE.md](LITERATURE_UPDATE.md)。这两篇没有被计入本轮方法复现。

本轮没有把历史归档中已经完成的WeightCode SCAN重放、WeightLoop测试或工具库验证重复计入。此前SCAN的99.8053%来自官方归档编辑程序重放，不能变成本轮GPT新发现电路。真正新增的是实际Laya绑定、HCSN受控实验、收敛补充与HIA原生组件。

[REA官方仓库](https://github.com/morluto/rea)是软件逆向分析工具工作流。可借鉴证据组织、工具调用和可追溯操作；它不是现成的神经权重全局优化算法。

### 三类方法必须分开比较

A：纯解析/语义编程。由单位、符号、置换、概率约束或已知结构生成修改，不用标签优化损失。

B：无反向传播的拟合。闭式最小二乘、ridge、校准、投影可能省算力，但只要利用标签求解，就仍是监督学习。

C：梯度对照。相同checkpoint、标签、写集、选择预算和目标，并报告收敛残差及公共成本。

本次HCSN属于B/C，回答小型解析读出的求解和代理目标是否可靠，没有证明GPT静态理解大型模型全部电路。

## 4. 新实验：真实checkpoint、固定body、七臂对照

### 4.1 来源与数据

使用固定公开提交c3a090dc05ece8a6c821cd9fc39fd489ec33d38b中的真实trained_raw.hcsnq与trained_anchored_folded.hcsnq。

每个模型166个F64参数：前76为body/初始状态，后80为8×10 readout，最后10为offset。主实验所有候选前806字节（198字节头与76个body值）不变。Raw和Anchored的body也不同，分别报告。

Pendigits官方train的7494行按原seed/索引分为5999 fit+1495 development。坐标归一化保持原FP32舍入，随后转F64；8个空间点各重复10次，形成80个数值tick，该tick并非传感器物理时间。

development已用于原checkpoint选择和历史诊断，不独立。official test为3498行；当前QVI原训练未读它，但全项目历史曝光不能排除。因此结果叫“冻结后的官方划分评估”，不称全新盲测。作者ID不在所用数据行中，未把每行假装为独立作者计算显著性。

### 4.2 先验证forward一致

训练前，对全部1495条与历史Torch logits比较：

| 模型 | 正确数 | argmax不一致 | 最大logit误差 | RMS误差 |
| --- | ---: | ---: | ---: | ---: |
| Raw | 1135 | 0 | 2.0799×10⁻⁵ | 3.0037×10⁻⁶ |
| Anchored | 1357 | 0 | 1.2104×10⁻⁴ | 2.3288×10⁻⁵ |

概率质量误差不超过约3.22×10⁻¹⁵。该结果支持固定实现与模型的功能一致性，不能单凭它推断所有任务的Reset均已正确。

### 4.3 七臂和共同目标

| 臂 | 写集 |
| --- | --- |
| zero_edit | 0，原模型 |
| ridge_full / adam_full | 80个readout+10个offset |
| ridge_no_bias / adam_no_bias | 80个readout；原offset不变 |
| ridge_bias_only / adam_bias_only | 10个offset |

no_bias不把偏置置零，也不采用方法私有归一化。令原logits为$Z_0$，写集设计矩阵为$X_M$，one-hot为$Y$，残差$R=Y-Z_0$：

$$
J(D)=\frac{1}{2n}\|X_MD-R\|_F^2+\frac{\lambda}{2}\|D\|_F^2.
$$

正则作用于相对原参数的改变量，包括可写bias。预定λ为10⁻⁸、10⁻⁶、10⁻⁴、10⁻²、1；每个body/写集由ridge development logit MSE选λ，配对Adam共用。Adam固定512步、学习率0.02、解析全批梯度，无body backward。

该设计隔离相同二次目标的求解器差异；不是相同墙钟预算，也没有为Adam独立调参。14个完整候选先冻结，随后仅一次打开test；未根据测试分数重新选掩码或λ。

## 5. 全部结果：没有接受任何非零主实验候选

### 5.1 官方划分准确率

![两个真实checkpoint的固定body七臂准确率](figures/HCSN_Weight_Edit_Accuracy.svg)

图由冻结的TEST_RESULT.json汇总值生成，没有重新读取测试样本或运行模型。绘图器固定输入SHA并保留全部七臂；[源码](figures/plot_results.py)可用Matplotlib重绘，虚线标出各自原模型。

| 方法 | Raw正确数/3498 | Raw准确率 | Anchored正确数/3498 | Anchored准确率 |
| --- | ---: | ---: | ---: | ---: |
| 原始zero_edit | 2522 | **72.098%** | 3071 | **87.793%** |
| ridge_full | 2406 | 68.782% | 2776 | 79.360% |
| adam_full | 1980 | 56.604% | 2144 | 61.292% |
| ridge_no_bias | 2172 | 62.093% | 1669 | 47.713% |
| adam_no_bias | 1649 | 47.141% | 2419 | 69.154% |
| ridge_bias_only | 1955 | 55.889% | 2183 | 62.407% |
| adam_bias_only | 1955 | 55.889% | 2419 | 69.154% |

Full ridge比原模型分别下降3.316和8.433个百分点。全部12个非零候选都不合格，两个原checkpoint保留。不能写成“直接编辑已提升Hepta Neuron”。

### 5.2 代理目标下降，分类质量恶化

| 模型/臂 | logit MSE | 交叉熵 | 概率Brier |
| --- | ---: | ---: | ---: |
| Raw原始 | 13.2727 | 0.9728 | 0.4350 |
| Raw full ridge | 0.05595 | 1.9751 | 0.8211 |
| Anchored原始 | 78.6929 | 0.4197 | 0.1903 |
| Anchored full ridge | 0.05642 | 1.9615 | 0.8202 |

把已有分类间隔的logits拉向数值0/1的回归目标，可大幅降低平方误差，却不保证保留概率预测质量或分类间隔。本项目因此已有“局部解析目标正确、端到端能力反降”的真实例子。

进一步的[目标语义与间隔保护推导](OBJECTIVE_ANALYSIS.md)说明：标准温度下，十分类的完美one-hot logits仍只有约23.2%的正确类概率；该数学例子解释概率目标错位，不单独解释分类准确率下降。

应终止继续扩展该目标/候选族的无目的搜索。之后若换交叉熵、校准或完整NDU，需要新的实验定义与验证数据，不能继续在已看过的同一test上选方案。

### 5.3 收敛补充避免夸大直接编辑优势

原full Adam512相对ridge的训练目标差：Raw 0.331723、Anchored 170.461644；梯度L2残差约0.142864、3.17847，未充分收敛。Raw bias-only接近最优，是保留的例外。

原test结束后，另立POST_TEST_FIT_DEV_ONLY协议，运行6个L-BFGS-B和6个预条件梯度CG。原λ不变，不替换原14臂，不读取test，不产生新test分数。12个控制全部满足预定残差/目标差阈值，最大稳定目标差为：

- L-BFGS-B：1.8633×10⁻¹⁴。
- CG：2.3394×10⁻²¹。

数学原因：对$\lambda>0$，

$$
H=X_M^\top X_M/n+\lambda I\succ0,\qquad
D^*=H^{-1}X_M^\top R/n,
$$
$$
J(D)-J(D^*)=
\tfrac12\operatorname{tr}((D-D^*)^\top H(D-D^*))\ge0.
$$

固定body、写集和二次目标后，充分收敛的直接解与梯度解达到同一唯一最优点。求解效率可以不同，不能把有限步梯度未收敛造成的差异解释为直接编辑固有质量优势。更快求解错误代理目标，仍会得到不合格模型。

### 5.4 成本与复现限制

主实验5999行fit特征提取：Raw 29.24秒、Anchored 18.97秒。选定full ridge求解约0.626毫秒、0.047毫秒；Adam512约2.802毫秒、2.569毫秒。上述毫秒数仅包含形成Gram矩阵与右端向量后的头部求解，不包含公共特征提取、Gram构造、整个λ网格搜索或端到端训练。单次短计时受初始化与精度影响，不宣传稳定加速比；共同特征提取显著大于这类小头的求解成本。

新实验未调用外部GPT API生成候选，未测量LLM总体token/API成本；未记录成本不能当0。这里验证的是本地解析编辑与梯度对照。

干净目录实际恢复10个输入共258133字节，10/10与实验输入逐字节一致。恢复器校验公开归档和白名单成员，不解包任意路径、不下载test。

结果仅保留汇总指标及ridge/Adam成对正确错误计数，未持久化逐行test预测；没有为补这一遗漏重跑test。FIT_DEV.compact.json保留完整JSON，可精确重建原66461字节报告及冻结哈希。

## 6. 六模块定位与可编辑边界

| 模块 | 首先核验 | 有条件成立的修改 | 当前结论/缺口 |
| --- | --- | --- | --- |
| 状态表示 | 单位、坐标、归一化、历史窗口、饱和与信息缺失 | 已知坐标精确重参数化、保护约束读出 | Laya/HCSN输入契约已分清，尚不能把Laya adapter视为六模块表示 |
| First-Passage/Reset | hit/release/age顺序、时钟、边界、移动框架 | 合法域内边界/门控/率参数 | HCSN parity与质量守恒通过；时序错误仍可能需修算子 |
| Call/Put | 符号、共享Belief、交换、抵消 | 精确符号/置换等价变换 | 历史Fit53中p同时进入1−2p与2p−1，不是两个独立头 |
| Belief | 先验、概率单纯形、观察条件、更新时钟 | 温度/bias、合法投影 | 局部修复传播到另一通道及全域，需要覆盖验证 |
| Continuation Q | 终止、discount、bootstrap、费用、状态覆盖 | 固定表示受保护残差头 | 本轮改头不改body；代理MSE下降不足以验收 |
| NDU | 全局效用、风险、费用、库存/财富、执行律 | 定义目标后的可行投影与联合候选 | pocket4预测效用尚未与完整交易/NDU实测链绑定 |

**头部权重不能创造缺失信息。** 两种需要不同动作的历史若映射为同一z，确定性读出g(z)只能给同一动作。修改bias或低秩头不能同时修复二者，必须增加观察、记忆或可辨识表示。

**固定body不等于闭环轨迹固定。** 条件转移公式可以不变，但动作改变会改变未来状态占用、财富和风险。缓存单步特征足够评价固定输入分类，不足以证明闭环NDU；Reset、观察律或行为策略变化都需重算受影响轨迹与事件。

“历史已付费用列可置零”只可能在明确future-net-reward契约下成立。若NDU对当前财富非线性，费用经财富影响最优动作，就不能统一删除该输入。

## 7. 原生 HIA 组件与完整子系统边界

### 7.1 已执行的原生内核

ABI为：

~~~text
uint64_t wsp_scope8(uint64_t graph, uint64_t changed, uint64_t claimed)
~~~

graph每个字节记录一个节点的直接后继，最多8节点。changed/claimed必须为非零低8位；非法返回bit63。有效返回低8位为自包含传递闭包，8–15位为闭包外声称目标。

八轮同步单调扩展覆盖全部简单路径并处理环。若上下文、输入和数值配置固定，且图是实际计算的保守上界，闭包外确定性observable不受编辑影响。闭包内仅代表可能影响，不保证效果或质量。

实际通过29292用例：25088个三节点图/掩码穷举、4096个随机八节点、54个非法、54个边界。原构建与干净重建是同一套用例，不能累加为58584种独立情形。

HIA直接生成x86机器码与ELF object，GCC仅链接。artifact SHA256：

faac0e0cc2f04fee9599ea0aa6555279cc0becf89fcfe011f1dd88e1794a0f49

编译器52文件按不可变Git blob/SHA256固定。安装编译器有7个导入文件与所查仓库提交不同，因此没有误标为该提交。干净重建暴露的资源和原pyproject布局元数据缺失已补齐，最终重建同一artifact。

### 7.2 host上下文与实际模型绑定

适配器要求loader、tensor map、representation、Reset law、observation law、action map、objective、numeric profile、data和dependency binding一致。Laya使用主模型+adapter组合身份，限制owner仅修改所声明组件。

相同33个上下文用例分别通过独立host oracle及实际HIA，另4次真实Laya调用验证ACT、PRICE、校准、外部Neuron作用范围。真实包缺5项完整评估身份，正确拒绝进入验收阶段，没有合成hash代替实际身份。

真实图整数36028797287412742超过JavaScript精确整数范围，wire采用规范十进制字符串。host在ctypes前拒绝bool、浮点、负数和uint64溢出；发现的转换边界缺陷已修复验证。

scope通过仅允许进入后续评估，始终不声明model_quality_proven或production_eligible。构造Python owner对象不能替代真实模型写入/读回。

### 7.3 复用既有事务

既有Rust artifact/cohort事务记录完整文件SHA、tensor descriptor与声明的五项identity、精确字节写集、journal、预算和恢复源文件身份。HIA补丁与EvaluationSubject读回接口在[固定研究提交b87cdd](https://github.com/TrillionniumFoundation/hepta-runtime/tree/b87cddaffb3afe1d7c9d854a77f9d74af7e6a0d8/src/mcp)。本轮另将[真实归档读回验证器](https://github.com/TrillionniumFoundation/hepta-runtime/tree/a08e56c0504d621a0bfaa639565f02d10d331b0c/experiments/weight/hia_causal_scope_20261220/owner_projection)发布到a08e56c；它与原入口执行、生产部署分别记录。

该验证器以真实Belief49私有owner归档为正例，共18种独立情形通过。核对两份owner记录、每份完整的两个成员和49个已编辑F32值，重建候选全文件及恢复文件，验证描述符、编辑索引、原生artifact身份与原始五项identity；12个原私有文件在验证后保持不变。重复格式/布局验收没有算作36种情形。

它拒绝成员遗漏、额外成员、重复成员以及任一评估身份差异。旧Belief49依赖身份与本轮Laya绑定不同，保持旧值并拒绝混用。原journal request digest依赖未纳入这12文件的旧根路径、状态及编译文件，未重算；预算范数也未重算，相关声明仍限定为原记录读回。

该组件没有做模型前向、训练、重新patch或restore，也没有部署服务。其read_cohort执行标志、完整BehaviorContext、模型质量和生产准入均为false，不能将18个归档用例视为原生产入口已经接通。

完整流程是：真实loader读取→机制假设→scope检查→确定性编辑程序→影子patch与读回→失效缓存重算→旧能力/任务/风险/NDU验收→owner原子发布影子artifact；失败时另建恢复artifact并核对原始全文件SHA。现有restore不覆盖源/候选，也不切换生产incumbent。scope/context是其中新增的前置环节。

编译bootstrap、host适配器和实验器仍有Python；整个WSP系统尚未HIA自举，生产MCP也未全部接通。不同模型需要真实loader和完整算子/数据契约，不能混用Laya、Fit53、HCSN参数格式。

### 7.4 原owner的实际入口读回已执行通过

新增源码与完整收据已推送到独立[原owner集成提交 4af0b72](https://github.com/TrillionniumFoundation/hepta-runtime/tree/4af0b72f7e221ea0d6e3ca8f0b3bd8c0fef25bbc/experiments/weight/native_owner_complete_subject_20261220_ef9a)，其父提交固定为b87cddaffb3afe1d7c9d854a77f9d74af7e6a0d8。三个源码文件中，原cohort仅增加63字节模块声明；新增evaluation模块和显式忽略的私有fixture定向测试。原v1接口、旧事务行为与默认入口保留。

新Rust入口为 `weight_artifact::cohort::evaluation::complete_subject(id)`。测试实际调用隔离的 `complete_with_state` 核心，经原 `evaluation_subject_with_state`、`read_cohort`、`open_pinned` 读回；检查完整且唯一的request/patch集合、真实retained header和descriptor，以原 `weight_tensor::prepare` 重建完整patch并逐项相等验证，最后以原streaming inverse、`output=None` 核对target词值和完整source SHA。

**恰好1个指定Rust测试通过，另外2854个被过滤、没有执行。** 此测试包含2份真实artifact，每份2个tensor、49个编辑元素，以及4项仅在内存中的metadata负例。它与上节standalone的18种情形分开计数。12个私有输入和13个源码文件验证前后不变，没有新增owner journal。

成功的第4次尝试包含缓存库编译，用时80.2466秒，child CPU79.5143秒，峰值RSS4,932,996 KiB（约4.7045 GiB），实际cgroup限额8GiB及1CPU。前三次2GiB、2GiB、4GiB构建均由kernel OOM终止，未执行指定测试；准备阶段的两次lazy-transfer超时也保留。第3次supervisor被杀而缺少operator终态收据，报告没有把unknown伪写成完整terminal。第4次获得succeeded、exit0、terminal_publication_confirmed；成功后没有再次运行测试。独立静态审查和执行收据复核均已发布。

这次执行覆盖原owner的只读归档路径，仍有明确边界：

- 配置态 `complete_subject(id)` wrapper和live MCP服务未运行；不可把收据中 `new_complete_subject_calls=2` 解释为两个生产调用。
- `cfg(test)` 下使用原descriptor的进程内parser，生产隔离worker未执行。
- 保留原64MiB evaluation snapshot上限，实测文件17,592字节；没有由此验证643,835,514字节Laya主文件的全量owner接线。适配器作为独立组件仍需真实base依赖绑定。
- 预算norm与完整历史journal request digest未重新合格。原五项identity不变，新源码identity独立记录；不声明旧在途journal续跑兼容。
- 没有新模型前向、训练、HIA调用、patch/restore事务或生产切换。返回的behavior_evaluated、scope_admitted、production_eligible仍为false。

该门补齐的是“真实编辑成员和底层文件是否完整一致”的功能证据。它没有改变本轮HCSN的拒绝决定，也没有授予Laya独立质量或全局NDU准入。

## 8. NDU优化应怎样落地

在合法候选空间$\mathcal C$中，目标可写为：

$$
\max_{\Delta\in\mathcal C}U_{\mathrm{NDU}}(\theta+\Delta)
$$

并满足旧能力、风险、资源和解析约束。该式不等于全局最优算法。实际求解前需要固定状态、目标、transition/Reset/观察律、执行费用及独立验收方法。

Hepta解析结构适合缩小写集、检查概率与单调性、构造可直接求解的子问题、提前判定不可达目标；它不能提供缺失观察或新分布，也不能把局部二次近似的最优点变成全系统NDU全局最优。

新增的[全局NDU条件性准入推导](NDU_EDIT_ADMISSION.md)已对照实际NDU规格、recursive.rs与group.rs核验。固定真实目标/聚合器，若候选递归算子单调，且在完整相关历史域满足

$
\mathcal B'_k[V_{k+1}]\ge V_k,
$

则有限次反向归纳得到候选初始效用不低于旧策略。近似critic需满足更强裕量：

$
\widehat{\mathcal B}'_k[\widehat V_{k+1}]-\widehat V_k
\ge e_k+L_ke_{k+1}+\delta_k.
$

此式分别支付当前critic、后继critic与算子计算误差，不需要对权重求梯度。实际Q32零噪声递推的单调性与一般随机NDU的比较条件已分开；量化算子不能直接继承实数递推的Lipschitz常数。候选Reset/终止需对应共同历史和保持终端效用的吸收规则，不能默认补零reward即可。

这是条件性证明，目前没有可把Laya/HCSN标为已满足的完整候选规律与统一误差界。修改utility estimator也不能重定义成功尺度。实际准入仍按原规格绑定独立未来效用及保留能力等联合门槛。

本轮结果决定优先级：先绑定真实模型、作用路径与验收效用，再选求解器。小型凸读出适合直接解；状态体和闭环控制修改须有可复现行为证据支持。

## 9. 闭合状态与具体blocker

| 事项 | 状态 | 证据或缺口 |
| --- | --- | --- |
| pocket4模型、形状、有限值及来源 | 本次快照已完成 | Laya主模型/adapter/运行源码 |
| PRICE/ACT/外部Neuron作用路径 | 已完成 | 源码绑定及真实HIA调用 |
| 两个HCSN七臂实验 | 已完成 | 协议、14候选冻结、一次官方划分评估 |
| Adam收敛解释缺口 | 已补齐 | 12个fit/dev收敛控制，无新test |
| 候选验收决定 | 已完成 | 保留两个原模型，拒绝12个非零候选 |
| 干净恢复科学输入 | 已完成 | 10个输入逐字节一致 |
| 原生scope与host边界 | 已完成组件验证 | 29292原生用例、33上下文用例和实际绑定 |
| 真实owner归档完整投影 | 已完成独立验证器 | 18种情形、两个完整成员与49个编辑值；未等同原read_cohort入口 |
| 原owner完整成员读回 | 已完成隔离原入口功能验证 | 1个真实归档定向测试、2854个未运行；独立分支4af0b72，无生产部署 |
| Laya新增独立质量证据 | 未闭合 | 无新成熟标签，行情陈旧；历史五类证据已追溯，完整live数值/loader上下文仍不足 |
| 局部编辑到全局NDU的条件性比较 | 已完成源码约束的推导 | 有限时域单调比较、critic/算子误差裕量；当前模型未验满足 |
| 全局NDU实际闭环 | 未闭合 | 目标、状态、执行和transition统一绑定不足 |
| 完整HIA WSP owner/MCP集成 | 未闭合 | 新scope/context尚未接入全模型生产链 |
| GPT自主候选与完整训练成本对照 | 未闭合 | 本轮未运行外部GPT候选生成，也未完成全模型端到端训练的同总预算比较 |
| WISP官方机器人复现 | 代码可用性阻断 | 作者页当时仍标代码待发布 |
| Colab/Kaggle路由 | 当前不可用 | 3个Colab AUTH_KEYRING_LOCKED，3个Kaggle HTTP_ERROR |

已优先实际检查hepta-runtime的Colab/Kaggle入口，未绕过认证或改写配置。科学计算回退至获授权ROG，单线程、nice10、1GiB限制；原owner库编译另按上节8GiB/1CPU资源收据记录，没有改动pocket4训练服务、线上权重或交易路径。

可核验的工作是以上实际执行、代码与收据。本报告不将周期任务或长计算当持续研究，也不声称已经连续工作满20小时或全部原目标闭合。

## 10. 复现和证据

按[REPRODUCE.md](study/REPRODUCE.md)在新目录恢复输入，依次prepare、qualify、fit-dev。已完成的目录不再用于测试。

- [目标语义与有限集间隔保护](OBJECTIVE_ANALYSIS.md)
- [NDU条件性准入推导](NDU_EDIT_ADMISSION.md)
- [固定实验结果图](figures/HCSN_Weight_Edit_Accuracy.svg)
- [原owner完整成员源码与执行收据](https://github.com/TrillionniumFoundation/hepta-runtime/tree/4af0b72f7e221ea0d6e3ca8f0b3bd8c0fef25bbc/experiments/weight/native_owner_complete_subject_20261220_ef9a)
- [实际Laya五类身份追溯](pocket4/IDENTITY_GROUNDING_REVIEW.md)
- [科学源码](study/study.py)
- [收敛对照源码](study/posttest_convergence.py)
- [固定公开输入恢复器](study/restore_inputs.py)
- [数据及归一化身份](study/SOURCE_AND_PROTOCOL.md)
- [全部开发集/求解记录](study/FIT_DEV.compact.json)
- [主实验结果](study/TEST_RESULT.json)
- [收敛结果](study/POSTTEST_CONVERGENCE_RESULT.json)
- [验收决定](study/DECISION_RECEIPT.json)
- [逐行预测持久化限制](study/PREDICTION_PERSISTENCE_LIMITATION.json)
- [研究文献](study/literature_review.md)
- [结构化参数与混合求解文献补充](LITERATURE_UPDATE.md)
- [公开文件清单](study/PUBLICATION_MANIFEST.json)

仓库实际公开。发布原创代码、协议、汇总结果、身份与分析，不含私有Laya权重、行情行、订单、凭据、二进制候选或原数据归档。公开HCSN输入由固定来源恢复。

数据归属：E.Alpaydin与F.Alimoglu，Pen-Based Recognition of Handwritten Digits，UCI Machine Learning Repository，[DOI 10.24432/C5MG6K](https://doi.org/10.24432/C5MG6K)，CC BY4.0。
