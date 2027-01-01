# Theta 官方源码与 Neuron 接口审计：一次 LAPE 索引检查未完成

本报告核的是 Weight Space Labs 的 Theta 官方发布，和此前同名近似的 toy WeightSpaceLab 项目不同。结论有两层：官方代码提供真实的权重编码、解码与 latent 优化接口；但当前 Neuron 四个参数张量能否直接使用随包 LAPE，仍未核实。唯一获准的完整索引检查触发了冻结的 90 秒墙钟上限，保留为失败，没有延长预算或另起下载。

这次没有下载 Theta 权重或 LAPE 向量，没有调用外部 8B embedding，没有导入目标模型、运行神经前向、训练、修改候选或改变生产配置。本文的架构适用性判断来自固定源码；作者的重构指标不是我们的复现结果。

## 1. 固定来源与版本

| 来源 | 固定身份 | 本次范围 |
|---|---|---|
| 官方发布页 | <https://www.weightspacelabs.ai/theta/>，页面日期 2026-12-08 | 接口和作者实验说明 |
| Theta 论文 | <https://arxiv.org/abs/2612.25075>，v1，2026-12-15 | 方法与范围；不把前作 WeightCLIP 2607.03551 当本论文 |
| 官方 Git | `weightspacelabs/theta`，`e389fc60f3961e72bec04a58a647c07d8971f879` | 20 个文本源/配置/Notebook，103,088 B，完整 UTF-8 与 Git blob 身份 |
| 官方 200M 模型库 | `weightspacelabs/theta-200M`，`f7e7f518f777035b8cb0dedf835603145c3caedf` | 配置、LFS 大小/SHA与本次公开索引流 |

20 件源码的路径、长度、SHA-256、Git blob 和固定 URL 在 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)。官方代码与模型卡声明 MIT；本交付只公开来源身份、我们的审计和检查器，不复制论文正文。

主要官方实现入口：

