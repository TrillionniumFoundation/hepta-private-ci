# 固定输出头的概率边界逆解

本目录将一个事先指定的正概率输出目标转成有限 log-odds 边界，在固定隐藏表示和同一硬保持空间中求参数更新。它接续已有 greedy 输出边界，而不改变已有真实模型实验、预注册面板或最终评估身份。

## 文件

| 文件 | 作用 |
|---|---|
| `PROBABILITY_BOUNDARY_THEORY_ZH.md` | 可达性、KL 分解、安装误差、路径概率、硬保持逆解与预算的完整证明 |
| `probability_boundary.py` | 普通 float64 数值参考实现 |
| `check_probability_boundary.py` | 完整词表和原坐标 KKT 独立数值对照 |
| `PROBABILITY_BOUNDARY_RESULTS.json` | 本地有限数组的实际执行结果和源码摘要 |
| `PROBABILITY_BOUNDARY_SOURCE_AUDIT.json` | 当前研究分支和两条 PFT 论文分支的来源记录 |
| `PROBABILITY_INDEPENDENT_REVIEW.md` / `check_probability_edge_cases.py` | 独立数学与极端尺度审阅及 25 条复核记录 |
| `MODEL_EXPERIMENT_ZH.md` / `PROTOCOL.json` / `INPUT_SELECTION.json` | 实际模型概率实验的预声明、四例身份和共享面板 |
| `run_model_experiment.py` / `check_model_registration.py` | 实际模型 runner，以及不加载模型的有限数组/调用路径检查 |
| `MODEL_RUNNER_INDEPENDENT_REVIEW_ZH.md` / `check_model_runner_metrics.py` | 实际模型执行前独立审阅，21 条数值、调度和故障收尾检查 |

## 重现

依赖 Python 3 与 NumPy。在本目录运行：

```sh
python3 check_probability_boundary.py
python3 check_probability_edge_cases.py
python3 check_model_registration.py
python3 check_model_runner_metrics.py
```

脚本只生成自己的结果 JSON；不读取模型缓存、训练集、最终测试集或网络，不安装或激活任何参数，不派发云端工作。检查器从完整 logits 计算真实 softmax/KL，并直接求原坐标密集 KKT；它没有以被测零空间 SVD 自己验证自己。

## 如何接入真实模型

固定同一 checkpoint、untied 输出头、隐藏表示、词表和 prefix 身份。`token_probability_boundary` 接受每个 target token 及其概率；`distribution_boundary` 接受归一化的完整正 teacher log 概率。前者自动保留非 target token 的相对 odds；后者显式返回部分可写词表造成的不可消除 KL。

`decompose_protected(H,P,Q)` 只做一次白化/零空间/目标 SVD；`solve` 在同一空间选择 λ，`solve_budget` 按已声明的参数能量预算选择 λ。每次返回原 H、P 上重算的残差和数值 rank 阈值。之后应在实际安装后的完整 forward 和实际 decoder 中验收 target、保持和成本，不能用缓存数值残差替代。

数值审阅修复了巨大共同 logit 平移和谱平方上溢的问题。容差内 teacher log 概率会先明确规范化；预算检查的能量口径为实际返回 U 的 `0.5||LᵀU||²` 普通浮点值，不是原 Q 的严格区间界。代码披露预算搜索的精度/迭代限制，并对不可表示能量或乘子明确拒绝。正预算流程在 λ=0 硬解能量不可表示时仍可能拒绝，不能称为全部极端有限尺度均可求解。

只要求最低 token 成功概率时，理论稿第5.1节给出更弱的凸 NLL 约束；当前实现仍是明确选定 log-odds 边界的线性/岭逆解。它不把这两个优化问题混同。

## 结果范围

本目录结果均为合成有限问题。比较对象固定在同一边界与保持空间内；没有新的真实模型候选、语言质量、端到端训练加速、物理参数 owner、HIA 原生浮点执行或区间算术结论。输出全部标为普通浮点诊断，保持概率、模型泛化和实际安装各有独立验收义务。

本次另准备了四例实际模型实验，但准备和审阅阶段没有执行它。运行入口、冻结要求及未来真实结果的判读见 `MODEL_EXPERIMENT_ZH.md`；已有合成结果不会被改名为真实模型结果。冻结后重跑检查器会更新其结果文件，因此应在独立审阅和有限检查完成后生成最终 `SOURCE_FREEZE.json`，再发布和运行。
