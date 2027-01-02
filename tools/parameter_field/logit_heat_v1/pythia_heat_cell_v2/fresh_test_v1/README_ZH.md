# 从官方 train 划出的本次编辑留出面板：未执行准备

当前新文章读取、roster 选择、backbone 运行和质量评分均为零。源代码先准备，最终 `FROZEN_HELDOUT.json` 与 `CANDIDATE_BINDINGS.json` 必须等唯一 risk 候选的原训练协议、求解结果、保存后 F32 门和前一个完整 AR24 结果绑定以后才能产生。入口缺任一绑定文件就失败，不能先读取新文章再挑候选。

## 元数据触发的方案修订

最初 `PROTOCOL.json` 冻结了官方 test 的 32 篇文章方案。随后恢复并核验 R17 继承的更早曝光 ledger：已有 test 48 篇、validation 56 篇、train 49 篇被研究使用。原 test 方案有无法提供 32 篇真正新增文章的可用性风险。此发现只来自旧 GitHub ledger 的身份/可用性元数据；未获取新 test 文件、标签、模型输出或质量结果。

原方案及其 SHA 保留不动。`PROTOCOL_TRAIN_HELDOUT_V2.json` 按授权改为从原固定 WikiText-2 train 文件中选源顺序首 32 篇合格文章，固定每篇第 63/127 个 hidden 位置及第 64/128 个 next token 标签，共 64 预测位置。词表仍为完整 50,304，tokenizer 与模型 revision 不变。这个面板来自官方 train，只对本次编辑及已记录研究谱系作留出，不叫官方 test，不声称没进入父模型预训练或未记录的历史工作。

完整排除集包括 345 个文章 SHA 和 345 个 prefix64 SHA；另有 208 个 prefix128 和 192 个 tokens129 SHA。它覆盖早期 153 个曝光文章，加本次原 128 fit、64 old diagnostic、16 protection 和 1 target 文章后去重。每篇不足 129 tokens、命中旧身份或重复已选 article/prefix64 时按固定规则跳过；选不满 32 就明确失败，不降低数量、不重抽、不放松排除。指纹包含 next-token 身份用于去重，选择不使用模型分数或质量。

`EXCLUSIONS_V2.json` 是合并后的固定排除集。原源在 `PRIOR_EXPOSURE_EXCLUSIONS_R17.json`（SHA `76540773667638604b011655f050fa6fc669cddbf796e6462d8a04f3f87c63e0`）、`OLD_PANEL_IDENTITIES.json`、`R17_SELECTION_SOURCES.json` 和原 public anchor recipe 中有出处。`SWITCH_METADATA.json` 明确记录修订时全部新语料读取/选择/评分次数为零。

## 两个候选与同一 backbone 输出

原 `saved_f32` 必须保留首跑 manifest `6d5a7f1a2424390b0b002c9902c82815d6d3c0132706facb09d0f1561cb733e8`。risk 候选最多一个，只能由预先声明的训练与保存门准入；若失败，原候选仍按同一方案报告，risk 的失败单列，不能根据新面板决定换一个 risk 候选。

root 已限定 risk 与原候选共用 40 个 centers、16 个 active columns、128 维 hidden 和同一 variance，仅改变系数。两者均沿用原 constant-heat sparse residual 保存 schema。`fixed_cell.py` 是 AR 已核验读取/计算模块的逐字节复制。

复用原 `FrozenNativeModel.observe_articles`：每批 4 篇 × 128 tokens，共 8 个真实 backbone/head 调用、4,096 backbone 输入 token、64 个 head 行。该接口直接运行 `gpt_neox` 和 native output head，完整 model wrapper 调用为零；这不表示 backbone 没执行。一次得到的只读 native parent logits/hidden 被两个候选共享。每个候选独立产生实际 F32 endpoint，再各自做完整词表 F64 log-softmax。没有权重写入、backward、重训 backbone 或为第二候选重复 backbone。

为了在 32 MiB artifact 合同内完整保存可复核端点，共享 native parent 的全部 64×50,304 F32 logits（12,877,824 原始 bytes），每个候选另存实际完成 F32 加法后的 64×16 active 值（4,096 原始 bytes）。读回时用 scatter assignment 覆盖 parent 的 active 列，逐位核对完整 endpoint。这里保存的是实际端点值，不是再次相加可能改变舍入的 residual。每个完整 endpoint 的 raw F32 stream SHA 保留，所有类仍参与归一化/评分。

## 报告与最终绑定

报告原 parent、原候选、可准入 risk 的 NLL/正确数、paired row ΔNLL、KL、direction、两位置 article mean、实测最坏四分之一 article CVaR、argmax 改变、F32运算成本和所有失败。预声明 NLL/CVaR 不增加及 mean KL≤0.01 的门都如实报告；不会用结果再选系数。32 篇的经验 CVaR 不是总体尾部保证，也不是完整语料 perplexity。

`CANDIDATE_BINDINGS.json` 将绑定本协议 SHA、原 risk 训练协议及 gate receipt、已完成 AR24 原始 result、每个 candidate 的真实 manifest SHA/saved binding/目录。准入状态只能是 `accepted_after_saved_f32_gate` 或 `rejected_by_predeclared_gate`，不能是 pending。最终 freeze 还要绑定 source、完整排除集、模型 pins 和现有 runtime versions。当前这些终态文件尚未生成，故当前目录不是可提交的科学 bundle。

已执行的一项测试只用合成字符串/token，核对旧 article/prefix 排除、选中前缀重复排除和不足数量时不重抽。它没有公开语料读取、真实 tokenizer、模型或实际候选计算。其余 source 目前仅静态/语法检查；最终 frozen bundle 仍需输入绑定与端点存储路径的必要前置核验。
