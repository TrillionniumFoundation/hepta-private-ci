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
| `FRESH_PROTOCOL_REVIEW.zh.md` | 首次协议观察，保留96项 family 范围等问题的背景。 |
| `FRESH_CODE_REVIEW.zh.md` | fresh 当前五文件审阅与非阻断的失败回执额度问题。 |
| `FRESH_REVIEW_RECEIPT.json` | fresh 被审五文件完整身份及状态；没有 entropy 或试运行。 |
| `fresh_secondary_bounds.py` | 标准库 CLI：从已完成的 fixed512 保存汇总计算独立非同分布经验 Bernstein 次级界。 |
| `FRESH_SECONDARY_PLAN.json` | 读取新 PMF 数值前固定的次级公式、family、常数与舍入方式；不是原预注册。 |
| `FRESH_SECONDARY_DERIVATION.zh.md` | Primary Theorem 11、分层独立性、96 项联合覆盖和单向舍入推导。 |
| `FRESH_SECONDARY_REPORT.zh.md` | 实际 96/96 变紧、mean 0/48 与 calls 8/48、无新增阳性结论。 |
| `FRESH_SECONDARY_RESULT.json` | 唯一一次 0.600731857 CPU 秒运行的全部 96 项精确聚合结果。 |
| `FRESH_SECONDARY_RECEIPT.json` | 次级源码、计划、输出身份和执行边界。 |
| `PUBLICATION_MANIFEST.json` | 本目录可公开文件白名单及身份；清单本身不作循环哈希。 |

## 可重复运行

需要 Python 3.10+、NumPy，以及 POSIX 的 `resource` 支持。在本目录运行：

```sh
python3 -B schur_core.py --seed 20261225 --relative-tolerance 1e-10 --rank-cutoff 1e-12
```

也可从其他工作目录给出脚本路径。脚本不读取外部数据或环境凭据，CLI 将 BLAS 线程数设为 1，CPU 软/硬限制为 15/18 秒。stdout 包含成功或失败信息；异常的 case 保留在结果中并导致非零退出。

本次一次运行使用 0.145673579 CPU 秒，NumPy 2.3.5，8/8 通过。跨 NumPy/BLAS 版本可有末位差异；数值恒等式检查不是原 F64 程序的形式证明。`absorb_readout` 接受行特征和归一化样本权重，输出补偿与诊断；它是研究核心函数，尚未接入 Hepta 的输入 schema 或原生编辑接口。

## 次级 fresh512 运行

主实验完成后，设置 `FRESH_RUN_DIR` 为其已完成输出目录，再运行：

```sh
python3 -B fresh_secondary_bounds.py --run "$FRESH_RUN_DIR"
```

脚本只依赖 Python 3.10+ 标准库和 POSIX `resource`。它核对主实验完成标志、固定 family、world/PMF manifests 与原统计输出身份；只从保存的 mean/calls 汇总形成配对差值。CPU 软/硬限制为 18/19 秒。stdout 不含逐世界数据；本次真实执行仅 0.600731857 CPU 秒。

96 个次级下界全部紧于原 Hoeffding 下界，正下界仍为 mean 0/48、calls 8/48，没有新增阳性比较。它是单独标注的 secondary 分析，保留原预注册输出；不作总体 CVaR 或 J/NDU 结论。

## 范围

Schur 部分为 `synthetic/core-only`：没有 Hepta checkpoint 验证或论文全基准复现。fresh 次级部分只分析主线程已经完成的程序生成世界汇总，没有新增 teacher、模型 forward、梯度步骤、采样或真实市场收益评估。本目录没有执行任何 Git 或 Library 操作；manifest 给出可公开文件白名单，私有主实验记录不随代码发布。
