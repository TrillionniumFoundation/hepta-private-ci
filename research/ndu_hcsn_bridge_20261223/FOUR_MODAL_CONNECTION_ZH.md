# 从当前初值桥接到真实四模态生成的接线位置

本稿区分可复用的实际模块、仍缺的执行证据与需要新资格的接口。当前 digits 初值桥接、梯度资格及九组真实三臂训练已经完成；新的自然 P16 已实际成功并完整收件。E64随后已单次完成64次实际编码并独立核验，四模态联合训练正在接线；没有启动或重放旧的未知媒体作业。

## 受审来源

四模态部分固定在研究分支 commit `0da0c244afc878464e9e68d2667eeb763213cf32`，不是当前 main 已合入能力。路径共同前缀为 `experiments/multimodal_output_portfolio/control/continuation_20261217/`。

| 实际来源 | 可复用内容 | 该来源没有证明的事项 |
|---|---|---|
| [neural_media_worker_typed_v2/neural_media_model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/neural_media_model.py) | typed 4×768 输入、16维隐藏态、四个媒体头、带反馈的状态推进、proposal 梯度 | 实际自然训练成功、真实序列化目标的无偏／精确梯度 |
| [first12_encoder_actual_v2/ACTUAL_FIRST12_V2_REVIEW_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/first12_encoder_actual_v2/ACTUAL_FIRST12_V2_REVIEW_ZH.md) | 真实 text/image/audio/video 的 12 次前向，保存实际向量与重复一致性 | 64 个自然输入 bank 齐备、生成质量、策略收益 |
| [natural_encoder_bank_assembly_v2/CONTRACT_AND_PLAN_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/natural_encoder_bank_assembly_v2/CONTRACT_AND_PLAN_ZH.md) | 原媒体身份、输入准备 P 与 encoder E 的严格接口和失败保留 | 完整原视频组装和该候选的成功执行 |
| [BLOCKER_ACCEPTANCE_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/BLOCKER_ACCEPTANCE_ZH.md) | 当时已接收的模型资产／first12 结果，以及仍开放的明确验收项 | 较新的未知作业已经终止、全仓所有分支已经闭合 |

PhaseNetwork 另固定于 main `17568f4011b1947a3731dbc764689244b6ef0ac5` 的 `tools/hcsn/fixed_upper_phase_network_20261222/network.py`；三份原源身份见本目录 `SOURCE_MANIFEST.json`。当前 digits 研究只使用新目录的桥接，没有修改该源或生产 Rust。

## 现成四模态网络到底是什么

`NeuralMedia.initial(embedding, mask)` 要求 `embedding.shape=(4,768)`、二值 `mask.shape=(4,)` 且至少一项可见。每个模态由自己的 768→4 仿射层和 tanh 编码，再乘该模态的 mask，最后拼成 16 维。这是真实的 typed 输入投影，不能把任意四份同维向量直接当成合格的 bank。

四个现成读出头都以 16 维状态为输入：

| 头 | 原始输出尺寸 | 实际能力边界 |
|---|---:|---|
| 文本 | `64 × 257 = 16448` | 64 个字节位置的 logits 和结束符；不是现成自然语言自回归大模型 |
| 图像 | `3072` | 32×32 RGB 的连续值，再交 codec |
| 声音 | `16000` | 一秒 16 kHz 音频的连续值，再交 PCM codec |
| 视频 | `12288` | 四帧 32×32 RGB 的连续值，再交 codec |

原 typed 模型共有 `827123` 个参数。`head` 还允许 private innovation `-1/0/+1`，四模态输出的实际序列化及 public feedback 在 codec 路径执行。这里已经有可训练的实际媒体读出，但它们的容量、时间长度与任务范围都远小于全模态大模型。

## 初始桥接可以直接复用的位置

现成 `initial` 输出同样满足 16 维、tanh 有界条件。因此可以在四模态模型第一次读出前，使用当前已经核过的映射：

\[
s_0=-0.2+0.1\,\operatorname{reshape}(h,2,4,2),\qquad
z_T=(\operatorname{flatten}(s_T)+0.2)/0.1.
\]

随后让四个原媒体头从 `z_T` 读出。终端损失对 16 维 `z_T` 的导数可以沿已核过的 all-layer terminal cotangent → `adjoint.initial` 链回传到四个 adapter。实际 media head 梯度与 codec／surrogate 关系仍需另外验收，digits 两个头的资格不能替代它们。

