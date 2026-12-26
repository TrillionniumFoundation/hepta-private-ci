# 按留出收益选择读出策略能迁移到月频吗

**能，在这批数据和收费规则下成立。** [季度事后推导](QUARTER_OPTIMISM.md)发现，在 B 上挑出三个免费端点中最好的一个，又用这一成绩作门槛，容易把有价值的更新挡回去。迁移到月频前已固定[六个检验条件](MONTH_PLAN.md)、[训练结果](month_lock.json)、[评分程序](month_score.py)和[分层抽样规则](MONTH_SAMPLING.md)。先用[合成未来](month_synthetic.json)走完整条路径，再取公开测试值。六项条件全部满足。

## 一次决策的含义

48,000 条 M4 月度序列各做 18 次滚动决策。预测下一期时，免费信息只到上期。如果付出 64 点，能读到 8 字节的本期观测，读完才能给出预测。每个位置的收益是相对维持上期值少掉的截断平方损失减去费用。损失与费用均为预先规定的点数。不是 M4 原竞赛的多步指标，也不是服务账单。各策略都按相同规则运行，评估进程核对决策、交付长度、预测和实收净分。该通信协议没有提供操作系统级隔离。

A 学按周期买入的策略 H，B 用来决定是否采用，C 评估。若保持，使用全 B 选出的免费冠军。若采用，用 A+B 重估 H 的相位均值，收缩强度 4 和门槛 −36 不变。原方法将 H 与全 B 选出的冠军在同段 B 的得分比较。全修正改为按年留出，在其余年份挑冠军并在被留出的年份计分，最后相加。只有一个完整年时，留出选择退化为维持上期值。两种方法都在严格胜出时才采用。修正量非负的[恒等式](QUARTER_OPTIMISM.md)仅保证新增采用方向，无法保证未来获益。

## 实测与反例

| 方法 | C 总净分 | 购买次数 |
|---|---:|---:|
| 全修正 | 66,939,411 | 446,729 |
| 半修正 | 66,418,412 | 433,720 |
| 未修正 | 64,116,378 | 410,280 |
| B 选四个端点 | 61,565,789 | 440,892 |
| 单用 H | 55,117,873 | 652,733 |
| 仅相位过零 | 53,312,081 | 507,745 |
| 仅全局过零 | 50,583,845 | 615,816 |
| 全买 | 42,975,421 | 864,000 |
| 只用免费冠军 | 22,398,233 | 0 |
| 维持上期值 | 0 | 0 |
| 去年同月 | −134,406,989 | 0 |
| 线性外推 | −144,274,801 | 0 |

[十二条路线](month_score.json) · [逐项比较](month_compare.json)

- 采用从 27,035 条升至 30,039 条。新增 1,721 胜、14 平、1,269 负。少付损失 5,155,769，多买 36,449 次，净增 **2,823,033**。路线固定且只对额外读取加价时，每次再收约 77.45 点就会吃掉全部增益。未含训练、验证、内存、签收和运行时间成本。
- 八个编号组均为正，最小增加 85,821。去掉贡献最大的一组仍增 1,950,659。把单条净差截到正负 512 仍增 250,703。47,766 个不同可见前缀。完整路径去重保留 47,801 条，仍增 2,812,463。编号组不是独立来源样本。
- 误采从 6,158 增至 7,427，误采损失从 6,396,596 升至 8,416,575。漏采从 8,387 降至 6,666，漏采损失从 16,065,194 降至 11,222,182。两者相加距逐条事后择优仍差 19,638,757。最坏单条变化为 −17,945。故不能用平均净增替代逐项回退权或风险限制。

## 等量扩张还能解释多少

对原方法保持的 20,965 条，按 B 的完整年数和冻结策略在 C 预计要买几次分成 76 层。每层额外采用名额固定为全修正的实际数量。按 B 收益差排序扩张时，边界并列均匀抽取。全修正比这种方法的精确期望多 1,167,968.03 点，比均匀抽取的精确期望多 2,086,643.82 点。这两种比较同时固定了采用数和购买字节数。

