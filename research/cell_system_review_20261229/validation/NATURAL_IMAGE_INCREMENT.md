# 自然图像增量复核：真实状态瓶颈重建 pilot

## 1. 固定范围与结论

本报告只审固定提交 **`d12ee8dcb37b003bf3f100e4e1816e70f17cbf84`** 的 `research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/` 全部 **32 个文件**，以及核对其绑定所必需的三个既有依赖。后续 main、修复或新运行不属于本报告。伴随的 [NATURAL_IMAGE_INCREMENT.json](NATURAL_IMAGE_INCREMENT.json) 保存关键身份、实际指标、失败和审阅边界。

**结论：不能再把自然输入实绩概括为“只有自然文本”。** 本增量已有真实 Fashion-MNIST 像素 → 可训练输入投影 → 两层真实 HCSN 最终状态 → 学习型像素 decoder 的实际训练、持出重建和新进程重载资格。它属于小规模独立图像研究支路，尚未形成共享多模态主干、成对跨模态任务、NDU 效用校准或组合策略训练。[协议][protocol] [模型][models] [实际聚合结果][aggregate]

未发现足以推翻这一限定执行／重建结论的 P0/P1；确认一处 **P2-IMAGE-01：保存前八张切片视图时仍携带完整底层存储**，影响私有产物体积和传输成本，详见第 7 节。本报告保持原源码与原结果，不修复或重训。

本轮只读取固定 Git blobs、解析已保存 JSON、核对 SHA／长度及已保存数字的算术关系；**模型导入、训练、推理、测试、资格脚本重执行、数据请求均为 0**。没有加载私有像素、权重或逐图张量；没有重新取得原公共 ZIP 或复核其 CRC，已有 ZIP／私有分片核验只按原回执表述。新增 Rust Native／HIA 集成资格为 **0**，不能把 ROG 上的 PyTorch CPU 执行记作该支路的 Native 集成。

## 2. 真实目标、数据分割与信息边界

训练目标是 `mean((reconstruction - pixels)^2)`，即 28×28 灰度像素 MSE；报告还计算 MAE、全局 MSE 对应的 PSNR、每图 MSE 的 p90 和十类分组误差。没有分类监督、用户效用、NDU 风险函数或预算分配目标；目录名称包含 NDU 不改变实际损失的含义。[训练 L26–36、L49–122][training]

| 数据项 | 固定规则与已保存实绩 |
| --- | --- |
| 原件 | 官方 Fashion-MNIST 四份 IDX，既有授权缓存；源码固定各文件长度、完整 SHA、IDX header，原身份回执记录四份均匹配且无新下载 |
| 分割 | 官方 train 按域隔离 SHA 排序：前 2048 项训练、随后 256 项验证；官方 t10k 独立排序取前 256 项测试 |
| 排序 | seed 2951；输入域分别为 `official_train`、`official_test`；相同 hash 时按原 index 排序 |
| 表示 | 原 uint8 像素；仅 `float32(u8)/255`，无随机图像增强 |
| 标签 | 用于类计数、分组误差；不进入模型、损失、batch 选择或 checkpoint 选择 |
| 私有子集 | 1,148,663 字节；SHA256 `db5c13d3e8b857dce0afca031f3d981497070391b4dc88077aabc9f363189a84` |

分割函数的两个 train 切片没有 index 交叠，测试来自另一官方原件。加载器核对 archive SHA、成员集合、成员尺寸及 SHA、固定 indices、表示和许可；原准备回读记录的三个 split 与最终聚合结果完全一致。本轮验证的是源码规则和已有身份／回读记录之间的一致性，未重新读取四份私有 IDX 或 subset 内容。[数据源码 L9–144][data] [来源回执][existing-source] [更正回读][prepare-readback]

**“本轮持出”不等于“来源全新”。** 协议和结果均标明该数据集已在项目内曝光；没有按商品内容去重或检验近似图片跨 split，也没有恢复旧 E64 私有 bank 的身份。本轮支持固定实验内的训练／验证／测试隔离，不支持来源级新颖性或外部图片泛化保证。[协议][protocol] [来源候选][candidate]

## 3. 模型消费者与成本配平

