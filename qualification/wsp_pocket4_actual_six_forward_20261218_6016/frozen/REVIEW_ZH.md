# Pocket4 原 checkpoint 六次前向：冻结审阅包

当前状态：**已完成源码与真实输入绑定，0 次模型前向，尚未提交执行。**

## 端点与固定输入

从已曝光的 62 条真实历史 observed 记录中，各历史 job 固定取最早的 observed 锚点（两者均 slot 0）。不按正确率、标签或损失选样。每条输入依次运行：

1. 已训练父 76d6b1…，adapter SHA 52adec4b…；
2. 与该保存预测对应的旧 child（35aca9db… 或 f2859415…）；
3. 当前 child，adapter SHA 94a8a227…。

共 6 次完整 encoder/model 前向，无 warmup、无额外样本、无优化或权重候选。8e3ba4… 只作为父的 ZERO_DELTA 训练起点身份，不运行它，也不把它冒充保存 parent_probs 的端点。全部完整 SHA、文件大小、原路径、输入身份、源码兼容性见 CHECKPOINT_AND_SOURCE_BINDINGS.json。

原历史 helper 在 RAW 输入一致时只运行旧 child 的完整 forward，再在捕获的 frozen scorer 输入上重放父 scorer。本探针另外运行完整父，并保留两条父路径的数值差异；不会因为缓存路径与完整父不同而自动改变合同或多跑一次。

## 运行路线与预算

采用 Pocket4 已安装的同一 Python 3.14.4 / PyTorch 2.13.0+rocm7.14.0 / Transformers 5.20.2 / Laya 0.3.28，使用原模型 loader 的正式 enforce_gpu=False 路径，在独立进程中作 **CPU 诊断**。随后使用原部署的 load_local_tokenizer 和同一个 tokenizer.json 编码所有输入。历史保存值来自 ROCm FP32，因此跨后端只报告预先固定容差内的一致性，不宣称逐 bit 相同。

- 完整模型调用上限 6；encoder pre-hook 单独计数。
- 额外的原最后层复核：PRICE 6 次、ACT 6 次；原缓存父完整 scorer 2 次。它们不是额外 encoder/model 调用，但算入实际计算和日志。
- worker CPU soft/hard 240/245 秒；supervisor CPU soft/hard 10/15 秒；worker wall 300 秒；外部 durable job timeout 330 秒。
- systemd CPUQuota=100%、单核 affinity、PyTorch threads/inter-op 各 1；nice=10。
- systemd MemoryMax=8 GiB。worker 实读自身 cgroup v2 memory.max / cpu.max 并确认限额；这不是把 RLIMIT_AS 或声明当作实测 RSS。
- 启动前 MemAvailable 必须至少 10 GiB；此前只读硬件快照约 13.3 GiB available，不是资源预留。
- GPU 被排除，末尾必须确认 torch.cuda 尚未初始化；不中断或修改任何现有训练、服务或模型文件。

选择这个 route 是因为当前正式 Colab 路由拒绝独立输入与网络引用，固定底座 643,835,514 B 也超过普通 Kaggle 64 MiB 私有输入上限。本次利用设备已存在的完整权重和 tokenizer，不拆分输入绕过云端上限、不上传或下载底座。

## 实际捕获与验证

每个端点保全真实 PRICE marker768、PRICE 最后线性层前的 7×768 hidden、ACT 首层 772 输入、ACT 最后层前的 256 hidden、原 PRICE/ACT logits，以及 token / marker 顺序。另保留原 ACT/PRICE 最后层的 FP32 底座参数和全部小 adapter 张量，供后续精确可行性研究。当前 2-logit cache、native_episode 和 synthetic activation 均不代替 hidden。

所有捕获由被动 hook 从实际 full forward 取得；逐个已完成端点立即落盘，即使后续 gate 失败仍保全原件。检查原未合并 RowLoRA/MaskedActionLinear 最后层能否逐字重建原 logits、上游 frozen 表示是否相同、缓存父 scorer 与完整父是否相同。任何不一致都保留，不自动更换后端或放宽门。

对旧保存输出比较 raw PRICE、冻结 v3 校准后 PRICE、同训练行父校准、温度 ACT 及其 OOD/status/recommendation。概率容差预定 atol=1e-5、rtol=1e-4；同一 CPU 计算路径上的最后层/缓存父/冻结表示检查要求 exact equality。v3 calibration 和 ACT 温度使用原 profile，没有 refit。当前 child 在这两行上没有原保存预测，明确只生成新历史诊断输出，不伪造外部参考。

本次不计算新 Brier/交易收益、不会产生模型质量改进结论；两历史 job 均 REJECTED，样本不具备 fresh/promotion 资格。父 raw training dataset 完整字节缺口保留。

## 源码与封套

source/probe_worker.py 为科学探针，source/launch_probe.py 为 stdlib 监督器。后者使用普通 Popen + start_new_session，不使用 preexec_fn；超时终止自身 child process group。通过/失败均保存 stdout/stderr、实际退出、资源与计数、完整 output manifest 和一次归档。原 key 对账未知启动，禁止换 key 重跑。

旧 Oct30 resident_predict.py 的完整 SHA 与当前不同，但实际 diff 仅为加载过程两个时窗过期检查；_prediction_batches/_prediction_outputs 的 AST 精确相同。其余 11 份相关数学模块在三个 job 的原 source pins 中相同。没有将整个历史 runtime 宣称为同字节。

本目录 PROTOCOL_DRAFT.json 是待审阅合同；最终 worker_sha、FROZEN_APPROVED 协议与完整操作请求将只在 root/peer 静态审阅完成后封存。当前仅作 Python AST 语法解析与纯元数据核验，没有导入 torch 执行探针或启动远端过程。
