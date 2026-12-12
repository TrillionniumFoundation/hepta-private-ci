# Qwen 大权重身份已核实；历史依赖栈恢复失败

本批新增的已核事实是：Kaggle 受管模型输入 `qwen-lm/qwen-3/transformers/0.6b/1` 中的 `model.safetensors`，在原任务内只读 **1,503,300,328 字节**，SHA-256 为 `f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b`，与原 Qwen/Qwen3-0.6B revision `c1899de289a04d12100db370d81485cdf75e47ca` 的权重 pin 一致。读前后文件身份、大小和修改时间一致，哈希耗时 19.580781 秒，任务未写入权重。

**这只核实了一份大权重。** 原 Kaggle 官方目录确实与原 HF revision 不同：`README.md` 为 13,864 对 13,965 字节，`tokenizer_config.json` 为 9,676 对 9,732 字节，目录中没有原 `LICENSE`。其他同大小的小文件也不能仅凭大小认定一致。实际运行在此后 120 秒的临时目录依赖安装阶段超时。程序总计 139.640294 秒；尝试安装 1 次，8 份 HF 小资产下载 0 字节、权重写入 0 字节、模型加载 0 次、前向尝试和完成均 0 次，训练更新、用户样本、新效用样本均 0。pip 在超时前实际传输了多少依赖字节未知；不能把模型资产的 0 下载量解释为整个任务没有网络成本。

请求的是 T4，原任务在 CUDA 设备检查之前失败，故不能把请求的加速器当成实际已认证的设备执行。未调整 RLIMIT，未分割或搬运大权重，没有复用旧 3072D head。即使以后恢复真实 1024D Qwen encoder，旧 3072D head 的 profile、归一化和训练来源仍需独立满足。

## 证据路径与恢复边界

- `SOURCE_AND_RESULT_PINS.json` 汇总原 revision、唯一请求、权重哈希、实际计数及未知成本。`source/qwen_profile_restore_v3.py` 是原冻结的 19,044 字节任务源。
- `runtime_receipts/QWEN_MANAGED_METADATA_V2_READ.json` 保存原官方 `GetModelInstance` 和 `ListModelInstanceVersionFiles` 结果；首个过大响应的失败记录也保留。旧 pin 取自 `../encoder_profile_restore/historical_encoder/ORIGINAL_PINNED_ASSETS.json`。
- 唯一请求 `hepta-objective-qwen-managed-4379-v3` 仅提交一次；`execute` 的 CLI 退出 0 时只观察到 `RUNNING`。随后原请求中两次有效的 `inspect` 都在固定 notebook version 1 上得到 `ERROR`。两次 `collect` 在新鲜状态检查时均出现 `TRANSPORT_ERROR`，尚未进入产物下载阶段。没有以新提交取代原请求。
- 固定 `hepta_compute_base.py` 的 `collect` 合同在 Kaggle `ERROR` 下只收集原任务日志，`kaggle_jobs.py::artifacts` 只允许 `COMPLETE`。本批通过原 provider 的 `batch logs` 读取同一 provider request，provider 仍核对原 notebook source 身份。明确没有获得该失败任务的 artifact，也没有把路由器状态写成 `COLLECTED`。
- `runtime_receipts/QWEN_MANAGED_PROVIDER_LOGS_V3.json` 保存日志接口与终态原件；`evidence/PROVIDER_LOG_ORIGINAL.json` 是完整未删改的 4,744 字节原日志，`0:0 → 0:4744`，`eof=true`、`redacted=false`，已独立复算 snapshot SHA-256 `2272604125bdd95bc0d7a13d403cea4b2aa65f0438b18baaf0df503b0b24e5a3`。`evidence/RESULT_FROM_STDOUT.json` 是对其中唯一 stdout JSON 的解析，单独核对原 source SHA，未替代原日志。

本批不声称已运行模型、恢复历史 backend、接入原生 `SharedEncoderOwnerV1`、取得原生用户轨迹或实现效用提升。后续如使用预装依赖栈，须使用独立 backend 身份并重新核验精确资产集合。
