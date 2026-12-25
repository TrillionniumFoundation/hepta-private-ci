# 已保存有限 MLMC 律的费用—方差比较协议

状态：SOURCE ONLY。三份源须先完整审阅、冻结、发布，再单独授权一次保存数据计算。本阶段没有导入候选、聚合新比较表、执行旧科学程序或产生新原子。

## 1. 固定输入与比较目标

原资格 publication 为 `d02f1e21b2d1de7d131e7af52d4ede945e0e7f13`，科学 freeze 为 `cf45efdc436d7f6555a262bd9baec778fa85d19a52d5cf3e2bdd8d691d2e5f0c`。`INPUT_BINDINGS.json` 绑定完整原 run 清单、原五源及 freeze、实际外层工具返回与其退出绑定；内部 passed 不替代实际工具退出。原 run 已保存 154 cases、1840 weighted atoms、835 checks，原 child wait 和外层工具实际退出均为 0。

只读取这些保存文件。固定五个 profile 为 affine、quadratic、cubic、reciprocal、entropic，参数 p 为 1/4、1/2、3/4，K=4、r=3/8，共十五行。全部保留，不按照结果挑选家族、层数、r 或输出模式。

每行的共同目标为保存的有限 `t4 = E[fine_N16]`，同时须等于 cap4.mean、cap4.direct_reference 和 level4.direct_reference。它通常不同于无限层目标的真实梯度。原 finite_target_bias 完整保留，不能把有限截断说成对无限目标无偏。

原 1840 原子全部解析以核记录闭合。仅其中十五组各 81 个已保存 K4 fine 原子（合计 1215）参与 direct 的两个矩：直接对保存的 probability 与 fine 求和，不调用 binomial、transform、reference、level_atoms 或任何原科学模块。其余四个反例及十条原检查按保存值完整投影。

## 2. 三种方法与精确算术

令 μ=t4、S=cap4.second_moment、C=3905/2048、a=1-r^5。p_l=(1-r)r^l。全部关系使用 Fraction，无浮点容差；报告显示的小数不参与判定。

| 方法 | 层/输出合同 | 均值 | 二阶矩 | 期望 inner calls | 最大 inner calls |
|---|---|---|---|---|---|
| direct_fine | N=16 的保存 fine | μ | 保存 K4 atoms 的 E[fine²] | 16 | 16 |
| zero_tail_cap | L≤4 时 Δ_L/p_L；尾部输出 0 | μ | S | C | 16 |
| conditioned_cap | L 取 p_l/a；输出 a·Δ_L/p_L | μ | aS | C/a | 16 |

分别计算 V=second_moment−μ²、V×expected_calls、相对 direct 的比值及带符号差值。比值分母为零时输出 null 与明确状态，不删除该行；全部 lower / equal / higher 状态保留。

条件截断还必须逐行核对恒等式：

`(S−μ²) C − (aS−μ²) C/a = C μ² (1/a−1)`。

由于 0<a<1，μ≠0 时该差严格为正；μ=0 时等于零。这一性质只比较 conditioned 与 zero-tail，不是它们优于 direct 的判据。条件截断的期望调用增加至 C/a，不能只报告方差降低。

检查保存的五层 delta_mean 的和等于 μ，delta_second_moment/p_l 的和等于 S；核 cap 层概率、尾部、最大成本及 C。它们是保存矩的关系核对，不重新枚举原子。原“condition level 但仍用旧分母”反例保持原值；新方法额外乘 a，不能将二者混为同一估计量。

## 3. 费用和结论范围

这里的成本只是原合同的 inner calls，未计入层抽样、非线性变换、权重、控制分支、内存、调度或尾部判定的实现开销。V×expected_calls 是该计数口径下的估计器效率量，不是实测墙钟、服务总成本或固定随机预算下的完整性能保证。

不新增 RNG、随机样本、模型调用、训练更新、原生调用或无限层运行。不声称全模态质量、深递归可扩展性、优化的全局最优或实际加速。原四个负例完整保留；没有任何“必须优于 direct 才 passed”的门槛。

## 4. 身份、执行和失败

新 `SOURCE_FREEZE.json` 的 schema 为 `hepta.mlmc-saved-cost.freeze.v1`，`sources` 必须恰含 compare_saved.py、PROTOCOL_ZH.md、INPUT_BINDINGS.json 的 bytes/SHA256。源目录运行时恰含这三件及 freeze，拒绝额外文件、子目录或符号链接。

运行采用原固定 CPython 3.12.16 的 `-I -S -B`，不增加 sys.path、不导入任何旧科学模块或第三方包。核对原 freeze 中解释器及 60 份标准库文件的身份；这不宣称完整 OS/所有共享库闭包。参数：

```text
python3.12 -I -S -B compare_saved.py
  --saved-run <original-run>
  --saved-execution <original-execution>
  --parent-source <fixed-original-five-sources-and-freeze>
  --freeze-sha256 <new-source-freeze-sha256>
  --publication <new-published-40-hex-commit>
  --output <fresh-disjoint-output>
```

源、freeze、原闭合 run、两份实际退出文件、原科学源和 runtime 首末逐项核 SHA。内层 60 秒逐行时限；未来外层须另以 120 秒有界实际 wait/H 管理唯一进程并保存 stdout/stderr 与真实终态，候选自身不创建子进程。没有自动重试或修容差续跑。

输出目录必须新建且不与源、原数据、原回执目录重叠。逐行 comparisons.jsonl flush/fsync，首失败停止并保存已完成行、FAILURE、可取得的 after 身份和失败 RESULT。参数验证或目录创建阶段失败可能尚无内部 RESULT；I/O 本身无法保存时以外部真实退出和完整 streams 为准，不伪造完整清单。

成功产物为 15 行 COMPARISON.csv（LF、全部精确分数）、comparisons.jsonl、COUNTEREXAMPLES.json、SUMMARY.json、RESULTS_ZH.md、RESULT.json 及不含自身的 MANIFEST.json。失败产物标 output_complete=false。RESULT 中仅记录 intended_exit_code；实际 OS 退出由外部收据另行确认。

公开汇总不包含私有主机配置或凭据。原件、负结果及来源映射由任务的持久归档保留；本阶段不上传或推送 Git。
