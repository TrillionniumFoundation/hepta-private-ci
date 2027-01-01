# 自然文本 memory_v2 最后增量审计（固定 8f4aadcf）

## 1. 固定范围与结论更新

本报告只读审计 `8f4aadcf5c1780b47d1be3b2ade05eb9bec30194`，比较基点为 `a48f144ecdaebee5101a392977599cf834d54e28`。两点间共新增 24 个文件，其中本审计覆盖 `research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/` 的全部 **21 个文件**；另外 3 个 CI 文件不在范围内。没有追随此后的 main，没有运行训练、probe、模型推理或私有 checkpoint 反序列化。本文是保存证据与源代码审计，不是第二次科学运行。

**当前不能再写“长记忆尚未实测”。** 三个预登记 profile 已各完成 400 次自然文本训练更新，并在独立子进程中按配置与选中 checkpoint 重载，保留 lag 0/16/32/64/128/256 的实际前缀导数、状态差和 logit 差。`duration_spectrum` 在该固定前缀替换实验的 lag256 仍有非零有限状态差与 logit 差；default 和 `range_only` 在 lag64/128/256 的这些前向差均为精确零。三组新模型的持出测试 NLL 都低于 train-only bigram。与此同时，spectrum 的测试 NLL 比 default 高，已有证据仍未建立具有预测收益的长记忆。[聚合结果][aggregate]、[三个独立 probe][publication]、[probe 实现][probe-source]

旧 `NATURAL_TEXT_INCREMENT.md` 固定在 `378b4f4bffa81b7bda04efbe44267761633712ee`：当时 100-step pilot 与尚未执行的 memory 预登记属于正确的历史事实。该报告保持原字节；其 pilot 未胜 bigram 的结果不能继续概括这次 400-step 增量。`LATE_ANALYTIC_COLAB_INCREMENT.md` 的另一组解析计算也保持独立，不能替代本次训练或资源回执。

## 2. 源与结果是否对应

对固定 Git 对象逐字节读取并以标准库复核，未发现以下身份或字段不一致：

- `INDEPENDENT_REVIEW.json` 列出的 **17 份原始公共结果／日志**，其字节数和 SHA256 均匹配固定提交。
- **9 份科学源码**同时匹配预登记、运行回执和独立 review 的 source pins；聚合中的 7 个本目录 Python 源哈希也匹配。另一个输入身份是私有原始文本元数据，不计入 9 份源码。
- `PUBLICATION_GROUPS.json` 的 20 个条目逐一匹配 bytes、lines、SHA256；加上清单自身，恰好覆盖新增的 21 个文件。
- 三份独立 `MEMORY_PROBE.json` 与 final aggregate 中嵌入的 probe 完全相同；配置文件身份、规范化配置身份、checkpoint 身份在训练、配置、probe 和 review 间一致。
- 15 条主 stdout 记录对应 12 次非零 step 验证和 3 次 profile 完成；其验证 NLL 与 aggregate 对应。选中 step 均是保存验证历史的最小 mean NLL 所在 step400。
- 与旧自然文本发布 `378b4f4bffa81b7bda04efbe44267761633712ee` 比较，原有 **44 个文件字节未变**。新结果没有覆写旧 pilot 或预登记。

本次只对已公开 Git 文件做静态对账。上游 `review_saved_results.py` 还记录了公共 ZIP 的 SHA、CRC、27 个唯一成员与路径检查；本次未取得该 ZIP 本体，不能把这些 archive 检查说成本次重新完成。该 review 明确记录 `new_scientific_model_executions_in_this_review=0`、`private_checkpoint_deserialized_by_this_review=false`。其脚本包含提取／写文件操作，本次仅阅读，未执行。[保存证据 review][review]、[review 源码][review-source]、[发布清单][publication]

## 3. 实际训练、数据隔离、样本量与计时

冻结输入是 PG11 自然文本，原件 174311 bytes，SHA256 为 `01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e`；12 章共提取 153860 bytes。按整章 I–VIII／IX–X／XI–XII 分为 train／validation／test；next-byte target 数分别为 **104061／26149／23638**。源代码只从训练章采样，bigram 也仅在训练章拟合；checkpoint 按 validation mean NLL 选择，不按 test 选择。原文身份、章节范围和切分元数据与旧 pilot 相同。[语料实现][corpus]、[训练实现][train-text]、[聚合结果][aggregate]

