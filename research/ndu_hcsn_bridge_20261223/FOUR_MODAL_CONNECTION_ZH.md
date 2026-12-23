# 从当前初值桥接到真实四模态生成的接线位置

本稿区分可复用的实际模块、仍缺的执行证据与需要新资格的接口。当前 digits 初值桥接及其梯度资格已经执行；本稿没有启动旧媒体恢复作业，没有生成新的 64-bank，也没有把四模态训练记为完成。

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

当前 digits 三臂联合训练使用 1078 个真实训练输入，比较直接 MLP、冻结 phase body、训练 phase body。实际 Colab train-only 成本 pilot 已完成，正式四 epoch／32 batch／三 seed × 三臂协议已冻结，单次完整训练获得派发 GO；此处尚未记录其结果。这一步直接检查全局终端 G 对 encoder 初值和合法动力学参数的联合训练及该真实任务上的效果。

要把同一问题放到现成四模态头，下一项数据前置工作是完成原 P/E bank 合同。受审快照中已接收 15 个模型资产共 `1,525,810,627` 字节和 first12 前向结果；完整 64-bank、实际四模态训练及生成策略收益仍标为开放。P 要求 16 份原视频完整身份共 `1,956,384,776` 字节，按固定参与者划分 8 train／8 eval，并保留原媒体窗口与损坏规则。P 的输出上限是 4 MiB／152 文件，E 的上限是 8 MiB／295 文件；不能用假字幕、替换缺音轨或重复一份 embedding 补齐 bank。

当完整 bank 的原件、来源和 64 次实际 encoder 输出被接收后，才冻结新的四模态初值桥接资格与联合训练协议。先做真实 adapter→phase→四头的有限差分／VJP、实际 codec 输出与梯度范围检查，再运行固定预算的原网络、冻结 phase、训练 phase 对照。此前已存在的有限树、first12 重复前向或 generic Bellman 验证都不能代替这项自然媒体实验。

这条接线保持了原始目标的主要结构：encoder 给出神经动态初值，全局终端目标回传至初值和合法动态参数；后续动态 portfolio 决策还需依可观察状态、真实动作动力学和完整费用另行接入。自然数据规模、完整递归 NDU、可变预算控制及全模态泛化仍分别保留其尚未完成的验收。

## 较新分支的真实进度：原件已齐，新的 P/E 尚未完成

上文的四模态模块审计固定于 `0da0c244`，不能把其旧 blocker 快照当作当前全部分支的状态。本轮继续按明确叶路径检查了 main 与六个相关研究分支的树，发现 `fix/ndu-pyav19-side-data-20261219-1786` 的 **`27025a1e2a3e6f0f7211a5a7e870290792e5ee85`** 已保存更完整的原视频组装和 P4 失败证据；这不是 main 已合并能力，也不是所有数千分支内容都已逐文件审阅。

| 项目 | 较新实际证据 | 当前仍未被该证据证明的事项 |
|---|---|---|
| EPIC16 完整原视频 | `fixed_input_extents_v1/assembly_epic16_v10/actual/files/receipt.json`：16 份、1,956,384,776 字节，正常终态成功，完整 SHA256／Git／发布者 MD5；receipt SHA256 `43d9947105d0be86be980422ed2582a0ef265a4e873912575b562d774ac51093` | 当前文件不可变租约、媒体解码与 P/E 成功 |
| V10 独立元数据审阅 | 同目录 `actual/independent/DELIVERY.json` 与 `V10_ASSEMBLY_ACTUAL_INDEPENDENT_PEER_ZH.md`，5,004 项有效检查 | 独审自己重新读取 1.96 GB 视频、P 准入 |
| 当前原视频缓存 | 本轮对回执的 16 个确切文件使用正常只读 `file_info` 重新计算全文件 SHA256；全部大小／SHA 与 V10 一致 | 未来文件不变、当前完整 decoder 环境和 445 路径元数据图已重核 |
| 原 P4 | 已只读收取权威失败终态与原 `result.json`，exit 1、0 context；16 份完整哈希之后在首个 `chosen.side_data` 遍历报 `AttributeError` | 已完成自然 P16、旧失败能被改记成功 |
| PyAV 19 修正 | 27025 的 `natural_encoder_bank_assembly_v2/epic_media_windows.py` 改用完整位置切片，SHA256 `abab7d58aace1dd9906735620c7b22a5beecb873766bf6f6fbfcc325b359e6e0` | 同目录的旧 `prepare_epic16.py` 自动兼容 V10 原件；native 修正已完整跑过 |
| first12 小包 | 本轮取得 211,272 字节 `encoder_bundle.zip`（SHA256 `dd872a5759bff4989e279e5ed537f09f3323d175596ce77f19b34bbd90ed9e3a`），逐 13 个 manifest 成员核大小、SHA 和 Git blob | 两个固定资格样例的 12 次实际前向可以代替 16 个自然上下文的 64 次编码 |

原 P4 实际使用的是 `epic16_P_v10_prepared/STAGING_CREATE_BUNDLE.json` 内的 **V10** 入口，SHA256 `e7127660ebcacf0269cb15bfc654613e4bfc4dab8bcf4348613bb1373bb036e3`；修正目录同名入口仍只接受旧 V2。把这两份目录直接混用会在原件身份检查处失败，不能通过删掉 guard 解决。

本轮已经在独立目录 [ndu_natural_p16_20261223](../ndu_natural_p16_20261223/README_ZH.md) 实施可复建接合：恢复并逐字节核全 11 份 V10 staging，保留 V10 prepare 与其他四份原科学源码，仅在 windows 中加入已经发布的 `[:]`；新 manifest 为 `2f83386a2f486018be1b793da901604d87f682502c4fbd418cab38556ebd1b4b`。新 launcher 限 P、绑定新目录／新请求，保留原 4 GiB／单 CPU／600 秒及 8 MiB metadata、4 MiB／152 文件输出限制。

45 项本地源码资格已通过，包括完整闭包、原 bootstrap、拒绝未登记源码改动及重复 SideData 次序。该资格没有执行 native PyAV、解码原视频或启动 E。完整发布 URL／16 份当前内容身份见其 `NATURAL_INPUTS.json` 与脱敏 cache receipt；当前环境／原生二进制和完整 metadata 图仍待正常复核后，执行一次新的 P16 并完整收取原件。这将关闭真实的数据准备缺口，而不是重建有限 toy 或再次验证已有 generic Bellman。

另一个较新分支 `research/ndu-completion-control-20261219-ec2b` 的 `430ce8d8f1b483be1fb35d45d4b8e94b3d5e6c50` 也没有提供可直接替换这一步的已训全模态 backbone：`four_modal_backbone_20261222/STATUS_ZH.md` 是来源审阅，`omni_checkpoint_assets_results_20261221` 的通过指小资产／header 获取、完整 tensor 下载仍为零，而 `omni_fulltext_r7_model_results_20261222` 保存的是未到 ready 的实际 native 文件归属失败。不能把这些 metadata／资源资格的成功字样写成权重加载、四模态 forward 或联合训练成功。
