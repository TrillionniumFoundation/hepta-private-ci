# 冻结 tokenizer、CPU processor 与 v4 autograd 的实际资格

## 当前结论

三个明确的功能资格已有实际通过证据：corrected resource v3 对固定真实 Qwen tokenizer 的 admission、其真实 CPU logits processor/warpers preflight，以及 unchanged v4 生产函数在有限合成模型上的真实 PyTorch autograd。冻结源、输入、容差和 seed 均保持原样。这些结果不把旧 Colab admission 失败改成成功，也不把原未知云训练改成完成。

| 资格 | 实际观测 | 结果文件 |
| --- | --- | --- |
| 真实 tokenizer | 85,170 个 admitted ASCII token 单例、333 个全表拼接组、8,836 个单字节有序对、2 个 EOS；NFC 的 128 个 ASCII 单例和 16,384 个有序对 | `tokenizer_processor_v2/TOKENIZER_ADMISSION.json` |
| 实际 CPU processor | 96 个固定 mask admission、75 个 processor 位置、3 条最长路径、5 个负例拒绝、真实 upstream generation-config merge 隔离 | `tokenizer_processor_v2/PROCESSOR_PREFLIGHT.json` |
| 实际 autograd | 4 条固定完整路径、每条 60 个可训练坐标、8 条原生产 sampler 轨迹、4,096 个分组联合批次、4 次优化器更新 | `autograd_v1/RESULT_SANITIZED.json` |

摘要分别见 [GATE_STATUS_V2.json](GATE_STATUS_V2.json) 和 [AUTOGRAD_STATUS_V1.json](AUTOGRAD_STATUS_V1.json)。旧 `ACTOR_SOURCE_FREEZE_V3.json` 的 pending 与 autograd `SOURCE_FREEZE.json` 的未执行字段是冻结时的历史状态，没有被覆盖；本目录提供后续新执行证据。

## 输入身份与原失败

真实 tokenizer 原件来自已保存的 `Hepta_NDU_Constrained96_v1_Failed_Original_Execution_20261219.tar.xz`，其失败阶段是旧 no-normalizer admission，模型调用数为 0。固定 Qwen tokenizer 实际配置为 NFC。恢复过程检查外层包、nested archive 000/001 和原 artifact manifest，按已固定 SHA 验证原文件，未把 JSON probe 当作 live tokenizer。

| 文件 | 字节 | SHA-256 |
| --- | ---: | --- |
| `tokenizer.json` | 11,422,654 | `aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4` |
| `tokenizer_config.json` | 9,732 | `d5d09f07b48c3086c508b30d1c9114bd1189145b74e982a265350c923acd8101` |
| `config.json` | 726 | `660db3b73d788119c04535e48cf9be5f55bc3100841a718637ae695b442f27dd` |

三份文件均绑定 `Qwen/Qwen3-0.6B` revision `c1899de289a04d12100db370d81485cdf75e47ca`。只下载了该固定 revision 的 726 字节模型配置来取得真实 vocab size 151,936，没有下载权重。[原件来源](INPUT_PROVENANCE.json)与[再次材料化核验](INPUT_MATERIALIZATION_V2.json)记录可复核身份。

本地首次 tokenizer-only 运行曾观察到 PASS，随后安装 CPU wheel 时执行器更换导致临时文件丢失。它只作为 [恢复观察](RECOVERED_OBSERVATION.json) 保留，没有伪造或重建丢失的原始结果。当前 `tokenizer_processor_v2` 是独立命名的新执行，其三个 JSON 原件完整存在。关于该事件的边界见 [恢复说明](RECOVERY_NOTE_ZH.md)。

## CPU processor 证明的范围

实际使用 `Qwen2TokenizerFast`、`tokenizers==0.21.4`、`transformers==4.51.3`、`torch==2.14.1+cpu`，调用既有 `admit_fixed_tokenizer` 与 `preflight_processor`。实际 torch build 的 CUDA 字段为 null。来源校验绑定 v3 freeze 的七个模块与固定 96 输入，执行后再次逐字节核验。

每个被检查的合成位置均经真实 FSA processor、temperature/top-k/top-p warpers 与 softmax；检查支撑、采样可行性、实际 tokenizer 完成和 uncertainty 观测。NaN、正负无穷的非法分数、改变的 prompt 与过早 EOS 共五项拒绝符合既有 gate。三个合成完成路径包含 EOS 在内分别为 5、6、64 token，共 75 位置。

upstream `GenerationMixin._prepare_generation_config` 的阳性对照确实继承四个合成 model-default 字段，因此日志出现一次默认配置变更提示。隔离调用的 `use_model_defaults=False` 随后得到与请求完全相同的配置；这一提示不是失败。未实例化模型。

全流程 wall 22.7444 秒，其中 admission 5.6732 秒、processor 7.2033 秒；其余包含导入和真实 tokenizer/config 装载。这里没有模型权重、模型 generate 或 GPU tensor 调用，不能据此声称 Qwen 生成效果或 T4 数值后端已经验证。NFC 结论限定在声明的 ASCII 子域，不推广到一般 Unicode 拼接。