这支持“实现上按整章隔离，并未把 test 索引送入训练”。它仍是单书内部泛化：重复词句未去重；本审计没有打开私有原始文本再次分章，因此没有额外建立内容级去重或跨作品无泄漏结论。probe 自身使用训练章，不能称为持出来源的长记忆测试。

冻结参数为 seed2931、width32、2 层、25088 个可训练参数、batch8、length64、learning rate0.003、400 updates、每100步验证；三个训练目标都为 teacher-forced **mean next-byte NLL**。实现使用 AdamW、weight decay0.001、梯度范数上限5、2 个 Torch 线程与 deterministic algorithms。每臂重新设置相同 NumPy 窗口随机流，验证包括 step0/100/200/300/400，三臂均选中 step400。[冻结协议][freeze]、[训练实现][train-text]、[memory 训练入口][train-memory]

每臂 `400 × 8 × 64 = 204800` 次 target 更新暴露，来自 3200 个可重叠、有放回采样窗口；训练章有 103557 个合法 length64 起点。这不是 204800 个独立样本，也不是 3200 个保证互异的窗口。三臂合计 614400 次更新暴露，仍共享同一语料和同一随机窗口序列。

持出评估每个 target 恰好覆盖一次；test 为 23638 targets／370 chunks，validation 为 26149 targets／410 chunks。**每个不超过64 targets 的 chunk 都重置状态**，因此本项 test NLL 没有使用跨 chunk 的 >64-token 历史。β=2 的 chunk entropic risk 是评估统计，包含尾 chunk 等权；它不是三臂的训练目标，也不同于按所有 token 加权的 mean NLL。[评估实现][train-text]

| 计时范围 | 保存值（秒） | 解释 |
|---|---:|---|
| RUN_RECEIPT scientific phase | 103.157544928 | 完整科学阶段；预登记上限240秒 |
| RUN_RECEIPT 外层 elapsed | 103.171248762 | 回执外层计时，不能当作纯训练耗时 |
| final aggregate 内部 elapsed | 93.210640575 | 训练入口自己的阶段计时 |
| default 训练臂／独立 probe | 23.883433543／8.204787986 | 臂计时含该臂验证、测试及输出 |
| range_only 训练臂／独立 probe | 22.172921794／9.090674378 | probe 上限30秒 |
| duration_spectrum 训练臂／独立 probe | 20.916049217／8.831730480 | probe 上限30秒 |

三个 probe 均 exit0；总回执 `all_passed=true, exit_code=0, timed_out=false`。这份新运行回执显式给出 Python3.13.18，未给出同等完整的 Torch／NumPy／硬件身份，不能借用旧 pilot 的版本字段填充。公共科学回执没有可用于独立核验本次资源释放的 provider job／allocation／release ID；不能借用解析 Colab 报告的释放证据。[运行回执][receipt]、[冻结协议][freeze]

## 4. 新任务 NLL 已胜 bigram，但不是长记忆效用胜出

| Profile／对照 | Test NLL（nats/byte） | bits/byte | chunk risk（β=2） | 选中 step |
|---|---:|---:|---:|---:|
| default | 2.0790070694244718 | 2.9993731890317825 | 2.143994324788711 | 400 |
| range_only | 2.0778675145511447 | 2.997729158867213 | 2.1417688450799344 | 400 |
| duration_spectrum | 2.1503456345527585 | 3.102292983166496 | 2.20162592424303 | 400 |
| train-only bigram | 2.2894023730715856 | 3.302909450229801 | 不作此列比较 | 不适用 |

数值来自保存的完整 test 结果，三臂均低于同一 bigram。`range_only − default = −0.0011395548733271` nats/byte；`duration_spectrum − default = +0.0713385651282867`，约高3.43%。这是单 seed 的观察，不是显著性或稳健优势证明。bigram 使用训练章全量104061个相邻转移和0.1平滑，训练暴露／计算成本与神经模型不匹配。[聚合结果][aggregate]、[bigram 与采样实现][corpus]

