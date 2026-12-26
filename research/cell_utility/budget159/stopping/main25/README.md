# 第一个训练区间能否同时保住收益和成本

**未通过。** 在[主线第 25 次发布](../../../recheck/milestone25.json)已披露的 885 个半径可行区间里，第 1 个非零区间是唯一同时满足三项弱改进和 J 严格提高的训练点。本分支从该区间左端字独立生成三偏置修改，重载 E6 并试验。这个候选只用于本地研究。主线未据此生成或采用另一模型。

[预案](PLAN.md) · [程序](run.py) · [动作冻结](choices.json) · [结果](results.json) · [测试](test_results.py) · [计时](time.json) · [复验计时](time_repeat.json)

## 4,096 个新模拟条件

先冻结[程序](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/fc9c5401eb399ca0a83deda93e97609fad48f45d)，再抽[随机种子](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f10fce94c91ff443aca68262270af1fc3f7e47e8)。去标识后与可重建的 23,088 个既有条件零重合。未取得上游逐项私有样本，不能确认与它们的交集。评分前[锁定所有动作](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5799d16457dc58b1590ada886bce50779fa792e4)。两次计分进程的结果逐字相同。

可达状态数从 26,200 降为 26,021。旧第 160 区间候选为 15,488。新模型只在 43 个条件改变动作，历史候选为 1,397 个。所有路径都只允许提前结束。两端同时化简后仍有 20 个条件改变。下表均为第 1 区间相对原版的变化。费用与风险越低越好。

| 环境与动作 | 平均回报 | 损失 CVaR95 | 调用数 | J | 整任务重抽的 J 差分位区间 |
| --- | ---: | ---: | ---: | ---: | --- |
| 学得、原始 | −.000307 | −.000640 | −.014266 | −.000004 | [−.000588, .000496] |
| 独立、原始 | −.000528 | −.000728 | −.014103 | −.000205 | [−.000895, .000339] |
| 学得、化简 | −.000387 | −.000455 | −.013380 | −.000140 | [−.000598, .000252] |
| 独立、化简 | −.000608 | −.000453 | −.013235 | −.000362 | [−.000921, .000018] |

独立环境原始动作中，受影响的 43 项按单条件 J 计有 28 项提高、14 项降低，其余 1 项相等。学得环境分别为 33、9、1。直接数胜场忽略了变化幅度，同时合并分布的尾部风险不等于逐项尾部风险的平均。两端同时化简后，独立环境只剩 6 项提高、14 项降低。全部四个比较都没有同时保住平均回报和 J。重抽区间跨零，未确认总体退化。没有真实用户、模型发布或支付。

## 独立复算

沿用[上次实测的五个输入与环境](../main24/README.md)。档案中的 free 是上次原主线候选。

~~~sh
args=("$V147" "$E6_SRC" "$V2_PATH" "$R4" "$E6_CHECKPOINT")
base=budget159/stopping/main25
STAGE=choose python -B -m budget159.stopping.main25.run "${args[@]}" "$out/lock"
cmp "$out/lock/choices.json" "$base/choices.json"
for round in a b; do
  STAGE=score python -B -m budget159.stopping.main25.run "${args[@]}" "$out/$round"
  cmp "$out/$round/results.json" "$base/results.json"
done
python -B -m unittest budget159.stopping.main25.test_results
~~~
