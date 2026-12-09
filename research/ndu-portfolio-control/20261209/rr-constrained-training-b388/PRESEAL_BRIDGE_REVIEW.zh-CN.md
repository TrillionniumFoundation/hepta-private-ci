# 实际RR递归NDU与proper-risk训练桥：独立科学审查

本记录只读尚未封版的候选源码，及其所调用的已封RR和原训练/CV接口。没有执行NN、autograd、optimizer或新辅助随机draw。下列hash绑定本次读到的版本；不能把审查通过当作预定preflight已完成。

| 文件 | 审查SHA-256 |
|---|---|
| risk_bridge.py | 6a325c39171d7e16da2a9b512ddc7abc59f23e580a3d68ca2b135dd129062cf5 |
| rr_training_case.py | 0e5d56fe4ee50821a6a68253ac848d048e5126fb85a1acdebcf30d7e108f075b |
| study_preflight.py | 9939ca2daa3cda7638ced5bda207aae00bc15e3409cac963ee45af2a76d8c0b4 |
| bridge_parity.py | 199d9bc9189ec75a36cbcf2195e5809c731b97c9eeb2f08796c9f99f7c6fa5b1 |
| training_step.py | 9d8948e8d3c6e7d1f0039ef53fa9c1df694773f5c930aa8d07b1f7b6a9b55df4 |
| train_state.py | be46a304c20ac3a58538232ef0fdfd3fc5a9e9527d7760335736cbcbb6a390de |
| study_plan.py | 1f5889d2b6ac3d1ffec592ef450f976bc61dd2cbf3febdef1411951754aacfa1 |
| study_runner.py | 32189def20d6f4dd6f3732dab85535cbb54ac668d2312ca32bcf1dc4503d8369 |
| study_geometry.py | 7dde6a44f647a2021609de69701e307eaac8ba82a3851b45227da1c73e748812 |
| study_admission.py | f9ddfe8919d28c7516442b20e5ccb852d13ac5e00c4587389d7de4ca64d1f2c5 |
| PROTOCOL.json | e4ad53321f1515c39209667bc141084021113154ae9706b7d0c1c2d4731064d2 |

## 结论与范围

当前连接未发现科学公式或核心程序顺序阻断。固定000路径的风险law、完整RR树的NDU目标、两个不同文本处理方式、Gaussian CV以及旧λ/更新前risk的dual顺序相容。封版前仍需完整纯组件、所有实际执行入口/冻结选择分析器、依赖准入和原计划的真实bridge preflight。当前审查不构成NN执行授权或约束可行性证书。

## 1. 四个固定首路径为何可用于原风险

每个外生RR树的child count至少1，形状与模型参数、实际生成创新独立；固定(0,0,0)路径存在且按原三shared+STOP转移执行。其路径law与原完整单路径一致，不依赖旁支叶数。四个独立root在给定同一public input和确定encoder下给四个条件独立完整路径。

risk_bridge.select显式只读取每root的000叶和(0),(0,0),(0,0,0)三条真实H score。旁支的core、媒体和text score均不进入risk factors。选路在观察输出之前由常量地址确定；没有按quality、失败状态或形状挑最好的叶。共享确定encoder图只让四个路径的参数导数在同一图上相加，不改变条件独立律。

因此原四粒子完整PP−2PQ+QQ风险及其原target-text-RB/CV可原样应用到这四条路径。RR其它叶继续参与NDU，不能把它们当独立额外风险粒子。

## 2. NDU与risk文本求导不互换

NDU形式调用已封whole-RR objective：每个实际叶先用它真正采样的两头文本和全部媒体计算完整Q的E[1/(1+k)]，再在整棵RR树上做非线性product，最后四root求均值。每个唯一H/text/media factor使用所属root的正确系数；不会用四粒子risk influence替代非线性树系数。

risk选原target_text_RB：四路径媒体固定为已交付量化结果，完整文本概率表与两个pair endpoints保留显式导数，完整Q及QQ保留。该部分不再添加sampled categorical score。Gaussian CV只改变估计器而保持该risk primal。NDU的sampled-text score与risk的RB显式文本导数来自不同的目标表示，可以在线性总loss中相加；并未声称对非线性NDU直接应用旧文本RB恒等式。

combined_head_check逐实际leaf检查NDU解析(one_hot−prob)项，只有四个000叶再加λ乘原risk的完整文本logit_reference。旁支leaf仅有NDU项，符合目标。

## 3. 五梯度preflight覆盖了实质连接风险

每个预定mask的四root中，root0首层N=2、其余层N=1，其它root都N=1，故5个候选outputs、15次core。四条原CV-path reference真实重跑相同000创新后，总共9outputs/27core/5encodes。

