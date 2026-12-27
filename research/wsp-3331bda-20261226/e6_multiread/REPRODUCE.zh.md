# 复算、依赖与执行边界

只在仓库根执行。Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0，Linux。不要使用 -O。每个工作进程强制 BLAS 单线程，主确认并行两个进程。完整确认会重算每张真值表、全部候选、两个梯度对照和两组环境，耗时为分钟级。

```bash
set -eo pipefail
cd e6_multiread
python3 -B -m unittest discover -s . -p 'test_*.py' -v
python3 -B confirm.py | cmp - results.json
python3 -B bounded.py | cmp - bounded.json
python3 -B future.py | cmp - future.json
```

[开发程序](develop.py)只在上次开发种子上观察候选密度和不可达分支的影响，不会被主确认调用。确认前保存的 [frozen.json](frozen.json) 记录本批代码及相邻只读依赖的摘要，其 SHA-256 为 ac1ca6c089e67de1e6d92603b5e346d55a88073c9b72dd4983c6594bdcce5126。[首次计划](PROTOCOL.md)、[确认方案](CONFIRM.md)和两个分开记录的追加问题 [ADDENDUM.md](ADDENDUM.md)、[FUTURE.md](FUTURE.md)分别交代数据可见顺序。没有第三方预注册。

公开参考归档 SHA-256 为 da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d。相邻 [task.py](../e6_schedule/task.py) 及 [experiment.py](../neuron_evidence/experiment.py) 检查策略、转移、费用与归档摘要。脚本初始化先读归档，将独立模拟参数 nominal_raw 从控制器可见副本删除。全体主确认候选和验收摘要生成后才用该字段构造第二个评分器。后续测试使用函数级别屏蔽，未实现进程级隔离。压缩字节和求解器浮点结果在其他平台可能不同，遇到摘要变化应复查真实执行器的动作、半径、费用与所有表资源最优性。

## 只运行不含训练的构造

从本目录的 Python 运行以下片段。每份公开调度只激活一次，后续全部动作使用这个 Actor。不把候选树或逐步动作查询交给执行者。

```python
from reduced import compile_public, CTX, worlds

p = worlds.sample(173459841, 14, "dev")[-1]
p = dict(p, latency_price=.005, read_price=[.01]*6,
         read_delay=[1]*6, repair_price=.01, failure_probability=0.)
job = compile_public(p)
actor = job.activate(p)
initial = actor.predict(p, CTX.initial(p))
```

`job.fallback` 表示最后采用的层次。reduced 包含无新增提案时沿用旧树的情形。若原生读出重放未通过，依次尝试 one 和 e6。one 表示旧逐表方案，e6 表示未改父策略。输入调度摘要、重载归档摘要或参数半径不匹配会拒绝激活。只有全部成员核验成功后才会组成候选组。

## 如何定位某个调度

在同一目录读出有增量调度的索引，用生成器按相同种子重建，无需保存成千份含权重的归档。

```python
from confirm import panels, world
from pathlib import Path
import json

key = "standard"
report = json.loads(Path("results.json").read_bytes())["panels"][key]
index = report["improvements"][0]
plans, counts, bounds, notes, digest, example, overlap = world(panels()[key][index])
print(index, counts, bounds, example)
```

主确认各组的 `counts` 中 `joint_k_d` 表示全局必要时点数和最大最小深度的联合计数，`multi` 按底本统计至少一个分量的 k≥2。`positive_tables` 涵盖所有最优压缩，含上次的单次交付收益，`multi_positive_tables` 才是对应 k≥2 的新增。表计数只为逻辑验证，不能当独立样本或按表数加权算真实传感器概率。所有有理数下界取到小数点后 14 位向下舍入。结果压缩为单行 JSON 以控制文件大小，阈值或精度改变不应重用这些数字。

这里的研究对象是 E6 固定六步仿真，不是交易建议。未操作 Pocket4、Colab、Kaggle、云账户、实盘、生产参数或远程服务。本目录只给出公开 Python 复核，未测试 HIA/HeptaRuntime 设备等价性。

## 失败诊断与追加留出

先按主确认固定版本重建失败集，然后分别复核割线解、预算下界与追加留出。命令仍在本目录执行。

```bash
set -eo pipefail
python3 -B misses.py | cmp - misses.json
python3 -B budget.py | cmp - budget.json
python3 -B rescue.py | cmp - rescue.json
python3 -B holdout.py | cmp - holdout.json
```

[扩展写入接口](dispatch.py)只在原来 196 坐标的线性解无法重放时继续尝试割线代入。出现真预算障碍时才允许第 8 个公开特征连接至 48 个隐藏单元的权重同步修改。保存时只有 196 或 244 个改变量。为复核低价调度 627，从本目录运行

```python
from misses import panels
from dispatch import direct_public
from reduced import CTX

p = panels()["cheap"][627]
job = direct_public(p)
actor = job.activate(p)
first = actor.predict(p, CTX.initial(p))
assert len(job.choices[0][1].words) == 244 * 8
```

输入来自同一份公开生成器。扩展构造路径不调用评分器、求导器或训练器。这里只把已经通过重放的改变量嵌入内存 E6 副本；代码从不写入、推送或替换模型归档。对于预算障碍本身，重验存档中的整数乘子无需再训练。执行下段会从原始隐藏向量重算。

```python
from budget import terms, bound
from fractions import Fraction
from pathlib import Path
import json

proof = json.loads(Path("budget.json").read_bytes())
r2 = bound(terms(), proof["weights"])
assert r2 == Fraction(proof["minimum_squared"]) > Fraction(25, 64)
```

另有三项复核。在 627 上排除每个单独的隐藏坐标，并搜索稀疏上界。随后关闭直接路径中的梯度程序，复查全部拒绝件的新读出及完整执行。

```bash
set -eo pipefail
python3 -B singleton.py | cmp - singleton.json
python3 -B sparse.py | cmp - sparse.json
python3 -B recheck.py | cmp - recheck.json
```

[单字排除证书](singleton.json)和[稀疏上界](sparse.json)针对追加诊断中的一个明确调度。真正的下界由整数区间重放程序计算，摘要中的区间计数本身不足以证明不可行。[测试](test_interval.py)还用高精度十进制算术检查若干 tanh 边界，重算区间证书与实际稀疏件。
