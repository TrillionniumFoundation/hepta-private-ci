# AQ 标签单步研究：原始输入身份审查

## 已核实的输入

本审查只读取原源码合同、指定 NPZ/NPY 与 safetensors 的头信息和原始字节摘要。没有进行新 forward、softmax、梯度、谱分解、候选构造、dtype 转换或新验证集数据访问。结果不是一次新的科学试验。

原始归档固定在 Git `9c6a95edc220021af828db888ba555263b9cc29f`，AQ 构造源码来源为 `381592a13f9d834dbf6aadf393692fa9af7f5a7d`。详细原 Git 路径、blob 身份、NPY 文件摘要和数组 payload 摘要均见 [INPUT_INDEX.json](INPUT_INDEX.json)。下表的 raw SHA 仅覆盖 C 顺序数组 payload，NPY 头和压缩文件的摘要另行记录。

| 角色 | NPZ 成员 | dtype / shape | raw bytes | raw SHA256 |
|---|---|---|---:|---|
| X_train | `train_hidden.npy` | `<f4` [64, 128] | 32768 | `16d0695822efc1f7047426e016070c8943e40415bb4aa1444f5ad4dbfa1c73a0` |
| y_train | `train_y.npy` | `<i8` [64] | 512 | `1973cb57de54d83c6923fb87a2d4a1a3cac3ebd809a9764cd6b2c8f69ecdc146` |
| parent_train_logits | `train_z.npy` | `<f4` [64, 50304] | 12877824 | `383b19a24db54ad54cab7ff9dd9137bea0c823dfd7536cf7e359a2cb5408f218` |
| P_protection | `protection_hidden.npy` | `<f4` [32, 128] | 16384 | `f0902f3a73dec9c9fb75accbb2a33137e1500a498383f2f9fb1bb8a3fd5204ad` |
| T_target | `target_hidden.npy` | `<f4` [8, 128] | 4096 | `35bd11bd68cc028b7e895f891828f8796aa57fa2ef355b026546f82757973a13` |
| y_target | `target_labels.npy` | `<i8` [8] | 64 | `7b0f23f755f6d84774e69c3018282a3fb19a3a540d6f714698d86199b5b5c0bc` |
| W_AQ_stored_F32 | `weight.npy` | `<f4` [50304, 128] | 25755648 | `fd27d33a6feec7db2c65948455df51f893d98d1770b20ed93166ce186bf0707b` |

### 文件与路径别名

- `X_train`、`P_protection`、`T_target`、目标标签、prompt 和 solution：`[AQ_EVAL_TASK]/construction/CONSTRUCTION_INPUTS.npz`，63773 B，SHA256 `4387f910ab127e3c7d3faae4a47be8b74dd95349678b24a01da668bf8e0eb9c0`。
- `y_train`、Parent 训练 logits：`[PEER_OWNED_TASK]/inputs/FIT_INPUTS.npz`，17810025 B，SHA256 `3808619e95c586d1cd87ec1df14016e6928f4245cdb5083f0881d64e81b4b916`。`y_train` 与原 study 的 `train_y` 逐字节相同。
- 实际 AQ 头：`[AQ_EVAL_TASK]/construction/AQ_HEAD.npz`，15214913 B，SHA256 `609d8fde9e91c3d55bf7ed72a888110932b3484e5e98d95387d06b5273518da4`。
- 公共 Parent 模型：`[DIRECT_SEQUENCE_TASK]/artifacts/direct_boundary_v1/model_cache/model.safetensors`，28143920 B，SHA256 `116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1`。同目录五个 tokenizer/config 文件也匹配原协议。

实际私有宿主路径只保留在执行者的私有索引；以上别名用于公共归档，不表示另一份数据。

## 必须保留的身份区别

**40 行硬锚点来自 AQ/direct 的原 32 行 protection 与原 8 行 target。** 本审查没有组装新的 40 行矩阵，也没有计算其 rank。后续协议必须固定二者的堆叠顺序。