三臂初始化有真实差异：default 的 `dt_min=.05`，`range_only` 的 `dt_min=.0001`，二者 `dt_max=1`，保留随机 time weights；仅放宽下界不等于实际初始化为慢时钟。记录的零输入初始 duration 大致分别为0.48–0.57和0.46–0.54。spectrum 设32个通道的边界齐次 e-fold horizon 为4..256，`duration=1/(.75H)`，time weights 初始为零，bias 写入对应 logit，每层循环移位17；初始 duration 约0.00520833..0.33333333。[profile 实现][profiles]、[各配置原件][publication]

所有参数后续都可训练；spectrum 初始化的4..256不是学后语义记忆跨度保证，也不是固定最终权重、只替换时钟的受控消融。三组首次更新的 embedding／body／decoder 梯度均有限且非零，选中 checkpoint 三组参数均改变。新结果提升了自然文本可学习编码、递推与解码的 PERC/PRED 研究证据；没有产生生产 Cell 参数采用或 durable MEM 闭环证据。[聚合结果][aggregate]

没有400-step GRU对照。旧 pilot 为100-step、seed2911；本次为400-step、seed2931，不能把二者当作同预算模型比较，也不能只把阶段间改善归因于步数。400步预算依据已测 pilot 成本预先冻结，不能因现有 test 已被看见而把它继续当作后续配置选择的未见确认集。[冻结协议][freeze]、[本阶段说明][readme]

## 5. probe 实际测量了什么：共同未来、真实前缀图与全部 lag

`probe_memory.memory_probe()` 的 A、B 前缀分别为训练章I和II的 `[512:576]`，各64 bytes。共同未来为训练章I的 `[576:849]`，273 bytes；其中272个输入与后一位 targets 对齐。A 路径使用 `return_edit_cache=True` 取得实际前缀 embedding 中间张量，以及两个层的四个 `(boundary, ready)` 状态张量，随后将状态直接送入共同未来计算，没有 detach。B 路径在同一重载权重下、`no_grad` 中读取完全相同的未来。`autograd.grad(loss, (embedded,) + state, retain_graph=True)` 求的是实际前缀表示和初态导数，不是共享 embedding 参数梯度的替代品。[probe 实现][probe-source]、[上游状态传播][upstream]

lag0 的状态差取前缀结束处；lag>0 取共同未来 cache 的 `lag-1` 状态，即已推进 lag 个共同输入后、首个计分输入前的状态。logit 差取索引 `[lag:lag+16]` 的16个输出位置最大绝对差；suffix NLL 也只对 A 路径该窗口的16个 targets 求值。不同 lag 的目标位置不同，不能把 NLL 随 lag 变化解释为同一任务的记忆收益曲线。

下表状态差为两个层各自 boundary／ready 差的最大值再取层间最大；梯度列为 **squared L2**，不是 L2 本身。表中有限小数作展示舍入；保存原件保留完整数值。[default probe][probe-default]、[range probe][probe-range]、[spectrum probe][probe-spectrum]

| Profile | lag | 状态差 L∞ 最大值 | logit 差 L∞ | 前缀 embedding 梯度 squared L2 | A 路径 suffix NLL |
|---|---:|---:|---:|---:|---:|
| default | 0 | 0.4005066752 | 2.139249325 | 6.219856667e-4 | 2.3479886055 |
| default | 16 | 4.066228867e-4 | 9.002685547e-4 | 1.093244516e-10 | 2.4573466778 |
| default | 32 | 6.556510925e-7 | 1.907348633e-6 | 1.634005679e-14 | 2.3122670650 |
| default | 64 | 0 | 0 | 2.319565469e-24 | 1.5371301174 |
| default | 128 | 0 | 0 | 2.484826989e-46 | 1.6484442949 |
| default | 256 | 0 | 0 | 1.715296166e-85 | 1.4997402430 |
| range_only | 0 | 0.3884895146 | 2.345373154 | 4.216961961e-4 | 2.3590896130 |
| range_only | 16 | 0.001197874546 | 0.001590967178 | 1.486469684e-10 | 2.4591751099 |
| range_only | 32 | 3.695487976e-6 | 5.245208740e-6 | 3.625021632e-14 | 2.3342592716 |
| range_only | 64 | 0 | 0 | 6.897008304e-24 | 1.5292879343 |
| range_only | 128 | 0 | 0 | 9.455122695e-46 | 1.6478368044 |
| range_only | 256 | 0 | 0 | 7.601409194e-84 | 1.5139895678 |
| duration_spectrum | 0 | 0.4544596970 | 2.571210861 | 3.802855931e-3 | 2.4103493690 |
| duration_spectrum | 16 | 0.07430309057 | 0.3862161636 | 1.040285225e-5 | 2.5747489929 |
| duration_spectrum | 32 | 0.04109552503 | 0.2052903175 | 8.447969141e-6 | 2.4026408195 |
| duration_spectrum | 64 | 0.01785570383 | 0.07130146027 | 1.020157749e-6 | 1.5560060740 |
| duration_spectrum | 128 | 0.007632941008 | 0.02592849731 | 7.782422981e-7 | 1.7727559805 |
| duration_spectrum | 256 | 0.001806974411 | 0.004061222076 | 1.329177437e-7 | 1.7067786455 |

