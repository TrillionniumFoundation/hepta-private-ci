# HCSN 组织范围审计：覆盖与证据边界

日期：2026-12-28（用户时区 America/New_York）。机器证据见同目录 `organization_hcsn_inventory.json`。本文件只报告这次组织范围补充审计；主仓的实现修改、独立测试和模型评估另有报告。

## 结论与覆盖

已完整枚举当前 GitHub 连接可见的 TrillionniumFoundation **37 个仓库**，下一页为空；逐仓冻结了 **37 个默认分支 HEAD SHA**，并对每仓单独执行 `HCSN`、`topn=25` 的索引搜索。没有采用“多个仓库合并查询返回空”作为证据。37 次搜索均成功，返回 **88 个路径命中**；最终 HEAD 获取失败和搜索失败均为 0。libfprint-pocket4 的带斜杠分支最初出现 URL 解析错误，后以指定分支的 commits 接口恢复；原始失败完整保存在 JSON。

6 个仓库返回命中，31 个仓库本次未返回索引命中。可识别的实质 HCSN 证据集中在 **hepta-private-ci、NDU、hepta-runtime**。heptavideo 的 4 个命中只是其他任务的 HCSN 资源/进程观察；theta-theory 的 2 个与 HeptaTorch 的 25 个命中均是编码归档内容中的偶然子串，未把它们计作 HCSN 研究，也未解码无关归档。

**这完成的是可见仓库枚举、逐仓检索和默认 HEAD 固定，不是 37 仓全部分支、全部文件的逐字审计。** hepta-private-ci、NDU、HeptaTorch 的返回数达到 25 上限；API 没有给出完整总数，不能把这些列表称为穷尽路径清单。零结果也不能推出非默认分支、未索引内容或其他名称下不存在 HCSN 相关研究。

## 逐仓记录

完整 40 位 HEAD、分支名称、获取时间、每个命中的路径、匹配 commit SHA、分类、`isError` 与原始错误均在 JSON 中。下面 SHA 仅缩写显示。

| 仓库 | 冻结默认 HEAD | 返回命中 | 本次证据类型 |
| --- | --- | ---: | --- |
| academic-rebuttal-maintainer | `2bb5c501691e` | 0 | 本次索引未返回 |
| CEX | `8e685ec2e056` | 0 | 本次索引未返回 |
| hepta-private-ci | `a09f6a410113` | 25（到上限） | HCSN 主实现/报告 |
| Trillionnium-World | `0f6117a56263` | 0 | 本次索引未返回 |
| Trillionnium-Chain | `660e56ddb933` | 0 | 本次索引未返回 |
| TrillionniumGame | `7b8f8b5c0b51` | 0 | 本次索引未返回 |
| Trillionnium-Integration | `200f548ab761` | 0 | 本次索引未返回 |
| Trillionnium-OpenRA-RTS | `2ad7a5077cd4` | 0 | 本次索引未返回 |
| trillionnium-os | `d784e3e12640` | 0 | 本次索引未返回 |
| hepta-paper | `156938b3f0dd` | 0 | 本次索引未返回 |
| HeptaBao | `e947b0ba6cd8` | 0 | 本次索引未返回 |
| theta-theory | `2e41893633a8` | 2 | 编码归档字符串噪声 |
| heptatrader | `51bb798efd59` | 0 | 本次索引未返回 |
| NSE | `ac1c38114169` | 0 | 本次索引未返回 |
| hepta-web | `e49e3a098e97` | 0 | 本次索引未返回 |
| trillionnium-web | `48916344b5fe` | 0 | 本次索引未返回 |
| hepta-glasses | `719b4bdb38d5` | 0 | 本次索引未返回 |
| hepta-paper-legacy-reference | `a282c06ba317` | 0 | 本次索引未返回 |
| NBO | `64007af0e97e` | 0 | 本次索引未返回 |
| ICLR-2027 | `239f1e1ef07c` | 0 | 本次索引未返回 |
| HeptaDLL-main | `fcd804427f66` | 0 | 本次索引未返回 |
| NDU | `419b467c6db6` | 25（到上限） | 研究、交叉审计及索引记录 |
| hepta-papers | `161fd87fdc87` | 0 | 本次索引未返回 |
| heptatrader-ib-paper-qualification | `835da5fcd7fc` | 0 | 本次索引未返回 |
| libfprint-pocket4 | `697a2613dece` | 0 | 本次索引未返回 |
| hepta-runtime | `28bcc3cf2a51` | 7 | 数值求解与运行时资格 |
| android_device_motorola_leap | `37621d894da9` | 0 | 本次索引未返回 |
| pipecat-rs | `5a6ca71878ab` | 0 | 本次索引未返回 |
| RAZR-SLIDE | `92d80fbef80b` | 0 | 本次索引未返回 |
| AI395-native-WMMA | `d182bf1094f5` | 0 | 本次索引未返回 |
| trillionnium-os-desktop | `16bc329f1874` | 0 | 本次索引未返回 |
| Hepta | `11ce24d78c5e` | 0 | 本次索引未返回 |
| Image_gen | `3c8b77ec2490` | 0 | 本次索引未返回 |
| workspace-source-recovery | `66c1e3904921` | 0 | 本次索引未返回 |
| heptavideo | `2c94329f5e31` | 4 | 资源观察引用 |
| HeptaTorch | `26fe8c78f172` | 25（到上限） | 编码归档字符串噪声 |
| HeptaKernel | `d0ee06735505` | 0 | 本次索引未返回 |

