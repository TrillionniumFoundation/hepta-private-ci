# 固定增量审阅：自然文本三种时长配置与记忆探针

## 1. 审阅边界与结论

- 固定上游提交：`f49b329c57c5ac812d5a6dbf1a5c3675b64e538c`；本稿不追踪后续 main，不重跑训练、探针或归档检查，不读取私有 checkpoint 或原始文本。
- 阅读该版本的 `memory_v2/README_ZH.md`、`INDEPENDENT_REVIEW.json`、`RUN_RECEIPT.json`、聚合结果、复核脚本、三份探针、三份配置及九份科学源码；另读取 default 探针 stderr。
- 本次重新计算了上述 22 个已取回文件的 Git blob SHA，全部与固定提交的返回身份一致；九份科学源码的 SHA-256 同时匹配冻结协议和运行回执，三份配置的规范化身份也匹配。
- 证据支持：三种配置各自完成真实自然文本训练和独立进程的配置绑定探针；时长谱初始化在这个固定探针中保留 lag 256 的可观测前缀影响，但其持出 NLL 更差。
- 证据不支持：普遍长上下文质量优势、免 BP 训练、四模态基础模型完成、原 E64 已恢复，或本轮新 HX／正谱记忆模块已经接入这些训练。
- 这是对已保存源码与结果的独立审阅；原 `INDEPENDENT_REVIEW.json` 的 `passed=true` 是归档与结果一致性复核，不是新的科学模型复现次数。

## 2. 实际训练，而非单独展示记忆曲线

共同设置为 seed 2931、两层、宽 32、25,088 个可训练参数、batch 8、长度 64、400 次更新，每配置 204,800 个目标字节更新；三者使用同一训练窗口随机流。
实际 `train_text.py` 使用 **AdamW**，学习率 0.003、weight decay 0.001、梯度范数裁剪 5；README 的“Adam”应按源码收窄为 AdamW。
三臂均优化 teacher-forced **平均下一字节 NLL**；beta 2 的分块熵风险只是评估统计，不是此次训练目标或全局动态 NDU。
保存结果记录输入嵌入、主体和输出读出三个参数组均有非零梯度范数及选中权重变化，所有参数均有有限梯度；这不是每个参数元素都改变的声明。
原文本身份为 SHA-256 `01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e`，174,311 字节；本审阅未重新下载该文本。
UTF-8 字节直接映射到 0–255，不作归一化；《Alice's Adventures in Wonderland》章节 I–VIII／IX–X／XI–XII 分别为训练／验证／测试，目标数 104,061／26,149／23,638。
这是同一作品的章节划分；不是跨作品或跨领域泛化。验证只在 0、100、200、300、400 步进行，三者均由最低验证平均 NLL 选中第 400 步，然后测测试集。

| 配置 | 实际改变 | 测试 NLL，nat/byte | 测试 bit/byte | 分块熵风险，nat |
|---|---|---:|---:|---:|
| default | 原时长范围 [0.05, 1] | 2.079007069424472 | 2.999373189031783 | 2.143994324788711 |
| range_only | 只把时长下界改为 0.0001，上界仍为 1 | 2.077867514551145 | 2.997729158867213 | 2.141768845079934 |
| duration_spectrum | 同一宽范围，加显式慢时长初始化 | 2.150345634552759 | 3.102292983166496 | 2.201625924243030 |

range_only 比 default 低约 0.001140 nat/byte；单种子不足以判断稳健优势。duration_spectrum 则高约 0.071339 nat/byte，不能隐藏这个负结果。
只用训练章节计数的 bigram 测试 NLL 为 2.289402373071586；本增量没有 400 步 GRU 对照，旧 100 步、seed 2911 的 pilot 不是同预算对照。
测试有 370 个不重叠、最多 64 目标字节的块，每块重置状态；全局平均 NLL 按目标数加权，分块熵风险对块平均损失等权。因此该测试不是携带 256 字节上下文的预测质量测验。

## 3. 时长谱究竟改了什么