三个 probe 都保留了全部6个 lag，18行实际前缀梯度的 nonzero 字段均为 true，四个初态梯度 squared L2 均有限且非零。它们来自 **同一对训练前缀、同一个共同未来**；18行不是18组独立前缀实验。输入身份跨三臂一致：

| 固定片段 | SHA256 |
|---|---|
| prefix A | `6848642a2f6142ef03025f89d36d592339522fd8038c433a05f9c58d65d6b88a` |
| prefix B | `d00b25e3a866f6bea282356a88a5fd7c897efd395c8b30935b3aa64a11c75c21` |
| common future | `c3e0d9483868c018f2bc6b93d758a0b7947a842cb087d3968a72b4895e53a606` |

共同未来控制排除了自由采样导致后续输入分叉这一混杂，但仍未测量“所保留内容是否有用”：没有 B 路径 suffix NLL、前缀消融的预测改善、延迟标签检索任务、多对 heldout 前缀、互信息或条件信息指标。A 的未来是其训练章中的原连续片段，B 是另一训练章的反事实替换。logit L∞ 差本身也不是 softmax 分布距离、argmax 改变或质量收益；例如统一 logit 平移可改变该统计而不改变分布，原件没有保存分布距离来消除这一可能性。可直接确认的是该固定替换仍造成有限状态／logit 数值影响。[probe 实现][probe-source]

## 6. dtype 核验：不是“F64 梯度证明长记忆”

实际代码顺序是先 `torch.autograd.grad(...)`，再用 `gradients[0].double().square().sum()` 和各状态梯度的同类表达式计算统计。`.double()` **在求导之后**；它将已取得的梯度转换为 F64，再平方与累加。`1.7152961658966092e-85` 是 default lag256 的 **梯度平方 L2 统计**，不是一个原始梯度元素，也不是对整个模型做 F64 前向／反向的证据。[probe 源码第40、52–54行][probe-source]

`create_profile()` 与 `load_profile_checkpoint()` 都以未显式传 dtype 的 `model_type(config)` 建模；重载以 `weights_only=True, map_location="cpu"` 读取、`strict=True` 加载。`HCSNLanguageModel` 的 Embedding／Linear 沿用该 dtype；上游 `_state_dtype(x)` 只有在输入为 float64 时才返回 float64，否则返回 float32。冻结入口未调用模型 `.double()` 或设置 F64 默认 dtype。按这条普通 PyTorch 默认执行路径，模型、prefix embedding 和状态递推是 F32 路径，随后才将得到的梯度转 double 做范数统计。[profile／重载实现][profiles]、[上游 dtype 与构造器][upstream]

初始化 horizon 使用 F64 计算，然后显式转换到 `block.time.bias.dtype` 再写回；零输入 duration 元数据也用 detached double 统计。这些辅助 F64 计算不能改写训练或 probe 主图的精度身份。公共 JSON 没有逐张量 dtype 字段，本次也未读取私有 `.pt` 张量；因此这里明确区分 **冻结源码支持的 F32 执行路径** 与 **回执未逐张量记录 dtype**，不将源码推断伪装成私有张量实测。

