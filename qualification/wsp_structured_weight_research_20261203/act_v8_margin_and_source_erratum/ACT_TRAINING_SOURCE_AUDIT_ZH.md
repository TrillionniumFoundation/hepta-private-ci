# 真实 Laya 当前 ACT 训练与推理链：完整源及候选身份审计

本审计获得了真实当前适配器对应的完整候选清单，并将它与实际源码分支、原始基座配置和已完成的42行头诊断联系起来。结论是：**当前候选使用 v8 的独立 ACT 训练与冻结温度研究推理；原始两通道 argmax 不能替代这个研究接口。源码标签约定没有反转。** 本次只读文件、核字节和静态审阅，0训练、0模型前向、0参数修改、0交易。

## 1. 实际候选身份已经闭合

当前完整 `candidate.json` 为219353字节，SHA256 `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9`。它来自已观察的 pocket4 最新 completed job 的 artifact 目录，经四段同 version token 的原生只读字节接口完整恢复，每段有独立SHA，末段 EOF，合并长度一致。

去掉 `candidate_id` 后，按排序键、紧凑分隔符的原JSON规范编码得到摘要：`8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`，与清单内 candidate_id 相同。适配器摘要为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，与本轮 ACT 头诊断使用的9988字节完整适配器相同。

原父候选为76d6b1bf…，原父 adapter 为52adec4b…；父 artifact 只有 scorer 适配器，没有 ACT 因子。当前 manifest 记录的 ACT 相对父有效增量基准因此为零 B 初始化，而不是任意猜测的当前权重球心。

完整旧安装配置仍声明 objective v1；这不能推翻实际当前 candidate 的 objective v8。实际源 `resident_train.run_job` 接收job中的目标，按v1至v8选择分支；预测也根据候选清单中的目标分派。把旧安装配置当成当前训练版本会得出错误解释。

## 2. 当前训练流程及标签

完整 `resident_train.py` SHA为cfea9653…，与之前只保存了片段的同一原件SHA一致。本次补齐了训练v2至v8、闭合数据来源、研究推理和预测模块，未用旧12臂研究脚本的自定义训练循环替代它。

当前manifest记录如下。这些是历史执行证据，不是本次重新运行的结果。

| 项目 | 真实候选记录及对应源码 |
|---|---|
| 目标版本 | `heptatrader.laya-resident-objective.v8` |
| PRICE阶段 | 32个独立行、64步，连续4轮；该阶段关闭ACT参数 |
| ACT阶段 | 40个闭合行，20正确、20错误，20对、4轮、80步独立ACT optimizer |
| ACT标签 | 冻结父模型PRICE的第一索引argmax与已观测target_class相同为0；不同为1 |
| 两通道语义 | 0为ACT，1为ESCALATE；不是BUY/SELL或Call/Put |
| 损失 | `.1 * CE(action_logits / T, (~parent_correct).long())`，两行mean |
| 固定温度 | T=2688.9150390625，由冻结训练父ACT margin的P90确定 |
| 优化器 | 独立ACT-only AdamW，lr=.0001、weight_decay=0、gradient clip=1 |
| ACT更新范围 | 参数名含`.act_head.`且以`.A`/`.B`结尾；PRICE和encoder梯度被拒绝 |
| 候选保留 | 每步检查相对父有效矩阵范数；失败同时回滚参数与optimizer状态 |
| 历史调用记录 | ACT阶段20次encoder、80次head；同步wall约26.2247秒 |
| 实际历史后端 | PyTorch2.13.0+rocm7.14.0，ROCm7.14.60850 |

`resident_action_v2_closed_source.collect_parent_closed_train` 从原计划、预测和outcome中验证父ID、预测/结果摘要、截止时间、因果输入、价格分类目标、原parent_probs及Brier一致性后生成父正确性标签。`resident_closed_action_training` 固定一正确一错误的互不重复配对。没有依据ACT自己的输出反向产生标签的源码路径。

这说明**标签路由在源码中是明确且方向一致的**。本次没有重新取回并资格全部40个原始预测/outcome文件，所以不能额外声称独立证明了所有训练标签的数据真值。

## 3. 当前 P64 rank1 能改变什么

`resident_model.MaskedActionLinear` 保留原256→2基座层，输出为：

\[
z_{current}(h)=z_{base}(h)+B(Ah_{0:64}).
\]

A有64个参数，B有2个参数，共66个ACT因子参数，对应最后一层128个有效矩阵坐标。当前总2379个可训练参数还包括PRICE的scorer适配器。W1、两层bias、最后一层剩余192隐藏列、encoder和其余原始参数均不由这个ACT optimizer更新。

源码以随机小A、零B初始化新ACT适配器。候选 `changed_by_tensor.A=35` 只是该次训练初始化到结束的记录。独立父artifact验证明确把A changed count记为null，因为父artifact没有A；不能把35描述为独立核验的“相对父artifact有35个A字改变”。原清单对最终有效矩阵记录128坐标改变、最大绝对差约0.0002941147，B的2个变化有零初始化基准。

