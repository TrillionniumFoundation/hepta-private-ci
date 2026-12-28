# HCSN 架构独立审计（2026-12-28）

## 结论与范围

当前最有任务证据的可直接编程组件是 **compact projective HCSN：原始事件历史 → 正矩阵信念递推 → 精确预算有限策略权重 → 类型化 Cell 读出**。最完整的大规模共享事件骨干是 **input-conditioned two-state HCSNStem**。前者已有窄域物理、预算、状态和动作证据；后者已有真实三档权重、完整 latent、前向、编辑、恢复和 GPU 数值资格，但尚无稠密主体的正向任务贡献或扩大参数量收益证据。

本次读取当前 GitHub 固定对象，没有重新运行远端 GB 工件；报告数字来自已保存原始运行记录。部分 qualification JSON 已直接读取并与源码核对。251 个名称含 HCSN 的 branch 经四次分页枚举（100、100、51、0），不等于251分支逐文件审计。

| 对象 | 本次 API 核对 HEAD |
|---|---|
| hepta-private-ci main | `a09f6a410113eea200c5d4651d1c61d8dc7e0fea` |
| research/hcsn-rsi-stem-20261227-49878 | `143a05e75e0c2bc3bb2b7d23196316dff5968eb0` |
| research/hcsn-direct-programmed-20261227-7ccdb09f | `f96ac595e14585f6d0046560e5a5497211817065` |
| research/hcsn-paired-renewal-20261225-bb0f | `26cec04b62cdc4e0b3fc9ac36dfd188e67f01d82` |
| research/hcsn-independent-audit-20261225-eff61133 | `a35a68359871462c6526982ac76f621de8af5f38` |
| fix/hcsn-material-inputs-20261228 | `55cbc64fe18be113759c03a875c8c4f9d48c2348` |

main 文档不能代替读取后续直接编程分支。材料分支提供 durable pin/current snapshot 恢复前置组件，未关闭普通 Agentd provider 的启动、模型选择、发布和持续激活。

## 不同三档系列

| 系列 | 0.1B | 0.5B | 1B | 方法与边界 |
|---|---:|---:|---:|---|
| RSI 历史事件模型 | 100,780,041 | 503,599,113 | 996,582,409 | 真实数据、局部显式导数、有限差分、ridge 与 GPU 拟合；不是纯知识 CPU 赋权 |
| main direct_stem | 100,824,092 | 503,687,196 | 996,692,508 | CPU DCT/排列/解析 bias；七个四维坐标 probe；完整 GPU 功能资格 |
| direct-programmed 分支 | 100,807,692 | 503,654,412 | 996,651,532 | CPU 编译12条线性规则至保护子空间；36个非零规则系数；后续 projective 模块另计算真实信念/预算 |

另有 main 四标量格点场99,550,567/498,550,119/998,191,653参数，是 moving-implicit 插值控制组件，不是 dense event stem。以上三档早已存在，重复写同一DCT权重不是新进展。

main direct_stem 的实际 F32 NPY 总字节403,322,992/2,014,812,272/3,986,869,360，构造收据记录 CPU、Torch未导入、forward_calls=0、optimizer_steps=0。原路径：Pocket4 `/home/alex/hcsn_direct_c7da57679085/models/{0.1B,0.5B,1B}`。manifest SHA分别为 `c66770794b9e197677d8e43bf996466c7853e254d4507988b661f2087361b55c`、`9e48b7a60f8d9eac98f5240f4d80238af743a3bd3c931d153becc04c102a0b19`、`cddaf10db9f1777ae98ad6207e9f95698c7668cbbedad9695ce529e28135631b`。本次没有重新盘点远端文件。

direct-programmed 的三档纯解析父工件路径：Pocket4 `/home/alex/hcsn_direct_7ccdb09f/campaign_v1/models/{0p1B,0p5B,1B}`。GPU Python（已从LAUNCH_DECLARATION实际读取）：`/home/alex/.local/share/heptatrader/laya-runtime/venvs/20261021-rocm714-torch213-transformers5202/bin/python`。源码根：`/home/alex/hcsn_direct_7ccdb09f/format_checkout/tools/hcsn/direct_programmed_stem_20261227`，入口runtime.py的DirectStemRuntime。

## 候选比较