## v4 生产函数的真实梯度验证

执行对象是已发布的 [冻结 CPU 资格](../generative_controller/neural_adapter_v4/cpu_autograd_qualification_20261220/)，`check_autograd.py` SHA 为 `dc90c0bbdeab3291fe7c23f762c92bd490f498b52f5b211a1e95707a89afe37d`。其原模块 payload SHA 为 `64eaff1f0533b7dc303532b09c97e02d0c699006a4816277fd3c4ed9cc61c954`，来自原 v4 生产 bundle 的四个完整模块，而不是重写近似实现。

这次只把原计划 Desktop 宿主改为已授权的独立本地环境。包装器 [invoke_autograd.py](invoke_autograd.py) 先核对全部冻结文件、安装版本，再对原检查脚本执行一次，限制 180 秒和 4 GiB address space。它没有改变输入、seed、容差或生产算法，也没有调用原 main、云 runtime 或完整 `tensor_checks.verify()`。

真实 autograd 的 38 组前向、梯度、独立中央差分和 Adam 首步比较全部通过；最大冻结容差比为 0.0191837094。完整四组抽样律的 4,096 个联合批次总质量为 1.0000000000000346，指数矩 M 为 0.4861225889。M 臂的原始 score 期望与独立目标导数相符；SN 臂相对 `grad(log M / 2)` 的最大有限批偏差为 0.0005996119054，结果明确没有将它称为无偏。

两个常奖励 fresh-Adam 情形的参数变化精确为零；常规 NLL 首步产生非零更新；预先固定的放大 NLL 数值 fixture 确实触发 clipping，并符合独立首步公式。只有 A/B 可训练，冻结原参数的字节身份、版本与梯度状态保持不变。实际执行 83 次合成 backbone forward 和 4 次合成 optimizer update。

原检查记录 wall 22.7821 秒，外层进程 wall 25.4926 秒，最大 child RSS 360,673,280 字节；stderr 为空。公开结果只把 `environment.executable` 中的私有路径前缀替换成占位符，其他数值不变；[调用记录](autograd_v1/INVOCATION.json)保留原始结果 SHA、事件日志 SHA、公开修改字段及实际依赖绑定。原始结果 162,650 字节、SHA `fb06e02f417c509388cd87f63ba3eb39e3da28510ee72f3fdc44566b7aaacdc0`；公开结果 162,640 字节、SHA `eeffcee9ecdd83afc123ebc615fd0cae49a7454c0707e5c2024c9d6efb364a7c`。

这个有限模型使用合成 frozen feature generator 和明确命名的 fixture token binding。它关闭的是真实生产函数 autograd 尚未执行的缺口，不能替代真实 Qwen KV cache、完整 tensor gate、T4 CUDA、原 56 更新训练、训练效果或全模态最优性证据。原云训练的未知副作用和费用仍按原请求单独对账。

## 环境、复现与剩余边界

完整安装版本见 [requirements_v2.txt](requirements_v2.txt)，下载 wheel 的字节与 SHA 见 [WHEEL_IDENTITIES_V2.json](WHEEL_IDENTITIES_V2.json)。CPU wheel 由 [PyTorch 官方 CPU index](https://download.pytorch.org/whl/cpu) 取得，其余依赖由 PyPI 取得。安装只发生于专属 venv，no-cache/no-compile；成功安装 wall 18.2510 秒与资格时间分开保留。下载的网络流量和实际货币费用未知，没有填零。

复现者先建立独立 Python 3.12 环境，安装官方 CPU `torch==2.14.1`，再按本目录 requirements 安装其他固定依赖。准备上述固定 revision 的三份文件并核验 SHA 后，从仓库根目录运行；输出目录必须不存在：

```bash
NDU_PYTHON=/absolute/path/to/isolated/venv/bin/python
NDU_TOKENIZER_DIR=/absolute/path/to/fixed/tokenizer_snapshot
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 CUDA_VISIBLE_DEVICES= \
  "$NDU_PYTHON" -B research/ndu_completion_20261219/tokenizer_cpu_validation_20261220/validate.py \
  --tokenizer-dir "$NDU_TOKENIZER_DIR" --output-dir independent_processor_result --phase processor
```

autograd 复现使用同一环境、相同冻结源与新身份：

```bash
"$NDU_PYTHON" -B research/ndu_completion_20261219/tokenizer_cpu_validation_20261220/invoke_autograd.py \
  --python "$NDU_PYTHON" --public-output independent_autograd_result \
  --private-output /absolute/path/to/new/private_result
```

每个新运行必须保留自己的结果和失败，不能覆盖旧结果、调容差或挑 seed。与 HIA 的实际有限控制核资格、真实 Colab 生成实验、encoder 状态充分性、真实联合多模态转移模型、动态策略学习及端到端训练效果应分别判断；本目录没有新增云实验、生产部署或 HIA adopt。