大正raw margin及当前小有效编辑域的数学可达性证书依然有其范围，但它们只能说明所定义的raw argmax或具体解析域。知道实际v8研究规则后，不能未经桥接就把raw正margin直接称作实际研究建议必为ACT。

## 4. 表示、dtype和置信特征

`upstream_laya_common.DecisionAgent.forward` 的表示路径是encoder隐藏状态、type embedding与head layers，然后直接取 `h[:,0].float()` 的768维向量。这里不是平均池化，也没有另行RMS归一化。追加的四维为PRICE softmax的top1、top1−top2、归一化熵、类别数/255；7分类时最后一项为7/255。

置信特征从 `logits.detach()` 计算，ACT损失不会沿这些置信特征反传进PRICE scorer。resident base本来已冻结；ACT-only阶段还单独关闭并检查PRICE参数。非autocast时输入转到ACT W1的dtype。

原基座 `rl_agent_config.json` 472字节、SHA25061739…，与完整base manifest的对应条目逐字相同。原配置写明wrong ACT成本3、ESCALATE成本.5、AMP bf16。完整base manifest的规范摘要24a87544…等于当前candidate.base_id；它声明模型文件SHA9d628fd9…及643835514字节。本次只核manifest与小配置，没有重新读取或执行完整321M模型。resident加载器则采用显式FP32运行profile，将存储权重适当拓宽到FP32。不能把原预训练AMP、实际resident ROCm、原CPU Torch capture和本轮显式NumPy profile混成同一后端资格。

上游完整ACT预训练loop及其15987次更新未在本审计中重放。配置摘要中的训练次数和epoch不是该训练算法的独立复现证据。

## 5. 必须追加的解释纠正：raw argmax 与 v8 研究建议

实际调用链是 `resident_predict.predict` → `resident_training_v2.action_inference` → `resident_action_v2_research.v2_action_inference`。

当前支持的冻结profile下，源码先把有限两通道logits转成float64，按`abs(z0−z1)>10T`判OOD，计算`softmax(z/T)[:,0]`。当概率至少5/6时给 `RESEARCH_ONLY_ACT_CANDIDATE`，否则为 `ESCALATE_RESEARCH_ONLY`。OOD覆盖为 `ESCALATE_OOD_ACTION_LOGIT_SHIFT`；无双类训练支持则只ESCALATE。该分支没有额外action mask、概率clamp或raw argmax门。

旧冻结的210行诊断仍正确记录：五种表示的raw argmax均为ACT，固定current-RAW正确性代理成本123，而常量ESCALATE成本21。它没有做v8 softmax接口重放，也没有按实际v8规则报告交易行为。**不能把raw argmax成本123当成当前v8研究接口或真实生产交易的损失。** 新的既存字审计专门对原qualified Torch RAW42与显式NumPy RAW42检验固定温度规则的充分精确谓词；其结果独立封存，不改写旧实验。

此外，旧诊断标签是当前RAW PRICE答案正确性；实际ACT训练标签是冻结父模型答案正确性，40行训练人群也不同。42行中的1次正确并不能证明40行标签被颠倒，或训练曾试图拟合当前这1次正确。

冻结温度和成本阈值在训练/预测源码中已经存在。即使随后证明它们在这些行给出ESCALATE，也只是解释真实既存接口，不是本轮创造的新权重修复或泛化能力。

## 6. 证据与剩余范围

全部完整源、完整候选清单、原生读取回执、分块版本和SHA保存在本目录。代码没有被导入或执行。原闭合数据真值、真实未来交易效果、完整上游训练重现和真实pocket4逐行推理重放，均不由本次静态审计证明。

主要完整源摘要如下；完整SHA在 `SOURCE_RECEIPT.json`、`SOURCE_RECEIPT_ADDITIONAL.json`、`CURRENT_CANDIDATE_READ_RECEIPT.json`、`ORIGINAL_BASE_CONFIG_READ_RECEIPT.json` 中。

| 原件 | SHA256前缀 | 作用 |
|---|---|---|
| resident_train.py | cfea96538a918048 | 真实版本分派、optimizer范围、rollback、候选记录 |
| resident_closed_action_training.py | fdbb0be17fec63a2 | 闭合配对、冻结profile、ACT-only损失 |
| resident_action_v2_closed_source.py | 1aac8deb8a9dc286 | 原预测/结果、因果截止与父正确性标签 |
| resident_predict.py | 5aeaf0649edc3e90 | 当前候选版本和推理接口分派 |
| resident_action_v2_research.py | 57107c7d5ba3eb72 | 固定T、OOD、成本阈值、研究建议边界 |
| resident_model.py | 5d4c0dc65fd5b765 | P64 rank1、冻结基座与0/1标签方向 |
| original_model.py | 64bfa801f4d98c79 | dtype、PRICE适配器、相对有效矩阵范数门 |
| upstream_laya_common.py | 09367ede4c900fba | pooled与置信特征的真实计算路径 |
