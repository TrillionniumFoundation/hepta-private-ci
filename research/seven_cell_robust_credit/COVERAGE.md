# 全候选评价能降低成本，保护权重无法达到胜组门槛

[预先约定](COVERAGE_PLAN.md) · [第 1 期冻结](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/412abc6039dd7141e109135411f855f5b488c1f1) · [第 2 期冻结](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/42493f81a157c2900df249f38ccfb34e2cab1def) · [第 3 期冻结](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/af52ea020f27fbc8bd308329941993610eb05507) · [汇总](coverage_compare.json) · [连续权重上限](coverage_envelope.json)

**维持原模型。** 主比较 H 相对两种 GEPA 起点都降低总损失，命中也增加。两个逐组门槛、强对照、单独的完整覆盖门和继承门均未通过。下一步应改变每个任务可以采取的动作，继续调整这条保护曲线无法通过本轮门槛。

## 方法与结果

[伦敦负荷归档及许可](LONDON.md)中另取 1,110 个家庭，与前次保留研究互斥，按既定顺序余 1,696 个。三期各十组，每组 37 户。共 155,400 个 C 决策，各策略均付费读取 150,844 次。每户每周的读取量在同组的策略间完全一致。六种记忆读出各用 48 棵树。A 拟合、B 三周定选择、A+B 重训。每期训练文件先写入 GitHub 并回读才开始 C。第二实现从原始分段重算评价。ROG、Pocket4 分别启动服务及新进程复算，逐期记录、训练与汇总一致。

| 方法 | C 总损失 | 命中 |
|---|---:|---:|
| 父代 | 924,831,627 | 114,348 |
| GEPA 从 old 开始 G | 906,784,339 | 114,906 |
| GEPA 从 slow 开始 S | 906,705,542 | 114,912 |
| G 准入集合三周最优 A0 | 906,323,885 | 114,924 |
| 六项完整表三周最优 P | 906,118,625 | 114,922 |
| 完整表以 slow 保护 H | 906,473,667 | 114,918 |
| 完整表以 old 保护 D | 906,427,224 | 114,920 |
| 最严格保护 | 906,274,303 | 114,930 |
| 固定 slow | 906,061,173 | 114,926 |
| 固定 flat | 905,784,439 | 114,922 |

H 对 G 三期损失差为 −167,176、−14,193、−129,303，合计 −310,672，命中多 12。严格胜、负、平共 9、5、16 组。对 S 为 −204,499、+23,693、−51,069，合计 −231,875，命中多 6。胜、负、平为 6、7、17 组。两次均少于要求的 24 胜。H 比固定 flat 多损失 689,228，少命中 4 次。G 与 S 共有 16 组选出不同读出。

P 比 A0 仅改变三组，三组都降低损失，合计 −205,260。其命中变化分别为 −4、+4、−2，净少 2 次。这是完整覆盖未过门的原因。P 与 A0 同用六臂原序破平，排除了改变破平的影响。

## 保护能覆盖什么

记候选减锚点的三周总损失为 T。去掉一个整周后，记其余两周各户的合计差为 b。再去掉至多一户，最坏总差恰为

$$\sum_i b_i-\min(0,\min_i b_i).$$

因为允许不删，删一户时只需去掉最小贡献。再对三个遗漏周取最大值即 W。以锚点为后备，严格降低 W 足以保证在这些 B 子样本上均改善。[HIA](retention_cells.hepta) 与独立穷举在双户、三周、每项五种取值的 15,625 例上吻合。C 发生重训和时间变化，上述保证不延伸至 C。

实际继承的保护权重 u 三期均为 2，两个起点都没有实际换代。即使事后在九条合法整数路径中选择，最小损失 906,075,828，仍比 flat 高 291,389。

[事后推导与有理数复算](coverage_envelope.py)把整数扩展到整个闭区间 [0,4]。每臂分数为仿射函数 $8T+u(3W-2T)$，两两交点切出的每个开区间内顺序固定。单独计算交点可保留只在平分时当选的锚点。将交点和端点按整数平移后截回 [0,4]，同时纳入初值 2。每个开区间取中点，保留全部分点。这个映射保序，且在平移 1 后仍在定义域时与该平移交换。因此任一满足相邻步差至多 1 的路径映射后仍合法，每组赢家不变。反向每个网格路径本来就合法。

共有 617 个代表点、95,481 条合法代表路径。最优路径的损失为 906,021,910，比 flat 仍高 237,471，最大胜组数对 G 为 11、对 S 为 10。放开跨期限制，允许每组看完 C 后独立挑连续权重，slow 锚点最多分别胜 19 和 17 组。每组还可任选两个锚点时也只有 22 和 21。这个上限已经排除仅靠调权过关。若可以直接挑六种读出，每组事后最低损失能胜 28 和 29 组。可达集合保留了进一步研究空间。上限使用了答案，不计为部署成绩。

## 成本与复核

G、S 为 GEPA 0.1.4 引擎与固定有限提案器。B 户周评价分别 25,197、25,493 次，完整表 19,980 次，分别节省 5,217、5,513 次。B 合计调用 1,978,760 次原生排序、1,440 次保护核。15 种部署配置在每次完整 C 服务合计购买 2,262,660 次。各方法共享的六臂预测、数据处理和服务开销不能视作逐方法独立端到端成本，不能推出超过一般生成式 Agent。

| 主机 | 输入准备 | A 拟合及 B 预测 | G | S | 全表 | 选择及核对 | A+B 重训及核对 | C 首次 | C 重开 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ROG | 6.290 | 34.766 | 0.875 | 0.862 | 0.632 | 0.035 | 78.615 | 26.007 | 25.859 |
| Pocket4 | 7.497 | 41.850 | 0.896 | 0.872 | 0.616 | 0.037 | 93.668 | 30.952 | 29.833 |

前三期求和，末两列为墙钟秒，其余为进程 CPU 秒。按照[前次复算](RETENTION.md)准备外部归档、运行环境、GEPA 和两个原生目录，保留仓库中的 retention_index.json。再从研究目录运行以下命令。

~~~bash
set -euo pipefail
umask 077
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export TMPDIR="$D"
python3 -B coverage_choices.py "$D/native" "$D/gepa" | cmp - coverage_choices.json
python3 -B -S coverage_index.py "$D/original.zip" "$D/coverage" | cmp - coverage_index.json
for k in 0 1 2
do
    file="coverage_fit$k.json"
    pin=$(sha256sum "$file" | cut -d' ' -f1)
    model="$D/covmodels$k"
    out="$D/covservice$k"
    python3 -B coverage_train.py "$D/coverage" "$model" "$D/native" "$D/week" "$D/gepa" "$k" | cmp - "$file"
    python3 -B coverage_referee.py "$D/coverage" "$k" | cmp - "coverage_referee$k.json"
    python3 -B coverage_service.py "$D/coverage" "$model" "$D/week" "$out" "$k" "$pin" | cmp - "coverage_calls$k.json"
    python3 -B coverage_check.py "$D/coverage" "$model" "$out" "$k" "$pin" | cmp - "coverage_results$k.json"
done
python3 -B -S coverage_compare.py | cmp - coverage_compare.json
python3 -B -S coverage_envelope.py | cmp - coverage_envelope.json
~~~
