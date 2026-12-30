# ai395 单机 CPU 备用路线：保留原依赖失败

本阶段仅选择 `h_host_list` 明示允许 operator 执行的 Linux 主机 `ai395`。没有扫描其它主机、改变 pocket4 门、停止服务、申请 GPU、修改既有环境或开始完整模型前向。

## 已观察的资源

- AMD RYZEN AI MAX+ 395，32 个逻辑 CPU。
- 元数据进程记录 `MemAvailable=100075556 kB`，约 95.44 GiB；home 磁盘空闲 93,368,082,432 B，约 86.96 GiB。
- 系统 Python `3.14.4`；load average 为约 `4.29/3.67/3.22`，属于当时观察，不是预留保证。
- 小进程内实际读到 `memory.max=268435456`、`cpu.max=50000 100000`，与 HeptaRuntime 请求一致；该元数据进程 peak=22,556,672 B、OOM=0。

标准 HeptaTrader Laya runtime/base cache 不存在。一次有界目录查询被工具以 `directory exceeds 10000 entries` 拒绝后保留原结果，没有覆盖或扩大该遍历；只检查四个明确环境根与其中两个已识别的 venv。

## 既有 ROCm 环境不能实际导入

识别的现有 rocm10 venv 包元数据为 Torch `2.13.0+rocm10.0.0`、NumPy `2.5.2`，没有找到所需 Laya/Transformers/Tokenizers/Safetensors 元数据。元数据存在不等于库可导入。

实际 import-only job `1a2c50bfb12-49c7-1cb8c` 在 2 GiB MemoryMax、1 CPU、nice 15、单线程、60 秒、GPU visibility 关闭的约束下退出 1。失败发生在 `import torch -> _rocm_init -> rocm_sdk.find_libraries`，错误为 `FileNotFoundError`，缺少 `_rocm_sdk_core/lib/libamd_comgr.so*`。两数 CPU 求和尚未执行；导入后的版本 assert 和 `cuda.is_initialized()` 检查均未到达，不能伪造这些值为已通过。

这不是完整模型实验失败，也不是发现 8 GiB 不足。原 base/tokenizer 下载为 0 B，私有样本传输为 0 B，encoder/训练为 0。没有修改原 venv、修补 `_rocm_init`、重试或自动增加资源。

## 接续边界

原失败已单独冻结于 [EVIDENCE.public.json](EVIDENCE.public.json)；15 份原工具回执在仓库外私有目录，其长度和 SHA 见 [PRIVATE_RECEIPT_COMMITMENTS.public.json](PRIVATE_RECEIPT_COMMITMENTS.public.json)。后续若采用另行明确的官方 CPU 构建，应记录为新的隔离依赖修复阶段，不覆盖本失败，也不称为原 ROCm 执行器的位级重现。

拟定科学阶段仍为 8 GiB MemoryMax、1 CPU、nice 15、单线程、600 秒、禁 GPU。原三行×两顺序设计保持不变；扩展六个下游配置须另冻 v2 runner、输入、环境和接线，最多 6 次 encoder、36 次 PRICE、36 次 fresh ACT。

原 pin 的 ACT 接线已经由 checkpoint 审查者只读确认：`h` 是 encoder hidden 加 `type_emb(qtype)` 并经过可选 head 的结果；pooled 为 `h[:,0]`，不能用裸 encoder CLS 代替。对 raw logits 的 detached softmax，四标量依次为 top1、top1−top2、按 `log(k)` 归一化的熵和 `k/255`；`k=marker_mask.sum().clamp(min=2)`。ACT 为 772→256→GELU→2，无 temperature。修改 PRICE 后必须重新计算这些标量；改变候选文本顺序则须重新运行 encoder 获取本次的 h/pooled。这些接线事实不表示科学执行已完成。
