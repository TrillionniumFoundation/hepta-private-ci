# K-event recursive NDU reference

本目录把已有二事件递归研究扩展到有限 K 类事件，提供一个带 continuation feedback
和饱和方差风险项的具体光滑 NDU 子类。完整推导、整树链式梯度与动作间隙条件见
[THEORY_ZH.md](THEORY_ZH.md)；独立只读数值复核见 [REVIEW_ZH.md](REVIEW_ZH.md)。

## 实现和最终证据

| 文件 | 用途 |
|---|---|
| `recursive.py` | 有界域准入、隐式根、continuation/logit/duration/driver 参数偏导及数值异常拒绝 |
| `check_recursive.py` | 成对方差与 Brent 参照、中心差分、对称/比较检查及极端回归 |
| `check_portfolio.py` | 两单位预算、K=3/4 两通道的 Bellman、完整条件计划枚举与共享参数整树梯度 |
| `RESULTS_qualified.json` | 最终局部证据：72 根、2,616 偏导对照、576 结构检查 |
| `PORTFOLIO_RESULTS.json` | 最终组合证据：12 模型、1,308 完整条件计划 |

局部最大根差 `7.827072323607354e-15`，偏导最大差 `2.4184288599515824e-10`；
整树最大值差 `8.992806499463768e-15`，梯度最大差 `2.1553203666258014e-11`。
已修复近临界根提前停止、duration 中间乘积溢出及 logit 风险项溢出；两项近临界
根与 90 位 Decimal 参照的误差均小于 `7e-17`。这是浮点参照验证，不是严格区间包围。

本文档只读取最终保留结果，没有再次执行检查。复现时使用新的输出路径，脚本拒绝
覆盖已有原件；需要 Python、NumPy 和 SciPy：

```bash
cd research/ndu_completion_20261219/continuation_20261220/multi_event
python -B check_recursive.py /absolute/new/path/local_checks.json
python -B check_portfolio.py /absolute/new/path/portfolio_checks.json
```

最终结果绑定同一 `recursive.py`：
`050c55f53ba94ecf155f938fd426b4d1d489ebb8eadef794f625d39557d75ed8`。
局部结果 SHA256：`f8b3f36e6227b2347121a77cdb7f3147cb011f08e2a66cd78154f5d1711e27eb`；
组合结果 SHA256：`fe1e846869a4722821adcc4dad69013ee75b62b0af2f8135aeec3f30632b037d`。

K 是一次动作的后果数；本目录没有全词表训练、真实音视频生成或 HIA 原生执行。
导数行和通常为 `1/D`，不能当作概率。任务硬门、信息充分性、真实转移校准及新数据
上的联合语义收益仍须由训练/部署实验提供，不能从这里的有限已知模型推得。
