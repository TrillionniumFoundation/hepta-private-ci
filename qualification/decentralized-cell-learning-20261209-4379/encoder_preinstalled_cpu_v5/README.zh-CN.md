# V5：在固定 CPU 后端完成一次真实 Qwen3 编码

**实测范围**：一个独立构造的 739 字节 JSON 协议样本，经原 tokenizer 和一次 Qwen3-0.6B 前向，得到 1024 维标准化 Q24 特征。它没有经过 Agentd 的入口认证，不能追认为某次既有 run。没有用户、奖励、行为概率、训练更新、任务效用或加速比。云端没有调用 Rust SharedEncoderOwner，也没有使用历史 3072 维路由器。

## 环境和输入

- 受管 Kaggle 私有 CPU 任务 `hepta-objective-qwen-preinstalled-cpu-4379-v5`。V4 T4 任务因无 CUDA 失败；本轮是预先冻结的另一后端，Python 3.13.18、Torch 2.11.0+cpu、transformers 5.20.2、tokenizers 0.23.3、safetensors 0.8.0、huggingface_hub 1.33.0。FP32 eager，Torch 计算和互操作线程各 1，禁用梯度和网络。规定确定性算法，单次测量不足以证明跨机逐位一致。
- `evidence/originals/SOURCE.py` 为受管版本返回的实际提交源码，35,075 B，SHA-256 `cf726f8acef79131c9663d1c940bb06255a5dc51077088953fdfcf7dfab0bb6b`。运行前冻结见 `runtime_receipts/QWEN_MANAGED_SOURCE_FREEZE_V5.json`。`create_qwen_preinstalled_cpu_v5.py` 是从 V4 生成此版本的原工作目录脚本，依赖 V4 源码与原始日志。
- 指定 revision `c1899de289a04d12100db370d81485cdf75e47ca` 的九份输入共 1,519,207,673 B，逐份核实后加载。模型挂载并非原目录的完整副本，详见同级 V4 包。复用前一步已核实的三份原元数据 35,040 B，未再次下载。权重 1,503,300,328 B 只读，另五份小文件 15,872,305 B。安装、任务下载、权重写入均为 0。程序未调整任何资源限制。
- 首次计划的外层启动回执未知，查原请求为 REQUEST_NOT_FOUND；确认同账户仍就绪后按相同源码、请求和预算完成计划。原版本仅一次提交，运行至 COMPLETE，回收为 COLLECTED。没有重复执行。回收日志、原件、受管 manifest 及各阶段记录都在包中。

| 核验项 | 实际结果 |
| --- | --- |
| 原始 JSON → 整数向量 | 每字节左移 16 位，739 项，无补齐和截断；逐字节还原 |
| tokenizer 输入 | 固定前缀及模板，297 个 token，低于 512 上限 |
| 模型 | 1 次加载、1 次 CPU 前向；最后一个输入 token 的末层隐藏向量，无文本采样 |
| 输出 | 1024 个有限 FP32 值；FP64 L2 范数 140.43088797046394，单位化后乘 2²⁴，最近偶数舍入 |
| 独立复算 | 1024 项完全相等；最大反量化误差 2.972415668808792×10⁻⁸（相对计算得到的 FP64 标准化坐标，绝对误差） |
| 程序耗时 | 共 56.208748 s，含权重校验 14.908345 s、加载 3.867877 s、前向 4.723087 s；没有单独的计费证据 |

## 独立复核

在本目录运行 `python3 verify_qwen_cpu_v5.py`。仅使用标准库及已回收文件。检查归档 SHA、十个成员、原始输出与日志一致性、九个资产记录、编码器身份及输入和输出的 Rust 兼容域哈希。以记录的 FP32 隐状态重新计算单位化和全部整数坐标，输出应与 `SOURCE_AND_RESULT_PINS.json` 一致。此检查不重跑 tokenizer、模型或工具，也不把受管回执解释为链上证明。

原始归档 `evidence/objective_qwen_evidence.tar.xz` 34,388 B，SHA-256 `ebbbe0b7eb73687cc84b452820468a19b795d43f2c1866cd4f00226aa0322a3c`。原始输入、提示与 token、模型身份、向量和输出在 `evidence/originals/`。首次计划及读取时遇到的传输故障保留在相应的运行时记录中。
