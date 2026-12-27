# Post-Cutoff Tabular WSP：固定来源审阅与同架构三臂重播准备

状态：SOURCE_PREPARATION_ONLY；新的 split、网络构造、forward、Adam、测试指标与外部 LLM 调用均为 0。本文记录原发布资料与静态代码审阅，不把历史数字写成此次实际结果。

## 1. 已固定的问题与比较

主来源为《Knowledge or Memorisation? Weight-Space Programming on Post-Cutoff Tabular Data》，arXiv:2612.26234v1。官方仓库 lusob/wsp-automl 固定到 e715f507416315e7fb7b8b4b0f06beec2a093b93，完整 tree 为 07e2e5f1396ef965fe71a2af40a5a1f372a77a70；tree 未截断，共 1707 项。本准备完整保留 31 件所需官方源码、数据及历史原件，合计 1,053,096 B，逐件 Git blob SHA1、长度与固定 tree 相等，另有 SHA256 清单。仓库无依赖 lock，也未提交本任务原 weights.npz，不能声称还原作者当时整个运行环境或原模型文件逐字相等。

先按公开任务表的行数选择 river_tomorrow / named / seed 0：2204 行，是非对照任务中最小者。选择记录在读取该任务性能前已保存。没有根据历史准确率挑任务或 seed。三臂固定为：A，原保存 build.py 重新构造的 WSP 网络；B，从 A 初始化、原 finetune_mlp 训练 Adam 200 epoch；C，原 random_like 同架构初始化、同一 finetune_mlp 训练 Adam 200 epoch。B/C 的隐藏宽度、参数个数、train/test、随机种子和训练步数相同。不得用逻辑回归或别的 sklearn MLP 替代这两臂后仍称同架构比较。

这检验的是“已发布程序能否重建，并在同一固定划分上比较两种初始化”。它不重新调用 LLM，也不检验新生成程序的成功率、成本、跨 seed 稳定性或整篇九任务总体结论。

## 2. 来源与许可证

代码为 MIT；LICENSE 原字保留。river_tomorrow.csv 与 raw_rivers.csv 来自作者保存的 Open-Meteo Flood / Archive 数据；官方 API 数据许可为 CC BY 4.0，需按其规定注明来源，并保留 Copernicus/GloFAS 归属。复现只用已发布 CSV，不联网执行 fresh_more.build：该函数会抓取并重建多任务数据，而非只读取当前固定输入。

主来源：

- https://arxiv.org/abs/2612.26234v1
- https://arxiv.org/html/2612.26234v1
- https://github.com/lusob/wsp-automl/tree/e715f507416315e7fb7b8b4b0f06beec2a093b93
- https://open-meteo.com/en/licence

## 3. 数据与原划分的证据

river_tomorrow.csv 为 197600 B，SHA256 3d1087e98a62e2b931f2f1c01acca26452a31555faf5021b30b31fd36a437190；raw_rivers.csv 为 171083 B，SHA256 fdb943691016d265d678dfa3e8a88366c61ba7a586e4884003bcea6319462925。已做的 CSV 检查仅是字符串/schema：2204 数据行、每行 11 列。10 输入依次为 abs_latitude、month、discharge_today_m3s、discharge_change_1d_pct、discharge_change_3d_pct、precip_today_mm、precip_last3d_mm、precip_last7d_mm、precip_tomorrow_mm、temp_max_c；标签为 river_rising_tomorrow。

原生成器按河流和日期排序，构造当前流量、1/3 日变化、3/7 日降水和次日降水等特征；标签为次日流量超过当日 1%。最终过滤、dropna 后即使未触及 4500 行 cap 仍会 sample(random_state=0)，因此不可擅自改回原时间顺序。原 split 是 train_test_split(train_size=32, random_state=0, stratify=y)，余下 2172 行为 test；不是 70/30，也不是未来日期外推。应在唯一执行中保留原 CSV 行号及分割原字，不重复分割寻找相同结果。

