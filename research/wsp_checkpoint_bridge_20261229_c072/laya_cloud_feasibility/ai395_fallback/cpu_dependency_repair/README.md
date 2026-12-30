# 官方 CPU 依赖修复、原失败与锁定结果

原 ai395 的已安装 Torch 2.13.0+rocm10.0.0 在实际导入阶段因 libamd_comgr.so 缺失失败，尚未到达 CPU 张量运算或模型前向。失败回执仍在 [上层 EVIDENCE.public.json](../EVIDENCE.public.json) 与 [PREFLIGHT_ZH.md](../PREFLIGHT_ZH.md)。本阶段没有修补旧 venv、修改 _rocm_init、改变服务或 GPU 配置，而是在任务私有目录建立独立 CPU venv，使用官方精确构建完成依赖准备。

## 1. 正式 CPU wheel 的可核来源

官方索引为 [PyTorch CPU wheel index](https://download.pytorch.org/whl/cpu/torch/)。实际选定的文件是 [torch-2.13.0+cpu-cp314-cp314-manylinux_2_28_x86_64.whl](https://download-r2.pytorch.org/whl/cpu/torch-2.13.0%2Bcpu-cp314-cp314-manylinux_2_28_x86_64.whl)，对应 Python 3.14 的 cp314 构建，非 cp314t。大小 191,822,516 B，SHA256 为 d20fa53ee744502fa4c69818a720b05ca0d37abd055d4f6e66cae155114bc691；官方 wheel metadata SHA256 为 b3c7f4b3f77d06f86a42aab7d0facef7b661ca3c22967bfcc396917d935dd335。[OFFICIAL_CPU_WHEEL.public.json](OFFICIAL_CPU_WHEEL.public.json)

原部署核心依赖固定为 NumPy 2.4.1、Transformers 5.20.2、Tokenizers 0.23.1、Safetensors 0.8.0。NumPy 2.4.1 的正式 wheel 与摘要通过 [PyPI 原始元数据](https://pypi.org/pypi/numpy/2.4.1/json) 核对，wheel SHA256 为 2f44de05659b67d20499cbc96d49f2650769afcb398b79b324bb6e297bfe3844。

初次 resolver 在原部署 NumPy 版本库存消息到达之前，按 ai395 已观测版本解析了 NumPy 2.5.2。该阶段是 pip dry-run，**实际下载了依赖 wheel，但没有安装它们，也没有下载模型或执行模型**。原记录未覆盖，完整保留在 [UNINSTALLED_RESOLUTION_V1.public.json](UNINSTALLED_RESOLUTION_V1.public.json)。之后在任何依赖安装或模型执行之前，依据原部署库存把最终锁定改为 NumPy 2.4.1；这不是根据模型结果改选版本。

## 2. 完整依赖锁与实际安装

[LOCK.public.json](LOCK.public.json) 固定 38 个 wheel 的版本、精确 URL 和 SHA256，并检查 49 条当前环境生效的 Requires-Dist 约束。未引入 ROCm、NVIDIA 或 Triton 包。对应 [requirements.lock](requirements.lock) SHA256 为 957556704d7f3a0fbb8b224dbe7e3a305ef71d8649eaf7821e0b6bdac7b81a0d；LOCK 文件 SHA256 为 ed756f84df6a3a5079c7c8b56f57a8cd500971fb4132645d7bcf9811522217b2。

LOCK 中 installed=false 是执行安装前的冻结状态。后续 [INSTALL_RESULT.public.json](INSTALL_RESULT.public.json) 单独记录真实安装结果，不能把两阶段合并成回填的成功记录。安装源码使用完整 URL 清单与 --require-hashes、--no-index、--no-deps，安装后 pip check 返回 0，结果为 No broken requirements found。原环境未修改，模型下载和前向均为 0。

安装使用 2 GiB 内存、单 CPU 配额；实际耗时 69.0550 秒，cgroup peak 1,700,388,864 B，无 OOM。实际安装报告 SHA256 为 e339cb9719e636a93187cc011fbe76125692bc73175abbe354d3e2ae53c55aba。[安装源码](install_locked_cpu_dependencies.py)、[实际安装回执](INSTALL_RESULT.public.json)

## 3. 实际导入 probe

[probe_locked_cpu_dependencies.py](probe_locked_cpu_dependencies.py) 使用独立新 venv 导入实际锁定包及 ModernBertModel，运行一个简单 CPU 张量计算，返回 3.0。没有构造完整模型、下载模型或执行模型前向。CUDA/HIP backend 均为 null，cuda_initialized=false，Torch intra/inter 线程均为 1。

实际环境为 Python 3.14.4、Torch 2.13.0+cpu、NumPy 2.4.1、Transformers 5.20.2、Tokenizers 0.23.1、Safetensors 0.8.0。probe 保存完整包版本与导入模块源 SHA256；ModernBert 实现源 SHA256 为 29b598c408582bd53c0a48ae34dce2cb008aefc5f6087b03c310b5ce7bb0de9b。后续科学 runner 再次核对这些身份。

导入 probe 耗时 1.3904 秒，cgroup peak 303,579,136 B、RSS 428,187,648 B。两者是不同记账口径，不能相加或相互替代；本次没有 OOM。[IMPORT_PROBE_RESULT.public.json](IMPORT_PROBE_RESULT.public.json)

该依赖环境与历史 ROCm 执行器不同；成功导入不能证明历史 GPU 的位级数值一致性。后续完整前向结果独立封存在 [full_forward_cpu_v2](../../../full_forward_cpu_v2/README.md)，科学资源合同为 8 GiB / 单 CPU / 600 秒，未由这里的导入测试自动推定。

## 4. 原始生命周期与公开范围

原始各作业分别绑定固定 idempotency key，没有以新的 key 掩盖未知效果。公开终态提取见 [LIFECYCLE.public.json](LIFECYCLE.public.json)：

|阶段|原始 job|
|---|---|
|官方 index 核对|1a2c50faf52-49c7-1cbf7|
|官方 metadata 核对|1a2c512603f-49c7-1cc6b|
|独立 venv 创建|1a2c5139173-49c7-1cc95|
|未安装的初次 resolver|1a2c51580b3-49c7-1cce1|
|最终 NumPy 2.4.1 锁定|1a2c51854e8-49c7-1cd3a|
|固定锁安装|1a2c51a1f6d-49c7-1cd75|
|真实 CPU 导入 probe|1a2c51c9018-49c7-1cdc5|

上述七项均取得原 job 的 exit 0、持久且完整的终态；原 ROCm 导入失败位于上层独立记录，没有被这些成功终态覆盖。源码发布 SSH 失败属于后续科学文件准备，也在对应前向目录保留。

本目录公开文件仅含来源、锁、源码、脱敏结果与回执摘要。25 份原始 H envelopes 保留在仓库外，逐文件摘要见 [PRIVATE_RECEIPT_COMMITMENTS.public.json](PRIVATE_RECEIPT_COMMITMENTS.public.json)。原始回执中存在主机路径、SSH 目标或 launch nonce，故不加入 Git。这里没有私有行情样本、适配器权重、完整 base 或 tokenizer 文件。全目录公开文件由 [FILE_MANIFEST.public.json](FILE_MANIFEST.public.json) 固定。
