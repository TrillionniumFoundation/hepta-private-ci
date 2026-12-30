# 2026 年末 Weight-Space Programming 核验与 Hepta 实施取舍

本更新补充已有[全仓审计](DECENTRALIZED_CELL_TRAINING_AUDIT_ZH.md)和[持续目标/Circuit 理论](CONTINUAL_OBJECTIVE_AND_CIRCUIT_THEORY_ZH.md)。核验截点为 2026-12-30 America/New_York；以下区分作者报告、固定源码事实与本次纸面推导。外部代码未在本任务中执行，未下载或训练外部模型。

## 1. 最近工作实际支持哪些能力

| 原始来源 | 本次核验发现 | 对 Hepta 的直接用途 |
| --- | --- | --- |
| [Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/)，2026-11-02 | 作者报告在50次forward预算内修复已有Qwen行为，Math500从7.9到48.1；其Gemma270M数学实验仅6.8到7.0，作者区分修复已有能力和获得新能力 | 先定位reset、路由、符号、读出和价值控制缺陷，再用有限编辑预算及独立任务验证 |
| [RLSEdit，IJCAI 2026](https://ijcai.org/proceedings/2026/265) | 官方compute_z.py的目标向量阶段实际使用可求导delta、Adam与backward；后续RLS写回有闭式结构 | 统计可增量维护和参数写回可复用；全流水线成本必须包含目标发现阶段 |
| [Physics-guided mechanistic weight editing](https://arxiv.org/abs/2612.11187)，2026-12预印本 | 官方WSP-Weather对照包含匹配平均偏移的constant-twin；同一起点、变量及lead的门阻止混用评价 | Hepta解析算子编辑应加同偏移对照，区分修复动力学与简单输出偏置 |
| [Weight-Space Programming as Compilation](https://arxiv.org/abs/2612.46094)，2026-12-29预印本 | 官方实现把已知程序编译成MLP/循环Transformer/LoRA；真实LoRA路径先对触发与背景文本做model forward，再求ridge参数 | 可为已知的HIA/Core算子与有限控制逻辑增加权重后端；表示与行为未知部分仍需可识别数据 |
| [FisherAcc](https://arxiv.org/abs/2612.33050)，2026-12预印本 | 原始摘要的方法包含streaming backward pass | 评估优化器和内存改进时，应按实际前向/反向/统计更新分开计量 |

Sparks一行只记录作者的两个代表结果，没有将其作为本项目成绩。12月预印本也没有改写成已经同行评审的通用结论。

### 已读取的固定源码

- RLSEdit目标代码：Git blob `23a80e5f7ca8d0f328ce324ed6f5b0141ff39275`，路径 [RLSEdit/compute_z.py](https://github.com/Euphoria040201/RLSEdit/blob/main/RLSEdit/compute_z.py)。
- WSP-Weather：固定提交 [97f78ff293e0e1d08c044f4aed254bd9b83839bc](https://github.com/AGI-2030/WSP-Weather/tree/97f78ff293e0e1d08c044f4aed254bd9b83839bc)。README全文、controller与辅助代码实际读取；主控仅语义复核与constant-twin/同起点评价相关片段，不宣称逐行审完整个controller。
- wsp-compiler：固定提交 [90f9f4aa60c087e9e13657a148a26fc40fb9c918](https://github.com/ahmedehabb/wsp-compiler/tree/90f9f4aa60c087e9e13657a148a26fc40fb9c918)。static_analysis.py、decompiler.py、lora_compiler.py全文读取；compiler.py与python_mlp.py核对相关实际路径。文件身份另存相邻JSON。

## 2. 不能直接继承的源码保证

### 2.1 近零激活仍能产生显著输出

wsp-compiler的 [static_analysis.py](https://github.com/ahmedehabb/wsp-compiler/blob/90f9f4aa60c087e9e13657a148a26fc40fb9c918/wsp_compiler/static_analysis.py) 将正但不大于1e-9的pre-activation上界也纳入dead-neuron剪枝。下面是纸面精确反例：

设一个ReLU隐藏神经元输入权重全为0、bias为2^(-31)，输出权重为2^31、输出bias为0。所有输入下原网络输出都是1；剪除该神经元后输出都是0。两个数均为可精确表示的二进制幂。因此“很小的正激活”不足以推出剪枝后输出完全不变。这里没有实际调用外部prune，也没有把纸面反例包装成作者库的运行日志。

Hepta需要两个明确不同的验收：精确等价路径必须证明整个输入域上ReLU输入上界≤0；近似路径必须传播下游增益、量化和路由误差，并纳入最终NDU/行为验收。

### 2.2 连续门函数需要声明比较域

[python_mlp.py](https://github.com/ahmedehabb/wsp-compiler/blob/90f9f4aa60c087e9e13657a148a26fc40fb9c918/wsp_compiler/python_mlp.py) 把严格大于和大于等于送入同一门构造。相等点上Python原表达式的真值不同，因此该映射不可能同时保持这两个表达式在所有输入上的精确语义。有限ReLU网络是连续函数；实数域上不连续的精确布尔阈值需要离散输入域、离阈值间距或单独离散算子。

这直接影响HIA：应冻结整数/固定点域、比较边界与舍入，分别验证Core→机器码和Core→权重程序的等价性。只在演示样本上动作相同，不能替代边界语义。

### 2.3 局部可读权重与整网解释有不同条件

当前 [decompiler.py](https://github.com/ahmedehabb/wsp-compiler/blob/90f9f4aa60c087e9e13657a148a26fc40fb9c918/wsp_compiler/decompiler.py) 用聚合的gate统计遍历，但相关W1/W2属性在 [compiler.py](https://github.com/ahmedehabb/wsp-compiler/blob/90f9f4aa60c087e9e13657a148a26fc40fb9c918/wsp_compiler/compiler.py) 实际指向第0层；注意力描述也主要从V/O读取。不能据此认定任意多层神经网络已被完整反编译。

在 [lora_compiler.py](https://github.com/ahmedehabb/wsp-compiler/blob/90f9f4aa60c087e9e13657a148a26fc40fb9c918/wsp_compiler/lora_compiler.py) 中，有限触发/背景向量用于近似ridge拟合。对有限背景的抑制还需要在新文本和后续层上检验；写入选定若干神经元不自动限制其下游效应。记录实际forward、触发搜索、失败编辑、回滚和独立评估成本，才能公平比较。

## 3. Hepta 现在应采用的三种更新

第一种是可精确指定目标的参数写回。固定encoder、样本权重、标签、归一化和原prior后，readout二次目标可直接求解。对输出×特征矩阵W，设

```text
A = lambda I + sum_i w_i phi_i phi_i^T
B = lambda W0 + sum_i w_i y_i phi_i^T
W* = B A^(-1),  lambda > 0.
```

分布式参与者合并未加prior的充分统计，最后统一加入一次prior。新一批的加权特征/目标列矩阵X,Y可用

```text
W_new = W_old
      + (Y - W_old X) (I + X^T A_old^(-1) X)^(-1) X^T A_old^(-1).
```

该式来自A_new=A_old+XX^T、B_new=B_old+YX^T及Woodbury恒等式；要求W_old确实是同一旧目标的解。它没有允许把encoder变更后的旧统计重贴generation。实际实现应使用受控分解/解方程，避免仅凭公式就显式形成病态逆矩阵。历史重复事件、withdrawal及prior变化的精确影响已在原持续目标理论中展开。

第二种是机制已识别的局部结构编辑。Hepta解析h/逆算子、First-Passage、Reset或状态转移的显式结构可以帮助定位错误，并构造具备域条件的候选。验证要同时检查动力学、任务输出、保留集、动作路由和整个执行成本。解析一个状态变量的逆，并未唯一确定全部encoder、belief、模型和policy参数；多参数到有限观测的不可识别性仍须用新数据、结构先验或受保护约束解决。

第三种是明确的表示或函数类扩展。原四种子矩诊断显示同一仿射平方目标已接近其数值最优，剩余差约1e-11；继续改同一线性头通常不能解除这个瓶颈。二次lift、显式因果输入、稀疏专家、adapter或新Cell会改变可表达函数类，必须重新比较泛化、曝光、选择及全部成本。原四seed二次lift任务已提交一次但终态仍未知；本任务没有再次投递替代训练。

### 量化后的实际目标必须单独过门

连续ridge解经Q24舍入后，离散原目标不保证每次严格下降。当前原生受测host的真实路径仍是原CellHeadRidgeUpdatePortV1；其“返回有效候选”本身没有给出这种下降保证。

后继实现已按真实API核验确定最小兼容切口：针对同一原prior、lambda、实际统计和current head，核算候选的完整Q24目标差；严格负值才在strict模式返回候选，等值/增值返回NoUpdate，算术未核实则拒绝并保留实际成本。原polish API的改后words不符合旧payload重算合同，所以不把它们静默塞回旧codec。这一切口在独立源分支开发，尚未执行其回归，也不改变当前受测提交。

## 4. 从接口夹具推进到真实权重执行

已合入的Native Replay入口绑定原始可见TurnStartParams、真实DurableInferenceControl记录、当前artifact/bundle/semantic/head、独立Replay来源及可写Cell owner。完整原请求最多4096字节；终态标签用于监督而不进入输入特征。这条路径覆盖候选提议，普通入口默认安装、长期发布/采用和下一次真实FinalUse仍有独立责任。

最新静态审阅确定现有EventStemDriver接受的是固定numeric32 producer frame及其完整request身份，并执行已产生hidden的ACT投影；它不能通过更改请求ID来接管原Native轨迹。相应后继正在实现实际两份selected shared-base/adapter参数的加载，复用PinnedQ24Projection真正执行权重，通过独立SignedFinalUse、撤销fence和WAL。右侧补零若使用，必须是声明profile的一部分，原请求长度与身份仍保留；超出声明维度直接拒绝。

这能把“用了一个SharedEncoder接口”推进为“实际执行被选中的两个权重payload”。预训练参数的真实来源、自然语言表示质量、独立发行者材料及端到端收益仍需真实材料。数值夹具只用于检验来源/权重/输入/执行对象是否接对。

## 5. 对最终架构的取舍

HIA应承担可核验的数值与调度核心：权重/矩统计的版本、固定精度、溢出/比较语义、bounded loops、owner更新和硬件计划。已知程序可以比较直接机器码与权重程序两种后端；原生算子并不要求先把所有逻辑神经化。两种后端都要核验同一语义和实际成本。

Cell之间首先共享已声明语义的局部特征，通过稀疏路由、批处理和同机驻留组合。跨机传播较粗粒度的专家结果或统计，链上处理确认、来源/版本和结算所需记录，避免把每个神经激活都放上链。自组织需用真实分工、组合收益、撤回恢复和规模曲线检验。

proof-of-useful-work的可支付对象应是独立评价下、计入搜索/失败/验证/存储/通信后的保守净改进。训练事件、参数变化量、solver次数与贡献不能直接互换。旧数据重复曝光以及相同observation的历史encoder成本必须去重；来源使用、模型执行、权重采用和奖励各自仍通过真实owner边界。

近期原NDU有限支持实验已有1246项实际检查，直接值界已有1560项实际检查；它们改进了可验证的组合数值界。当前同环境耦合后继和移动目标异步Circuit推导继续解决局部正确如何组合为整体正确。用户数增加只有在新增信息、有效表示、可用执行资源与验证净收益同时成立时，才可能转化为新模型能力。当前证据支持按这些接口和目标继续建设，没有给出全模型、全任务、全成本优于BP的统一结果。
