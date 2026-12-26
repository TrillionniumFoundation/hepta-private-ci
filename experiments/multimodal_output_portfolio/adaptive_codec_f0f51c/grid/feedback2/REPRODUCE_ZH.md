# 从已发布的总量独立复核

在本目录运行一条命令即可验证第 5 至 7 批的聚合统计和这批数据上的稳健决策边界。使用 Python 3.10 以上及 NumPy 1.22 以上提供的接口。本次实测版本为 Python 3.12.16 和 NumPy 2.3.5。

```bash
python3 -I -B reproduce.py
```

[入口](reproduce.py)先核对[24 个输入文件](portable_inputs_v1.json)的长度和 SHA256，再依次运行八项检查。清单绑定到[输入版本](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8c632eda3aa9f1df4a73029bad1cfea83767e36d)。输入全部从 GitHub 回读后在空目录重建，逐个复算 Git 对象标识。程序只读本地文件，不需要网络、私有媒体和模型、服务身份或云端配额。浮点结果逐值比较，绝对误差上限为 2×10⁻¹³，其他字段精确比对。[本次回执](portable_receipt_v1.json)的八项最大差均为零。

| 复核项 | 含义 |
|---|---|
| reprice_check | 20 项固定对比、3,212,538 个 J 和 12 个错误输入 |
| exhaustive | 全部有序人物重抽下的两项 D 减 S |
| mixing_bound | 三模型各一个启用概率时的连续区域与符号上界 |
| check_mixing | 独立检查三角形、分位秩和全部格的斜率 |
| conditional_tail | 根据历史选择的五个概率及最差 5% 的经验优化上下界 |
| conditional_eval | 核对全部 32 个历史顶点，在固定与全部重抽上评估 K |
| tail_cap | 事后最优下尾的有限重抽与穷举差异 |
| tail_integer | 用整数证据核对完整重抽下的五维最优解 |

求解器拟合时使用 SciPy。此入口读取拟合记录后重做切平面与顶点核对，不用 SciPy 重新寻优。若要重做拟合，另运行 `python3 -B conditional_tail.py`，实测 SciPy 1.17.0。不同求解器版本可能给出不同但等价的上界组合。聚合复算不包括原媒体采集、神经网络再训练、文件解码评分和授权过程。有关这些步骤见[文件对比](LAST_ZH.md)、[运行记录](CONDITIONAL_LIVE_ZH.md)及[训练说明](../training/ENDPOINTS_ZH.md)。
