# 2026-12-14 持续研究状态：递归 NDU、多输出生成与实际执行

本页更新截至本轮 17:32 UTC（纽约 12:32），用于接续 [早期完整审计](AUDIT_ZH.md)，不覆盖或改写已冻结的旧实验。研究正在推进；本页不是“所有 blocker 已关闭”或“已运行20小时”的声明。没有创建每小时续研自动任务。源码、原始数组、失败收据、独立复算和实际推送分别保留。

## 结论与当前最重要的缺口

encoder 初始化多模态生成状态，再以递归 NDU 控制 refinement、停止和计算分配，在明确状态、信息、效用和预算的有限问题中可以实现，也能证明相应最优值存在。当前已经有实际神经 forward、条件风险 Bellman、已收费的可执行控制器，以及真实树上的效用伴随。尚未得到可训练的通用全模态基础模型、Hepta 的普适优势或完整预算下的可部署全局最优策略。

现阶段最应优先解决的是生成的共同语义质量。在本轮12个小型冻结 residual 模型、21条路径的受控干预诊断中，四模态共同正确及共同一致均为0。这里严格限定到该小型合成模型；不能外推为整个 Hepta 项目或所有历史训练都为0。控制器提高合成代理净分，不会自动修复这个缺口。末层直接修复已经实际完成并独立复算：IID共同正确率从0升到约0.46%，OOD仍为0且净分下降。原始输入的解析结构基线约99%共同正确，下一步以相同数据的raw/z探针定位表示与读出瓶颈。

## 1. 仓库审计范围与项目既有进展

起始固定主树12,550个blob、5,803个heads快照及40个模块绑定已完整清点，但未逐行审阅所有文件，也未逐分支复现全部实验。2个production登记不能换算为“完成5%”。主线已有共享encoder/stem、NDU规格与有限递归、Hepta状态、MP1预算/反馈owner、Bellman表格原语及限定weight edit，不能说项目只有文档。

本轮持续复核主线到了 fcc0dc0884ac35ffb1685f84a2d038536606ffb8。最近 c88→fcc 的12个可达提交净改两个Planner文件49行，没有改变神经生成或NDU实现；该增量只做源码检查，没有冒称重跑Windows/Rust测试。见 [最新主线增量](neural/v2/runtime/MAIN_DELTA_FCC.md)。

还直接审阅了 NDU 上游最新理论源及活跃训练分支，而不再只依赖旧摘要。UPA是有条件的价值逼近；当前NDU-RL稿已撤回超出一般RL的严格分离主张；真实Qwen LoRA更新已经存在，但单seed最终正确概率仍很低，强采用确认也没有证明主方法优于近oracle强基线。具体版本、读取范围、未重跑的实验数值与接合约束见 [上游审计](neural/v2/runtime/UPSTREAM_NDU_AUDIT_20261214_ZH.md)。

## 2. 已实际完成的新神经结果

所有下列数值来自小型合成任务，原base每个11,512参数，训练seed只有11/23/37三个；12个core×arm行不是12个独立训练seed。U=.55mean(exp(-loss))+.45prod(exp(-loss))不是人类质量或成功概率。

### 2.1 便宜控制器：IID改善成立，OOD回退仍未建立

新版控制器在冻结生成器上直接求解ridge，改变了昂贵critic的实际费用结构。新数据分离训练、选择、gate及持出test/OOD；旧gate失败后封存的810404/810505没有打开。

| 策略 | IID test相对重新选择的强fixed，12模型均值 | 正模型数 | IID平均MAC |
|---|---:|---:|---:|
| 旧critic | -0.00080172 | 0/12 | 见完整结果 |
| text_open | +0.00083179 | 12/12 | 14,115.02 |
| all_open | +0.00067773 | 12/12 | 15,705.13 |
| text_feedback | +0.00088457 | 12/12 | 14,064.25 |

这是真实执行并扣除查询MAC后的比较，不是事后退还critic费用。独立NumPy审计核对61个清单成员、294,912条策略请求及全部保留账本；浮点64重放argmax没有变化。36个能从原失败ZIP完整恢复的成员与正常transport replay逐字节相同；replay不是新独立trial。

OOD上，text_open和text_feedback相对直接STOP分别平均 -0.00269766、-0.00215597，均12/12为负。all_open/选择后部署的某些均值为正也主要集中于一个训练seed；不能声称可靠OOD回退。反馈与open同时改变特征、函数类及费用，差额不是纯粹的信息价值。见 [完整v2结果](neural/results/control_v2/)。

### 2.2 Critic精确折叠：真实省算，质量和动作保持

