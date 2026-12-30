# 真实图像经过 HCSN 状态瓶颈的重建：固定预算实际结果

本阶段已经实际接通 **Fashion-MNIST 原始像素 → 输入投影 → 真实两层 HCSN 的最终状态 → 学习型图像 decoder**。100 步固定预算下，HCSN 在本次 256 张持出图像上的平均像素 MSE 为 **0.06473536**，MLP 为 **0.07458503**，仅使用训练集的平均图像基线为 **0.08733331**。这是一组单 seed、小子集的重建结果；HCSN 的训练与验证耗时在本次测量中约为 MLP 的 **25.4 倍**，不能据此声称计算效率更高。

来源是已经恢复的四个原始 Fashion-MNIST IDX 文件，采用项目冻结的源指纹、MIT 许可和固定 hash 排序。该数据集此前用于项目其他工作，故“持出”仅指本次训练和选择隔离，不代表项目从未接触过该数据集。此支路没有恢复旧 E64 私有 bank，也没有形成四模态成对上下文、共享生成主干或已校准的 NDU 奖励。

## 数据与训练

固定子集包含训练 2048、验证 256、测试 256 张 28×28 灰度图。训练和验证来自官方 train 的互不重叠索引，测试来自官方 t10k；抽样 seed 为 2951。保留原始 uint8 像素，模型只做 `float32 / 255`，标签用于报告分类误差，不进入模型、训练损失或 checkpoint 选择。私有子集 1,148,663 字节，SHA256 为 `db5c13d3e8b857dce0afca031f3d981497070391b4dc88077aabc9f363189a84`。

两臂均使用 seed 2953、batch 32、Adam 学习率 0.001、100 步、每 50 步验证、2 个 CPU 线程。每臂实际处理 3200 个图像样本、2,508,800 个像素目标；两臂训练索引流 SHA 相同。只在 step 0、50、100 的验证平均像素 MSE 中选最小者，持平取较早 checkpoint；两臂实际都选中 step 100。测试集没有用于配置或 checkpoint 选择。完整分类计数、全部验证历史和测试干预结果见 [AGGREGATE.json](results/AGGREGATE.json)。

## 真实计算图及对照差异

HCSN 把 28 行像素作为 28 个事件，每行经 28→32 投影进入固定上游 HCSNStem。decoder 只接收两层各自最后的 `b`、`ready`，共四个 32 维真实状态，组成 128 维状态瓶颈，再经 128→64→784 学习型映射和 sigmoid 重建。没有原图或 encoder hidden 直接接入 decoder 的旁路。上游 model SHA 为 `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`，对应已经审阅的稳定 affine 积分实现。

末层 gate/out 不被状态 decoder 消费，因此明确冻结其 2112 个参数并从 optimizer 排除，但该分支的 forward 矩阵乘法仍执行。不能把“各活跃参数组梯度及更新非零”写成“所有分配参数均被训练”。MLP 是 784→41→41→784 自编码器；二者活跃参数数接近，但状态维度、decoder 深度和计算量不同，不是等结构或等算力对照。

| 观察量 | HCSN state | MLP |
|---|---:|---:|
| 分配参数 | 68,592 | 66,835 |
| 活跃参数 | 66,480 | 66,835 |
| decoder 输入维度 | 128 | 41 |
| 每图像 dense forward MAC | 312,832 | 65,969 |
| 其中冻结 gate/out 仍执行的 MAC | 57,344 | 0 |
| 训练及验证循环实测秒数 | 1.963139 | 0.077289 |
| 单臂全部阶段实测秒数 | 3.020463 | 0.088942 |

MAC 只统计实际 dense forward 矩阵乘法，未计非线性、scan、反传、验证和运行时开销。MAC 比约 4.74，训练与验证时间比约 25.4；后者只有一次运行，未形成重复性能基准。依执行顺序，HCSN 臂还先承担部分初始化开销，单臂总时间不能解释为稳定的推理吞吐比。

## 测试误差与实际干预

| 测试输出 | MSE | MAE | 基于全局 MSE 的 PSNR dB |
|---|---:|---:|---:|
| 训练平均图像 | 0.08733331 | 0.23291097 | 10.588201 |
| HCSN 正常状态 | 0.06473536 | 0.20492197 | 11.888585 |
| HCSN 状态清零 | 0.19221542 | 0.40138818 | 7.162118 |
| HCSN 状态循环交换 | 0.09983932 | 0.25225771 | 10.006984 |
| MLP 正常状态 | 0.07458503 | 0.22954626 | 11.273483 |
| MLP 状态清零 | 0.16667984 | 0.378975998 | 7.781169 |
| MLP 状态循环交换 | 0.09481052 | 0.25605366 | 10.231435 |