HCSN 将每张图的 28 行作为 28 个事件，每行 28 像素先投影至 width 32。两层实际 `HCSNStem` 使用原 affine/scan 路径、初始 boundary/ready 均 0.5、dt 范围 0.05–1、sequential scan。decoder 拼接两层各自最终 `b`、`ready`，四个 32 维张量合成 128 维输入，经 `2*latent-1`、128→64→784、tanh/sigmoid 输出图像。[模型 L21–48][models] [固定上游状态生成 L124–153][upstream-block] [Stem L181–207][upstream-stem]

源码没有将原图、最后一行、input projection hidden 或全序列 hidden 直接送入 decoder。第一层 gate/out 会影响第二层输入；末层 gate/out 只生成不被本消费者使用的最终层输出，因而四个参数张量被冻结并从 optimizer 排除，完整 upstream forward 仍执行。这里的真实消费者确为状态，而非用 HCSN 名称包装普通 hidden readout。

| 比较量 | HCSN state | MLP |
| --- | ---: | ---: |
| 分配参数 | 68,592 | 66,835 |
| active 参数 | 66,480 | 66,835 |
| inactive 参数 | 2,112 | 0 |
| decoder 输入维度 | 128 | 41 |
| 学习 decoder | 128→64→784 | 41→784 |
| 每图 dense forward MAC | 312,832 | 65,969 |
| 冻结末层 gate/out 仍执行的 MAC | 57,344 | 0 |
| 训练与验证循环秒数 | 1.963139424 | 0.077288619 |
| 单臂全部阶段秒数 | 3.020462738 | 0.088941617 |

参数枚举的总和与 active 求和均与聚合结果一致。dense MAC 可由源码直接复算：HCSN 为 `28×28×32 + 2×28×4×32×32 + 128×64 + 64×784 = 312832`；MLP 为 `784×41 + 41×41 + 41×784 = 65969`。这些数排除非线性、scan、反传、验证和运行时开销。[参数声明与消费者 L84–94][models] [实际成本与参数][aggregate]

两臂**同原始信息、同图像 presentation 数、近似 active 参数数**；并非同瓶颈维度、同 decoder 深度或同实测资源。HCSN dense MAC 为 MLP 的 **4.742106 倍**，本次训练／验证时间为 **25.400110 倍**。后者是单次 CPU 观察，不是重复性能基准；单臂总时间还受先后执行和初始化影响。不能把质量差异归因于 HCSN 核本身已经完成等结构、等算力对照。[独立保存结果审阅][saved-review]

## 4. 实际训练、选择与好坏结果

两臂 seed 2953、Adam lr 0.001、batch 32、100 步、gradient norm clip 1、CPU 2 线程。独立 batch generator 使用 seed+10000；每臂实际为 **3200 次图像 presentation、2,508,800 个像素目标**，并不表示 3200 张不同图像。两臂随机取样索引流 SHA 同为 `08f2ccca6dae975033e1949718a42531a32f842d356bec8bce1f62f9758b8167`。[训练 L49–92][training] [聚合结果][aggregate]

只按验证平均像素 MSE 在 step 0、50、100 中选择；代码使用严格“小于”更新，平手保留较早 checkpoint。两臂实际均选中 **step 100**，测试评估在选中并加载权重后进行，没有以测试值选择 checkpoint 或停止。

| 验证 MSE | step 0 | step 50 | step 100（选中） |
| --- | ---: | ---: | ---: |
| HCSN | 0.1733390944 | 0.0818855624 | 0.0657494507 |
| MLP | 0.1724524760 | 0.0886395565 | 0.0735091657 |

测试集有 256 张、200704 个像素，以下全部是原保存值；本轮没有重新计算模型输出。

