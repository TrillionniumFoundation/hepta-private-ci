# 真实入口与新端口义务

本文件是明确未完成的实际接线清单。已全文 caller 来源仍为固定 b16af72 的6e389c0f…包及 V1 CALLER_INTEGRATION_ZH.md（本包保原字）。新控制器不修改这些 Rust 路径，不扩 owner 权限。

| 新端口 | 当前必要真实来源 | 仍缺的实现 |
|---|---|---|
| admit_poll | 原 CURRENT/ParameterBundle、输入law/终值/费用单位、精确坐标映射、全菜单预算/可行域 | 完整 terminal-law producer；真实全方向可行性及预算 reservation 的只读 verifier |
| admit_direction | 同一原 attempt、实际执行结果/UNKNOWN、物理 checkpoint与坐标读回、候选完整 law、误差/新 gap 来源 | 从真实保存执行与参数构造 Observation 的 binder；不能凭hash/opaque bytes授准入 |
| close_unsuccessful | 所有2r原方向回执、旧 CURRENT仍当前、校准/正交子空间/光滑证据和实际预算状态 | 完整来源检查及当前性复查；未绑定时默认 INCOMPLETE |
| commit_once | LearningArtifactOwnerService原publish，或独立CellParameterBundleOwner原CAS | 保留原签名、admission、完整payload、expected predecessor、operation、clock和权限的实际port |
| observe_original | 原 owner 的同operation ACK/恢复/查询 | 只读协调完整首请求，不在UNKNOWN后再造新operation或重算候选 |

原 LearningArtifactOwnerService 的 Prepared -> PayloadDurable -> RegistryDurable -> WitnessDurable -> Acknowledged 次序不能替换为本模块 state字段。历史ACK/recovery不调用此轮询器。数学ACCEPT_READY只位于构造一个全新的原publish请求之前；实际CAS仍可能因并发版本、预算、容量或权限而拒绝。

原 CellParameterBundleOwner 与文件artifact service不同。回滚创建新generation/lineage，不复活旧head。controller不实现rollback，也不把 old checkpoint的比较当作撤销当前head的权限。

当前源中 ContributionVector评分、H36每槽递归、global terminal NDU继续分开。坐标编辑是完整策略/参数候选，不是离散kernel argmax，也不是同输出空间混合。此模块从不把onehot解释为数值portfolio。

二阶来源至少明确：固定目标与同时覆盖事件；旧anchor/root/error的来源；新实际点gap上界；整段正交参数映射与可行性；投影梯度Lipschitz常数；每个真实费用单元和预算。根定理给构造方式，未证明现有HCSN满足它们。固定beta/eta/scale的sound gate不能替代这组来源。

Python Admission/CommitReceipt只是trusted port的返回形状，不是可反序列化的能力令牌。实际port必须自行用现有owner API验证回执，不得把来自普通用户JSON的COMMITTED字符串直接塞给控制器。默认端口全部不绑定；fixture端口的SYNTHETIC字样会留在每份回执里。
