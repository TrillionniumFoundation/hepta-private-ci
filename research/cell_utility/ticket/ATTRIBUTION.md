# 单移除多扣了五段，最高五阶交互确实出现

[预案](ATTRIBUTION_PLAN.md) · [五机原始实验](PEERS.md) · [反事实](attribution.py) · [全部计数](attribution.json) · [公开证明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4514b99078f4adbda9a53eb6c5da9192b1ea376d/qualification/trajectory-useful-learning/coalition_cost.md)

**全合并使整段成功数从 1,256 降至 1,251，五个分别移除的影响之和却是 −10。** 总共 4,700 个请求，只有 16 个请求的整段全对标志在 32 个子集中改变。即使事后知道全部结果，并且允许提前停止，在没有任何消费者受损的前提下，最多只净增 1 段。这是事后可达上界，不是部署规则。

## 哪些贡献被重复计算

五个来源依次单移除的贡献为 0、−3、−4、0、−3。按所有 120 种加入顺序的平均边际为 29/60、−71/60、−47/20、1/15、−121/60，恰好合计 −5。第 0 和第 3 端的平均影响是正数。但全体是负数，保留正数并将负数截断无法自负盈亏。以每个成功为一个理想化可转移单位，要求总损失被补齐、每个来源至少零且不低于自身移除值，仅恢复平衡最少还需五个外部单位。将正的平均影响也发放是另一要求。没有对真实付款定价。

|阶数|交互和|绝对量之和|非零请求与子集对|涉及请求|
|---|---:|---:|---:|---:|
|1|2|20|20|9|
|2|−18|42|42|15|
|3|22|48|46|14|
|4|−13|35|33|12|
|5|2|8|8|8|

令 Hₖ 为逐请求成功标志对子集作 Möbius 反演后所有 k 阶系数的和。整组变化按每项一次相加，得到 2−18+22−13+2=−5。单移除计账使每项被计 k 次，得到 2−36+66−52+10=−10。即使某一阶净和很小，其各请求影响仍可能相互抵消。八个请求涉及五阶项。不能仅用两两连接计数复原这些高阶变化。

## 安装次序和使用边界

80 个“已有集合加一个新端”选择中，45 个全段成绩下降，21 个不变，14 个上升。32 个子集中有 6 个在终态不使任一消费者比初始少答对，其中只有 5 个可经由所有前缀都不减的路径抵达。每次一步都不使任一消费者下降时也是 5 个。包括空集。只加入 0 号端时五个消费者分别增 0、0、1、0、0。全合并分别增 −3、−1、1、−1、−1，任一路径上至少出现损失三段的消费者，按 0、1、2、3、4 顺序可达到这个下界。

该次整段、位置、调用及负误触发四张表均按五组 940 段分列。负误触发越高越好。第一次开发输出按原次数列出误触发，后改为负数统一效用方向再复算，其他三张表和全部模型摘要不变。没有将各项奖励相加。额外子集在本机独立重建，实际五机执行仍限定在原先冻结的 234,935 个预测。原有模型、返回包和计分均按摘要核对，每个新增头都以整数法和单线程数值库独立对照。反事实不计作用户消费。

依[五机复算](PEERS.md)准备缓存。公开工作树取上列证明提交。以下命令在私库研究子树中运行，重新生成临时包并当场清理。

~~~sh
(cd "$CHAIN" && bash scripts/project-preflight.sh)
python -B - "$TMOUT" "$CHAIN" <<'PY'
import sys,tempfile
from pathlib import Path
from threadpoolctl import threadpool_limits
from ticket.local_peers import run
from ticket.relay import HERE,read,json
from ticket.attribution import analyze
with threadpool_limits(limits=1),tempfile.TemporaryDirectory() as root:
    d=Path(root)/"jobs"
    run(Path(sys.argv[1]),d)
    report=analyze(d,Path(sys.argv[2])/"qualification/trajectory-useful-learning")
    assert json.loads(json.dumps(report))==read(HERE/"attribution.json")
PY
python -B -m unittest discover -s ticket -t .
~~~