既有critic的重复输入块可代数合并。实测12,288条策略轨迹一致，质量及生成动作MAC差为0，独立核对35,596次score查询。IID平均查询MAC少约1,942.319，按固定κ对应净分增加约0.001059293。该结果减少执行矩阵工作，注册参数总数并未降低，也没有以MAC节省冒充墙钟提速。见 [specialization结果](neural/results/critic_specialization/)。

### 2.3 迭代交换与语义代理

同权重下切换latest/initial-only读取，9条不受影响路径严格相同，12条混合路径只允许第二次更新的模态变化。独立重建损失与效用通过；虽然检测到实际输出变化，24个主要组的同时Hoeffding区间均包含0，没有建立语义收益。

固定64模板的因素decoder由另一程序重新实现，4,032次argmin一致。随后固定一个不读输入的训练分布常数基线，OOD均值U约0.54284263，高于Hepta初始输出约0.52773476及ordinary约0.52652181。标签可见、无费用的21路径oracle在三seed平均上仍低于该常数基线，但不声称每个checkpoint/请求都被支配。这个基线是预先声明的后续诊断，不被混入原确认门。

代理U的数学边界、充分正确阈值及“更厌恶风险仍可偏好模糊平均”的反例已写出。共同一致也可能共同错误。见 [intervention结果与分析](neural/results/intervention/)。

### 2.4 末层直接解：IID代理改善，语义和OOD没有闭合

新CPU合同完整运行12组模型，源程序33.150895秒、GNU time墙钟35.50秒，54个产物完整收回。只改四路24→D末层affine共5,200参数，非affine张量哈希不变；拟合的是固定变换目标下λ=.001的残差ridge子问题。它没有直接求解原NDU全局最优参数。

| 新旧模型比较，均12行均值 | IID净效用差 | IID共同正确率（原→修复） | OOD净效用差 | OOD共同正确率 |
|---|---:|---:|---:|---:|
| 同为STOP | +0.04507799 | 0→0.455729% | -0.00418249 | 0 |
| 同一旧fixed路径 | +0.04591832 | 0→0.406901% | -0.02218627 | 0 |
| 双方各自从select重新选最强fixed | +0.04918968 | 0→0.439453% | -0.01455195 | 0 |

最后一行IID为12/12正，OOD为10/12负；不能据代理提升把末层修复写成语义或OOD成功。独立审计重新生成7,168个原数据请求，核对48个ridge解、1,548,288个portfolio、6,193,152次因素argmin、456个神经hook及48组CPU账。F64与原F32有13处近边界argmin差异，完整保存regret/数值比较容限，没有隐藏为零差异。最大U误差2.7315e-7、weight解差3.1131e-13。

审计器曾遇两处实现错误，原失败源码/JSON和无阈值变更的修复收据均保留；没有改科学runner或重训。[CPU原结果与审计](neural/results/decoder_affine_cpu/)

### 2.5 原始输入能恢复信息，尚不能证明encoder保留信息

预冻结的已知64因素字典与噪声模型，对512个IID/512个OOD输入分别识别507/505个正确共享因素，即99.0234%/98.6328%。固定64支持均匀先验用于两种split；没有偷用仅四个OOD标签的先验。60支持版本在OOD共同正确为0，说明支持限制本身影响结论。

这是已知合成结构的解析posterior诊断，不是训练得到的组合泛化，也不是免费基线。字典搜索、RSS、三档噪声积分和CPU/内存费用单列。Q256为事先固定主值；Q64/128/256的MAP全部相同，量化cell积分仍未实现。四输出来自同一因素使agreement=1是结构事实，正确率另核。

独立程序核对5个原清单成员、786,432个似然数值、6,144个posterior决定、4,096个portfolio和12,288个旧模型配对，0个argmax差异。该输入基线和新affine实验的数据seed不同，不能直接把两个百分比差当作因果效应。[原输入证据](neural/results/input_semantics/)

## 3. 递归 NDU 的实际闭合部分

### 3.1 真正的条件递归与同终时结算

实际73节点神经树使用一个请求内不变的60状态隐藏目标、已知posterior及独立生成coin。324个模型×噪声×风险×预算组的Bellman递归与完整可行策略枚举相符，最大差在浮点舍入量级。固定η的tower性质得到核验；变化η时不能拍平成一个终端CE。

原STOP会按停止深度结算隐藏风险，随后冻结固定T的诊断将STOP解释为输出不再变化、等待同一终时结算。这个版本不收新增等待延迟费，是估值诊断。修正引起的某些值变化约0.00135–0.00154，远大于这棵树中小的后续反馈收益，因此两者必须分开。