`memory_profiles.py` 为 duration_spectrum 取对数分布的目标边界时域 H∈[4,256]，将初始时长设为 1/(0.75H)，约 [0.0052083,0.3333333]。
随后将时间映射的 weight 置零，bias 设为对应区间 sigmoid 的逆；层间按 17 个通道循环平移。全部参数仍可学习，主体核公式没有改变。
仅放宽范围的 range_only，其零输入初始时长仍约在 [0.456,0.544]；较小的允许下界不会自行让初始网络使用慢状态。
这里的 H 是初始化所依据的边界衰减时域，不是训练后全模型、所有输入或所有状态的记忆长度保证。

## 4. 探针的前缀、状态与导数语义

固定 prefix A／B 分别来自训练章节 1／2 的字节切片 [512:576]，各 64 字节；共同未来来自章节 1 的 [576:849]，273 字节。
两个前缀分别产生两层的边界 b 与 ready 状态，随后向两条轨迹输入**完全相同的**未来字节；这是 teacher forcing 的前缀替换干预，不是两个自由生成序列的比较。
未来输入有 272 字节、对应 272 个下一字节目标；在 lag 0、16、32、64、128、256 各取随后 16 个目标的 NLL 和 logits。
lag 0 的状态差是前缀末状态差；lag>0 的状态差取共同输入推进 lag 次后的两层状态。logit 差取该 lag 后 16 个输出中的最大绝对差。
代码对 `first['cache']['embedding']` 求导，该对象是前缀实际中间嵌入张量；同时对前缀末的四个状态张量求导，图未 detach。
这不是对共享 `embedding.weight` 的梯度冒充前缀因果影响，也不是对处理前缀之前的模型构造初值求导；四个状态导数对应进入共同未来时的 b/ready。
不同 lag 的目标窗口不同，不能把其 NLL 序列当作同一预测任务随延迟的质量曲线。单个训练内前缀对也不构成普遍因果记忆评估。

| 配置 | lag 256 最大状态差 | lag 256 最大 logit 差 | 前缀嵌入梯度平方范数 |
|---|---:|---:|---:|
| default | 0 | 0 | 1.7152961658966092e-85 |
| range_only | 0 | 0 | 7.601409194482206e-84 |
| duration_spectrum | 0.0018069744110107422 | 0.004061222076416016 | 1.329177436559903e-7 |

default 和 range_only 在 lag 64、128、256 的保存状态差与 logit 差均为浮点零；记录没有删掉这些退化结果。
其梯度在转为 F64 后平方求和仍非零，但自动微分计算的是所用运算的形式导数，不是离散浮点映射的差分；极小非零导数不能代替实际可区分的前缀效应。
duration_spectrum 的固定前缀效应随 lag 减弱而保留到 256；此处只说明可观测依赖存在，没有证明它保留了有助预测的信息，持出 NLL 反而提供了不利证据。

## 5. 执行、身份和复核口径

保存回执为 exit 0、未超时，科学阶段 103.157544928 秒，小于冻结的 240 秒；传输总耗时 103.171248762 秒，聚合内部耗时 93.210640575 秒，三者覆盖范围不同。
训练臂耗时依次 23.8834／22.1729／20.9160 秒，独立探针 8.2048／9.0907／8.8317 秒；冻结预算每探针 30 秒、2 线程、云合同最大 600 秒，运行 Python 3.13.18。
源码执行路径是 CPU 张量；这份 RUN_RECEIPT 没有可独立识别云提供方的字段，本稿不单凭该回执声称复核了某个 Colab 账户。
每配置由独立进程读取精确配置并 strict-load 选中 checkpoint，再做探针和新提示的 64 字节采样；配置文件、规范化配置身份及 checkpoint SHA 由聚合结果和探针相互绑定。
公开结果只保存生成元数据；本审阅没有 checkpoint、原始生成字节或原文本，不据此主张自由生成质量。
三份探针 stderr 都保留相同的“requires_grad 张量转 scalar”警告，位置是状态差诊断；已读代码没有因此断开用于梯度的图，也没有把该警告当作执行失败。
README 记载过科学执行前的 NO_READY_ACCOUNT；原计划回执不在此次公开证据中，本稿仅记录其作者陈述，成功运行以所读 RUN_RECEIPT 为准。
原保存复核称 ZIP 为 58,946 字节、27 个唯一成员，SHA-256 `038b56f09643de62ae7e90bfd5cb413e6e9d9e0d5e17d6d7d73bf90672a23f2f`，并检验 CRC、成员白名单、17 个公开结果／日志及 9 个源文件绑定。
本次阅读了其 `review_saved_results.py` 并重新核对取回文件身份，没有再次运行 ZIP／CRC 复核；不得把两种动作合并成新的模型重复实验。
冻结协议 SHA-256 `070567ab3f1739a04f658d4eba1ab80cb564b727749f1296cfd5d0a7539dae85` 与运行回执一致；协议写明预算来自 pilot 成本而非当前测试结果，本次只读不能单独重建事前冻结的完整时间证据。

