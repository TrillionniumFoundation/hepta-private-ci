# HAR 原作业只读回收：2026-12-19

## 当前结论

**本轮没有取回 HAR research-profile V2 的训练结果，不能报告三种子准确率、宏 F1 或训练时间优势。** 两项已存在的只读观察作业（原 seed 的 `inspect-key` 和保留目录 listing）都在读取输出时遇到 SSH deadline；随后对原观察作业的 status 读取同样失败。独立的固定 10 秒主机健康挑战返回 `reachable=false`、`authenticated=false`、`status=ssh_failed`。这说明当前控制通道不可读，不能据此推断科学作业成功或失败。

协调代理此前观察到首个 V2 provision key 已为 `released`，且分配次数为一；该历史观察尚未由本子任务取回原始回执。即使 `released` 被重新证实，它也只说明资源生命周期，不能替代完整的科学输出、原始预测和独立数值验证。

本次恢复记录只保留公开 seed、错误类型和允许公开的健康字段；未写入账户身份、主机别名、profile 路径、endpoint、kernel 标识或远端 job 标识。各观察见 `recovery_observation_20261219.json`。本轮没有 create、submit、run、release 或 runtime 配置修改。

## 已完成的本地只读验证

为区分旧证据和未回收的新结果，本轮重新解读了仓库已保留的两个原归档。解包在独立临时目录进行；重新核对了包装源身份、归档字节数与 SHA256、成员清单、每个成员的 SHA256，并调用独立的已保存数组验证器。本次未导入 Torch，未重跑模型、训练或云端资格轨迹。

| 证据 | 本轮独立重算结果 | 可支持的结论 |
| --- | --- | --- |
| 既有 qualification V2 归档 | 完整性通过，3 个成员，wrapper 为 `complete` | 资格原始数据字节和冻结包装一致 |
| 既有 qualification 数组 | 80 项检查通过；203 点面板重算通过 | 该面板上的解析值 / Jacobian 和已保存 CPU、CUDA 数组满足冻结误差门槛 |
| 原 seed 20261218 V1 归档 | 完整性通过，0 个科学结果成员，wrapper 为 `failed` | 保留了负面执行证据；没有形成该 seed 的训练准确率 |
| HAR research-profile V2 三种子训练输出 | 当前未观察到原始字节 | 不能进行训练结果或方法优劣比较 |

资格数组验证的边界仍然存在：V1 未保存 classifier logits、参数梯度或初始化张量，因此相关断言只能检查回执一致性、输出形状和静态参数数量；该重算不能独立恢复这些张量，更不能证明经过训练的分类器性能。完整本轮验证为 `qualification_raw_recheck_20261219.json`；归档身份与范围为 `local_saved_evidence_recheck_20261219.json`。这些是既有证据重验，不是新获取的 V2 HAR 训练结果。

## 原任务的可续接步骤

1. 当前 SSH 通道恢复，或取得已有产物的获授权镜像后，读取原来的 inspect 与 listing 观察作业输出，保留原控制器身份；不重新创建 seed 或执行科学代码。
2. 从已观察到的原作业取回已经存在的包装回执、归档和完整 stdout / stderr。使用 `research_profile_control.verify_collection` 核对冻结源 SHA、原分配、唯一 submit、terminal stopped、原 fetch 回执、归档和日志字节，以及原 release 记录。公开结果使用白名单字段。
3. 使用 `har_artifacts.unpack` 核对冻结 payload 和每个 archive 成员，将原字节放在新的输出目录，保留失败或部分输出。
4. 若三种子全部完成，调用冻结的 `task_benchmark/analyze.py`：要求三个不同 seed、五种模型面板、每个模型恰好一次选定模型 test evaluation、共同数据行与 subject、保存 logits / predictions 相符；从原预测重新计算混淆矩阵、cross entropy、macro F1，再做配对 subject-cluster bootstrap。
5. 若任何 seed 的原数据不完整或科学状态未知，分别报告该事实，保留已经回收的字节；不把资格成功、资源释放或单 seed 结果提升为三种子性能优势。

此外，即使三种子 HAR 比较完整，该冻结任务使用整段 128 × 9 输入窗口上的解析群体特征分类器，并不执行跨层因果移动边界密度态网络。它能支持的是该任务和该模型预算内的比较，不能单独支持全模态大模型、连续流式边界网络或普遍取代 BP 的结论。具体产品接线审计见上一级 `REPOSITORY_AUDIT_ZH.md`。

`public_artifact_manifest.json` 记录本目录三份 JSON 原始结果的实际字节数与 SHA256。SSH 失败观察不含科学输出字节，不能用其校验和替代 HAR 原产物身份。
