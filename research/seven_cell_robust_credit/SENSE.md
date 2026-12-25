# 买一笔更新到底值多少

[方案](SENSE_PLAN.md)在 [e89a233](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e89a233ab5f0b84b88a07d7a168aeea146fdf602) 确定。[训练及选择](sense_lock.json)在 [240a460](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/240a4606af4b0b10f6b6c265ed701b54284c9ccc) 固定。[更细的网格](SENSE_DETAIL.md)是看完 B 后增加的次要比较。[评分和策略进程](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/befc2c876e9fdeef3b758f0727b66aa3b763e21d)先于 C 的公开测试对象读取提交。

## 结论

跨组继承改变了 2,239 条序列上的 7,196 次购买，相对初始规则多得 370,847 点。它从第二组起便只用各序列的总体均值。若从一开始便这样做，反而能多得 125,129 点。**主门未过。** 下表是 M4 日频 4,227 条，逐策略 59,178 个未来位置，每次读取 8 字节计 64 点。净分等于全不读的误差减本行误差，再扣读取费。

| 策略 | 误差 | 购买 | 相对全不读净分 |
|---|---:|---:|---:|
| 全读 | 14,758,761 | 59,178 | 4,329,206 |
| 仅总体均值 | 15,078,652 | 55,678 | 4,233,315 |
| 主继承者 | 15,323,717 | 53,804 | 4,108,186 |
| 细网格继承者 | 15,329,450 | 53,826 | 4,101,045 |
| 每条用 B 选 25 种之一 | 16,015,784 | 48,641 | 3,746,551 |
| 固定各一半 | 16,056,676 | 48,146 | 3,737,339 |
| 每条用 B 选 6 种之一 | 16,196,985 | 47,314 | 3,650,278 |
| 仅近况 | 16,201,847 | 47,239 | 3,650,216 |
| 仅七步相位 | 16,927,219 | 42,398 | 3,234,668 |
| 全不读 | 22,875,359 | 0 | 0 |

主方法胜八个预定基线中的六个。相对固定各一半，逐序列 1,238 胜、1,990 平、999 负，后面三组分别多 104,800、133,357、132,690 点，转移和覆盖条件均通过。相对全读则是 390 胜、3,269 平、568 负，最差一条少 3,205。省 5,374 次读取却多 564,956 点误差。固定购买路径时每次要贵于 \(564956/5374\approx105.13\) 点才胜全读。真实换价还要重训策略。CPU、核验、搜索、传输时延和存储都未折成点数，这个盈亏平衡点仅限任务价格。细网格从 \((32,32)/64\) 变到 \((4,1)/64\)，再到 \((0,3)/64\) 并保持，少得 7,141 点。

## 事后能否靠继续细分权重翻盘

只讨论每条序列基于 A+B 固定三个均值、所有位置共用一组实数权重。将三个均值的正分母乘清。第 i 个位置买入当且仅当 \(s_i=G_i+\alpha P_i+\beta D_i>0\)，买入净收益为 \(w_i\)。对闭正方形 Q 逐项取线性函数最小值 \(l_i\) 和最大值 \(u_i\)。有

\[
\sup_{(\alpha,\beta)\in Q}\sum_i w_i 1_{\{s_i>0\}}
\ \le\ \sum_{l_i>0}w_i+\sum_{l_i\le 0<u_i}\max(0,w_i).
\]

必买项即使亏损也须计入。可能项才可乐观取值。零分不买，分界线两侧都被覆盖。递归四等分直到每片上界严格低于全读或达到预算。检查精确面积和未判定叶片数。[整数复算](sense_bound.py)和[结果](sense_bound.json)用 124 片覆盖 \([0,1]^2\)，用 475 片覆盖 \([-1,1]^2\)，二者上界均为 4,329,119，低于全读 4,329,206。量化后完全重复的六对序列各留首条，原方形上界 4,320,764，全读 4,320,851。该上界无意估计精确最优，也不限制分组选权或改变阈值。