default 和 range 的 lag64/128/256 状态／logit 差为源代码直接求最大绝对差得到的零，没有 epsilon 判零门槛。与此同时 autograd 可传播极小非零局部导数，转 F64 平方累加后仍可保存；它不会使已经舍入合并的两个有限前缀轨迹重新可辨。故准确表述是：**极小非零梯度统计不等于 F32 功能性记忆**。spectrum 的有限前向差是更强的动态影响证据，但仍须与上述任务效用缺口分开。

## 7. passed 到底检查什么；partial 与警告是否失败

memory probe 的数学准入是导数有限性；JSON 写入另以 `allow_nan=False` 禁止非有限统计。`prefix_embedding_gradient_nonzero` 和前向差是保存测量，代码没有要求每个 lag 的梯度非零、状态差超过某个阈值，或相对对照提高 NLL；字段也明确写着 `state_decay_is_a_measurement_not_a_pass_fail_quality_threshold=true`。因此不能把 `execution_passed=true` 读成“长记忆质量达到阈值”。[probe 实现][probe-source]

整个执行流程并非只有一个 finite 布尔：训练还检查 objective／heldout loss、精确 target 覆盖、首次更新三组参数梯度与 clipping；入口／重载检查源、配置和权重身份；子进程必须成功，训练生成流程检查 prompt 分块一致性。这些是计算与身份的正确执行门，不是长期记忆收益门。[训练实现][train-text]、[memory 入口][train-memory]、[重载实现][profiles]

`MEMORY_AGGREGATE.partial.json` 顶层 `execution_passed=false` **不是第三臂失败**：它的三条 runs 与 final 完全相同且均成功。源码先把顶层设为 false，在每臂结束后写 partial；循环结束才计算总体 all(...)，加入 bigram 和 selected-trained 总体标志，再写 final。partial 的93.196238485秒是更早的写盘阶段，final 为93.210640575秒。[partial 原件][partial]、[memory 入口第51–108行][train-memory]

主 stderr 为空。三个 probe 各有同一456-byte Torch scalar-conversion warning，位于 `initial_delta` 的报告取标量处；其 SHA256 都为 `e66e8e5bebf5a8c5c3d9e8df4e8dd953c9e8fff154d30d89a1e42f18154c5a52`。该警告没有把随后传入 autograd 的原 state／embedding 变量替换成 detached 标量；保存的全部梯度记录和 exit0 与此相符。没有在审计中改源码或擦除警告。[probe 实现][probe-source]、[原始日志清单][publication]

README 还陈述同一冻结包此前一次资源准入被 `NO_READY_ACCOUNT` 拒绝、未开始科学计算。这是已明确标注的资源层失败；21文件及公共科学 ZIP 的保存范围不含那份前次 plan 原件。本审计不补造该尝试的 job ID、重试次数或释放结论，也不将它计作模型训练失败。[本阶段说明][readme]

## 8. 选中权重重载、真实生成与独立性的边界

`train_memory.py` 为每臂另起 `probe_memory.py` 子进程，传入 source／checkpoint／config 的精确 SHA。loader 验证完整 HCSN 配置的规范化身份、upstream pins、配置绑定的 checkpoint SHA 与实际文件 SHA，然后严格装载选中权重。保存结果显示三臂都完成了该配置绑定重载，并用新39-byte prompt、seed2943、temperature0.8 各生成64 bytes，总计3份／192 bytes 的独立重载生成记录。递推复用真实状态，不是模板输出。[入口][train-memory]、[重载][profiles]、[解码][decode]、[各 probe][publication]

| Profile | checkpoint bytes | checkpoint SHA256 |
|---|---:|---|
| default | 106980 | `26d76c000fbb8e7d8292a9853487e2b1c8f34bbab43c4fb309d0e0cf6821a548` |
| range_only | 107119 | `6af89afcbb01a70cdc87eadd9c4f68e9131a43ca300541e72bbb174c6267f43a` |
| duration_spectrum | 107358 | `2f890f70f963ac48347aa5e2177272136cccc0c3eda114e830e1df43afd2d419` |