当前桥接是 binary64 NumPy 与原 Python phase reference，四模态网络是 CPU binary32 Torch。实接需要明确的数据类型转换和 `torch.autograd.Function` 或等价 VJP 边界：forward 保存原 phase trace，backward 接两层终端 cotangent，返回 adapter 初值及合法 body 参数梯度。不得 detach 后只训练头，也不能把自动微分穿透了 Python／NumPy 边界当成默认事实。转换、trace 保存和反向开销都要计入实际训练成本。

这一初始桥接适合先做四模态共同状态和终端目标的端到端资格；它本身没有替换原模型的反馈推进或证明动态 portfolio 收益。

## 反馈推进不能被当前自主 flow 静默替换

原 `advance(h, action, observation, remaining, mask)` 的第一层实际上是 **44→32**，第二层是 **32→16**。44 个输入由 `h16 + action5 + public_feedback16 + budget3 + mask4` 构成。static 对照把 public feedback 的 16 个坐标置零。只写成“16→32→16 的状态网络”会漏掉决定适应性的实际输入。

当前 digits phase 把 `U_0` 固定为零。若直接把这个自主 flow 填入 `advance`，action、feedback、budget 与 mask 对状态转移的作用会丢失，不能称为原系统的等价接入。

保持同一物理状态跨动作的后续方案应明确如下：

1. encoder 只在初始时刻生成 `s0`；每个动作后的 phase 调用以前一次 `final_state` 为初值，不重新 tanh 映射隐藏态。
2. 将 `action5 + public_feedback16 + budget3 + mask4` 组成 28 维 held context，采用单独的 `input_dim=28` profile。
3. 新 `U_0` 为 `4×28`；连同 `bias_0`、`U_1`、`bias_1` 一共 136 个仿射参数。相较当前 24 个可训练参数，新增的 112 项必须重新规定合法域、初始化和计量。
4. 保留严格的逐层 sample-and-hold 语义，核验非零 `adjoint.inputs`、全部新增参数、跨动作分段 forward／adjoint，以及 feedback 到前一次读出的梯度路径。
5. 每一次继续演化、控制器、媒体头、编码器、序列化和外部资源费用分别记录。固定 K 的当前结果不能自动提供可变预算的费用模型。

这是后续具体接口设计，尚未实施。也可以先保留原 `advance`，仅检查初始 phase 桥接；两种方案要分别命名和评价，不能混为一次完整连续状态替换。

## 全局目标还有一条实际差异

现成 `soft_partition` 对四模态的 soft quality 计算 joint 或 factorized proposal，并沿 soft policy 和 soft feedback 求梯度。`propose` 自己明确记录 `actual_serialized_objective_gradient_claimed=False`。文本 soft quality 使用交叉熵的变换，其他模态使用连续值误差；真实序列化、量化、dyadic 概率和区间接受走另一条执行路径。

因此，把 phase VJP 接入 Torch，只能首先证明**该 surrogate 的梯度确实到达 encoder 初值和神经动力学**。若目标改成真实序列化输出的全局 NDU，还必须处理离散 token／codec、随机路径概率及 public feedback 的梯度或策略优化误差，并用原实际执行的目标验证更新。当前 digits 的精确 token 期望和连续图像 G 不自动解决四模态 codec 的这一问题。

## 下一项可运行工作及前置缺口

当前 digits 三臂联合训练使用 1078 个真实训练输入，比较直接 MLP、冻结 phase body、训练 phase body。Colab 已按冻结的四 epoch／32 batch／三 seed × 三臂完成九组训练和 45 个检查点，独立分析核对逐行 G／MSE／正确数字概率误差为零。可训练 phase 相对冻结 phase 的平均 G 增量为 **+0.001695574262**，相对直接 MLP 为 **−0.001288883536**；三个 seed 对 MLP 的符号并不一致。实际 workload 304.847 秒，没有将 phase 实现的 Python 逐样本成本排除。完整结果见 [TRAINING_RESULTS_ZH.md](TRAINING_RESULTS_ZH.md)。这证明真实联合目标可回传并更新 encoder、合法 body 参数和两个输出头；本实验没有证明相对 MLP 的净收益，也没有把开发集结果当新独立确认。

