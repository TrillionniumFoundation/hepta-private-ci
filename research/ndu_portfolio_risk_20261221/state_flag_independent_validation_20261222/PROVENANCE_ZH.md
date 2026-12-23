# State-flag 独立验证输入来源审计

## 结论与边界

当前追溯范围内没有可以认证为“从未用于训练、选择或研究评分”的原 UCI 验证池。现用 512 条是原 1078 条训练数组的原序前缀；其初始生成器继承的参数早已在该 1078 条训练池上训练。余下 566 条不是事先保留集。原 359 条开发验证、360 条测试，以及另取的 3823 条 UCI 输入均已有评分。

这是对已绑定模型、数据、源码和保存结果的结论，不是对所有历史文件、所有研究人员或所有外部数据源的全局审计。没有重放训练批次，故不声称每条训练样本都实际出现在每次梯度更新中。训练池资格和已有全池评分足以排除“566 条干净保留集”的说法。

本轮只进行了来源读取、NPZ/NPY 字节解析、16 个参数张量的 F32→F64 精确提升核对和四个数组前缀核对；没有导入原模型、NumPy 或 Torch 来重算科学结果，没有生成 RNG、forward 或新评价。新 MNIST 适配器仅为 SOURCE ONLY 候选。

## 已闭合的字节链

| 环节 | 固定身份与实际证据 | 能说明什么 |
|---|---|---|
| 原数据准备 | `data.py` SHA `9c949c117fd3a860b5baef521c9dd9e520acc10b5c2366d4628dcfec7b5d53db`；数据清单 `7fbdc483ffc253ed9f2a6ff94fb00db064107b47a568b83c049633473bf30e9b` | sklearn digits 1797；1078/359/360 标签分层样本划分，未保留逐 writer 身份 |
| 原训练池 | `train.npz` 211074 B / `912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5` | 1078 个唯一 id；现用 512 与余下 566 不相交，但均属于原训练池 |
| 原生成器训练 | `train.py` `4219b07802ac31628d2c363e88135084c5b847ed5a5a8ceb1a82823f1d2f63e1`；训练清单 `6aa69398a19fce0718e659c34ad43ad6103153c2a1aae3402d87ec918c50ef24` | seed 1103，240 warmup + 240 joint 更新；父 checkpoint `f3b15862b52245dc0483b4d1f1ff4cc854903200dc81e76ae24290d84dc814b5` |
| low-cost 初始生成器 | 67932 B / `5bae5f9a1dcd4b8caf0aa53beb1e92b2308a798dcd771bcf06e44d501fe833ac` | 16 个张量逐值、逐字节等于父 checkpoint 的 F32→F64 提升；首末文件身份相同；“initial”不表示未训练 |
| 512 打包程序 | [固定 Git 源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0a4fd6a33f0fdcb7301765851fd79b1c40e3ea75/research/ndu_portfolio_risk_20261221/package_pilot.py)，blob `dbdcc7de565c4a26d36cc6100e826b5ac4597677`，6932 B | 对 `x,target,label,id` 分别取原数组 `[:512]`，没有产生新样本 |
| 512 输入 | 101091 B / `1acfc1baaf0c969c411521ea559f0c4526ea7c4b30f273c40efb4dbaec986c47`；INPUT_MANIFEST `fc7a762adba95cf30ae93881296603e20647a3088a40951bc7b287a1271871aa` | 四个数组的 dtype、shape、全部 payload SHA 与原 1078 前缀完全一致；不是仅比标签或 id |
| 旧 actor 初值 | 7148 B / `60001b384fc77a3f03dd0178ccf31d37231353089f98b90d0b456fffa8a51c7f` | 原打包输入身份已核；没有把 actor 的更早训练逐值转换核验冒充本轮完成 |

包装程序的只读显示副本曾因落盘多加一个末尾 LF；旧副本已保留。随后从原 Git 工具回包恢复两件精确原字节，重算 Git blob 与原对象相等。此修正不触及任何模型、训练输入或既有科学文件。

## 已曝光输入的范围