| 测试输出 | MSE | MAE | 全局 PSNR dB | 每图 MSE p90 |
| --- | ---: | ---: | ---: | ---: |
| train-only 平均图像 | 0.08733331 | 0.23291097 | 10.588201 | 0.12755837 |
| HCSN 正常状态 | **0.06473536** | 0.20492197 | 11.888585 | 0.10833949 |
| HCSN 全状态清零 | 0.19221542 | 0.40138818 | 7.162118 | 0.23100978 |
| HCSN 状态循环交换 | 0.09983932 | 0.25225771 | 10.006984 | 0.17082375 |
| MLP 正常状态 | **0.07458503** | 0.22954626 | 11.273483 | 0.11274146 |
| MLP 状态清零 | 0.16667984 | 0.37897600 | 7.781169 | 0.20234500 |
| MLP 状态循环交换 | 0.09481052 | 0.25605366 | 10.231435 | 0.14967500 |

HCSN 正常 MSE 比该 MLP 低 **13.205964%**，比训练平均图像低 **25.875523%**。反例仍须保留：class 8 的 HCSN 为 **0.09900310**，MLP 为 **0.09244825**，HCSN 更差；HCSN 的两种状态破坏结果也不能选掉。平均图像仅用训练图求均值，是无输入条件信息的基线；普通 MLP 是已训练的弱架构对照，两者都不足以建立广泛方法优势。[完整测试原值][aggregate] [训练平均图像计算 L149–155][training]

对六组已保存模型测试指标，本轮只复算了类计数加权 MSE 和 `-10 log10(MSE)`：前者最大差 **1.3877787807814457e-17**，后者差为 0。这是保存数字一致性检查，不是新模型实验。没有多 seed 置信区间、跨数据集或语义图像生成质量结论。

## 5. 真正更新、状态路径与重载资格

首次更新记录表明两臂所有 active 参数都有有限梯度，三个 active 参数组的梯度平方和非零；选中 checkpoint 的输入 encoder、recurrent/MLP body、output decoder 三组均发生变化。HCSN 三组更新平方和分别为 **1.09695543、7.93993594、86.86558185**；末层 gate/out 四张量变化均为 **0**。这是“每个 active 参数有梯度、每组有非零更新”，不能升级为“每个参数元素均有非零更新”或“所有分配参数均训练”。[梯度／变化检查 L97–125][models] [聚合结果][aggregate]

训练后两个新进程分别核对完整 config、subset、checkpoint 和 reload-reference 身份，strict 加载权重，并以同 seed 新初始化模型比较参数变化。资格输入是固定前八张训练图；损失的像素目标显式 detach，实际状态没有 detach，避免输入导数直接走 MSE 的目标支路。[资格源码 L17–108][qualification-source]

| 原保存资格 | HCSN | MLP |
| --- | ---: | ---: |
| gates | 10/10 true | 10/10 true |
| 实际状态形状 | 四份 [8,32] | 一份 [8,41] |
| 新进程 reload 最大误差 | 0 | 0 |
| state-only decode 最大误差 | 0 | 0 |
| swap 对 donor 输出误差 | 0 | 0 |
| zero 后跨输入输出差异 | 0 | 0 |

HCSN 输入、编码中间张量及四个真实最终状态的导数均有限非零；资格记录中的垂直翻转使状态最大变化 **0.61137223**、输出最大变化 **0.64639628**。全部 256 测试状态的循环交换，与前八张训练图上的资格干预是不同统计域；报告保留二者，未混用其幅度。[HCSN 资格原件][hcsn-qualification] [MLP 资格原件][mlp-qualification]

**新进程重载不是独立重写模型 oracle。** `state_only_decoder` 使用同一 decode 实现，检验计算图和消费者一致性；zero/swap/flip 检验输入相关状态被使用，不能替代语义或跨模态质量。原私有 checkpoint/reference 只核对其公开身份链，本轮未加载它们。

## 6. 身份链与两次原失败

已核对以下固定 Git 字节身份，未依赖后续 main：

| 核对项 | 本轮结果 |
| --- | --- |
| 目录清单 | 32 文件；`PUBLICATION_GROUPS.json` 登记其余 31 文件的 SHA、字节和行数，全部匹配 |
| 执行前 candidate | 7 个文件身份匹配；其 `root_review_pending_no_scientific_run` 是执行前历史状态，不覆盖后来 actual_rog 实绩 |
| 执行输入 | 11 项匹配：8 个图像源／协议／候选文件，加 text_models、upstream config/model |
| 公共展开产物 | ARTIFACT_REVIEW 登记的 24 个成员，各自对应固定源码或展开结果，字节／SHA 全匹配 |
| 运行绑定 | config 摘要、checkpoint 描述、reference 摘要、subset 身份、两臂参数变化与 qualification／aggregate／run receipt 一致 |
| 日志与准备 | 三个科学阶段 stdout/stderr、外层 stdout/stderr 身份匹配；更正准备回读的 splits 与最终 aggregate 相同 |