要把同一问题放到现成四模态头，下一项数据前置工作是完成原 P/E bank 合同。受审快照中已接收 15 个模型资产共 `1,525,810,627` 字节和 first12 前向结果；完整 64-bank、实际四模态训练及生成策略收益仍标为开放。P 要求 16 份原视频完整身份共 `1,956,384,776` 字节，按固定参与者划分 8 train／8 eval，并保留原媒体窗口与损坏规则。P 的输出上限是 4 MiB／152 文件，E 的上限是 8 MiB／295 文件；不能用假字幕、替换缺音轨或重复一份 embedding 补齐 bank。

完整 bank 原件与64次实际encoder输出现已接收；当前295文件又通过两次完整字节SHA与目录集合复核。已发布的 [natural phase候选](../ndu_natural_phase_20261223/SOURCE_AUDIT_AND_DESIGN_ZH.md) 保留原反馈advance和四类真实codec，定义原网络、固定phase、可训练phase三臂及四轮完整提案。实际序列化输出的 [NDU接受界](../ndu_natural_phase_20261223/ACCEPTANCE_SEMANTICS_ZH.md) 已推导，下一步仍需先完成Torch边界与实际试跑，再冻结三臂执行绑定并运行。此前的有限树、first12重复前向或generic Bellman验证不能代替这项自然媒体实验。

批量VJP第二次Colab资格已经通过 [完整原数组独立核验](../ndu_hcsn_vectorized_20261223/VJP_RESULTS_ZH.md)。Torch的22文件资格闭包与独立读取器也已发布，但实际Torch资格和自然媒体pilot/训练尚未执行。新查明的generic private600合同允许精确SHA绑定的新worker；固定owned-encoder专用recipe的限制不适用于这一通道。仍需完成新的分卷输出、4MiB单文件及96MiB总量保全封装，并绑定实际通过资格的依赖身份。

原 E64 worker 使用 `torch.inference_mode()`，保存冻结预训练模型的 4×768 输出。因此基于该 bank 的 adapter→phase→四头训练，只会把梯度传到 adapter 和后续合法参数；它不会更新产生 bank 的预训练 encoder 权重。若要联合训练那个 encoder，必须另行接通在线实际 forward／autograd，保存其计算图并计入模型与激活内存，不能将离线向量当作仍连接原神经网的张量。

这条接线保持了原始目标的主要结构：encoder 给出神经动态初值，全局终端目标回传至初值和合法动态参数；后续动态 portfolio 决策还需依可观察状态、真实动作动力学和完整费用另行接入。自然数据规模、完整递归 NDU、可变预算控制及全模态泛化仍分别保留其尚未完成的验收。

## 较新分支的真实进度：新的 P16 与 E64 均已收齐

上文的四模态模块审计固定于 `0da0c244`，不能把其旧 blocker 快照当作当前全部分支的状态。本轮继续按明确叶路径检查了 main 与六个相关研究分支的树，发现 `fix/ndu-pyav19-side-data-20261219-1786` 的 **`27025a1e2a3e6f0f7211a5a7e870290792e5ee85`** 已保存更完整的原视频组装和 P4 失败证据；这不是 main 已合并能力，也不是所有数千分支内容都已逐文件审阅。

| 项目 | 较新实际证据 | 当前仍未被该证据证明的事项 |
|---|---|---|
| EPIC16 完整原视频 | `fixed_input_extents_v1/assembly_epic16_v10/actual/files/receipt.json`：16 份、1,956,384,776 字节，正常终态成功，完整 SHA256／Git／发布者 MD5；receipt SHA256 `43d9947105d0be86be980422ed2582a0ef265a4e873912575b562d774ac51093` | 当前文件不可变租约、媒体解码与 P/E 成功 |
| V10 独立元数据审阅 | 同目录 `actual/independent/DELIVERY.json` 与 `V10_ASSEMBLY_ACTUAL_INDEPENDENT_PEER_ZH.md`，5,004 项有效检查 | 独审自己重新读取 1.96 GB 视频、P 准入 |
| 当前原视频缓存与环境 | 16 份全 SHA256、445 路径 metadata、39 包版本与完整 RECORD，以及 84 份相关原生库已重核；新的 P 又在实际解码前后核原视频身份 | 未来不可变租约、全部包所有代码或 wheel 发布者独立认证 |
| 原 P4 | 已只读收取权威失败终态与原 `result.json`，exit 1、0 context；16 份完整哈希之后在首个 `chosen.side_data` 遍历报 `AttributeError` | 已完成自然 P16、旧失败能被改记成功 |
| PyAV 19 修正 | 27025 的 `epic_media_windows.py` 使用完整位置切片，SHA256 `abab7d58aace1dd9906735620c7b22a5beecb873766bf6f6fbfcc325b359e6e0`；本轮与真实 V10 入口接合后，16 个上下文 native 解码已完成 | 旧同名 V2 prepare 自动兼容 V10；E64 或训练已经完成 |
| first12 小包 | 本轮取得 211,272 字节 `encoder_bundle.zip`（SHA256 `dd872a5759bff4989e279e5ed537f09f3323d175596ce77f19b34bbd90ed9e3a`），逐 13 个 manifest 成员核大小、SHA 和 Git blob | 两个固定资格样例的 12 次实际前向可以代替 16 个自然上下文的 64 次编码 |