| Profile | config 文件 SHA256 | canonical configuration SHA256 |
|---|---|---|
| default | `cd669428ad27ea677955081fec88f4476ceb4b3d5726a362e64ddeb9dd4fd807` | `65eb100c8376b53974b854fe2fc9d66ce8d4edff1e3f9a1babbabdb77f879233` |
| range_only | `28c4fbcf8bf19b28bfed27d48460250eb70cef7433bb61353b6c3ba1b08dd34b` | `6f1436c61f955f762f2e504e2c20a6761eff62441cff595632af8dd52d8bbdf7` |
| duration_spectrum | `b743ae515dfcdf8a1a3e46d13439944fa6ce431c7d06a0dfd97243eb2c500b43` | `083097046c09fdd9f4ab296d37de74eddb9e507cf3270999b449b5ee23a27494` |

三个 probe 的 prompt full/chunk logit 最大误差依次为 `3.814697265625e-6`、`2.86102294921875e-6`、`2.86102294921875e-6`；新 prompt 生成都记录0个 UTF-8 replacement。probe 记录这些数值，但其入口没有另行强制2e-4误差阈值；训练臂此前的两组生成检查才有该阈值。成功生成、UTF-8可解码和数值一致性都不等于语义生成质量通过。[probe 入口][probe-source]、[训练实现][train-text]、[解码实现][decode]

这里的“独立”是 **同次科学工作流中另一个进程重新构造模型并读取冻结权重**，不是另一套训练、另一 seed 或第三方重新获取原文与全权重复算。本次审计和已保存 review 都没有反序列化私有 checkpoint；公开目录不含原文、`.pt` 或生成正文。因此可核对完整身份链与执行记录，不能声称已经完成独立全权重重跑或自由生成质量评审。

## 9. 对当前 MEM／PRED 结论的可用替换表述

> 固定8f4aadcf的自然文本 memory_v2 已完成三个预登记时标配置各400步训练、配置绑定的独立进程权重重载，以及单一训练来源前缀对在共同未来下的六个 lag 测量。三个模型的同书持出 NLL 都优于 train-only bigram；spectrum 在 lag256 仍有非零状态和 logit 差，默认配置与仅放宽 duration 范围的配置在 lag64以后已出现前向差为零。极小非零梯度的 double 平方范数统计不构成 F64 梯度实测或 F32 功能性记忆证明。spectrum 的现有 test NLL 反而较默认高0.071338565 nats/byte，且 test 每64目标重置状态，所以目前建立的是长程动态影响的实际测量，尚未建立有预测用途的稳健长期记忆，也不能据此否定其他长上下文任务中的潜在收益。

尚未闭合的证据具体是：多 seed／多前缀／持出来源复现，能使用超过64-token历史的确认任务，对记忆内容与预测效用的控制，以及对私有权重和完整运行环境的独立复算。以上是本报告定位的证据缺口；本次未新增实验，未将它们包装成已有通过项。旧 E64 身份、四模态共同上下文、动态输出组合、生产 Cell 参数训练／采用均未由此增量闭合。

## 10. 固定身份索引与保留文件

以下文件均按本报告开头的固定8f4提交读取。`N/` 表示 `research/ndu_portfolio_continuation_20261229/natural_inputs/`，`M/` 表示 `N/memory_v2/`，`U/` 表示 `tools/hcsn/direct_stem_20261227/upstream/`。