均匀法的条件期望增量 736,389.18，标准差 125,044.84。由[有限总体抽样公式](MONTH_SAMPLING.md)，均匀抽取达到全修正增量的条件概率不超过 0.003579。[CPU 分区](month_sampling.json)与 [Colab Tesla T4 排序](month_device.json)用相同的 339,132,416 个随机键，16,384 次重选的整列摘要一致，最高增量 1,288,000。两者是对同一列抽样的实现复核。这个条件概率界只针对给定轨迹和配额，不能当作新任务上的显著性检验。云端只收到按层排序的净差、名额和目标总分。作业一次提交，核对产物后确认资源已释放。

## 数值证据与重现

[月度 HIA](month_cells.hepta)增加 4 个入口，机器代码 6,111 字节。[边界检查](month_native.json)覆盖 35,377 个有效输入和 22 个拒绝输入。A 与 B 分别使用 3,742,164、1,749,528 次信用更新，逐年留出 145,794 次。两套独立构建和拟合的训练文件、两套真实评分逐臂文件逐字节一致。[独立复算](month_replay.py)只用标准库，从原始 Git 对象以有理数取整、以正损失最小化重算决策，复核状态、购买位、两个对照权重、预测路线和得分。真实和合成未来各 10,368,000 个位置[全部吻合](month_replay.json)。

在本目录操作。环境同[季度复现](QUARTER_HOST.md)，HIA 指向干净的 Hepta `62649f3b05e84ef1309837de52958ca6df8fb923`，M4 指向[固定版本](MONTH_PLAN.md)，W 是空目录，全部为绝对路径。最后的 `job.py` 仅供在授权的 CUDA T4 设备上额外核对。

```bash
set -eu
python3 -B - "$HIA" "$W" <<'PY'
import json,struct,sys
from pathlib import Path
from artifact_set import build_pinned
compiler,w=map(Path,sys.argv[1:])
for name in ("sense","quarter","month"):
    m=json.loads(Path(name+"_kernel.json").read_bytes())
    k=name+"_cells"
    actual=build_pinned(compiler,w/name,{k:k},m["arguments_u64"],{k:m["artifacts"][k]["elf"]})
    assert actual==m
(w/"fake").mkdir()
(w/"fake/labels.bin").write_bytes(b"".join(struct.pack("<q",(-1)**i*(i+1)*1000000) for i in range(864000)))
PY
python3 -B month_native.py "$W/sense" "$W/quarter" "$W/month" > "$W/native.json"
cmp "$W/native.json" month_native.json
python3 -B month_prepare.py "$M4" Train "$W/train"
python3 -B month_fit.py "$W/sense" "$W/quarter" "$W/month" "$W/train/visible" "$W/fit" > "$W/fit.json"
cmp "$W/fit.json" month_lock.json
python3 -B month_score.py "$W/sense" "$W/quarter" "$W/month" "$W/train/visible" "$W/fit" "$W/train/hidden" "$W/fake" "$W/check" 3 > "$W/fake.json"
cmp "$W/fake.json" month_synthetic.json
python3 -B month_compare.py "$W/fit" "$W/check" "$W/fake.json" > "$W/check.json"
cmp "$W/check.json" month_synthetic_compare.json
python3 -B month_prepare.py "$M4" Test "$W/test"
python3 -B month_score.py "$W/sense" "$W/quarter" "$W/month" "$W/train/visible" "$W/fit" "$W/train/hidden" "$W/test" "$W/score" 3 > "$W/score.json"
cmp "$W/score.json" month_score.json
python3 -B month_compare.py "$W/fit" "$W/score" "$W/score.json" > "$W/compare.json"
cmp "$W/compare.json" month_compare.json
python3 -B month_sampling.py "$W/fit" "$W/score" "$W/score.json" "$W/compare.json" "$W/job.py" > "$W/simulation.json"
cmp "$W/simulation.json" month_sampling.json
python3 -B -S month_replay.py "$M4" "$W/fit" "$W/score" "$W/check" > "$W/replay.json"
cmp "$W/replay.json" month_replay.json
```

结论限于一个固定改进规则跨频率迁移。没有独立学习出新的改进器，没有把 864,000 个决策发布到普通任务，也没有和通用语言或工具 Agent 比过。