其中固定 upstream model SHA 为 `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`，config SHA 为 `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e`；调用层 `text_models.hcsn_types` 加载前会逐个验证。[执行输入回执][run-receipt] [依赖加载][text-models] [发布 manifest][publication]

32 文件集合的 SHA256 为 **`a3bd286b950da8f22b0da75f38575b26551fde93f60f51d3aae3821f14e57b62`**，规则为目录内相对路径排序后，逐行 `sha256 + 两空格 + path + LF` 的 UTF-8。关键原件摘要同时保存在伴随 JSON。

必须分开保留两个失败：

1. **子集准备 exit 1。** archive 已写出；外层额外断言 `manifest == result['manifest']` 因整数类别 key 与 JSON 回读字符串 key 不同而失败。源码的 class-count 构造与 JSON 转换支持此解释；后续回读同一 SHA archive 使用 canonical 表示核对，未重新抽样。原 job `1a2c0efeae4-49c7-13b34`、stderr 和更正回读都在目录中。[原准备状态][prepare-status] [原准备 stderr][prepare-stderr] [更正回读][prepare-readback]
2. **外层封装 exit 1。** train、qualify_hcsn_state、qualify_mlp 三个子进程均 exit 0、未 timeout；随后私有 ZIP **4,935,850 字节**超过 4 MiB 断言，外层失败。公共 ZIP 已生成。原私有 ZIP 保留，runtime 机械分为三片并记录重组 SHA 不变，没有科学重跑。不能把科学成功改写成原外层 exit 0。[原外层 stderr][outer-stderr] [ROG 回执][rog-receipt] [产物回执][artifact-review]

`AGGREGATE.partial.json` 的 `completed=false` 是写最终完成标记前的副本：其中已有两个 run，逐项与 final 的 run 相同，且没有 `failure` 字段，不应计作第三次科学失败。

原科学三阶段总墙钟 **8.549191955 s**；原外层墙钟 **8.837097024 s**；240 s 科学预算、300 s transport timeout 是上限，不是耗时。ROG 为 Python 3.12.3／Torch 2.9.1+cpu／NumPy 2.3.5、CPU affinity 2、Torch 2 线程、2 GiB 内存上限，记录 child peak RSS **331280 KiB**。这些资源事实既不等于 GPU，也不增加 Native 资格。[运行回执][run-receipt] [ROG 回执][rog-receipt]

公共 ZIP 的原记录是 48,668 字节、SHA `48d7c001e32521164f55c0419cbbd35919b8492d2254f712aa44b44814f91e6a`。本轮没有重新读取 ZIP，因此“CRC 通过”仍属于既有独立审阅的回执事实；私有 ZIP 的重组也是 runtime 回执事实，并非本轮独立重组。已保存 `INDEPENDENT_REVIEW.json` 的结果与本轮展开成员核对一致。[原独立审阅实现][review-source] [原独立审阅结果][saved-review]

## 7. P2-IMAGE-01：前八张视图没有收缩保存的 storage

**定位：`train_image.py:21–23,112–113`。** `save_tensors` 直接调用 `torch.save`，四个私有重建项传入的是 `test_x[:8]`、`normal[:8]`、`zero[:8]`、`swapped[:8]`，没有拷贝为紧凑的新 storage。[保存调用][save-views]

PyTorch 2.9 的序列化语义会保存 tensor 的 storage 和元数据，切片视图可以将比逻辑 tensor 更大的底层 storage 一起保存；先 clone 才会得到只含所选元素的新 storage。这里四个来源 tensor 均由 256 张测试样本构成。[PyTorch 2.9 官方说明][torch-serialization]

源码与已保存尺寸给出具体证据：