| 证据／源码 | SHA256 |
|---|---|
| `N/MEMORY_RUN_FREEZE.json` | `070567ab3f1739a04f658d4eba1ab80cb564b727749f1296cfd5d0a7539dae85` |
| `M/RUN_RECEIPT.json` | `ae8b2f4cc43df5520d00dc75c0bbb8cfd1a5ba27dcb7d91db17e910fcaf5f020` |
| `M/results/MEMORY_AGGREGATE.json` | `ebdcdec6443f5ea84cd94a5f6db8dfbfbf865d75a6e6cf63ccb701d87df15618` |
| `M/results/MEMORY_AGGREGATE.partial.json` | `b1153ec9c51c2259f9bf9815623935b3bad614a7ffd709be9bda4bd8420de2c2` |
| `M/INDEPENDENT_REVIEW.json` | `bd1f77e15c216a2696766e6ab5b13f7de72a42b534c11a7b8cc9924662865d9f` |
| `M/PUBLICATION_GROUPS.json` | `1f5ce2d026dcf0e531239ad769e87f22e769b29bc923a6044d4cda764c43d8f6` |
| `M/review_saved_results.py` | `88d22582a701964d8c1d2baafa9f07f404dbe06bd325687ca31f37baf56e4f13` |
| `M/results/default_mean_2931_probe/MEMORY_PROBE.json` | `9c113e7c90f066ee446294189a99fe159e2324b8d29c16680784a5699496d1cf` |
| `M/results/range_only_mean_2931_probe/MEMORY_PROBE.json` | `3882d46dafed30f50a4b010bf6fecb6a687e0c062af71a26189f718db8155030` |
| `M/results/duration_spectrum_mean_2931_probe/MEMORY_PROBE.json` | `3fdcb18cc185abc893c445ecb95544a0991fbefb2802070d71cb9d62c5616b5f` |
| `N/corpus.py` | `62eddb7af667ad14783b1a55980739dfb5e336128d7ecf241d21435043fa2285` |
| `N/text_models.py` | `a2f3f7593ef6db19eb5e5da38350c163e1d6111eb28fdd8ff3ddebe044b5d699` |
| `N/decode.py` | `3bbd4ad0d1f1bfebf12332c39c9423319754577b6d81074634cd8dd8dc0f4dec` |
| `N/train_text.py` | `c40cee950e96934f8047af32e301127612c3c7739dd0940e0a48e7a458257d42` |
| `N/memory_profiles.py` | `2a9fd587426427bd8eff24afcd2ad13f975570080e9161b1e9f60174d391b969` |
| `N/probe_memory.py` | `112b252b797ad58e26eab8ededecbf76b8ba39b6dd4777404fd8598015e4b44f` |
| `N/train_memory.py` | `7708660d6b358a51d9fb104f1ffb62e105678f02fd70dae838e16040aded7d99` |
| `U/model.py` | `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3` |
| `U/config.py` | `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e` |

公共 ZIP 的上游保存身份为58946 bytes／`038b56f09643de62ae7e90bfd5cb413e6e9d9e0d5e17d6d7d73bf90672a23f2f`；运行 bundle SHA为 `b15d9c42f2667605c462ffe9a543410b3621067612210889a62b2e09ed61d46b`。它们是已读回执身份，不是本次从未取得的 ZIP／bundle 原件重新计算值。

本次唯一新增文件为 `research/cell_system_review_20261229/validation/LATE_MEMORY_INCREMENT.md`。旧报告保留身份：`NATURAL_TEXT_INCREMENT.md` 为 `64a69ec34dfbaf900a568f67f3d2e537570ac4627a643e6df9db5c1377067db0`；`LATE_ANALYTIC_COLAB_INCREMENT.md` 为 `0c6ba7837cedbc7ddd93fdf34b1f026197a4cbed9b6daed0b0c6d9990ae7e5e6`。没有修改 Rust、root 文稿、运行环境或冻结 HIA 目录。

[aggregate]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/results/MEMORY_AGGREGATE.json
[partial]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/results/MEMORY_AGGREGATE.partial.json
[receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/RUN_RECEIPT.json
[review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/INDEPENDENT_REVIEW.json
[review-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/review_saved_results.py
[publication]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/PUBLICATION_GROUPS.json
[readme]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/README_ZH.md
[probe-default]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/results/default_mean_2931_probe/MEMORY_PROBE.json
[probe-range]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/results/range_only_mean_2931_probe/MEMORY_PROBE.json
[probe-spectrum]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/results/duration_spectrum_mean_2931_probe/MEMORY_PROBE.json
[freeze]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/MEMORY_RUN_FREEZE.json
[profiles]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_profiles.py
[probe-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/probe_memory.py
[train-memory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/train_memory.py
[train-text]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/train_text.py
[corpus]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/corpus.py
[decode]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/research/ndu_portfolio_continuation_20261229/natural_inputs/decode.py
[upstream]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f4aadcf5c1780b47d1be3b2ade05eb9bec30194/tools/hcsn/direct_stem_20261227/upstream/model.py