主要增益来自依输入选择一条预先承诺路径。相对于免费准确的条件open-loop oracle C，未来coin适配的D-C很小；sigma=.20下部分组的平均收益折算为额外查询MAC上限还不到1。该结论只限制超过C后的增量。真实廉价策略B可能低于C，D-B=(D-C)+(C-B)，不能用小D-C证明付费计算普遍无用。

完整原始与固定T结果分别见 [recursive](neural/results/recursive/) 和 [fixed settlement](neural/results/recursive_fixed_settlement/)。枚举器本身每输入297,216 MAC，超过部署预算；不冒充免费在线planner。

### 3.2 实际树上的固定策略伴随

已经对全部10,368个请求策略计算真实递归效用对终端U的导数。6,912个共同η实例的flat-tilt权重一致，最大差4.44e-16；权重非负、总质量1，324个预定方向的有限差分最大误差7.17e-11，物理费用账差0。变化η下，拍平到根η或终端η确实会改变权重。

这关闭的是固定策略、概率律、费用及状态下的dV/dU。[算子](recursive_ndu/recursive_adjoint.py) 和 [实际审计协议](recursive_ndu/NEURAL_ADJOINT_PROTOCOL.md)。

### 3.3 H2真实末层参数链已实际通过

同一固定T策略下，seed11的Hepta/ordinary×latest/initial_only、32请求、三个η profile，共12cells与384请求策略，已经把dV/dU链到真实5,200末层参数。独立NumPy/SciPy重建全部73节点，源Torch CPU核验state，且新逐模态loss与冻结double公式核对；原递归NPZ只有U，没有冒称重放了原loss数组。

预定10方向×2步长的7,680请求检查和240均值检查全保留，最大误差分别1.8631e-11/1.3043e-11。保存全部62,400个均值参数导数，科学程序3.926011秒。目标是32个请求各自条件NDU的算术平均，未再套一个跨请求CE。

这仍是固定policy/posterior/coins下的末层子空间，训练步数0、policy重优化0。encoder/core/First Passage/mean-reset/first heads和共享状态完整链正在扩展，不能把上述结果写成全模型梯度或质量改进。[H2协议](recursive_ndu/H2_HEAD_VJP_PROTOCOL.md)

## 4. 新的证明与方法论约束

| 已完成内容 | 具体结论 | 没有由此得到的结论 |
|---|---|---|
| [belief误差参考](recursive_ndu/BELIEF_ZH.md) | 有界效用下CE对TV误差的显式界、有限TV球最坏值与误差传播 | 真实learned belief已满足某个TV半径 |
| [信息与计算价值](recursive_ndu/INFORMATION_VALUE_ZH.md) | 固定η下VOI为零的共同最优动作判据，PI/TV/MI上界；变化η分解信息时序重定价；XOR说明零新增Shannon信息仍可有正计算价值 | 自产self-critic自动取得新的外部证据，或上界器免费 |
| [概率校准](recursive_ndu/RISK_CALIBRATION_ZH.md) | CE_eta(log q)在无限制有限分布上的最优q∝p^(1/(1+η))；明确改变reward可恢复proper性 | 原风险训练默认给出校准posterior，或该变换保留原风险目标 |
| [有限状态与预算](recursive_ndu/MODEL_WELLPOSEDNESS_ZH.md) | 用6个实际checkpoint给出全有限输入实数模型的状态界；有限Bellman值存在；最高预算允许eager4步165路径、deferred6步5461路径 | 两步实验已经全预算最优、机器浮点全域认证或无限时稳定 |
| [四路耦合可识别性](recursive_ndu/COUPLING_IDENTIFIABILITY_ZH.md) | Pε四比特族全部1–3阶边缘相同而四路组合最优动作相反；均值/协方差不足；精确有理数证书确认η8的风险排序反转 | 低阶配对数据可以自动恢复任意四路效用，或未知动态joint law已被识别 |

这些证明和有限数值见证是实际完成的研究工作，不能算成神经训练收益、更多独立seed或真实基础模型实验。风险参数变化时，费用、信息时序与概率训练的语义尤其不能在不同公式间混用。

## 5. 当前继续推进的实验与真实模型接口

**最终才解码。** 冻结代码与审计器已经完成。Kaggle原lazy身份仍为reconciliation-required/HTTP_ERROR，没有kernel/version；不重复execute，未取得真实GPU结果。[协议](neural/lazy_decoder/PROTOCOL.md)

**冻结表示的因素探针。** 新协议比较六个独特base encoder的z12与原始raw208；线性/小MLP两档、三个初始化，共42个probe，固定20epochs并分离训练/select/test/OOD。相同新heldout重算原STOP作配对；所有模型选定后才生成持出。源码和协议已随c59cbce冻结发布，新Colab T4 request已正常提交，仍等待真实完成与101件产物，不能把提交当GPU成功。探针失败只能说明这个有限函数族的可读出性不足，不能证明z没有互信息；解析字典renderer也不能冒充学得alignment。当前没有该新实验的结果。