搜索结果 URL 中的 SHA 是 **匹配 commit SHA**，不是文件 Git blob SHA；搜索没有提供单文件 blob SHA。HeptaTorch 的冻结 HEAD 为 `26fe8c78f1728d65091ef3aac3a483dce1ccf7b2`，查询结果来自 `54c430b700ca1bd7edbe5414d7db1c738d2cab3b`。两者不是同一快照；现有证据不能区分分支推进与索引时间差。其他返回命中的仓库，匹配 commit 与冻结 HEAD 一致。所有时间逐次保留，不能称为组织级原子快照。

## 非主仓实质内容与差异

### NDU：目标函数、参数可达性与采用证据

本次从当前固定 HEAD 读取 README、2026-12-26 组织研究报告和 2026-12-25 R2 汇总。NDU 提供直接编辑的目标、递归效用、约束、成本和采用条件；它不是另一套已经验证的 HCSN foundation model。

最新组织报告明确区分有界直接编辑/求解器正结果与通用训练主张：通用 BP 替代、表征学习、跨任务同质量总成本优势仍未成立。非线性信用分配、有限表示是否可达、保留与共享参数目标都不能靠快速局部求解自动闭合；部分实验出现局部训练改进，但独立任务或完整成本门未通过。这里引用的是当前 HEAD 保留的历史实验报告，本次没有重跑这些实验。[NDU 当前研究导航](https://github.com/TrillionniumFoundation/NDU/blob/419b467c6db6460959e4bf26c6089b1c17861c3f/README.md)；[最新组织报告](https://github.com/TrillionniumFoundation/NDU/blob/419b467c6db6460959e4bf26c6089b1c17861c3f/research/ndu_joint_edit_20261226_27ca91/NDU_ORGANIZATION_AUDIT_AND_RESULTS_ZH.md)。

R2 还记录了历史 HCSN publication contract 的 BP-only 限制，以及旧 Q24 与 Current100k 读出特征/格式差异。它支持为直接赋权设计独立、明确的发布与适配契约，不能据此假定当前调用链已接通；今天的实际代码状态需以主仓代码审计为准。[R2 研究汇总](https://github.com/TrillionniumFoundation/NDU/blob/419b467c6db6460959e4bf26c6089b1c17861c3f/research/ndu_weight_rl_20261214/continuation_20261225_a317/r2/R2_RESEARCH_SYNTHESIS_ZH.md)。

### hepta-runtime：可执行求解、真实权重写入和独立采用门

Runtime 当前 README 将不可变权重补丁、恢复、F32 Linear、CPU 模型探针与 HIA 原生工具分开声明，研究 worker 默认禁用，研究结果不自动晋升为生产模型。[当前 README](https://github.com/TrillionniumFoundation/hepta-runtime/blob/28bcc3cf2a51cd0614c21a414a2e81b784299f82/README.md)。

早期直接关联 HCSN 的关键证据包括：

- 正 ridge 在 F64 Gram 中被舍入吞掉时，中心化增广 QR 恢复惩罚与 anchor 的数值效果。该证据证明有限求解的数值保真，不证明整个模型任务质量或训练加速。[ridge QR 资格](https://github.com/TrillionniumFoundation/hepta-runtime/blob/28bcc3cf2a51cd0614c21a414a2e81b784299f82/qualification/ridge-qr-20261204/README.md)。
- trust-region planner 对有限二次目标求解并在实际 F32 补丁上检查预算；单次补丁界不等于无限连续编辑的累计漂移界。[原生 trust region](https://github.com/TrillionniumFoundation/hepta-runtime/blob/28bcc3cf2a51cd0614c21a414a2e81b784299f82/experiments/weight/native_trust_region_20261105/README.md)。
- Bellman 原生资格对既有有限 DAG 任务与独立递推实现做一致性检查；这属于有限运行时机制迁移，不是新鲜任务泛化或一般非线性 NDU 闭合。[Bellman 资格](https://github.com/TrillionniumFoundation/hepta-runtime/blob/28bcc3cf2a51cd0614c21a414a2e81b784299f82/experiments/weight/native_bellman_20261105/QUALIFICATION.md)。

从当前 README 继续读取了两份较新的 2026-12-17 报告。HIA 完整 episode 配对门为冻结候选、后抽取新 episode 和单 campaign 错误预算提供有限实现；报告的原生门比较与合成 fixture 成功，不能替代真实 Hepta Neuron 的完整 rollout 证据。该报告仍列明实际 Neuron snapshot adapter、效用支持界的推导、来源可信的新 rollout、隐状态因果定位、候选选择、公开原生 HIA 路由、调度与总成本核算等缺口。[HIA 配对门](https://github.com/TrillionniumFoundation/hepta-runtime/blob/28bcc3cf2a51cd0614c21a414a2e81b784299f82/experiments/weight/paired_ndu_gate_20261217/README.md)。

WSP toolkit 复现覆盖原始数学/interface 测试与 24 组 synthetic SwiGLU 比较；精确解优于上游 rank-one 近似，但没有建立相对 256-step Adam 的质量优势；独立背景输入上存在约束违背，输入分布变化后各方法收益明显下降。其 Adam 只优化相同的冻结门二次目标，也不能称为端到端 BP 比较。[WSP 受控复现](https://github.com/TrillionniumFoundation/hepta-runtime/blob/28bcc3cf2a51cd0614c21a414a2e81b784299f82/experiments/weight/toolkit_reproduction_20261217_77ebb/README.md)。

这些内容适合复用为 HCSN stem 的权重制品管理、精确有限求解、HIA 决策核和采用门；**不构成从零填写 0.1B/0.5B/1B 权重后获得通用语义能力的证据**。

### 非实质命中

heptavideo 的 README 明确是 GPU 资源刷新与其他任务所有权观察，不是 HCSN 模型实验。[资源观察说明](https://github.com/TrillionniumFoundation/heptavideo/blob/2c94329f5e31b44f312b50dc9c04e3a3338db427/experiments/longcat-tail-resource-refresh-20261127/README.md)。HeptaTorch 虽为框架仓库，本次返回的 25 项全是编码 payload 子串；因为查询到上限，不能进一步推导其全部源码没有相关内容。theta-theory 同样只保留编码噪声分类，不把该主题引入 HCSN 审计。

## 本次实际深度与未覆盖项

本次完整取回并定向审阅 **10 份当前固定 HEAD 文档**：NDU 3 份、runtime 6 份、heptavideo 1 份。JSON 保留全文与读取范围；对架构、实验结论、限制和关系作了重点审阅，没有逐一核验所有链接制品或重放所有实验。主仓 25 个返回路径本次用于组织定位，不代表本补充审计已逐字重读主仓。

尚未覆盖：所有非默认分支清单与内容；3 个达到上限仓库的全部命中分页或文件树遍历；37 仓完整源树的逐字阅读；没有 HCSN 字面串但可能相关的 HIA/PFT/Cell/Neuron 内容；归档内部内容；历史结果的独立重跑。历史 NDU 报告中声称的分支枚举数量是旧报告的证据，不能加总为本次新完成量。

因此，组织范围的发现阶段已经得到可核对的全仓覆盖；若交付目标要求“所有分支所有研究文件都逐字审计”，这一更强范围仍是明确的开放工作，不能写成已经闭合。