公开 transcript 另保留了作者实际 train.csv。gzip 29251 B，Git blob f33173694799f520f35a509075b77afddc604141；解压原 JSONL 135278 B / 80 条。record 17 的 tool_use_result/file/content 是完整原 file content，不是屏幕带行号摘录。已仅按字符串提取 2942 B，SHA256 de9ae3ce2e350bc748539bdd5d1fc379e6de06f74226a966274bd6b9793bffec，含表头与 32 行，提供独立的 split 对齐依据。此次尚未计算 sklearn 分割，故尚未宣布匹配。应冻结 CSV 字面/解析语义检查，版本造成差异须保留；不能调 seed、行排序或容差直到对上。

## 4. 原程序及预处理

build.py 为 2475 B / cbe58cb2005658a55f1de85d1876f580e36e7b0ae4baf146bce7d92a134e235b。它是确定性手写权重程序：输入 10，ReLU 隐藏层 [18,8]，输出 2，总参数 368。第一层用九对 hinge 构造裁剪斜坡，第二层组合七项规则，最后为对称二分类 logits；其中一个第二层单元未使用。该文件无 LLM、训练、随机搜索或下载调用。

原 Preprocessor 只在训练集拟合；数值缺失以 median 填充，再用训练 mean 和 ddof=0 的 std 标准化，std≤1e−12 改为 1。保存 build.py 通过 lib.py 读取这些训练统计和 spec。spec 必须严格由相同训练行产生，不能以全 2204 行拟合。当前任务预期为 10 数值特征，实际执行应检验这个前提。

本准备会完整保留 build.py、lib.py、net.py、prep.py 与 finetune.py 原字。必要装配薄层只生成绑定的 spec/train 文件、建立受控模块路径和输出目录，不调用 WSPClassifier.fit 或 brew。原 lib.py 从自身目录读取 spec.json 并写 weights.npz；必须在独立任务目录运行，禁止将它的路径副作用导向原仓库。网络构造后保存、读回、validate，三个训练入口绑定同一初始模型。NPZ ZIP 时间戳和作者未发布模型文件不是可验证的同一性来源；本次以数组字节、结构、元数据和实际产生的模型 SHA 记录。

## 5. 严格保留作者 Adam200

finetune.py 为 3097 B / ec05ca5ed4143d54e3ec0c488b8a885fc9b139716b69341e408b7333ad12a1f1。原 random_like 使用 np.random.default_rng(seed)，每层 W 与 b 都在 ±1/sqrt(fan_in) 均匀采样。它被作者称为 PyTorch-default-style，但实际 RNG 和初始化实现是 NumPy，不能替换为 torch.nn.Linear 后称原方法。

原 finetune_mlp 将权重和输入转换成 torch.float32；seed=0，Adam lr=.003、weight_decay=0，其余是该固定 PyTorch 版本默认值；batch_size=64，而训练只有 32 行，故每 epoch 恰好一次 backward 和 optimizer.step。两个臂各 200 次，合计 400 次；只有固定第 200 epoch 端点用于主要比较，不根据 test 曲线选 epoch 或最佳臂。

原代码记录 epoch 0、1、2、5 以及 10 到 200 每 10 epoch，共 24 个 train/test 曲线点。每臂除了 200 个优化 forward，还做 24 个训练与 24 个测试曲线 forward：248 batch、59296 样本行 forward；两臂共 496 batch、118592 行。test 被用于记录曲线，不进入 loss、early stopping 或候选选择。必须如实计入这部分费用，不能写“只最终看一次 test”。这些是从冻结循环与固定行数推导的预期计数，尚非实际执行账。

训练末点被 .double().numpy() 转回 NumPy 网络，实际值仍是 F32 参数的精确拓宽。A 原程序为 NumPy F64，而 B/C 优化为 Torch F32 后再 F64 推理；这是原作者方法的数值口径差异，三臂报告中应保留，不能默默把 A 先量化为 F32。

## 6. 作者已保存的历史结果

下表来自固定 commit 的 results.jsonl 与曲线末点，不是本次计算：

| 臂 | Accuracy | Balanced accuracy | AUC |
|---|---:|---:|---:|
| 原 WSP | 0.7757826887661142 | 0.6505813015398167 | 0.7183549340857256 |
| WSP + Adam200 | 0.7228360957642725 | 0.597853152677781 | 原曲线没有该字段 |
| Random same architecture + Adam200 | 0.7039594843462247 | 0.5236238242053438 | 原曲线没有该字段 |