AQ/direct 保护 hidden 的 raw SHA 为 `f0902f3a73dec9c9fb75accbb2a33137e1500a498383f2f9fb1bb8a3fd5204ad`。旧 study 的 protection hidden 为 `75f3e67e964f5e2286298cbfada10593b85cdd8c8356dedf2ec0c78b3e268689`，不相同；旧 typed-feature 96 行缓存的后 32 行不能替换 AQ 锚点。两者保护标签相同，task 编码也有区别。原 study 与 direct 源码选择相同的 16 篇文章及位置，但 direct 在另一次模型运行中重新计算 hidden，AQ 再原样复制 direct PREPATCH。本审查未测差异数值，不能仅凭源码认定具体浮点原因或误差大小。

原 direct `PREPATCH_INPUTS.npz` 在历史 ROG 路径已不存在，但 Git9c 中的归档仍可访问：21150 B，SHA256 `d3fe4231cb4315b691fd2c6e2faa66ee55e3cbf2ff54658fd696055da2a7968d`，blob `ed3092c451ca3f27b1bbde3106063dbdc814a105`。其全部 8 个 NPY 成员与现存 CONSTRUCTION_INPUTS 对应成员完全一致，因此需要的原始保护、目标字节并未丢失。

**FIT 的 `train_z` 是 Parent W0 的 logits。** 在本次审查的 construction/FIT 输入归档中没有 AQ 对 64 行训练 hidden 的 logits；这不是全机不存在的断言。未来若在实际 AQ 处构造标签梯度，应使用实际 AQ F32 头和这些训练行形成该点的完整词表 logits，不能用 Parent 概率冒充 AQ 概率。本审查没有执行这一步。

实际 AQ 头是 `build_candidate.py` 将 `parent.astype(float64) + delta_q` 转存为 F32 后的 `AQ_HEAD.npz::weight`。原 `evaluate_fresh.py` 校验候选数组身份，`execution_support.py::ModelAccounting.install` 将该 F32 数组写入真实输出头并检查数组相等。这里依据冻结源码、候选身份和原执行工件确认来源，没有检查一个当前常驻的已加载模型。

## Parent F32 原头尚未独立物化

四个已审目录的即时文件列表中未定位到单独保存的 Parent F32 raw 头；原 FACTORS 成员目录也不含 Parent 头。此结论限于已索引目录与原工件，不声称完成全机搜索。

公共模型的 `embed_out.weight` 在磁盘上的 dtype 是 **F16**，shape `[50304,128]`，raw 12877824 B，raw SHA256 `7c313f5f56093226a46430a2573b12de61fd553fbd9203f9eb9ce0caab83802f`。原协议在 `load_parent` 中核对的运行时 **F32** 头 raw SHA256 为 `c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6`。两种编码不能混称为相同 raw 字节。

冻结准备步骤可以只解析该固定 safetensors 的指定张量，执行 F16→F32，要求完整 F32 摘要匹配历史 pin 后才交给构造器；无需模型实例化或 forward。本审查没有执行转换，因此历史 F32 pin 未标为本轮重新核验。

## 训练标签与目标来源

数据来源为 `Salesforce/wikitext / wikitext-2-raw-v1`，revision `b08601e04326c79dfdd32d625aee71d232d685c3`。本索引的 train/protection/target 均来自原 **train split**。

原 study 以 seed `2026122201` 抽 48 篇文章，前 32 篇用于训练，后 16 篇用于保护。每篇取 hidden 位置 `[63,127]`，标签是原序列的实际下一 token `[64,128]`，不是伪标签。`data_model.py::FrozenModel.observe` 的顺序与原 `train_task` 字节绑定。

