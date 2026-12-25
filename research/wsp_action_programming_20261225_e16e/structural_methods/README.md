# Structural methods review

本目录独立于冻结的 action review 和主线程代码。所有文件通过 apply_patch 写入；脚本只向 stdout 输出结果，不创建模型、缓存或数据文件。

| 文件 | 内容 |
|---|---|
| `REPORT.zh.md` | 中文机制表、日期、作者代码证据层次、HIA 原语建议与下一步。 |
| `SCHUR_DERIVATION.zh.md` | 加权固定读出推导，奇异/bias/ridge/半径与动作边界。 |
| `SOURCES.json` | Primary URL、版本时间、阅读章节和真实访问失败。 |
| `schur_core.py` | 描述性变量的独立 NumPy 合成 CLI；无作者代码依赖。 |
| `SYNTHETIC_RESULT.json` | 唯一一次合成运行的原始 JSON 输出，包含预期奇异求解失败。 |
| `RAY_SEARCH_REVIEW.zh.md` | 随后的三条 direct ray 只读数学/代码审阅，独立于 Schur 合成实验。 |
| `RAY_REVIEW_RECEIPT.json` | 被审源码身份与既有执行 INTENT 的一致性、审阅范围。 |
| `PUBLICATION_MANIFEST.json` | 本目录可公开文件白名单及身份；清单本身不作循环哈希。 |

## 可重复运行

需要 Python 3.10+、NumPy，以及 POSIX 的 `resource` 支持。在本目录运行：

```sh
python3 -B schur_core.py --seed 20261225 --relative-tolerance 1e-10 --rank-cutoff 1e-12
```

也可从其他工作目录给出脚本路径。脚本不读取外部数据或环境凭据，CLI 将 BLAS 线程数设为 1，CPU 软/硬限制为 15/18 秒。stdout 包含成功或失败信息；异常的 case 保留在结果中并导致非零退出。

本次一次运行使用 0.145673579 CPU 秒，NumPy 2.3.5，8/8 通过。跨 NumPy/BLAS 版本可有末位差异；数值恒等式检查不是原 F64 程序的形式证明。`absorb_readout` 接受行特征和归一化样本权重，输出补偿与诊断；它是研究核心函数，尚未接入 Hepta 的输入 schema 或原生编辑接口。

## 范围

`synthetic/core-only`：没有 Hepta checkpoint 验证，没有论文全基准复现，没有新 teacher、模型 forward、梯度步骤、采样或真实收益评估。上述文件只包含公开来源说明、独立代码及合成聚合结果，可供主线程审阅；本任务没有执行任何 Git 或 Library 操作。