原 result.json 记录尝试数 2、生成费用 0.36893099999999995 美元、62.11685 秒；transcript 末条报告 num_turns=14，另一历史记录 turns=22，两者不能无解释合并。原 usage 将新输入、cache creation/read、输出分别记录；重播 saved program 不会再次产生这些 LLM 费用，须把历史生成成本和本次构造/训练成本分列。

历史指标文件仅作末端独立对照，不得用于构造、停止或调参。此次还没有任何新准确率、训练损失或候选。

## 7. 文献结论的边界

随机分割混合相邻河流日期与站点；precip_tomorrow_mm 是保存的次日观测，而不是一个当时可获得的预测产品。原论文也承认随机而非时间划分的限制。本次即使逐指标重现，也不证明未来实时业务能力或 post-cutoff 文本/数据完全未进入训练语料。

named/blind 源码还有两个需保留的精确性边界：blind 在仿射变换后 round(4)，故“标准化后只差符号”的理想推导不能直接宣称为逐字浮点等价；blind 又在重新编码标签后独立调用 stratified split，同一 seed 不足以证明原行号完全相同。这是源级未验证前提，本准备没有新跑 named/blind 划分，也不把它写成已观察到的样本不一致。

README 的旧统计段与论文正文并非同一版本口径：正文为双侧 exact Wilcoxon 并 Holm 校正 14 个比较；README 的旧单侧 p 值不能混用。单个固定 river seed 的 replay 不重算这些整体显著性，也不扩成整篇论文复现。

## 8. 运行环境与当前剩余工作

本地两解释器以及正常远端 metadata 所查的 ai395、rog、desktop 默认/已知备用解释器均未发现 PyTorch；ROG 的已存在 hx-nine-cpu 隔离 venv 也为空。有限目录搜索触及 entry cap 或接口拒绝，因此只说明已查路径，不证明整台机器绝无 Torch。全部 metadata 只使用 stdlib，没有 import numpy/torch 或执行网络程序。

为保住同架构比较，正准备在非 pocket4 主机 ROG 的新任务目录建立 CPU-only venv。候选固定 Py3.12.3、torch2.9.1+cpu、NumPy2.3.5、pandas2.3.3、SciPy1.16.3、sklearn1.7.2 及其完整固定依赖；全部从官方 PyPI / PyTorch wheel 源取得 hash、大小与许可后另交正常安装请求，不改系统 Python、不复用已有生产 venv。作者没有 lock，故这是明确的新数值平台，不冒充作者原环境。

科学封套将使用单 CPU 线程、固定 3 臂与 400 optimizer steps，记录安装成本、parent/child 整体资源和每阶段成本。具体 CPU/wall/AS 与输出门须结合已核环境独立冻结后交审；当前没有科学执行请求，不能把预计预算写成已准入预算。不得自动重试未知训练、扩大预算或改 seed。

## 9. 本审阅的实际范围

完整读了涉及数据生成/划分、预处理、构造、推理、两初始化训练、指标和原 brew/sandbox 路径的源码及论文；此次执行的只有文件读写、AST 语法检查、Git/SHA 字节核对、CSV 字符串结构、公开 transcript 的 JSON/字符串提取、远端 stdlib 环境 metadata。没有 import 作者模块或数值库来做新实验。

下载文本初次落盘多了末尾一个换行；只在去除这一个 transport 换行后长度和 Git blob SHA 同时与固定 tree 完全一致时恢复，30 件文本均通过，原作者代码未改。gzip 另由正式 base64 文件接口取得原字；先前 UTF8 接口拒绝原件保留。所有来源与这些修复有 receipt，不能用转述代替原字。

下一可执行交付应包括：官方 wheel 全 hash 与隔离安装请求；受控三臂 worker / entry / parent；完整 source/data/runtime closure；原 train.csv 对齐门；单次资源与计数协议；历史结果仅后置对照；完整失败前缀和输出保全。独立审阅通过前保持 0 新科学。