原 direct 以 seed `2026122211` 从训练 split 抽一篇、排除上述 48 篇，固定 prompt 为前 64 token，solution 为 token `[64:72]`。target hidden 对应正确前缀轨迹位置 `[63..70]`，target labels 与 solution 的 raw SHA 完全相同。这 8 行来自**一篇旧训练文章**，不等于后来的 fresh8 验证文章。

精确源码位置：`run_study.py:127–133`；`data_model.py:113–138`；`direct_sequence_boundary_v1/run_boundary.py:37–53,129–149`；AQ `build_candidate.py:29–38,64–69,96–104`；`execution_support.py:211–218,235–254`。对应 blob/SHA 完整保存在 [ORIGINAL_PREPATCH_AND_SOURCE.json](ORIGINAL_PREPATCH_AND_SOURCE.json)。源码行引用仅用于定位已固定文件。

## CPU 环境与只读成本

本次元数据探测成功执行系统 `/usr/bin/python3`：Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3。探测使用 `importlib.metadata`，未导入这些数值库。原有 BLAS 单线程 getter 证据保留在执行者此前数值运行时审查收据中；后续冻结运行仍应由自身资源收据核实线程设置。

已有 AQ 任务的 `DEPENDENCY_RESTORE.json` 记录另一 venv：Python 3.12.3、NumPy 2.4.6、SciPy 1.16.3、Torch 2.14.1+cpu、safetensors 0.8.0。其路径是 `[AQ_EVAL_TASK]/venv/bin/python`。这里复用的是既有恢复收据，并未把旧 direct 任务那个已缺失的 venv 当作当前入口。下一步若只需 NumPy/SciPy，不需要新装 Torch 或运行 backbone。

- 主文件/字节审查 H job `1a2b902ba58-49c7-d66`：exit 0；worker 0.281130532 s、CPU 0.2571 s、peak RSS 29424 KiB；H 创建至终态 6.752 s。
- 补充目录/依赖元数据 H job `1a2b90aaf64-49c7-ddf`：exit 0；worker 0.082947036 s；H 创建至终态 0.825 s。
- 两项都申请 CPUQuota 100%、MemoryMax 256 MiB；分别 timeout 120 s 和 90 s。此次审查没有记录实际 cgroup 控制值，不能把申请值写成实测值。无新 cloud plan、训练或模型计算；这些成本计入输入审查，不计入新候选训练时间。

[PUBLIC_MANIFEST.json](PUBLIC_MANIFEST.json) 记录公共工件本身的字节身份。输入索引内的原始收据摘要对应未脱敏原件，公共副本的摘要以 manifest 为准。没有对已完成候选、结果或科学协议做修改。

## 补充：原 train/protection 前缀缓存

依后续原训练/保护 native 验收的准备要求，仅从原 Git9c OBSERVATIONS 读取两个旧前缀成员的 NPY header 并流式计算 payload 摘要；没有解码 token 数值、没有读取 development/test 成员、没有运行模型。完整证据见 [PREFIX_INPUTS.json](PREFIX_INPUTS.json)。

| 成员 | dtype / shape | raw bytes | raw SHA256 |
|---|---|---:|---|
| train_prefix_tokens.npy | `<i8 [64,128]` | 65536 | `33290b1717090f279dfad018120d5e7b3275e555b710c871439774fed1ac7b16` |
| protection_prefix_tokens.npy | `<i8 [32,128]` | 32768 | `5a328b0deaa7a176d961eddf0765ddb794ba88d232dd4511874bfbb4d57e690e` |

原 `run_study.py:279–286` 将每行已观察 prefix 写入长度 128 的 I64 行，剩余位置用 `-1` 填充。对应真实 prefix 长度来自原 hidden 位置 63/127；新验收入口须按冻结源码处理 padding，不将 `-1` 作为 tokenizer ID。目标 prefix64/solution8 则直接使用 AQ CONSTRUCTION 中已绑定的两个成员。40 锚点的拟定顺序已由根任务指定为保护 32 行后目标 8 行；本次仅记录该接口顺序，仍未组装矩阵或做谱运算。