| 输入 | 保存证据 | 当前允许的称呼 |
|---|---|---|
| 原训练 1078，含当前 512 | 训练清单及后继全池训练评价 | 训练数据；剩余 566 不是未训练验证集 |
| 原 validation 359 | `static_selection.json` SHA `94e31095211bcce90a706ac499036baca3498bbeb5d05c0453c4abf9e09ea6cd`，后继多次开发评价 | 已使用开发集 |
| 原 test 360 | `test-finished.json` `9d05daa45e67caf5b046933b1a7d3c1506bca72526e755f54182f160e4da1ff5`；seed1103 joint summary `672049b32bc4087f285c997256275ae8b94fbc7d5fde3a9bfda420f141174cdf` | 已完成测试；不能重新命名为本轮盲测 |
| UCI 外部 3823 | cohort `0873c5b83c61cae619cd294296d899ad95730f8cf256eecbe18de8b27bbd0fe0`；path score `404b99ad2b27b6a52582769b636860bc440d8e4dca423e6d2f42b8a13f8948dc`；law score `48c4e3c77c468ca33da4bab7a081e48f04fefd65eff39c1fb899d3fa5ed81711` | 原独立外部评价已曝光；全部 3823 保留并已评分，非新 reserve |

UCI 官方说明 optdigits 来自 43 位书写者，原训练/测试按 30/13 人分开；当前 1797 内部的 1078/359/360 是二次样本划分，不能继承该 writer-disjoint 结论。3823 的原外部 writer 范围不能抵消其结果已经公开使用的事实。UCI 另列的原始 32×32 变体尚未建立与现有 5620 条的逐样本映射，也不能仅凭另一个文件名视为未见保留集。[UCI 原始说明](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits)

## 新数据域的可比定义

MNIST 官方测试文件含 10000 张 28×28 灰度真实手写数字和 0–9 标签。候选方案固定使用全部 10000 个原序 test id，不取训练文件、不按类别或结果筛样本。当前追溯的模型初始化和训练闭包没有 MNIST 数据输入；本方案尚未下载、解码或评分 MNIST。这个限定事实不等于证明所有研究人员从未看过该公开基准。[Keras 数据说明](https://keras.io/2/api/datasets/mnist/)

原 UCI 的 8×8 数值是 32×32 二值图的 4×4 on-pixel 计数，除以 16。新方案把整幅 28×28 灰度图作固定面积平均到 8×8，再除以 255。两者获取和预处理分布不同，不称相同原任务的 IID 新样本，也不把 28×28 重建质量冒充 8×8 目标质量。可以公平比较同一新目标、同一损坏输入上的固定 baseline 与固定两元素编辑；历史 UCI 数值不与新域数值混合平均。[UCI 处理定义](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits)

MNIST 的公开许可由 Keras 标为 Yann LeCun、Corinna Cortes 版权所有、CC BY-SA 3.0。后继派生数据必须附作者、来源、许可链接和明确的缩小/损坏修改说明，派生数据遵守相同许可；这不把原项目代码改为数据许可。[数据许可出处](https://keras.io/2/api/datasets/mnist/)、[许可正文入口](https://creativecommons.org/licenses/by-sa/3.0/)。CVDF 是取得原作者许可的镜像；冻结的 TensorFlow Datasets v4.9.3 清单提供两个 test 压缩件的长度和 SHA256。本轮读取的是清单文本，尚未验证下载数据。

## 实际工具边界

本地字节审计实际 `b346db/0`；ROG 前缀审计 job `1a2a228a0ce-d253-11b34` 为 succeeded/0，stdout 1284 B、stderr 0，双 EOF、durable/complete/terminal confirmed。这两次是已保存数组的来源核验，绝不计作新验证集模型结果。完整请求/返回/输入首末身份在私有取证目录；公开 `BYTE_AUDIT.json` 仅作其去私有路径投影。

当前仍需：审阅并冻结新域适配器；只获取固定两个 test 文件并核完整身份；资格检查独立评分及两元素导出；完成固定预算评价的源码、运行时与产物冻结后执行。旧 selected-only 与 batch32/q52 的实现一致性仍有具体缺口，详见 `SAMPLER_INTERFACE_ZH.md`。