## 6. 固定来源与尚未覆盖的内容

以下路径均相对于 `research/ndu_portfolio_continuation_20261229/natural_inputs/`；链接固定到同一提交，表内为 Git blob SHA，非 SHA-256。

| 已读来源 | Git blob SHA |
|---|---|
| [memory_v2/README_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/README_ZH.md) | `3baf26abc7b8d1f70bf53f572a9e9b2858111011` |
| [memory_v2/INDEPENDENT_REVIEW.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/INDEPENDENT_REVIEW.json) | `3c106344961e9ec59b2dbef2d473a4987b7c4e91` |
| [memory_v2/RUN_RECEIPT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/RUN_RECEIPT.json) | `da8d785e5aef61f962573ad8982d65eeecada033` |
| [memory_v2/results/MEMORY_AGGREGATE.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/results/MEMORY_AGGREGATE.json) | `a418ee8c64c4d3794f772cd74ba1caafb69fd1fb` |
| [memory_v2/review_saved_results.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/review_saved_results.py) | `5e1d69c128310de3519f2631503144ff79720b0d` |
| [probe_memory.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/research/ndu_portfolio_continuation_20261229/natural_inputs/probe_memory.py) | `ce3e5b53d64ec838740414f734a7004fd0eab8c8` |
| [memory_profiles.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_profiles.py) | `52a635052365cb4773a8b92c876a96d9f60ca47e` |
| [train_text.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/research/ndu_portfolio_continuation_20261229/natural_inputs/train_text.py) | `08d0084af806e6defefa9c273e12aad82ccc1083` |
| [default 探针](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/results/default_mean_2931_probe/MEMORY_PROBE.json) | `c84863fe177c7eac6f105409f1d7dc780c135904` |
| [range_only 探针](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/results/range_only_mean_2931_probe/MEMORY_PROBE.json) | `9526d2d1a5e6d0ff4cf8e4c599fb7f01fdab1f0d` |
| [duration_spectrum 探针](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/results/duration_spectrum_mean_2931_probe/MEMORY_PROBE.json) | `dd5a09d5eaa64686be86a810d97d3cd950e67324` |

聚合结果 SHA-256 为 `ebdcdec6443f5ea84cd94a5f6db8dfbfbf865d75a6e6cf63ccb701d87df15618`；三个独立探针的完整 SHA-256 可由已读 `INDEPENDENT_REVIEW.json` 的文件清单复核。
这次未审阅同批 typed admission 的三份 Rust 文件，不能据此给其实现、形式校验或 native 执行背书；也未重新运行训练、重载私有权重或确认外部云账户。
该增量关闭的是“只有允许慢时长、没有实测前缀影响”和“没有独立配置绑定探针”的部分缺口；有用记忆、多个种子／作品、同预算 GRU／Transformer、新解析 HCSN 核的接入仍未由这些结果闭合。
已经观察过的测试章节，后续再据此选配置时不再是未经查看的确认集；本稿在此固定提交冻结，不追加候选搜索。
