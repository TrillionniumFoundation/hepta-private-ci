# GoalError 到实际生产消费者：可实现的最小分界

## 已固定的事实

本轮从 GitHub API 逐字取回 bd2442cc15755eb5c79178181706693a638e3a9d 的 32 个关键源，Git blob 与 SHA256 在 SOURCE_AUDIT.json；不是把恢复 snapshot 当完整 Git checkout。2026-12-08 本次实查 main 仍为 494689d10dde0883f9140b9ed6c42f1c97833fac。新标量研究 API 位于独立 draft #8213（113a07f8fa95b9136e0580c6a0ce69757071a65c）。#8204 的 staged composer 是另一层新增接线，未把模型登记或授权凭据生成权移交给 builder。

**最短合法路径不是把 p 包成 Neuron receipt。当前没有一个现成函数，能把该研究 GoalError 模型合法变成生产神经 drive/prediction。** 以下给出每一段已有代码、所需 typed material 与实际缺项；缺项可分别实现，不能以 digest 相等冒充跨越。

| 分界 | 已有真正拥有者 / 函数 | 必须保留的原始 typed 输入 | 本 GoalError 模型缺项 |
| --- | --- | --- | --- |
| 原模型和输入 | agentd/observed_goal_error_model.rs、source-bound scorer；#8213 feature API | 完整 FP32 Observation 内部 candidate；encoder/base/checkpoint；模型与参数 bytes；generation/target | 当前 use_scope 只有 ResearchCandidateOnly。冷恢复也明确 NO_ADOPTION，不是已接受生产模型 |
| 持久发布 | learning-artifacts/owner_service.rs::LearningArtifactOwnerService::publish | WithdrawalBoundArtifactAdmissionV3；完整 V2 manifest；真实 signed writer lease / CURRENT；预期 registry head；exact payload | 本补丁实现原已训练 frozen readout 的研究导入：完整 checkpoint/参数、声明的训练数据、model/normalization/source-plan 绑定。实际 native-feedback candidate completion 的研究发布仍需另一个诚实的接口；不把原 readout 伪装为这种 completion |
| 冷装载及当前模型 | selection.rs::ArtifactSelectionVerifierV1::verify → load_selected_candidate；pinned.rs::RevalidatingCandidate::with_current | 独立 selector 签名（不能与 producer/registry key 混用）；真实 owner 当前视图；精确 published payload；当前 source use | 本补丁实现研究 reader，每次检查 owner CURRENT/selection/withdrawal；任何失败关闭。研究 old source hash 仍无法替代当前 Memory/ledger 权限 |
| 当前数值使用 | agentd/cell_learning_cold_start.rs / cold_score.rs 已有 affine head 的 reference 结构 | 独立 activation AuthorityLeaseVerifier、exact binding、selection/current/source 前后检查；原任务/candidate 身份 | 旧 binding 是 cell.head.cold-start.selected-numerical-use.v1、旧14D/affine utility ABI。不能给 GoalError 复用，亦不能把 raw p 改名 utility/confidence |
| 物理/自定义 feature dispatch | infer-worker-host/neuron_microbatch.rs::run_authorized → final_use_authorizer.rs::with_authorized_neuron_batch | actual FinalUseAuthority、外部 SignedFinalUseGrant、准确冻结 plan/subject/scope/epoch/deadline、真实 backend、durable metrics intent | 现有函数能验证/消费 grant，但本 destination 无现成生产 request issuer 与 GoalError backend；它不返回单个 NeuronFeatureReceiptV1。当前 NDU/source identity 仍须由 host owner 提供，freeze 只验证字段不认证出处 |
| 单请求 feature receipt | model_worker.rs::InferenceWorker<D>::run_neuron_features_receipt → infer-core/neuron_feature.rs；neuron/inference_control.rs::InferenceControlModelPort | 实际 loaded ModelDriver+NeuronFeatureDriver、实际 model/runtime tuple、已经授权的 WorkerRequest 与测得资源/终态 | ResourceGrant / WorkerRequest 是字段合同，不是签名 FinalUse；已找到具体 GatedHeadCpuDriver 受 cfg(test) 限制。须真实 host composer 持有授权栅栏，不能仅填结构体来声明已获权 |
| 神经状态/普通任务 | seven 的 owner prepare/commit/Ready 路径 + 原 NeuronRuntime journal/witness | 当前 NDU / RunStart / Canonical snapshot、V2 binding、真实端口输出、独立 calibration、owner CAS | 新 scalar 尚无有意义的 drive/prediction 配对与校准。max|drive−prediction| 决定误差及后续 confidence/OOD，p=p 会制造零残差 |