- 四份逻辑前八张 float32 的像素负载应为 `4×8×28×28×4 = 100352` 字节；
- 四份完整 256 张底层 storage 为 `4×256×28×28×4 = 3211264` 字节；
- 原 HCSN／MLP 重建文件实际为 **3,213,979／3,213,781 字节**，分别只比后一数多 2715／2517 字节，符合完整 storage 加序列化元数据的表现。[重建文件原尺寸][aggregate]

因此 `[:8]` 约束的是视图形状，未约束物理保存量；它是私有产物膨胀和传输成本的具体来源，与原 4 MiB 封装超限记录相符。**这不表示公开泄露了私有图像，也不推翻训练、指标或 reload**：公开目录没有原像素／权重，质量计算在保存之前完成，reload-reference 另有显式 clone。本审未打开私有张量，因此没有声称逐个检查其内部 storage 成员或独立算得修复后的 ZIP 大小。

后续修复可在私有保存边界对选定切片制作紧凑 clone，并单独验证存储量、恢复值与原数值一致；应采用新版本与新回执，保留本次原失败和原产物。本报告仅记录固定 d12 的问题，不修改其源码、预算门限或证据。

## 8. 对 root 主线表述的直接影响

可采用的限定表述是：

> 固定 d12 增量已有真实自然图像的状态瓶颈重建 pilot：两臂各训练 100 步，HCSN 的真实最终状态进入学习型像素 decoder，完成持出评估与两臂新进程功能资格。正常重建 MSE 优于本次 MLP 和训练均值基线，但瓶颈／decoder 配置不同、MAC 和单次实测训练成本更高，并保留类别负例及原封装失败。它扩展了自然输入实绩，尚未闭合共享多模态生成、全局 NDU 效用／策略训练或 Rust Native 集成。

从七族／stem 路线看，这支持 PERC 输入投影、真实状态表征及学习型输出消费者的研究级组合，也提供本次固定优化器确实更新参数的 LEARN 证据；不等于生产在线学习准入、CTRL/NDU 组合决策或 ACT 的真实外部操作已完成。不同自然模态仍须分别绑定自己的数据、目标、执行和消费者，不由本图像 pilot 代为宣布其他模态资格。

[protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/IMAGE_PRE_RUN_PROTOCOL.md
[data]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/fashion_data.py#L9-L144
[models]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/image_models.py#L21-L125
[training]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/train_image.py#L26-L171
[qualification-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/qualify_image.py#L17-L108
[aggregate]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/actual_rog_v1/results/AGGREGATE.json
[existing-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/EXISTING_SOURCE_RECEIPT.json
[candidate]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/IMAGE_SOURCE_CANDIDATE.json
[hcsn-qualification]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/actual_rog_v1/results/hcsn_state.QUALIFICATION.json
[mlp-qualification]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/actual_rog_v1/results/mlp.QUALIFICATION.json
[run-receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/actual_rog_v1/RUN_RECEIPT.json
[rog-receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/actual_rog_v1/ROG_RUN_RECEIPT.json
[artifact-review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/actual_rog_v1/ARTIFACT_REVIEW.json
[publication]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/PUBLICATION_GROUPS.json
[saved-review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/actual_rog_v1/INDEPENDENT_REVIEW.json
[review-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/actual_rog_v1/review_saved_results.py
[prepare-status]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/actual_rog_v1/source_preparation/ORIGINAL_PREPARE_JOB_STATUS.json
[prepare-stderr]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/actual_rog_v1/source_preparation/prepare_original.stderr.log
[prepare-readback]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/actual_rog_v1/source_preparation/corrected_readback.stdout.log
[outer-stderr]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/actual_rog_v1/process.stderr.log
[save-views]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/train_image.py#L112-L113
[text-models]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/research/ndu_portfolio_continuation_20261229/natural_inputs/text_models.py#L11-L37
[upstream-block]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/tools/hcsn/direct_stem_20261227/upstream/model.py#L124-L153
[upstream-stem]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d12ee8dcb37b003bf3f100e4e1816e70f17cbf84/tools/hcsn/direct_stem_20261227/upstream/model.py#L181-L207
[torch-serialization]: https://docs.pytorch.org/docs/2.9/notes/serialization.html#saving-and-loading-tensors-preserves-views
