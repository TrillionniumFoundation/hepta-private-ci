# 输入、依赖和范围检查

截至本静态准备，实际科学运行次数为0。没有执行新边界枚举、候选策略、区间器、模型forward或媒体生成。

| 项目 | 已定位证据 | 边界 |
|---|---|---|
| 当前完整权重 | 接受恢复包677d checkpoint，3,308,492 bytes；policy偏移57,088 bytes，长度460 bytes | 接受功能identity c836；不使用历史S32单字母坍缩模型 |
| 完整训练/开发树 | 当前8+8棵，每棵76 payload / 9 actor节点 / 73叶，原始字节在两包内 | 再加权只支持固定generator，获选新模型仍须完整forward |
| 原32floor | 95899模型的 `fixed_floors`、每训练上下文四模态阈值和原完整参考树 | 不重设κ、不加容差、不用μ代替候选真实law |
| 原始bank | 38a12快照中全部144文件Git blob已定位，manifest 909d479d… | 仍是既有8train/8dev，未获得新数据或独立最终测试 |
| 已有数学 | `candidate_law_scaling_v1` 已说明硬law分片常值；`feedback_parameter_feasible_step_v1` 是条件定理 | 连续softmax梯度不能冒充硬整数law真梯度 |
| 已有实现 | 旧policy-inner的实际F32 policy、完整叶重加权、区间缓存；当前worker的bank、完整生成与32floor | 920候选原baseline及门与本轮不同，旧结果不重跑或覆盖 |
| 本地环境 | 只读 `find_spec` 显示Python3.12.16环境无Torch | 不在此环境安装或运行模型 |
| desktop入口 | 正常只读job `1a290e88efc-774e-a571` 已实测Py3.12.3 / Torch2.14.1+cpu / NumPy2.4.6、原Python文件SHA吻合、2GiB/一个CPU quota | probe无forward/训练，实际模型逐字重放仍待执行；interop默认24，由runner设1并读回 |

新代码固定当前accepted模型和原inference源。`boundary_support.sources` 只抽取旧policy-inner的具名helper；完整forward使用原codec、legacy loader及memory-tree builder。没有启动旧CLI、920候选入口或generator optimizer。全模型验证失败时，不以缓存CE、前一份PASS或dev摘要替代验收。

当前环境原件保存在 `../runtime_observations/desktop_torch_readiness/RESULT.json`、`STDOUT.log`、`PROCESS_RECEIPT.json`。只读probe正常退出0，11.152792901732028秒wall，RSS223188KiB，原Python文件8,014,048 bytes；这些都是依赖/资源资格证据，不是本实验结果。212资产已在 `/workspace/scratch/3179aefbacba/recovered_evidence/actor_budget_boundary_v1_assets/` 正常复制并逐项核同，准备回执 `PREPARATION.json` SHA256为 `40c11e0c0441fae96334007c74cfdcfda81d40bc146d6821c13f2a44aadc5012`，明确 `scientific_code_executed=false`。

V2已由ROOT在冻结e44f174c上完成独立纯记录核验，完整结果提交9a1a8babac6e957bf60f18ca678e26041848efa7；该审计没有Torch forward。144节点实际count最大6、最大保存概率比29895894/9303241，3节点bonus cutoff gap为0。训练中的该类节点是P08_25根；新提案仍对所有节点保留tie规则，没有依据dev改变方向、预算或选择标准。

剩余一般问题包括：共享115参数全局可实现性/最优性、实际F32全部cell覆盖、16固定输入之外的泛化、后继h是否保留足够上下文、foundation encoder训练及一般全模态生成质量。本轮不临时改为读取持久c的新架构。有效结果可以是完整验收的新actor checkpoint，也可以是有限家族全部HOLD；不预承诺其中任何一种结果。