### 输入条件化两状态 renewal HCSNStem

真实源码包含input projection、每层drive/time/gate/out四个稠密矩阵、残差、完整latent和角色头。层数/宽度24×1024、30×2048、38×2560。每通道boundary b与ready a满足 `a_dot=0.5−(0.5+hit)a`、`b_dot=0.75((3call+9put+4ahit)/16−b)`。

同层旧boundary不反馈同层当前速率，这是affine scan成立的结构限制，不能继承一般Brownian first-passage/QVI或三状态移动边界全部理论。流式状态O(LD)，便携parallel scan为O(T log T)工作/O(log T)深度，当前仍有O(LD²)稠密计算；内部时长是模型时间。

所有张量被实际调用，但输入投影仅32维，第一层drive/time/gate至少存在`3D(D−32)`个实数模型不可辨识方向。参数数、生成器自由度、可编辑槽位、已有知识和任务维度应分别记账。main七族头仍为4维坐标probe。ACT头CPU旧锚点保护编辑和GPU +0.03125目标位移已做过，有限锚点保持不等于全旧任务保持。

### 四输入格点与紧凑场

signal/target/uncertainty/budget四维规则场增加插值分辨率。1,438参数compact直接表达相同已知规则，同机1,694输入/2,688状态步中，compact step中位241.065µs，三档格点853.507/882.140/913.135µs，compact误差也更低。

独立二阶控制任务格点drive成本约0.20121，零动作0.171136，phase读出约0.32594。新324参数预算候选平均略优于零动作，但胜/负4/12，反转、切换、斜坡均失败。应保留作数值控制/HIA专用算子，不能作为整个语义foundation的最优架构。

### 保护子空间 direct-programmed dense

E为32维列正交嵌入，P=I−EEᵀ，残差输出位于P，语义读出沿E。故逐层Eᵀh_L=x，规则读出等于已知Bx。这个保护结构也从代数上阻止dense非线性状态影响这些语义输出。正交probe随历史变化，不证明任务收益。

fft_dense_out保留原dense out、其他DCT支路用FFT，三档固定GPU负载中位时间改善约1.185/1.584/1.575倍。全因子化0.1B的hidden差0.003781/0.026182超过2e-4门槛，已拒绝；FP32投影消去与RMS放大说明实数因子等价不是机器等价。

### 最新 compact projective stem

`projective_model.py`只接收六维原始Q24 action/observation/duration/power/resource/budget，输入没有posterior。内部利用CPU写入事件矩阵计算`z'=z F_(a,o)`、`p=z/sum(z)`，再按已编译alpha与精确整数费用选有限预算政策。固定已知两态规律，最多64事件、H≤3，政策数1/3/19/723；不是未知世界模型。

直接读取compact原始JSON复核：350轨迹、1,888事件，posterior最大差4.440892e-16、根价值差1.110223e-15，预算/动作不一致0，HIA native整数oracle差0/1888，native对FP64累计差3.291202e-7，11项checks全true。

直接读取memory ablation JSON复核：reset belief而保留账本/价格/期限导致127次动作改变；条件Brier增量0.0478186638，条件决策regret0.00207053254。64条固定hold历史中，仅最后观测预测器的最优Brier增量下界0.0422257004。证明的是已知模型状态必要性，不是学习或业务泛化。

三档各1,120事件的compact/lane/full动作全同，dense最大Q24重构偏差64/104/124单位。64事件组full中位0.71567/3.06564/4.94578秒，compact约0.006469/0.008241/0.006626秒。已读0.1B原始JSON明确`dense_semantic_quality_gain_proved=false`和`canonical_q24_identity_proved=false`。当前任务默认走紧凑语义算子更有证据。

## 已有成果及本轮可做缺口

r2/knowledge已有46单位/校准项+19算法，260个F64权重、105非零、2080字节，7,320数值比较、128顺序编辑、24种编辑次序及冷恢复。键集合固定65列，编辑已有列。直接读取typed_knowledge.py证实：21–25行从catalog冻结_NAMES/_ENTRIES/_BASE；127–129行未知key拒绝；209–212行propose_edit拒绝不在_ENTRIES或不可编辑的键。Git blob为`20da7d3873526b2cfd904b5b32dc04ba5e929776`，catalog.py blob为`d134a437060f5b8cfdb053e92ef5c04d976d4d0d`。它不是构造后任意新key/value长期可寻址权重记忆。

