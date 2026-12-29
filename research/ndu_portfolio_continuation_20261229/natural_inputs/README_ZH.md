# 自然文本实际解码、前缀梯度与记忆时标

## 已完成的范围

自然文本 v2 已在 Colab CPU 实际完成训练、真实前缀计算图核验及独立进程重新加载后的自回归解码。输入是逐字节解析的原始自然文本，前缀经过可训练 embedding 和实际 HCSN blocks，所得四个状态张量继续驱动同一模型的未来字节输出。它关闭了这一小文本配置的真实输入与解码接线问题。

当前结果不关闭四模态基础模型、自由生成质量、跨模态一致性或动态全局 NDU 输出组合优化。原 E64 私有特征 bank 仍未恢复；本目录的数据是独立的新来源版本。未将特征向量、模板输出或随机数当成自然解码结果。

## 数据、版本与留出

[Project Gutenberg 官方条目](https://www.gutenberg.org/ebooks/11)标识 Lewis Carroll 的 1865 年作品《Alice's Adventures in Wonderland》在美国属于公有领域。原始文本来自其[明确下载地址](https://www.gutenberg.org/cache/epub/11/pg11.txt)，174,311 字节，SHA256 为 `01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e`。本目录只保存来源、章边界和校验值；原始下载、权重和逐项生成内容留在独立私有档案。

解析器排除目录和 Gutenberg 页脚，按完整章分为训练 I–VIII、验证 IX–X、测试 XI–XII。三部分各有 104,061、26,149、23,638 个下一个字节目标。UTF-8 字节直接映射到 0–255，无文本规范化。训练窗口不跨章，验证与测试目标各覆盖一次；短尾窗口的 entropic 指标等权，均值 NLL 按实际目标字节加权。这是书内跨章泛化，同书重复语句没有去重，也不是新作者或新领域的验证。

源码入口为 `corpus.py`、`text_models.py`、`train_text.py`、`decode.py`，独立核验入口为 `verify_prefix_graph.py`、`infer_text.py`。上游 `model.py` 固定 SHA `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`，`config.py` 固定 SHA `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e`。

v1 因云账户已有未绑定运行时而在计划阶段拒绝，没有执行训练。`source_history/text_models_pilot_v1.py` 保留原 loader；`NATURAL_SOURCE_REVISION_V2.json` 记录数值修复后的 pin。v2 只将 loader 指向上游等理想语义的稳定积分修复，其他五份阶段一科学源码没有改变。原 `PRE_RUN_PROTOCOL.md` 是历史冻结协议，其旧 pin 由上述明确版本记录接续。

## 实际小预算比较

配置为 seed 2911、width 32、2 层、batch 8、窗口 64 字节，每臂 100 次更新，每 50 步验证，学习率 0.003，CPU 2 线程。每臂实际处理 51,200 个训练目标更新。三个神经模型均按验证平均 NLL 选择第 100 步，测试不参与选择。HCSN mean 和 entropic 参数数相同，GRU 参数数略高；比较固定更新量，不能称为严格相等物理成本。

| 方法 | 参数数 | 测试 NLL，nats/byte | 测试 bits/byte | 测试 chunk entropic risk | 臂内实测 wall 秒 |
|---|---:|---:|---:|---:|---:|
| HCSN mean | 25,088 | 2.4387575063 | 3.5183833603 | 2.4735327320 | 8.5086 |
| HCSN entropic | 25,088 | 2.4770171687 | 3.5735803855 | 2.5070724221 | 9.9532 |
| GRU mean | 29,312 | 3.0449420084 | 4.3929227354 | 3.0743619910 | 6.3168 |
| 训练数据 bigram，平滑 0.1 | 256×256 计数 | **2.2894023731** | **3.3029094502** | 未定义相同训练臂 | 未单独计时 |

这个预算下 HCSN mean 好于 GRU，但仍差于 bigram；entropic 臂的均值和 entropic risk 均差于 mean 臂。所有不利结果保留。该单 seed 实验不支持 HCSN 普遍优于常规模型，也不支持 entropic 训练改进自由生成质量。

entropic 训练使用 teacher forcing 下窗口平均 NLL 的 minibatch logmeanexp，beta=2。它不是无偏的总体全局 root 梯度，不是动态递归 NDU，也没有把下游人类偏好或自由生成语义质量当成已测目标。

三臂训练阶段共 37.2657 秒，独立图核验 3.4451 秒，重新加载推理 2.5255 秒，科学传输进程共 43.2573 秒；云端 execute 总墙钟 115.569 秒包含基础设施工作。臂内时间含该臂验证、测试、保存和生成，不能只解释成纯训练成本。执行环境为 Python 3.13.18、Torch 2.14.1+cpu、NumPy 2.4.6。

## 实际计算图与推理证据

三个臂的输入、循环主体和输出 decoder 参数组均有有限非零梯度，并且选中 checkpoint 的三组参数都发生实际更新。以下前缀核验仅对预先指定的 HCSN mean 选中模型执行：

- 前缀 embedding 中间张量的梯度平方 L2 为 `6.718893931371426e-6`。
- 四个实际初态张量的梯度平方 L2 分别为 `4.468370697851502e-4`、`7.680155867582382e-6`、`4.5847801805503487e-4`、`4.637260768404362e-6`；形状均为 `[1,32]`，没有 detach。
- 完整与分段前向的参数梯度最大绝对误差为 `5.960464477539063e-8`，相对 L2 误差为 `1.5883501854283813e-7`，后缀 logits 最大绝对误差为 `1.9073486328125e-6`。
- 两种执行的后缀 NLL 均为 `2.387819528579712`。核验使用真实训练章字节，不是独立构造的状态 wrapper。

三个臂都实际生成了两个各 64 字节的输出；有效 UTF-8 不是硬约束，部分输出包含解码替换字符。独立进程随后只加载 HCSN mean 权重，以未用于训练期展示的新提示和 seed 2942 再生成 64 字节，输出 SHA 为 `c02079bd268cd18ed6abda74a0a7af6b1acfab211f9f20f6fb54aae6e27e8857`，该次无 UTF-8 替换字符。它验证 checkpoint 加载和实际生成链路，不能据此推出生成文本的语义质量。

图核验日志中的 Torch warning 来自将 logits 差异的报告指标转为 Python 标量；核验的 loss、实际前缀中间张量和状态导数另行求出并通过。日志原字保留，没有为了消除 warning 事后改动已执行科学源。

## 记忆理论及下一阶段预登记

`LONG_MEMORY_STAGE.md` 和 `MEMORY_JACOBIAN_BOUND.md` 推导固定未来输入下单 block 的状态收缩以及有限层级联 majorizer。共享 embedding 参数存在梯度不能代替对真实前缀中间张量的梯度测量。

`NEAR_BRANCH_PERTURBATION_BOUND.md` 处理实际积分近分支的三阶近似：P3 与精确分支存在非零跳差，不能从几乎处处 Jacobian 直接推出任意两条近似轨迹的全局 Lipschitz 界。精确 flow 保留 `B^n` 界；实际近似映射须加入逐层传播误差 `E`，两轨迹满足 `B^n δ0 + 2 Σ B^j E`，极限误差由 `2(I−B)^−1 E` 控制。浮点舍入需要另有误差项和域论证，不能用有限网格最大误差代替通用证明。

已冻结 `memory_profiles.py`、`train_memory.py`、`probe_memory.py`，比较 default、range_only、duration_spectrum 三个配置。`MEMORY_RUN_FREEZE.json` 固定 seed 2931、各 400 步、每 100 步验证，以及相同窗口流、width、层数和 batch。步数只根据 v2 的实际耗时确定，配置与全部六个 lag 没有按测试效果筛选。独立 probe 必须加载该 checkpoint 对应的完整配置和权重校验值，不能用默认 dt 加载另一时标的权重。实际运行结果须由另行保存的原件报告，不能由这份预登记代替。

`CLOCK_AND_DECODER_CONTRACT.md` 区分 token index、cell 服务时钟、物理计算成本和 NDU 偏好时钟。降低内部 dt 不自动减少 CPU 时间；不能通过改变时间单位冒充效用或资源效率提升。

## 已完成的 affine 数值资格

`qualify_affine_precision.py` 对固定新上游执行 F64/F32、dt_min=0.05/0.0001、dt_max=1 的四组网格，每组 34,830 例；独立长时长驱动再执行 F64/F32、dt=10,000 的两组，每组 34,830 例。合计 208,980 例全部通过预先规定的状态角点、row sum 和组合误差门。普通范围最大组合误差为 F64 `2.220446049250313e-16`、F32 `1.1920928955078125e-7`；F32 row-sum 上界有约 `2.95e-8` 的正舍入差，处于预定容差内。

这些是实际 Torch 数值网格资格和特定长时长回归测试，不是精确实数半群或全浮点域证明。`BLEND_DECIMAL_QUALIFICATION.json` 是先前单独运行的九点 Decimal 余项核验，明确没有执行 Torch；实际 Torch 证据位于 `affine_precision/`。

## 可复核材料

`pilot_v2/` 保留公开结果与日志的原字；`PILOT_V2_INDEPENDENT_REVIEW.json` 将公开 ZIP、八份执行科学源、日志与三个 checkpoint 交叉收据绑定。独立保存证据复核没有再次训练，也没有在本机反序列化私有权重。`PUBLICATION_GROUPS.json` 给出明确文件白名单及每个文件的 SHA 和分组；任何后续图像、语音或视频候选都须单独资格，不自动加入该发布范围。
