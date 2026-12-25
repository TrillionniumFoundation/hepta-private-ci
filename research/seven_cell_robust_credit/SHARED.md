# 一次错误由所有组共担，会改善学习吗

[事前推导与方案](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d08ef29fad95c586fc9ab02669833d43759e0140) · [策略锁定](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cf6b185ccf5d4cc752287d7a555b53d7712b567e) · [分格结果](shared_scores.json) · [穷举记录](shared_validation.json) · [GPU 记录](shared_device.json)

**精确解改善了指定训练目标，但没有改善未来数据上的分数。** 同一份 A 允许改错一项标签，逐组法相对于各自父代的最坏增益总计 2,317，共享预算最优为 4,158。256 个任务中 99 个严格提高。C 段共享方案比逐组法少买 114 行，少答对 54 行，净少 750 分。仍不建议将它设为默认更新器。

## 机制和核对

[推导](SHARED_PLAN.md)允许在任意组翻转相对父代的动作。共享 k 次错标，前 k 大损害之和的分段线性表示使所有子集的最优化化成三次逐组比较。这是有限样本上的精确解。它不承诺候选在新来源表现更好。原来每组各有一次错误的保护允许多组同时受损，两套约束不能等价替换。

[HIA 核](shared_credit.hepta)为每组一次生成三种价格对应的非负增量。任一增量至多 $17\cdot4096=69632<2^{17}$，三个 17 位槽可无损打包。宿主对每个价累加再减一次 $k\lambda$。在 A 量化表上检查 17,994 个合法和 10 个非法输入。该轮 k=1。0、16、32 三个价格分别选中 152、0、104 次。B 严格改进才交给 C。分组、A 的阈值父代与九个对照均固定。

[独立核对](shared_check.py)先排除经验收益非正的组。移除这类翻转会使经验目标不减，前 k 大损害不增，故至少有一个全局最优解留在其余组中。保留组最多十个。CPU 对 256 项任务的 6,141 个子集，按逐行损害排序重算 12 种预算，所有 3,072 个最优值吻合。另加 128 张含正负增益的合成表，每张 16 组。[第三次 Colab T4](shared_device.json)收到 A 组计数和合成生成器，在 GPU 对真实表和 8,388,608 个合成子集计算同一批预算。384 × 12 的 4,608 个整数最优值与 CPU 相同，36,992 字节数组摘要一致。已确认该实例释放。合成表只用于数值检查。Kaggle 再评估仍返回 HTTP 错误。

## 双向变化与实际效果

[上一次实验](FACTORIAL.md)逐组方案只有取消。本次换到四个不同文件，保留 286、891、387、1,009 行，其中 Hawks 排除 17 行，cars04 排除 41 行。沿用错标逐组法时同样出现了新购买。因此，数据分布影响是否只取消。共享预算在相同来源中增加了变化。

| 方案 | 相对父代有提案的任务 | B 接受变化的任务 | C 新增读取 | C 取消读取 | 正确数 | 总读取 | 净分 |
|---|---:|---:|---:|---:|---:|---:|---:|
| A 阈值父代 | — | — | — | — | 26,357 | 13,750 | 407,962 |
| 每组可改一次 | 147 | 76 | 119 | 722 | 26,331 | 13,147 | **408,149** |
| 全部共用一次 | 188 | 88 | 404 | 1,121 | 26,277 | 13,033 | 407,399 |
| 不保护 | — | — | — | — | 26,247 | 12,897 | 407,055 |

共享法相对逐组法，在 48 项任务更换最终策略，新增读取 501 次、取消 615 次。C 共 33,088 个样本位置。主终点为 **0/8**。按 L1 与平方 L2 顺序，叶形两格距离最强对照 −455 和 −242 分，鹰类 −34 和 −23 分，车型 −28 和 −7 分，二维分类 −300 和 −283 分。本次支出和字节由可见的反事实表计得，区别于上一次的真实逐行交付。两项试验的数据集不同，不能比较总分来断言跨代进步。

下一步更值得改变的是 B 的选择条件和反馈分布。对同一状态记录新旧预测不一致时的结果、来源及失效时间，事先冻结可接受的错误代价与证据量。将严格 B 改善、成本调整的保留下界、固定不更新和直接阈值放在新来源比较。错标半径只处理标签错误，不能代替来源变化、时间漂移、读费变化与选择偏差的处理。

## 复算

沿用[构建](REPRODUCE.md)中的环境以及[公开时间实验](ELIGIBILITY.md)的 Rdatasets 目录。只运行 CPU 检查时可以跳过运行 check_cuda.py 的一行，最后一条命令省略 optima.npy，输出会标明未核对 GPU。

```sh
rev=1dcc2bf5f955cc1224a3e1307256e1fe86b68dae
git -C "$work/Rdatasets" checkout "$rev" -- csv/DAAG/leafshape.csv \
  csv/Stat2Data/Hawks.csv csv/openintro/cars04.csv csv/modeldata/bivariate_train.csv
root="$work/Rdatasets/csv"
out="$work/shared"
mkdir "$out"
(
    cd "$work/Hepta"
    python3 -B -m hepta build --backend native --kind object "$lab/shared_credit.hepta" \
      -o "$out/shared_credit.o"
)
ld -shared -z noexecstack -o "$out/shared_credit.so" "$out/shared_credit.o"
python3 -B "$lab/shared.py" freeze "$root" "$work/first" "$out/shared_credit.so" \
  "$out/actions" "$out/training" > "$out/meta.json"
cmp "$out/meta.json" "$lab/shared_lock.json"
python3 -B "$lab/shared.py" score "$root" "$work/first" "$out/shared_credit.so" \
  "$out/actions" "$lab/shared_lock.json" > "$out/scores.json"
cmp "$out/scores.json" "$lab/shared_scores.json"
python3 -B "$lab/shared_check.py" generate "$out/training" "$out/check_cuda.py"
(cd "$out" && python3 -B check_cuda.py)
python3 -B "$lab/shared_check.py" check "$out/training" "$out/actions" \
  "$out/expected.npy" "$out/optima.npy"
```
