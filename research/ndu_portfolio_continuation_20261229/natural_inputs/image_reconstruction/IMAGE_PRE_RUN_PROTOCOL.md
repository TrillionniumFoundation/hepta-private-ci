# 真实图像状态瓶颈重建：阶段一冻结候选

本阶段检验真实商品图像经过可训练 encoder、实际 HCSN 最终状态及学习 decoder 后的重建和计算图。它不宣称已训练全模态共享基础模型，也不将像素 MSE 解释成用户效用或 NDU。当前文件是执行前协议；实际结果须单独绑定执行源码、数据子集和 checkpoint。

## 来源与数据隔离

原件为 [Zalando 官方 Fashion-MNIST](https://github.com/zalandoresearch/fashion-mnist/tree/b2617bb6d3ffa2e429640350f613e3291e10b141) 的真实 28×28 灰度商品图，官方训练 60,000 张、测试 10,000 张。官方 MIT 许可原字保存在 `FASHION_MNIST_LICENSE.txt`。旧授权缓存的四个 IDX 已重新核完整 SHA、长度和 header，与仓内固定科学协议完全一致，见 `EXISTING_SOURCE_RECEIPT.json`；无需下载新图像。

`fashion_data.py` 从原始像素逐条读取，保留字节原样。原始 train 与 test 分别按域隔离的 SHA256 排序选择固定 indices，域、种子 2951 和排序规则均写入源码。训练使用官方 train 的前 2,048 个排序项，验证取紧接的 256 个；测试取官方 test 的前 256 个排序项。训练与验证 index 集不交叠，不跨原官方 train/test 文件混用。标签只用于保存类计数和报告每类误差，不进入模型、损失或 checkpoint 选择。

私有 subset archive 保存三份 images.u8、labels.u8、indices.u32le、来源 manifest 及许可；每项有长度和 SHA。运行前由已审核准备程序产生其实际 archive SHA，再绑定到科学执行包。加载时同时检查 archive、成员、完整原件身份、固定 indices、shape/count 和许可。训练采用 `float32(u8)/255`，无随机图像增强。

本数据集在既有仓内研究中已曝光。本轮测试仅对本轮训练留出，不能称为来源全新或独立外部图片。未按内容去除原数据的重复商品或相似图像，不对来源级泛化作推断。

## 模型与参数消费者

HCSN 模型将一张图的 28 行当作 28 个输入事件，每行 28 个真实像素，线性映射到 width 32。调用固定上游的 2 层 `HCSNStem`，采用 dt_min=0.05、dt_max=1、默认初态、原 RMS/scan/affine kernel。decoder 仅接收各层最终 boundary 和 ready 的拼接，共 128 个标量；经 128→64→784 的学习 decoder 输出 sigmoid 像素。

原图、最后一行、encoder hidden、全序列 hidden 和标签均没有直接送入 decoder 的支路。上游最后一层的 gate/out 只生成未被消费者使用的层输出，不影响该层的最终状态，故明确冻结这四个参数张量并从 optimizer 排除，保留上游完整 forward。其 2,112 个参数仍分配，其每图 57,344 个前向 dense MAC 仍执行；不得声称这些参数训练了或没有计算成本。

对照 MLP 为 784→41→41→784，两个 tanh 隐层和 sigmoid 像素输出。计划 HCSN active 参数 66,480、allocated 68,592；MLP 66,835 个全部 active。必须与实际模块枚举交叉核验。两臂有相同图像更新量、近似 active 参数规模；前向 dense MAC 计划为 312,832 与 65,969，实际端到端耗时另记，不能称为严格相等物理成本。train-only 平均图像作为零条件基线。

## 小成本 pilot

- 固定两个臂：`hcsn_state`、`mlp`；模型 seed 2953。
- 每臂 100 步、batch 32、Adam lr=0.001、梯度范数 clip 1、CPU 2 线程；每 50 步及末步验证，含第 0 步基线。
- 每臂 3,200 个图像 presentation、2,508,800 个像素目标更新。独立 batch generator seed 为模型 seed+10,000，两臂 batch index 流须逐 SHA 相等。
- 以验证平均像素 MSE 选择 checkpoint，相等时保留更早者；测试不参与选择或停止。选择落在第 0 步须如实报告未训练选中权重，不能假报所有参数已经更新。
- 训练与验证阶段、测试/保存阶段、各臂总耗时、参数、目标数量、source/config/checkpoint SHA 均保存。首次有效更新要求三个 active 参数组梯度有限且非零，所有 active 参数都有梯度；inactive 参数不得有梯度或变化。
- 先完整执行上述 pilot，后续预算只根据实测耗时设置。质量导向的新假设须另立阶段，不覆盖这份配置，也不删除负结果。

## 测量和干预

持出测试报告平均像素 MSE、MAE、由全体 MSE 算得的 PSNR、每图 MSE 第 90 百分位和全部十类的样本数/MSE。同一选中模型测三种状态：实际最终状态、全部置零、对全部 256 个测试状态固定循环交换一位。交换 decoder 输出还与正常输出的对应 donor 比较；此操作不让 decoder 访问目标图。三个结果全部保留，不要求干预一定恶化来选择或删臂。

独立 Python 进程从完整 config、checkpoint 和 subset hash 重新加载每个臂，以固定八个训练样本核验保存重建，最大绝对误差门为 1e-6。对实际 input、encoder 中间张量和 HCSN 的四个真实最终状态求导；MSE 目标先 detach，防止输入梯度走直接目标路径，实际状态保持计算图。三个 active 参数组及所有中间导数必须有限且非零，重新构造的同 seed 初始模型用于核验训练更新和 inactive 不变。

独立资格还执行 state-only decoder 等价、置零输出跨输入恒定、交换输出对应 donor，以及原图上下翻转导致实际 state 和输出变化的诊断。翻转、置零、交换只属于因果/图诊断，不替代自然训练图片。这些功能门不等于更高重建质量，更不等于多模态语义质量。

## 私有与公开产物

原始图像、subset archive、权重、保存的逐图重建和 reload-reference tensors 位于研究仓外的私有执行目录。公开项仅限源码、许可、来源/索引/结果元数据、聚合指标、资格报告和日志。现有文本发布白名单不自动包含此新图像阶段。四模态数据、语音/视频真实 decoder、共享主干、动态 NDU 全局目标和等实测资源质量对照仍保持开放。