所有候选和references完成真实交付后才读取fullQ。parity比较完整encoder、三core packet、STOP、decoder、raw Gaussian、text probabilities、RNG、precodec样本、完整native输出、媒体hash和预算。selected path的H/media/full score也与原reference比较。

五次完整55块梯度分别是reference risk CV、selected risk CV、NDU raw、NDU whole-tree CV、NDU CV+0.5risk CV。风险的全部55块及选中head与原路径比较；旁支两个head必须为None，不能用数值0假装结构不相连。最后核全55块线性相加和全部实际text解析偏导。共享encoder与四次reference encoder导致不同累加图，因此使用明确缩放误差阈值而非无根据要求逐位相同。

这些是预定实际资格门，当前没有把它们报告为已执行。forced shape是连接control，不进入TRAIN/FIT/CONFIRMATION人口。

## 4. λ与训练目标的数学含义

当前每个primal step以旧的Python float λ_t计算

Lhat = Jhat_L + λ_t(Rhat_RB−rho),  rho=0.65。

固定λ、理想混合law和合适可微/积分条件下，两个合格估计器线性相加给该固定λ的首阶目标；同一随机结果被两个目标重用不会造成线性期望偏差，不要求两个梯度独立。λ的类型、固定臂取值和完整dual状态由train_state及调用方核对。

training_step先生成和评价更新前参数，保存完整raw梯度、检查直接文本partial，才执行norm5 clipping和一次Adam；之后使用早已计算并保留的更新前完整Q RB风险，更新

λ_(t+1) = projection_[0,10](λ_t + 0.1(Rhat_pre−0.65))。

最小化W的primal方向与对风险约束的dual上升方向符号正确。λ_t不通过autograd传播，也没有先看本batch风险改λ再称其为相对过去固定的无偏primal估计器。raw_ndu/cv_ndu始终λ0，fixed始终λ1，dual初值1。

必须继续保留两个限定：projection到有限[0,10]使它只是有界dual/惩罚搜索，不能自动强制R≤rho；梯度clip、Adam和有限步骤也没有给出KKT、无偏更新或全局最优。即使精确求解有界dual的max_lambda，其惩罚也只是J_L+10 max(R−rho,0)，原硬约束可行性仍需另证。

另外，TRAIN的30个public inputs确定轮转四epoch，只有条件于当前固定x的新路径创新。逐步估计的是该x的条件目标导数，而不是相对训练历史每步无偏的global ν平均梯度。可以如实称有限FIT人口上的增量优化启发式；不能把这套循环直接用于fresh IID的接受gate。

## 5. 完整参数、Adam与dual恢复

只更新原55块/589968个generator参数；frozen actor/critic与所有buffer身份在每步前后核对。所有raw返回梯度先保存再检查；赋给param.grad后的digest必须相同。所有55块Adam计数恰好各加1；clip前后digest分开保留。

每个15步block存完整model、Adam、persistent/nonpersistent buffers、执行配置、参数顺序、所有已完成case IDs及λ二进制值。restore先走原Experiment完整模型/Adam验证，再核新的完整dual和连续case prefix。block结束还在第二实例实际restore，检查dual、optimizer与完整前缀。坏restore、数值失败或缺失步骤不会通过省略分母恢复成成功研究。

## 6. 人口、信息与后续推断

每次job的完整RR辅助shape在任何新模型调用前由owned streams生成，全部返回/尝试计数与实际shape核对。shape预生成不是提前观察NN；算法必须继续不按shape丢弃cases或调整科学人口。公共输入仅七个原字段，所有实际RR叶完成后才full-Q读取。

四臂×两rep×120更新，共960步；18 FIT和18确认blocks覆盖全部九个固定endpoint。各rep的四臂使用相同path/shape创新，各endpoint确认使用配对创新。两个训练rep不足以估计广泛训练随机性；现协议将120确认及普通bootstrap明确标为描述性，不给familywise或自然泛化证书。实际冻结/选择/分析器还需按其最终源码检查。

FIT经验risk≤0.65仅用于提出模型，低J_L是capped目标选择；不存在通过它自动更新部署incumbent的步骤。J_L值与population W间的单侧Bcap不是梯度gap证明。未来真正接受一步改善仍需冻结新候选后新OS/input-block评价的联合NDU/risk门。

当前四臂能比较NDU raw/CV以及两种risk penalty的行为；没有同预算risk-only训练臂，故若后续报告应避免声称已经优于所有单风险训练方案。该范围不阻断当前明确的四臂探索。

数值目标也须分层描述：实际binary64/Q64 midpoint primal、理想有限RR J_L和population W不同。当前直接partial与primal门只认证已观察数值接线，非全域梯度误差界。原numerical-v5 totality及PRNG/辅助coin理想独立假设继续保留；新数值失败吸收profile没有在这里被悄悄替换。