**真实开源生成器接口。** 固定MUNI 581bcab的原FlowSampler/FlowDecoderAdapter源码，实际完成384个配置、1,536次snapshot恢复；最终张量全逐位一致，上游和游标各3,168次denoiser调用。科学程序1.241174秒。使用真实Torch/einops与确定性fixture权重，未加载pretrained checkpoint，不能当作自然媒体生成质量。

随后实际连接已有HIA query_guard.so：16个冻结配置中128次原生调用，64次拒绝均未执行网络、64次准入驱动132次网络调用，所有输出仍与原上游保留数组一致，科学程序0.602743秒。它是NFE维度的原生准入桥，不是HIA张量图或墙钟提速证明。[迁移审查与接口](real_backbone/REAL_BACKBONE_MIGRATION_ZH.md)

真实MUNI公开权重的revision、1.316GB体积和SHA已查明。已优先检查Colab CPU：其32MiB文件合同不能存该cache，接口也未给出独立内存加载的RAM下限。冻结正常ROG CPU/mmap只读清点，不修改云限制，不把fallback写成云实跑；目前没有下载/加载完成证据。新神经训练仍优先Colab。现有公开MUNI配置没有视频输出，四路自然媒体任务仍是开放验收。

## 6. HIA 的实际位置

HIA已经在严格限定的整数/bool动作选择和查询预算核上完成直接机器码、真实native replay；其中四参数query guard取得限定Core/x86/ELF模型的全输入精化证明。该证明不自动升级另一个11参数signed selector，更不覆盖整个张量训练系统。

合理的近期接合是可复核状态/预算接口、合法动作筛选、固定点选择、未来经单独验证的CE/伴随/线性求解算子。当前发现接口能返回安装manifest，但本轮backend/language/validation详情读取超时；本次没有新增HIA编译或adoption。[本轮发现范围](neural/v2/runtime/hia_current_discovery_scope.json)

HIA是否能带来端到端优势仍须由相应tensor/GPU、内存、数值、反向及计时证据说明。语言不能补足丢失的语义信息，也不能将有条件有限最优解变成未知大模型的全局训练算法。

## 7. 距离原目标仍开放的验收

| Blocker | 当前状态 | 继续关闭所需证据 |
|---|---|---|
| 原始输入→充分任务状态 | 解析64字典约99%正确；冻结z探针待执行 | 真实输入的条件信息保留、概率校准与持出决策质量 |
| 多输出共同语义 | 末层修复后IID共同正确仍低于0.5%、OOD为0 | 共同正确、时序/实体一致性及独立真实媒体评价 |
| 递归价值计算 | 已闭合本有限H2参考及固定T修正 | 未知/学习转移下的误差与部署代价 |
| NDU→真实权重更新 | dV/dU及H2真实5,200末层VJP完成；尚无该目标更新 | 完整共享参数链、固定目标训练、持出改进 |
| 动态控制净收益 | v2 IID改善；OOD、普适优势开放 | 独立训练seed与任务，STOP及强fixed同报，完整费用 |
| 执行优化 | critic代数折叠已实测；lazy待结果 | 同输出/同轨迹、各策略共同优化、同步耗时/显存 |
| 全预算最优性 | 已清点完整动作范围；旧协议明确H2 | 更大范围的准确参照或可验证误差界，计入求解成本 |
| Hepta特异优势 | 未建立 | 强普通core、相同参数/资源与多任务消融 |
| HIA全模型训练/推理 | 已有原生核实际接入MUNI接口预算准入；其他开放 | 对应真实算子与模型的编译、数值、反向和执行收益 |
| 云任务生命周期 | 大部分实际结果已收回；个别reconciliation/cleanup开放 | 原身份正常inspect/collect/release或权威retirement证据 |

原combined-v2的32MiB归档失败已保留，后续transport replay完整回收且身份不算新试验；原身份被权威inspect标记retired/remote-absent。recursive/specialization原身份在16:56:18 UTC经正常inspect取得assignment_count=0、RETIRED_REMOTE_ABSENT证据，历史输出保留，没有远端修改，也没有冒称此前release callback成功。Colab正常evaluate重新显示三个候选ready且assignment为0；Kaggle lazy未知身份仍单独保留，不得重放。

当前推进顺序由这些证据决定：先把语义生成、真实参数导数和可执行费用打通，再扩大任务/时域；不以长时间空跑、更多同分布噪声或不断换代理分数来宣称接近基础模型。
