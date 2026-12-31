# 自然文本 decoder：训练前执行与判断协议

本协议写于训练前，日期按本会话用户时区为 2026-12-29。Git 只保存源码、来源身份和聚合结果；原始数据、checkpoint、逐样本生成物保留在授权计算环境的私有运行目录。

## 已有证据及本次范围

固定 GitHub `main=4da9b93f48fae5ded3c5ff7b4f44aa4b63fca3a5` 相对上轮 `26b5b860643ba82f8ce475b364257d4a92e355b2` 的 8 个新提交，没有新增原 E64 自然特征库或四模态生成器。新增 Cell review 与 parameter-field readout 不能替代真实生成。旧 E64 的 1,747,280 字节、SHA256 `bf8aec643d9de8058c22e4c51fc26481d1ee0b33ffd6eb31c756e5aa2797b3fd` 仍是未恢复的独立版本。

仓内 `tools/hcsn/direct_stem_20261227/upstream/model.py` 的 `HCSNLanguageModel` 已有真实 token embedding、HCSN recurrent blocks、untied vocabulary head，并返回可继续运行的逐层 `(boundary, ready)` state。模型初始未训练。这里使用其原封不动的源码，分别核对：

| 源文件 | SHA256 |
|---|---|
| `model.py` | `ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26` |
| `config.py` | `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e` |

这允许执行一条限定而真实的路径：原始文本字节 → 可训练输入 embedding → HCSN 的 prompt prefill → 生成过程初始 recurrent state → vocabulary probabilities → 自回归文本字节。图像、语音和视频来源及自然生成器仍需要各自的实际模型、数据和测量，不能由文本结果推出。

## 数据身份与隔离

来源是 Project Gutenberg 的 [ebook 11 官方目录](https://www.gutenberg.org/ebooks/11) 与其 [Plain Text](https://www.gutenberg.org/cache/epub/11/pg11.txt)，即 Lewis Carroll 的 *Alice's Adventures in Wonderland*。目录标明原作 1865 年、该电子文本最后更新 2025-06-26、美国公有领域。训练前由独立取数步骤记录原始字节数与 SHA256；训练脚本没有联网下载和来源替换逻辑，并要求传入已冻结的 SHA256。

字节直接映射为 0..255 的 token。保留原 UTF-8 字节，不把词表从测试集学出来，也不以合成特征替代原文。只提取十二个独立章标题对应的正文连续字节区间，排除文件头、目录及 Gutenberg 文件尾；每章记录原文件起止字节和内容 SHA256。

| 划分 | 章节 | 用途 |
|---|---|---|
| 训练 | I–VIII | 梯度、bigram 频数、随机训练窗口 |
| 验证 | IX–X | 固定频率选择最低平均字节 NLL 的 checkpoint |
| 测试 | XI–XII | checkpoint 选择完成后的一次评价 |

这是同一本书的整章留出，不是跨作者、跨书或跨语言泛化。不同章节可能重复词句；不把互不重叠的字节范围称作语义独立。每个评估章节除首字节外的 next-byte target 恰好计分一次；每个不重叠 chunk 重置初态，尾部短 chunk 保留。训练窗口不跨越章边界，按合法起始字节均匀抽样。

## 模型、损失、预算

预设三臂是 `hcsn_mean`、`hcsn_entropic`、`gru_mean`，种子 2911、2912。HCSN width=48、layers=2；GRU 同宽同层，但报告实际参数数，不声称参数量相等。AdamW learning rate=0.003、weight decay=0.001、gradient clipping=5；所有臂共享同一 seed 派生的数据窗口流。

先在 600 秒 CPU 作业额度内以单 seed、小配置完整执行来源校验、训练、留出评价、生成、checkpoint reload 和图检查，记录实际成本。脚本的 400 步、batch=16、length=96 默认值仅是第二阶段候选预设；是否采用及所需 run budget 必须由 pilot 真实耗时决定，不按测试效果调整。pilot 不提供额外超参数挑选依据。

令每个 teacher-forced 训练窗口的平均字节交叉熵为 `ell_i`。mean 臂最小化其 minibatch 均值；entropic 臂最小化 `log(mean(exp(beta * ell_i))) / beta`，beta=2，使用稳定 logsumexp。这是**静态 minibatch 风险聚合**。minibatch 的 logmeanexp 梯度一般不是全局有限训练集 entropic root 的无偏梯度；它也不是对自由生成轨迹的质量梯度。这项对照不等同于一般非 entropic NDU、动态多模态组合最优控制或 Bellman/BSDE 全局最优性。

所有臂用同一个验证平均 NLL 规则选择 checkpoint，测试只在选择后访问。报告平均字节 NLL、bits/byte、chunk 分布的 90% 分位及同 beta 的 entropic 风险。短尾 chunk 的风险统计按 chunk 等权；平均字节 NLL 按实际 target 字节数加权。两者不能混为一项指标。训练集拟合的 additive-smoothed byte bigram 提供直接可复核的自然序列对照。

## 真正执行的检查

首个反向传播要求输入 embedding、recurrent body、output decoder 三组均有有限且非零梯度；训练后比较选定模型和初始模型的三组参数变化。若验证选择的是初始化 checkpoint，记录该事实，不能说选定模型已经训练。

独立图检查从真实训练字节切出 prefix 和 suffix，通过 prefix forward 返回的实际 HCSN state 继续同一个 decoder，在 suffix loss 上对 prefix embedding 和 state 求导，并与完整序列的参数梯度比较。验证不能只展示名称正确的 wrapper 或 detach 后的两个独立网络。

实际生成从固定原始文本 prompt prefill 后的状态开始，按模型概率逐字节采样 192 个新字节，复用 recurrent state。记录 prompt hash、初态 tensor 形状与 hash、输出 hash、采样 seed/temperature、prefill 与 decoding 实测耗时、UTF-8 替换字符数及不同输出字节数。完整 prompt 与分块 prompt 形成的 logits 最大绝对误差必须不超过 `2e-4`。独立 `infer_text.py` 核对 checkpoint SHA256，并通过 `torch.load(weights_only=True)` 重新加载模型生成，避免仅凭训练进程对象宣称模型可交付。

模型必须留下从实际分布采样的输出字节，不是 echo、模板或合成 feature readout。输出可执行不代表语义质量好；乱码、重复、弱于 bigram/GRU 或 entropic 臂退化都属于必须保留的结果。

## 运行入口

```bash
python research/ndu_portfolio_continuation_20261229/natural_inputs/train_text.py \
  --repo /private/checkout \
  --source /private/data/pg11.txt \
  --source-sha256 FROZEN_EXACT_SHA256 \
  --output /private/runs/natural-text-run
```

以上是说明路径，实际路径必须来自授权环境。脚本要求输出目录不存在且不在 Git checkout 内。raw data、权重与逐样本输出不进入公共 Git。运行产出的 `SOURCE_MANIFEST.json` 与 `AGGREGATE.json` 是可审阅聚合证据；计算平台 job ID、执行源 hash 和独立 reload receipt 随运行回执保存。

## 文本入口完成后仍独立存在的 blocker

原 E64 精确来源恢复或声明新数据版本；真实图像、语音、视频 encoder/decoder；跨模态语义对齐与自然质量；输出进程预算状态到一般 NDU controller 的接线；实际随机场景的独立评估；离散误差、优化误差及全局最优结论的适用范围。文本实验本身不把这些状态改为 closed。
