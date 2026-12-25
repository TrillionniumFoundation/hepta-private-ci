# Omni 本地真实音频构造兼容候选 v2（仅源码）

## 本次增量与固定来源

本候选保留已审 v1 的一次 Dream loader、延迟训练专用 deepspeed、真实 AudioEncoder/SenseVoice 类、本地主 checkpoint 唯一权重装载、无自动 hub 下载和 dtype/device 接线。唯一新增行为是：在构造 tokenizer/frontend/音频模型之前，同时强制校验本地三个真实音频资产的**长度与 SHA256**；任一不一致即失败。v1 目录保持原样，补丁从同一原始 HF 两源码重新生成，输出至新目录。

主模型固定为 `lijiang/Omni-Diffusion@2233ee1ae2aa2b63e00466197afdeea0ca9e0901`。音频资产固定为 `FunAudioLLM/SenseVoiceSmall@b89267fa807589e4cdafce084da4ed022326d062`。新增 FunASR 1.4.30 仍是后继兼容候选依赖，不把它追认成原 checkpoint 的训练版本。

| 本地文件 | 字节数 | SHA256 |
|---|---:|---|
| config.yaml | 1,855 | f71e239ba36705564b5bf2d2ffd07eece07b8e3f2bbf6d2c99d8df856339ac19 |
| chn_jpn_yue_eng_ko_spectok.bpe.model | 377,341 | aa87f86064c3730d799ddf7af3c04659151102cba548bce325cf06ba4da4e6a8 |
| am.mvn | 11,203 | 29b3c740a2c0cfc6b308126d31d7f265fa2be74f3bb095cd2f143ea970896ae5 |

三项身份来自已经完成的官方小资产/header 获取，RESULT SHA256 `ae2c2b3e075a25bdf5daf808d14aa475a8135c86c739f6a93f4d41ae9841ef75`，其原 MANIFEST SHA256 `b7fb8eb03629f2c59539266c948156f715d76fc3327693aacfb0e98068f9c3f9`。本次准备只读取已保存回执与两原始源码，不安装、导入或加载模型，不下载新资产。

## 构造和加载合同

调用者须显式设置 `config.ndu_audio_assets_dir` 指向上述三项原件所在目录。构造器读取三项内容，计算长度和 SHA256；完整映射与固定表全等后才解析 YAML，并把其中 BPE、CMVN 路径改为该本地目录。不得换成空音频模块、随机初始化后声称完整 checkpoint 或在线下载另一 revision。

固定 YAML 必须含显式 `model_conf`；只允许本地 reviewed `SenseVoiceSmall/SenseVoiceEncoderSmall` 注册类。传入 `init_param=None`、`trust_remote_code=False`，禁止 FunASR 的 download_model 分支及独立 model.pt 装载。HF 主 checkpoint 是所有神经参数的唯一填充来源。构造阶段不调用全局 set_all_random_seed 或 torch.set_num_threads。

Dream.from_pretrained 调用父方法一次并要求 loading_info 完整：missing/unexpected/mismatched/error_msgs 均为空，ignore_mismatched_sizes 必须为 False。调用者请求 tuple 时返回(model,loading_info)，否则返回model；不做 catch 后隐藏再次加载。generation_config 仍使用固定 checkpoint 的真实配置。

deepspeed 只在原训练 gradient-checkpointing 分支需要时导入。本候选没有声明该训练分支已兼容，也不把后继最小推理依赖误写成训练依赖全集。

音频 features 遵循已实际 materialize 的 embed.weight dtype/device；meta 参数直接失败。lengths 同步到该 device，encoder mask 跟随输入 dtype/device。保留真实 frontend/tokenizer，未资格化跨设备 offload。

## 源码准备与审核边界

`patch_sources.py` 首先验证原两源 SHA，再以唯一锚点和 AST 方法边界生成补丁；只对文本做变换及 ast.parse，保存统一 PATCH.diff、前后源身份与 SOURCE_BINDINGS，并再次核原两源未变。输出必须为不存在的新目录。生成源的 AST 通过仅表示语法可解析。

v1 patcher SHA256 `110c82e4d15f63ff4b9765976329b5f536fcf256ac7ecda0bc925b04172170fc`。v2 与 v1 的 generated Dream 源应完全相同；SenseVoice 的增量应只增加三项资产长度/SHA核对和保存同一次读取的身份。本次留存 v1→v2 差异供独立审查，不修改 v1。

后继实际资格须核对主 index 与四 shard header 的全 1,260 keys，特别是 921 个音频键以及 CTC [25055,512]/[25055]、embed [16,560] 等形状；完整 loading_info、已物化张量和真实音频输入都需实际验证。单独 strict=True 或此源码准备均不构成该资格。

## 资源和结果口径

根已获取的 header 元数据给出四 shard 总 16,075,690,238 B，其中 BF16 tensor payload 16,075,524,734 B、四 headers 165,504 B；另有 index 127,992 B。最大单 shard 4,992,396,112 B。该数字不是已下载/验证完整 LFS 权重的声明。

小型 NF4 算子兼容探针与真实主 checkpoint 加载是两道不同门。官方 Colab research 档位单文件 128 MiB 不能容纳最大原始 shard；不得修改合同或移除文件限制。完整模型使用用户已授权且具备所需合同的资源另行冻结执行。此候选不预填加载、音频效果、四模态或联合训练成功结论。