## 已有 issuer 为何不能改名挪用

final_use_authorizer.rs 的 Unix 请求 operation 固定 runtime.codex.turn_start，真实 CLI 由 bin/hepta-infer-worker.rs → AppServerModelDriver 调用；该路径的 effect 是已冻结的 App Server turn/start，不执行新神经 feature 请求。

bd244 中确有 operator_final_use.rs（blob a3b2da4d509698eac7ac7a2b7f72c2dcee694b25）：它只为同用户、有限、预先冻结的 native task 集签发 exact TurnStart 参数，并显式拒绝 digest-only claim；不是本轮新文件，也不是通用 inference.control 授权人。supervisor 的 hepta-final-use-signer 是单独的 owner utility，持有 owner-only seed，不能让 adapter 偷取该角色。

## 本次已实现并实际验证的研究接口

实现范围是 **原已训练研究模型的登记与只读消费者**：

1. `FrozenObservedGoalErrorArtifactV1::from_frozen_readout` 仅导入有固定 checkpoint/readout SHA 的原已训练 readout，生成有版本、长度限定的 payload（原 checkpoint 原字节 + 原 f64le 参数）。V2 manifest 固定 Model、generation=1、原目标、normalization、原 readout/checkpoint/model/numerical/source-plan 与声明的训练数据标识。`publish` 检查 exact manifest/payload 后调用原 owner；产品模块不持有签名密钥。
2. `RegisteredObservedGoalErrorResearchV1::load_selected` 通过原独立 selection verifier / load_selected_candidate 加载 owner 已发布的精确 bytes。每次 `feature` 重取 owner CURRENT、重新验证 selection 与当前 withdrawal registry 的 `admit_manifest`，再调用既有 source-bound API；任何 Err 永久关闭该 reader。输出只作历史研究 raw GoalError/Q24，无 Neuron receipt、policy utility 或 Ready。
3. 实际 owner 机制探针使用与 producer/head key 分离的明确 fixture selector key，已完成原 readout 的 live 和第二进程 cold 读取。CURRENT 不变的前提下安装训练数据 withdrawal，得到 WithdrawnDataset；过期 CURRENT 得到 CurrentHeadExpired。两次旧分数逐 bit 相同。原 authority fixture 不代表部署授权，独立科学样本数仍为零。

最初方案拟使用 native-feedback candidate；经历史源审计没有找到可诚实复用的实际该类型 completion，遂明确改为 `from_frozen_readout`，没有补写训练历史。训练数据 SHA 仍是 checkpoint 元数据声明，不证明数据真实性。当前原 source/ledger 使用权限、selector trust 配置更新、withdrawal 的持久分发和生产 qualification 仍由各自 host/owner 履行；本地共享 borrow 不等于分布式 final-use 锁。cold 读取后安装撤回的本轮实验也不证明撤回跨下一次重启仍能被分发。

这一步无需修改 V1 数值上限、owner adoption 权限、FinalUse issuer 或 seven 的状态提交。正式生产类型应在独立 qualification 完成后另设，例如 QualifiedGoalErrorReadoutV1；不修改旧 UseScope enum 来抹去研究限制。

## 真正驱动 PRED 闭环还缺一项因果对象

若最终选择 drive=y_actual、prediction=p_before_action，必须新增并保留 **先预测后观测的冻结记录**：实际当前模型 generation/registry/selection + 完整 source-bound request/candidate + 原 p bits/descriptor + prediction-before-dispatch 身份，随后只与同一实际执行程序的独立 Outcome/GoalError 相接。需要针对未执行程序保持 target 缺失；缺标签不能填零。使用事后重新评分 p_after_training 会把学习后的分数冒充事前预测，不能拿来校准动态误差。

当前 #8213 是事后同字节重算，既未创造这个时序记录，也未伪称 residual 有效。因此真正的生产 composer 应在有该原对象及独立校准之后才形成 drive/prediction；artifact 登记和权限校验本身解决不了这个科学/因果断点。
