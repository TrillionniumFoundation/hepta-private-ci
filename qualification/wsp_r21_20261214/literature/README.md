# r21 文献补充与复现差异

核对范围截至用户日期 **2026-12-14（America/New_York）**。这是对 [r19 文献与理论](../../wsp_joint_20261214/literature.md)、[r20 ALTER 研究](../../wsp_r20_20261214/alter/README.md) 的增量补充。本轮重新核查一手页面与源码身份；未重复宣称作者实验为本地复现。

## 新增：优先检查状态表示中的低覆盖参数

Adam Mastalerz 等的 [Representing Unseen Tokens by Direct Weight Editing](https://arxiv.org/abs/2612.17823) 于 12 月 11 日提交。其直接编辑针对从未见过训练样本、仍保留随机初始化的词嵌入行。50 个新模型的纯置零平均提升 **0.93 F1 点**；第 3 轮的频次收缩配方平均 **1.16 点、47/50 改善**，两者不可混为同一实验。预训练与子词表示没有同样收益。[正文 §7](https://arxiv.org/html/2612.17823v1#S7) 把近似匹配 UNK 重训的结论限定在其固定配方和数据上。

论文同时承认重复使用 holdout、首轮之后改变 guard 指标，以及部分控制使用全部 7,608 个测试样本，因此这些控制不是完全独立验证。不能据此宣称未知 checkpoint 的普遍无训练修复能力。[正文 §6、§10](https://arxiv.org/html/2612.17823v1#S10)

作者 [Scalpel 仓库](https://github.com/Adamonia/scalpel-weight-editing-for-patchrnn) 的 `tool` 分支经 GitHub 文件接口核对：提交 `f55daf2536c54cd319319b40c2235e4f5cbf5a40`，README blob `a2858f880e2ab1f176803a6c8d5efdbea2d1ba5d`。`experiments` 分支放研究实验。工具有诊断、aggregate guard、一次 finalize、权重指纹及 edit/rollback 日志。[LICENSE](https://github.com/Adamonia/scalpel-weight-editing-for-patchrnn/blob/f55daf2536c54cd319319b40c2235e4f5cbf5a40/LICENSE) 为 PolyForm Noncommercial 1.0.0；本项目没有复制其代码。

**针对 Hepta 的研究推断：**先统计训练覆盖、Reset 事件后活跃频率、Call/Put 分支触发次数及对应状态通道的贡献，检查低覆盖参数是否把随机或过时表示注入动作分数。若存在可证实的此类结构，再在时间顺序划分的 fit/selection 数据上比较置零、均值替换、频次收缩、相同支持集随机编辑、仅温度/偏置校准以及受保护重训。连续状态不天然等同离散词表；也不能因参数低频就抹除尾部风险所需的稀有事件通道。这是待验证假说，不是已发现的 Hepta 缺陷。

## FWSP v4：解析编译值得采用，基准边界必须保留

Lin Yao 的 [2611.34612v4](https://arxiv.org/html/2611.34612v4) 在 12 月 7 日更新，正式题名为 **Do We Really Need an LLM for Weight-Space Programming? A Unified Forward-Only Optimization Framework and Its Capability Boundaries**。方法区分任务规划与解析参数编译，可作为 Agent 的确定性数值后端；用激活统计和目标做回归或闭式求解仍是在利用数据学习，不等同于没有优化。

该版明确说 OpenWSP v8 是公开 practice set，500 题私有 holdout 和 W1/Read checkpoint 尚未发布，独立 solver 使用按基准家族校准的 adapter；其分数不能当成任意未见模型上的盲读权重保证。[§4.2、§5](https://arxiv.org/html/2611.34612v4#S5) 也保留符号规划、稀疏子网络搜索及多层范围判断的能力边界。

**针对 Hepta 的研究推断：**r19 已有保护子空间闭式解及可达性证书，r20 已做固定表示中的 ALTER 上界。继续开发应让 hia 调用这些明确前提的求解器，同时先判断状态是否把需要不同动作的情形映射到同一表示。如果表示发生别名，继续搜最后一层无法恢复丢掉的信息；如果输出校准不改变行动，loss 下降也不能证明 NDU 收益改善。局部二次目标的最优性不自动推出全局交易目标的最优性。

## 其他结果的准确分类

| 一手来源 | 日期 / 版本 | 对本项目最重要的限制 |
|---|---|---|
| [WeightCode](https://arxiv.org/abs/2611.25476)；[官方代码](https://github.com/Gen-Verse/WeightCode) | 11-19 v1；11-26 v2 | 可复用程序会读取新权重再求编辑；复制固定数值差分不具有相同迁移含义。 |
| [From Diagnosis to Repair](https://arxiv.org/abs/2612.14947) | 12-09 | 146/147 个接受修复在输出层；禁改偏置后，WSP 与定向微调都约提升 3.6 点。不能以此证明深层状态电路被理解。 |
| [ALTER: Learn, Then Edit](https://arxiv.org/abs/2612.16706)；[官方代码](https://github.com/lzrbit/ALTER) | 12-10 | 新任务先由梯度 LoRA 学到，再用无梯度编辑保护旧任务；不是完全免训练的新技能获得。r20 的公式复验不等于机器人全任务复现。 |
| [Bench the Weights](https://arxiv.org/abs/2611.37936) | 11-27 | 42 个任务中的故障可精确逆转；并非自然训练缺陷全集。正确局部修复可能在组合完成前没有分数提升。 |
| [Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/) | 11-02，技术博客 | 游戏策略与推理循环修复是具体案例；不能把回放已知编辑脚本等同 Agent 独立发现。 |
| [Sim-to-Real Policy Repair](https://arxiv.org/abs/2612.17806) | 12-11 | r19 已覆盖；作者报告的 best-of-editors 与单个固定编辑器效果须分开。 |

Bench the Weights 的组合修复现象与本项目 SCAN 的 E/W/B 消融相呼应：输入行单独干预没有新命中，并不证明它在带偏置组合中无价值。原生编辑器应允许在隔离沙箱中验证整个有数学依据的候选事务，再按完整效果决定提交或回滚；不能把每一步短期无提升一律解释为定位错误。[Bench the Weights 原文](https://arxiv.org/abs/2611.37936)；[项目 SCAN 消融](../../wsp_joint_20261214/cloud/SCAN_VALIDATION.md)

## REA 身份与 HIA 实现边界

[morluto/rea](https://github.com/morluto/rea) 的名称展开是 **Reverse engineer anything, Reimagine everything**，项目面向软件行为和原生二进制分析。它不是名为 REA 的神经权重优化算法。对本任务可迁移的是有证据的检查、假说、变更和核验流程；Hepta 专属的数学算子、状态契约与 NDU 评价器仍需自行实现。

建议的原生结构是：固定 checkpoint 身份 → 有界的张量/激活查询 → 明确约束与可达性判断 → 确定性参数编译 → 独立行动和 NDU 检验 → 原子提交或回滚。Agent 可以规划检查与编辑组合；数值结果、原模型保护和接受门槛由运行时核验。若恢复的是训练进程，回滚还应覆盖优化器状态、归一化器及 Belief/Reset 运行态，而不只覆盖参数文件。这些是本项目设计推断，不是 REA 已提供的模型能力。

## 本轮没有重复运行的原因与真正下一步

独立获取的 WeightCode 官方 HEAD 为 `297c24db4b63c09a78d3552ac5f90865eaf95c9a`，与 r19/r20 完全相同；SCAN 编辑程序摘要也与本项目已固定的 `b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320` 相同。因此重跑一次公开原程序不会弥补当前缺口。新增本地工作是 [r21 SCAN 续跑核验](../scan_audit/README.md)：确认 r20 已是 48 候选，固定当前结果，等待恢复原第 6、7 片的真实回执。

这份补充未宣称新增 SCAN、Scalpel、FWSP 或完整机器人复现；也未查看 Hepta 的 stage1/stage2 或 SCAN final 样本。接下来的模型质量判断应以当前研究分支的预先冻结时间外评价为准，而不是从文献分数外推。

## 12 月 12–14 日增量核对

最后一轮只查新版本和发布变化，没有重复上述实验。搜索结果中的“今天抓取”不等于今天发表；以下日期来自原 arXiv 版本历史或作者仓库提交记录。

| 一手记录 | 本轮确认的最新可见版本 / 提交 | 日期（UTC） |
|---|---|---|
| [FWSP 原始记录](https://arxiv.org/abs/2611.34612) | v4 | 12-07 |
| [Diagnosis to Repair 原始记录](https://arxiv.org/abs/2612.14947) | v1 | 12-09 |
| [Unseen Tokens 原始记录](https://arxiv.org/abs/2612.17823) | v1 | 12-11 |
| [WeightCode 原始记录](https://arxiv.org/abs/2611.25476) | v2 | 11-26 |
| [WeightCode 官方代码](https://github.com/Gen-Verse/WeightCode/commit/297c24db4b63c09a78d3552ac5f90865eaf95c9a) | `297c24db4b63c09a78d3552ac5f90865eaf95c9a` | 11-21 |
| [Scalpel 官方代码](https://github.com/Adamonia/scalpel-weight-editing-for-patchrnn/commit/f55daf2536c54cd319319b40c2235e4f5cbf5a40) | `f55daf2536c54cd319319b40c2235e4f5cbf5a40` | 12-10 |
| [ALTER 官方代码](https://github.com/lzrbit/ALTER/commit/770e482888011db216801645a3971f4627831254) | `770e482888011db216801645a3971f4627831254` | 12-10 |
| [Diagnosis 官方代码](https://github.com/FabSchmeiss/FromDiagnosisToRepair/commit/76a4b00513e4d1abb55794efd6617ce3dbd22168) | `76a4b00513e4d1abb55794efd6617ce3dbd22168` | 12-08 |

本次公开检索**没有核实到 12 月 12–14 日新发表且具有可验证原始方法/官方实现的直接 WSP 成果**；这不是穷尽证明。两个模型索引候选的作者页——[IWC-Qwen-27B](https://huggingface.co/oahosoh/IWC-Qwen-27B)、[weight-space-decoder](https://huggingface.co/yuyanghu06/weight-space-decoder)——及其公开元数据端点均无法由当前检索接口读取，因此未从索引摘要采纳其性能或方法主张。arXiv 的日期范围 API 也未能读取，不能把检索接口失败当成范围内零条文献。

### 另补一条方法分类：Theta 属于已训练的权重表示模型

本轮补查到 [Weight Space Labs 的 Theta](https://weightspacelabs.ai/theta/)，官网发布日期为 **12 月 8 日**，不是 12–14 日新增论文。其 [官方代码](https://github.com/weightspacelabs/theta/commit/c9470aa79ac184383f16e84f5997c61d884c8668) 最新可见提交为 12 月 11 日，新增 ImageNet ViT-S 潜空间 refinement 实验。它把权重编码进潜空间，再解码为网络；编码器/解码器经过大规模训练，refinement 和 latent optimization 使用梯度。因而不能把这条路线表述为 GPT 直接定位权重后完全免训练修复。

[官方模型卡](https://huggingface.co/weightspacelabs/theta-3B) 报告六个网络原始平均 top-1 为 77.7%，Theta-3B 重建后为 55.0%，十步 refinement 后为 65.3%。这体现有损重建和优化的边界，不是保持原始功能的无损参数压缩或恢复。对 Hepta 的可研究用途是模型检索、权重表示与候选初始化；采用前仍要检验对实际架构、LoRA 对称性、解析语义和端到端 NDU 的保持。当前没有必要用它替换已能精确验证的解析编译和参数事务，也未下载或运行其模型。