原 P4 实际使用的是 `epic16_P_v10_prepared/STAGING_CREATE_BUNDLE.json` 内的 **V10** 入口，SHA256 `e7127660ebcacf0269cb15bfc654613e4bfc4dab8bcf4348613bb1373bb036e3`；修正目录同名入口仍只接受旧 V2。把这两份目录直接混用会在原件身份检查处失败，不能通过删掉 guard 解决。

本轮已经在独立目录 [ndu_natural_p16_20261223](../ndu_natural_p16_20261223/README_ZH.md) 实施可复建接合：恢复并逐字节核全 11 份 V10 staging，保留 V10 prepare 等四份科学源码的原字节，只在第五份 windows 中加入已经发布的 `[:]`；新 manifest 为 `2f83386a2f486018be1b793da901604d87f682502c4fbd418cab38556ebd1b4b`。新 launcher 限 P、绑定新目录／新请求，保留原 4 GiB／单 CPU／600 秒及 8 MiB metadata、4 MiB／152 文件输出限制。

45 项本地源码资格通过之后，本轮完成独立来源／资源审阅，并单次实际执行新的 P16：succeeded、exit 0、16 个上下文、128 份媒体与 16 份轨迹，encoder forward 为零。全部 152 原件共 2,115,973 字节已收齐并核传输、目录集合及逐文件 SHA；实际总墙钟 61.397237 秒，CPU 58.702226 秒，进程 RSS 高水位 117,899,264 字节。独立标准库检查首次通过 canonical 媒体、64 个损坏关系、80 视频查询及 256,000 音频插值坐标，范围不包括重新解码原视频／重算未保存 PCM。完整私有原 ZIP 与 149 原字节拟公开子集的身份明确区分。该媒体／逐上下文来源候选尚未取得公开授权，仍只保留在工作区与原主机；目前已发布的只有 [P16 数值状态汇总](../ndu_natural_p16_20261223/evidence/P16_STATUS_SUMMARY.json)，没有发布媒体原件。真实P准备完成后，E64按当前P manifest/result绑定，在资产、Transformer源与资源准入后单次成功。全部295原件2,766,359字节已收齐，原主机副本保留；64次前向中language64、vision32、audio16。独立核过98,304个有限F32词、64组正向缩放与原unit-norm界、16组4×768拼接和144份P原件字节，未重放模型内部张量。[E64汇总与核验](../ndu_natural_p16_20261223/e64_verification/README_ZH.md)。媒体、逐上下文来源和embedding保持私有；编码成功不代表生成训练或NDU收益完成。

另一个较新分支 `research/ndu-completion-control-20261219-ec2b` 的 `430ce8d8f1b483be1fb35d45d4b8e94b3d5e6c50` 也没有提供可直接替换这一步的已训全模态 backbone。该分支 `research/ndu_completion_20261219/` 下的 `four_modal_backbone_20261222/STATUS_ZH.md` 是来源审阅，`omni_checkpoint_assets_results_20261221` 的通过指小资产／header 获取、完整 tensor 下载仍为零，而 `omni_fulltext_r7_model_results_20261222` 保存的是未到 ready 的实际 native 文件归属失败。不能把这些 metadata／资源资格的成功字样写成权重加载、四模态 forward 或联合训练成功。