事后固定 25 种中最高 4,233,315，4,225 种中最高 4,238,335。若允许每条事后选一种粗网格，可达 5,441,475，逐点事后选购可达 9,467,984。**不同的可检验假设**是均值过零的条件太苛刻。仅对总体均值按精确有理数分成 3,478 组，同分必须同选。事后改为均值大于 \(-1096/21\) 才读，最高 4,351,113，比全读高 21,907。这个数字使用了未来结果，不能拿它当外推表现。

## 工程与复核

[八个 HIA 导出](sense_cells.hepta)覆盖观测条件、累计、价值、选择、交付、核验、信用和更新。宿主掌握价格、可见性与采用权。两次构建相同，核心机器码 7,146 字节，[每次 126,981 次有效调用和 20 种无效输入](sense_validation.json)。补充方法另用[两个导出](fine_cells.hepta)。B 的 375,040,575 个细网格信号用张量和逐行区间累加核对。区间法只需 5,769,855 次行更新。无标签程序另核对全部动作。此项使用 CPU，云端没有取得可验证的 GPU 结果。

[评分父进程](sense_score.py)逐时刻先收购买位，只下发已购观测，收齐预测才公开本期。每个策略另起[工作进程](sense_worker.py)，参数不含测试目录。这是按协议隔离输入，双方仍在同一机器和用户下。替换未来的测试中，前两次的免费历史相同，共 84,540 个动作一致。[独立程序](sense_replay.py)另从原始 Git 对象和有理数复算 B 的 2,219,175 次购买决策、C 的 591,780 次决策及每条计费和误差。[两次构建的评分](sense_score.json)逐字节一致，[独立复核](sense_replay.json)一致。去重依据是定点值。序列不保证彼此独立，四组为编号切分。本试验没有经过 Agentd 或真实交易系统，也没有验证通用 RSI。

## 复现

在当前目录，以 `M4` 指向[方案中的 Git 仓库](SENSE_PLAN.md)，`HIA` 指向 Hepta 编译器的干净版本 `62649f3b05e84ef1309837de52958ca6df8fb923`，`W` 指向空的绝对路径。使用 Linux x86-64、GNU ld、Python、NumPy 和 scikit-learn。执行以下命令，依次比较相应 JSON。训练和评分不复用输出目录。

```bash
python3 -B - "$HIA" "$W" <<'PY'
import json,sys,struct
from pathlib import Path
from artifact_set import build_pinned
c,w=map(Path,sys.argv[1:])
for name in ("sense","fine"):
    m=json.loads(Path(name+"_kernel.json").read_bytes())
    k=name+"_cells"
    assert build_pinned(c,w/name,{k:k},m["arguments_u64"],{k:m["artifacts"][k]["elf"]})==m
(w/"fake").mkdir()
(w/"fake/labels.bin").write_bytes(b"".join(struct.pack("<q",(-1)**i*(i+1)*1000000) for i in range(59178)))
PY
python3 -B sense_native.py "$W/sense"
python3 -B sense_prepare.py "$M4" Train "$W/train"
python3 -B sense_fit.py "$W/sense" "$W/train/visible" "$W/fit"
python3 -B sense_source.py "$W/fit/reduced.bin" "$W/tensor.py"
python3 -B sense_masks_source.py "$W/fit/reduced.bin" "$W/nolabels.py"
python3 -B sense_fine.py "$W/fit/reduced.bin"
python3 -B sense_score.py "$W/sense" "$W/fine" "$W/train/visible" "$W/fit" "$W/train/unseen" "$W/fake" "$W/check"
python3 -B sense_prepare.py "$M4" Test "$W/test"
python3 -B sense_score.py "$W/sense" "$W/fine" "$W/train/visible" "$W/fit" "$W/train/unseen" "$W/test" "$W/score" > "$W/score.json"
cmp "$W/score.json" sense_score.json
python3 -B sense_replay.py "$M4" "$W/score" "$W/score.json" "$W/check"
python3 -B sense_bound.py "$W/train" "$W/fit" "$W/test" "$W/score/individual.json"
```
