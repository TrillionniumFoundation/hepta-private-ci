# 模型误差、无限折扣尾部与动作误差组合

本片补上 CTRL/PRED 间的一个明确数学边界：有限规划器给出的是声明模型内的动作值区间；现实模型偏差与反复执行的累计损失需要另外计算。bounds.py 是有界精确有理敏感性辅助函数，不选择动作，也不估计观测模型。

## 本次完成结果

一次 HeptaRuntime → Colab CPU 原始执行完成，request ID 为 `cell-fcf2-model-error-20261223-v1`，adapter job 为 `1ae807b8-d528-456c-b62e-59fe80664aa2`。资格程序实际 wall 5.152154579 秒、CPU 5.147774009 秒；外层包执行 wall 5.286633143 秒，子进程 CPU 5.249127 秒。运行实例于 2026-12-23 11:09:03 UTC 释放。没有自动重试、训练、D/E读取、native或owner调用。

| 项目 | 原始结果 |
|---|---:|
| 冻结网格 | 4,320/4,320 PASS |
| 独立 good/bad 概率递推阶段 | 72,900 |
| 无限折扣与余项核对 | 3,456 PASS |
| 有限动作、无限尾部、重复执行组合 | 3,456 公式核对 PASS |
| gamma=1 的无限接口拒绝 | 每接口864，共两个接口 |
| 两倍模型误差反例 | 12 PASS |
| 零cost-cap边界 | 2 PASS |
| 输入/计算位数拒绝 | 26 PASS |
| 完整原始case记录 | 4,360 |

七个科学源与首次冻结完全相同。独立收包核对了原始2,665,138-byte云归档全部19成员、冻结源和原始计数；流式读取4,360条保存记录，重新统计72,900个阶段，并核对记录中的闭式值、字面递推值和Bellman值一致。收包器没有导入被测helper，也没有重跑资格程序。

## 核心结论

令两模型在相同完整策略可见history/action上满足：条件期望代价差不超过 e_c，下一可见联合核的TV不超过 e_p，阶段代价处于[0,C]，策略类相同。条件须覆盖所有相关history/action，不能用D上的平均误差替代；若reward/cost会提供给策略，它也必须纳入下一可见联合核。

当前后还有H步，共H+1阶段。设 S_H(q)=Σ(t=0..H)q^t，精确条件界为：

`B_H = C*S_H(gamma) - (C-e_c)*S_H(gamma*(1-e_p))`。

证明按完整可见prefix耦合：第t阶段prefix仍相同的概率至少(1-e_p)^t；相同时代价差至多e_c，分离后至多C。独立good/bad见证逐项达到这个抽象合同的界，评价cost不作为该见证的策略输入。

固定策略、最优值和固定首动作Q值的差都不超过B_H。名义有限δ次优动作的真实有限regret则需要 `δ+2*B_H`。12个反例中，名义最优tie选择首动作，但真实regret恰为2e_c；只加一次e_c会失败。

gamma<1时，`B_infinity = C/(1-gamma) - (C-e_c)/(1-gamma*(1-e_p))`。冻结网格中的最大“线性上界/精确界”比值为100，发生于C=4/5、e_c=0、e_p=1、gamma=99/100：精确界79.2，线性界7920。这是同一声明合同的数值界比较，未测得任何模型预测或控制收益。

对真实阶段另有共同下界m的场景，有限到无限首动作的尾宽为
`gamma^(H+1)*(C-m)/(1-gamma)`。声明MEM模型有m=2*lambda/5。每轮都满足同一无限动作误差ε且真实转移确认后，闭环总regret界才是ε/(1-gamma)。

good/bad见证验证[0,C]下的模型误差；当e_c<m时，它不同时满足这个额外MEM下界。表中的action组合核对的是所声明附加条件下的公式，不能把两类见证拼成一次实际MEM控制实验。

## 工程合同与实际限制

输入和检查点精确Fraction最多4096 bits，H最多64、C最多9/5。gamma=1只允许有限目标。零cost-cap和合法4096-bit输入产生4097-bit中间结果的拒绝均有原始记录。位数规则没有宣称覆盖每个Fraction临时对象、机器指令、全部RAM或硬wall上限。

辅助函数不验证实际e_c/e_p前提，不输出动作，不改变七矩闭包，也不扩大原有限planner的h=0/1/2范围。真实PRED误差、带动作反馈的观测核、默认Agentd组合及同总成本任务收益仍须分别验证。一次动作界、完整策略界和改进器本身的多代增强是三个不同结果。

## 文件与身份

- `bounds.py`：条件敏感性及tail/action/repeated组合。
- `reference.py`：独立两状态质量递推、Bellman余项、两倍误差反例。
- `cases.py`、`PROTOCOL.json`：首次执行前冻结网格和拒绝范围。
- `qualify.py`：原始执行器，异常保留FAIL及已写记录。
- `SOURCE_MANIFEST_V1.json`：七源清单，SHA-256 `5840761523d822bedaf4f7905eaf2181016b55db7b0cca1225345f1c381e52bd`。
- `evidence.tar.gz`：原始云归档，SHA-256 `6cf83c891dd6034dd76782bb2c658a2a53be715365eb8797c467c12bd712eee0`。
- `CLOUD_EXECUTION.json`、`CLOUD_MANIFEST.json`、`RESULT.json`：原始运行和完整输出身份。
- `COLLECTION_CHECK.json`、`check_collection.py`：独立只读收包核对与实现。
- `ROOT_STATIC_REVIEW_V1.md`、`COMPUTE_RECEIPTS.json`、`cloud_execution.py`：静态审阅、原始运行路由及实际云脚本。
- `FORMATTING.json`：源码执行后实际仓库just fmt及字节保持回执；没有格式后重跑资格。

`PROTOCOL.json`和源清单中的首次执行待审状态是原始冻结时点的内容；本README与RESULT记录已经实际完成的执行，冻结科学源保持原样。