projective/MEM仅两维Markov充分状态、64事件合同；没有任意新实体事实写入、查询、删除、长干扰保持的通用关联记忆。**建议本轮增量：构造后独立生成未知key/value→CPU直接写入真实权重→跨大量干扰检索→冲突/撤销/跨scope/冷恢复→与三档既有完整骨干组合测试。** 显式字典基线必须保留；若由调用者提供key字符串则不能声称开放语义grounding或密集主体提供了记忆收益。

r2/provider_v2已有精确有理数历史费用、SQLite状态/响应原子事务、request_id幂等、真进程提交前后崩溃恢复、generation1→2→3目标回滚并保留物理历史。r2/parameter_field已有多Cell图度量、共同残差Schur解、真实KnowledgeBank成本编辑及数值修复，不应重复当首次成果。

## HIA具体缺口

f96ac595的hia_lowering_audit绑定已安装清单、原Core/object/ELF与Hepta e8e4620源码。生成后端能执行Bayes Q24，但独立SafeCore checker缺`int.mul.checked`和`int.div.checked`，机器decoder拒绝原ELF unsigned MUL/DIV。共58 Core操作、7 checked MUL、3 checked DIV；先行MUL拒绝遮住DIV，延长solver时间无助，all-input refinement仍false。

后续需要Core unsigned u64语义、x64 RDX:RAX MUL/DIV及别名/overflow/divzero/undefined flags、最终ELF绑定、非法输入abort和内存/栈/ABI/终止义务；不能只改allowlist。候选checker验证、安装升级、服务采用分别验收。

## 研究决策

复用既有参数，优先扩充可验证的新知识和真实任务。若仍保留EᵀP=0，沿E读出的头永远不能利用dense动态；必须显式改变任务耦合，再做旧能力保持与compact/full消融。长期记忆模块可关闭独立窄缺口，却不能代替自然语言、多模态、未知规律获取、十一角色正迁移或模型规模收益。RSI应保留模型×改进器2×2和独立未来任务，不能以版本增加、自测通过或更多参数代替自主改进。

## 精确来源

- [main架构](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/research/hcsn_foundation_20261227/ARCHITECTURE.md)
- [main构造源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/tools/hcsn/direct_stem_20261227/program.py)
- [main消费者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/tools/hcsn/direct_stem_20261227/consumer.py)
- [main构造原始收据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/research/hcsn_foundation_20261227/direct_stem/construction_receipt.json)
- [main独立direct审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/research/hcsn_foundation_20261227/direct_stem/INDEPENDENT_REVIEW.md)
- [main格点/compact结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/research/hcsn_foundation_20261227/RESULTS.md)
- [main分支补审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/research/hcsn_foundation_20261227/BRANCH_FOLLOWUP.md)
- [RSI真实模型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/model.py)
- [RSI冻结评价JSON](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/EVALUATION_RESULTS_v1.json)
- [direct-programmed总报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/REPORT_ZH.md)
- [最新projective报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/dynamics/projective_stem/PROJECTIVE_STEM_REPORT_ZH.md)
- [projective真实源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/tools/hcsn/direct_programmed_stem_20261227/r2/dynamics/projective_stem/projective_model.py)
- [dense真实adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/tools/hcsn/direct_programmed_stem_20261227/r2/dynamics/projective_stem/dense_adapter.py)
- [compact原始qualification](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/dynamics/projective_stem/campaign_v2/compact/QUALIFICATION.json)
- [原始记忆消融](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/dynamics/projective_stem/memory_analysis_v2/MEMORY_ABLATION.json)
- [原始0.1B dense资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/dynamics/projective_stem/campaign_v2/0p1B/QUALIFICATION.json)
- [模型/解释器启动声明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/dynamics/projective_stem/LAUNCH_DECLARATION.json)
- [knowledge已有结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/knowledge/KNOWLEDGE_REPORT_ZH.md)
- [provider v2合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/provider_v2/DERIVATION_ZH.md)
- [HIA lowering审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/dynamics/hia_lowering_audit/AUDIT_REPORT_ZH.md)

本文件供父任务整合，尚未发布；对应读取副本在同级hcsn_audit_sources/。
