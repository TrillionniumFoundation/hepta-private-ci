# Pocket4 当前训练与权重：V81 只读复核

本次直接读取 resident `status.json` 和 `trainer-admission.json`，并用原生文件接口对当前 adapter 做完整 SHA256 核对。没有导入项目、运行模型、查询 broker、修改参数或修改服务。两个状态文件是分别读取的完整文件，不是跨文件原子快照。用户日历仍按 2026-12-20 America/New_York；远端原始 `at_ms=1797917425014` 原样保留。

## 本次观察

训练状态为 `HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE`，等待阶段为 `NEW_TRAINING_RESOURCE_PREFLIGHT`。累计任务数是完成114、失败2、运行0、已准入0。内存准入记录的可用量为7,458,201,600字节，低于既有8,589,934,592字节门槛；该记录明确 `admit_new_worker=false`。本次没有刷新训练数据，也没有重新判定成熟样本数量，因此不能把V75的“成熟样本0”冒充本次重新观测值。

最新候选ID仍为 `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`。adapter仍为9,988字节，完整SHA256仍为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，与此前实验绑定的现有候选相同。原候选登记仍为 `NO_FORWARD_TRIAL`、future observations为0；登记没有证明模型收益。状态中的 `automatic_trading` 与 `canonical_agentd_owner_connected` 均为false。

## 对权重编辑研究的影响

V75观察时资源阻塞已清空；这一次内存门又阻止了新训练。二者是不同时间的真实状态，必须同时保留。当前记录支持把资源准入视为运行阻塞，不支持将停顿归因于某个神经权重，也不支持宣称修复权重就能使缺失的前瞻评估出现。

现有真实权重和已保存激活仍可用于隔离研究。V80解析候选是另建的rank4实验工件，其16,364字节身份与上述9,988字节实际候选不同；它尚未被Pocket4加载。继续用HeptaRuntime的Colab进行公开模型实验，可避免给这台机器新增重负载，同时保留其原来的准入标准。

## 证据

公开结构化摘要见 [PUBLIC_SUMMARY.json](PUBLIC_SUMMARY.json)。完整状态原件24547字节/SHA256 `5b91aa672586e6621cbaee72a98e0297a4dd6a5044c33b5a074dbbcdf2bd0d1f`，准入原件9587字节/SHA256 `6139d906f0c78717a6e23c0c6f566cdfe3d6aaa00b8af142e25f5bbc0be4324e`。包含运行进程和路径的原件留在私有工作区，公共提交仅保留与该研究有关的摘要。