- [pipeline_weight_space.py](https://github.com/weightspacelabs/theta/blob/e389fc60f3961e72bec04a58a647c07d8971f879/src/theta/pipeline_weight_space.py)：`encode`、`decode`、`prepare_state`、`EncodedModel`。
- [lape.py](https://github.com/weightspacelabs/theta/blob/e389fc60f3961e72bec04a58a647c07d8971f879/src/theta/lape.py)：精确名称/形状匹配与随包 lookup。
- [tokenizer.py](https://github.com/weightspacelabs/theta/blob/e389fc60f3961e72bec04a58a647c07d8971f879/src/theta/tokenizer.py) 和 [windowing.py](https://github.com/weightspacelabs/theta/blob/e389fc60f3961e72bec04a58a647c07d8971f879/src/theta/windowing.py)：256 值 token、2,048 token 窗口及 padding。
- [quickstart.ipynb](https://github.com/weightspacelabs/theta/blob/e389fc60f3961e72bec04a58a647c07d8971f879/notebooks/quickstart.ipynb)、[refine.ipynb](https://github.com/weightspacelabs/theta/blob/e389fc60f3961e72bec04a58a647c07d8971f879/notebooks/refine.ipynb)、[train.ipynb](https://github.com/weightspacelabs/theta/blob/e389fc60f3961e72bec04a58a647c07d8971f879/notebooks/train.ipynb)：自定义 LAPE、重构 latent refinement、任务损失训练。

## 2. 接口有真实实现，但不是无条件适配器

`encode` 与 `decode` 的 pipeline API 在 `torch.inference_mode()` 中运行。Tokenizer 对每个浮点且非空 tensor 编码为 F32 token，非浮点/空项依赖参考 state dict 恢复；解码再转换回参考 dtype。恢复原 dtype 不意味着恢复原值或原始 F64 字。

`EncodedModel` 同时保存 latents 和完整原始 state dict。公开接口中的该 Python 对象因此不能直接被称为一份仅占原 checkpoint 一半的独立压缩档案。窗口内 256→128 的表示压缩与实际交付对象大小是不同口径。

Tokenizer 对宽度大于 2 的矩阵按行补齐到 256，宽度不大于 2 的张量可以打包。按 Neuron 已知四张量形状作源码级计数，`w1/b1/w2/b2` 对应 48+1+4+1=54 个 token；默认 pipeline 仍补齐一个 2,048-token 窗口。若 latent 用 F32 存储，2,048×128 的 latent 约 1 MiB，已大于原 4,324 个 F64 参数的 34,592 B。这是尺寸推导，不是新模型执行或压缩率实测。

源码里的 LayerNorm/RMSNorm 是 Theta 网络内部算子，不等同于自动对任意目标 checkpoint 做可逆的逐层标准化。当前 inference tokenizer 没有以目标层均值/方差消除任意量纲的通用步骤。含 BatchNorm 的作者示例还涉及单独的统计重估；不能把该例视为 pipeline 自动保证 BN 行为不变。

## 3. LAPE 是当前直接接入 Neuron 的未闭合条件

官方 `layer_string` 的精确格式是 `name: {key}, shape: {tuple}`。Resolver 必须覆盖全部浮点非空 state-dict 项；显式 supplied 向量优先，否则查随包 store。缺项会抛出 `ValueError`。默认代码没有为未知层生成零向量、随机向量或自动换用其他 embedding 模型。

对当前 Neuron，要查的是以下四个小写字符串，不能把改名后的 PyTorch wrapper 键当同一接口：

| 原参数 | 形状 | 官方精确 lookup 字符串 | 本次最终判断 |
|---|---|---|---|
| `w1` | `(48, 85)` | `name: w1, shape: (48, 85)` | 未确定 |
| `b1` | `(48,)` | `name: b1, shape: (48,)` | 未确定 |
| `w2` | `(4, 48)` | `name: w2, shape: (4, 48)` | 未确定 |
| `b2` | `(4,)` | `name: b2, shape: (4,)` | 未确定 |

官方索引是完整 JSON 字符串数组，`{text: row for row, text in enumerate(rows)}` 使重复文本采用最后一行。本检查也采用该语义；只有完整数组、完整字节数、完整 SHA 和 EOF 都通过，才允许公布 present/missing。前缀没有找到不能证明缺项。

自定义向量的官方 Notebook 使用 `HF_TOKEN` 与 `Qwen/Qwen3-Embedding-8B`，取规范化后的前 512 维；原 LAPE 配置记录 producer_dim=4096。当前没有授权调用该外部服务或下载新 8B。使用零/随机向量或另一个 embedding 会改变方法，不能作为同一官方 roundtrip。

## 4. Latent refinement 及任务优化均包含梯度

`refine.ipynb` 冻结 Theta 参数，但使 latent `z` 具有梯度，使用 Adam，学习率 0.05，默认每窗口 10 步。目标是按窗口计算的 masked relative squared weight error；明确调用 `loss.backward()`。这可以不使用任务训练数据，但不是 gradient-free，更不是无需拟合。

`train.ipynb` 进一步通过可微 decoder 与 `functional_call` 把任务交叉熵梯度传回 latent。它用 `w0 - decode(shell(z0)) + decode(shell(z))` 统一初始网络，latent 按半径 sqrt(128) 处理；默认最多 10,000 步，并每 10 步查询测试准确率达到目标后停止。该例的停止集暴露和 decoder/梯度成本应一起计量，不能仅数优化步数就宣布相同预算优势。

官方 200M 模型卡在六个目标网络上的作者汇总是：原网络平均 77.7，直接重构 37.9，10 步 refinement 后 44.6。它显示有损重构与改善重构误差的可能性，不保证超过原模型，更不保证 Hepta 的动作、风险或受保护参数保持。我们未重跑这些作者指标。

## 5. 官方 200M 取得与内存范围

固定 HF revision 的公开 LFS 元数据给出：

| 对象 | 字节数 | SHA-256 |
|---|---:|---|
| `model/model.safetensors` | 864,820,232 | `b0cf54a408762e83673edb3308c3c2f752a840911eecf8090d5d78cdd1c12bbc` |
| `preprocessing/lape.safetensors` | 1,628,102,752 | `cec11468762c75ee42fb50ecc1a275e3705b546671613ec472113d44dc173178` |
| `preprocessing/lape_index.json` | 117,610,114 | `b654ac413a57ae8324119bc1677ed066efb83c6dc8bc9f43325d25a91784d535` |

三件合计 2,610,533,098 B，还没有计入解释器、网络激活、输入模型和加载临时副本。LAPE lookup 在需要匹配向量时加载矩阵；默认整个库的取得不能按四个小向量的大小计费。上述仅是已观察大小/源码，不是当前可用 RAM 或 GPU 资格证明。

同版本依赖最低声明包括 Python 3.10、Torch 2.2、Transformers 4.45、Diffusers 0.30、HF Hub 0.24、safetensors 0.4。当前已有 ROG CPU 环境不是完整 Theta 依赖与性能资格。未为此安装包、获取大权重、启动 GPU 或随机 toy 复现。

## 6. 唯一公开索引检查：明确失败，不能解释为缺键

冻结事件 `wsp0b80-theta-lape-index-membership-v1`，原 H `1a29f1a9297-d253-c2c8`，host `rog`，首次提交且没有应用层重试。源码 SHA `0307886a4bda341fa51786463511d5fbe97ea1a3f59e9bb836b7b0bcff8ac123`，正式协议 SHA `66cfb75cb820f51604d0546a225447e1c16ebf90fbe98965335f53c8254ae6f1`。

资源合同：Python CPU soft/hard 12/13 秒、alarm 90 秒、AS 128 MiB、单文件 32 KiB、输出合计 128 KiB；H 监督 100 秒/192 MiB/25% CPU。只流式读取固定公开索引，禁止凭据、模型、向量、目标输入或新目录扫描。

| 原保存量 | 结果 |
|---|---:|
| H 终态 | `failed`, durable exit 1，非 UNKNOWN |
| 原固定失败码 | `PYTHON_WALL_LIMIT` |
| 完整 stdout / stderr | 774 / 562 B，均 offset 0 到 EOF、synced、未截断 |
| 索引 body 字节 | 61,997,056 / 117,610,114 |
| 已解析前缀行 | 864,991 |
| EOF | false |
| 显式对象 open / redirect | 1 / 1；HTTP request intents 合计 2 |
| 应用重试 | 0 |
| `mapping` / `missing_keys` | null / null |
| `absence_claim_allowed` | false |
| 六个保存文件 | 26,169 B，全部逐字回收并与 manifest 核对 |

Python 在墙钟上限后保存了完整失败记录。终末 stdout 的 after-fsync CPU 为 0.970460048 秒、wall 为 90.00540474895388 秒，观察 maxRSS 25,952 KiB；这些是该源码打印时点，不能冒称整个 H 生命周期成本。外层 `timed_out=false` 只说明没有 H 超时终止；Python 自身墙钟拒绝依然成立。最后 post-flush 成功门再次拒绝，产生已保存 stderr。

结果中的 observed SHA 仅是所读前缀摘要，不是全索引的固定 SHA。前缀四个字符串的 occurrences 都是 0，但本报告不由此推断任一键不存在。索引 body 未落盘，未继续 Range 请求或改预算重读。

回收阶段曾只读请求错误的名字 `INPUT.json`，工具返回找不到；该原错误保留。随后按原 manifest 的真实名称 `INPUT_BINDING.json` 回收。这是传输定位错误，不是第二次索引检查，也没有改动原输出。

## 7. 对 Hepta 的采纳结论

官方权重空间表示值得作为一个不同的研究方向记录，但本轮不能把它接成已有 B49 或 Pocket 修复方案。B49 当前要求保护原 147 个 F64 字、原参数球及真实 producer 动作；Theta 的整网有损 F32 tokenize/decode 不自动满足这些合同。Pocket 的大 encoder、未合并 LoRA 和原数值 epoch 也需要独立的完整适配与资源封套。

最小有意义下一步的前提是完整核定 LAPE 四键覆盖及对应向量身份；本次失败没有完成这个前提。当前停止在可复核的源码、公开资产身份和一次失败的 metadata 请求，不以随机架构/随机 LAPE 制造一次名义“成功复现”，不为本轮增加任何模型或下载事件。

## 8. 可复核文件

- `metadata_event/source/inspect_index.py`、输入、冻结协议、原请求、根审阅与 freeze diff。
- `metadata_event/output/`：原六件输出，包含完整源与失败 RESULT。
- `metadata_event/receipt/`：原 H start/status/logs、完整 stdout/stderr、逐字回收证明及错误名字的原响应。
- `evidence/` 和 `SOURCE_MANIFEST.json`：官方来源 URL/版本/文本身份；不含模型权重、向量、私有样本、凭据或论文全文。

Library 已知配额限制仍保留。本交付走本地/ROG 原输出和公共 Git；没有重试大包上传，也没有把资料出版当作模型性能资格。