HCSN 正常重建 MSE 比该 MLP 对照约低 13.2%，比训练平均图像约低 25.9%。并非每个类别都占优：例如 class 8 的 HCSN MSE 是 0.09900310，MLP 是 0.09244825。所有 10 类计数、误差和每图像 MSE 的 p90 都保留；没有多 seed 置信区间或语义生成质量证据。

清零干预把全部四个 HCSN 状态置零，交换干预在全部 256 个测试状态之间做预登记的循环移位 1。交换输出与 donor 正常输出的最大误差实际为 0；正常输出相对清零与交换的最大变化分别约 0.701857、0.682431。它们说明 decoder 消费了输入相关状态，不能把状态相关性等同于完整语义理解。

## 独立加载与梯度资格

训练后分别启动新进程，按实际配置、checkpoint、reference SHA 严格加载两臂。资格输入固定为前 8 张训练图，不参与选择；输入梯度的像素目标已 detach，实际 HCSN 状态未 detach。输入像素、编码中间张量、四个实际状态以及三类活跃参数组都有有限非零导数；选中 checkpoint 的三个活跃参数组均有非零更新，冻结的末层 gate/out 变化为 0。

HCSN 的独立 reload 最大误差、以实际 latent 手动调用 decoder 的最大误差、交换与 donor 的输出误差、清零后的跨输入输出差异，均实际为 **0**。输入垂直翻转使真实状态最大变化约 0.611372、输出最大变化约 0.646396。两份资格的全部 gate 都为 true，原件见 [hcsn_state.QUALIFICATION.json](results/hcsn_state.QUALIFICATION.json) 和 [mlp.QUALIFICATION.json](results/mlp.QUALIFICATION.json)。这已经执行了真实计算图、参数更新及重载，没有用 wrapper 形状检查替代。

## 执行位置及保留失败

云正常准入没有空闲的我方 Colab runtime，Kaggle 的既有检查为 HTTP_ERROR，因此按既有授权使用 ROG CPU 后备。只读 venv 是 Python 3.12.3、Torch 2.9.1+cpu、NumPy 2.3.5；绑定两个 CPU、2 GiB 内存和 240 秒科学预算，既有环境未修改。训练及两次新进程资格均 exit 0，合计科学墙钟 **8.549192 秒**；见 [RUN_RECEIPT.json](RUN_RECEIPT.json) 和 [ROG_RUN_RECEIPT.json](ROG_RUN_RECEIPT.json)。

首次子集准备已经写出有效 archive，但驱动脚本额外使用 Python dict 直接相等比较，遇到整数类别 key 与 JSON 回读字符串 key 的表示差异而 AssertionError。随后只核验既有 archive，使用 canonical JSON 比较，通过 CRC、固定索引、payload SHA、计数和不重叠检查；没有重新抽样。原 stderr、job exit 1、更正回读 stdout 都在 `source_preparation/`。

训练和资格完成后，外层发现私有 ZIP 有 **4,935,850 字节**，超过单 artifact 的 4 MiB 断言，故外层 exit 1。公共 ZIP 已完整写出且 CRC/身份通过。runtime 保留原私有 ZIP 及失败 stderr，机械分为三个不超过 2 MiB 的字节片段，核对重组 SHA 与原 ZIP 相同；没有科学重跑。见 [ARTIFACT_REVIEW.json](ARTIFACT_REVIEW.json) 和 [process.stderr.log](process.stderr.log)。原图、像素子集、权重和逐图重建张量始终留在私有目录。

## 可复核入口及仍开放的工作

[review_saved_results.py](review_saved_results.py) 核查原公共 ZIP 的 CRC、24 个成员及各自 SHA、11 项冻结输入、实际数据版本、配置/权重/reference 身份、验证选择、训练流、参数计数、分类误差加权一致性、PSNR 定义、梯度及干预记录、子进程状态与原封装失败。[INDEPENDENT_REVIEW.json](INDEPENDENT_REVIEW.json) 已实际生成并通过；审阅没有加载私有像素/权重，没有重复模型实验。私有 ZIP 重组由 runtime 核验，独立审阅引用该回执，没有声称再次读取私有包。

原公共 ZIP 为 48,668 字节，SHA256 `48d7c001e32521164f55c0419cbbd35919b8492d2254f712aa44b44814f91e6a`，在授权 ROG 的 `continuation-20261229/execution/image_state_actual_rog_v1/image_state_public_results.zip`。命令为 `python review_saved_results.py --public-archive /path/to/image_state_public_results.zip --output /new/path/INDEPENDENT_REVIEW.json`。公共结果已逐字展开在本目录；历史上游按冻结 SHA 核验，没有把后来变化的工作树当作当时依赖。

这一结果解除小型真实图像状态瓶颈分支的执行与可复核性阻塞。独立文本、图像和语音支路仍需要统一状态/动作接口、成对多模态数据、可比较的输出效用、预算约束策略及真正的闭环策略实验，才接近多输出 NDU 组合管理目标。
