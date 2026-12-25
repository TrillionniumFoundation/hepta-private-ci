# 真实的签名账本记录的是实测效用还是动作回显

[启封前抽样](QUARTER_HOST_PLAN.md) · [输入清单](quarter_host_lock.json) · [HIA 独立参考](quarter_expected.json) · [实测摘要](quarter_signed.json) · [全样本数值结果](QUARTER.md)

128 笔都在 Agentd 受控宿主中完成了实际输出、结算、签名、追加和读回。按每组第一条采用、第一条保持分层取样，各跑八步。**50 次买入、46 次旧值持平、32 次免费季节预测。** 经济结果 34 正、56 零、38 负，范围 −1,069 至 +1,024，合计 +500 点。未覆盖线性外推。固定服务回显了 128 个正确动作。仅以回显正确率打分会抹掉所有亏损。

1. [数值进程](quarter_live.py)从预定十六条的训练记录中，在任何 C 分数结算前算出购买和免费路线。试验监督程序也持有目标，用于外部复算。它和模型进程在同一个可信测试环境内。没有授予生产权限。
2. [Agentd 测试](../../codex-rs/hepta-agentd/tests/support/learning_priced.rs)把决策送入真实驱动，受控模型端返回 read 或 abstain。只有观测器确认物理输出，才调用单次结算。未购买的动作还由路由号区分。数值侧对当前付费输入和免费端点按既定方法预测。先验路径固定，上一轮评分不能用于改变下一轮购买。
3. 评分侧向 Rust 回传 38 字节，含费用所对应的字节数、两个预测残差、比例尺、路线与 HIA 净分。逐次检查编号、交付、取值范围和持平路线，重算整数损失和费用。128 帧共 4,864 字节，另有控制消息和读回，实验实际计价的观测为 400 字节。发送的是数字化差值，测试未验证数据提供者在信任边界之外的真实性。
4. [签名观测器](../../codex-rs/hepta-agentd/tests/support/native_capture_observer.rs)把净分乘 \(2^{-11}\) 表为 Q32，原始值恰为整数分乘 \(2^{21}\)。单独的单位摘要区分文本匹配。Rust 对账本读回的数值、单位、事件、链摘要和支持记录逐项比对后回传原始 Q32。每组单独一个进程，含一次既有启动任务及 16 个经济任务，使用 34 条记录。启动结果没有计入分数。
5. 复用一次物理输出，分别令期望动作不符和数值端拒绝结算，观测端均未签名，账本保持原状。错号、错价、数值域、坏净分和重复结算另作直接检查。每个任务成功才计一条。已跑 Agentd 包 343 项通过，6 项跳过，含 128 笔的同一轮共 29.553 秒。按项目约定执行 `just fix -p codex-hepta-agentd` 及 `just fmt`，前者未改三个文件，后者只排版，未在排版后重测。测试前和排版后的文件摘要保留在实测摘要。没有跑全工作区 Rust。

首次宿主因分类脚本间接引入 scikit-learn 无法启动。改用[仅需标准库的适配器](quarter_bare.py)，逐一核对固定映像、导出、封存和实际加载字节。两条数值路径的 128 个结算帧摘要相同。此次是**观测到真实分数并写入**，尚未由这些 C 回执再训练出另一代模型，更不能用它们再次验收原模型。

## 从原始对象重现

在本目录下执行。设 `M4` 是[方案](QUARTER_PLAN.md)指定的本地 Git 仓库，`HIA` 是 Hepta 干净版本 `62649f3b05e84ef1309837de52958ca6df8fb923`，`W` 是新建的空目录。所有路径用绝对路径。Linux x86-64、GNU ld、Python、NumPy、scikit-learn。用于最后一步的 `repo` 指向本仓根，准备好 Rust 测试环境及本地 CLI。中间文件仅供本地复核。

```bash
set -eu
python3 -B - "$HIA" "$W" <<'PY'
import json,struct,sys
from pathlib import Path
from artifact_set import build_pinned
compiler,w=map(Path,sys.argv[1:])
for name in ("sense","quarter"):
    m=json.loads(Path(name+"_kernel.json").read_bytes())
    k=name+"_cells"
    actual=build_pinned(compiler,w/name,{k:k},m["arguments_u64"],{k:m["artifacts"][k]["elf"]})
    assert actual==m
(w/"fake").mkdir()
(w/"fake/labels.bin").write_bytes(b"".join(struct.pack("<q",(-1)**i*(i+1)*1000000) for i in range(192000)))
PY
python3 -B quarter_native.py "$W/sense" "$W/quarter"
python3 -B quarter_prepare.py "$M4" Train "$W/train"
python3 -B quarter_fit.py "$W/sense" "$W/quarter" "$W/train/visible" "$W/fit" > "$W/fit.json"
cmp "$W/fit.json" quarter_lock.json
python3 -B quarter_past.py "$W/train/visible" "$W/fit" "$W/hist.bin"
python3 -B quarter_source.py "$W/hist.bin" "$W/grid.py"
python3 -B quarter_score.py "$W/sense" "$W/quarter" "$W/train/visible" "$W/fit" "$W/train/unseen" "$W/fake" "$W/check" > "$W/fake.json"
cmp "$W/fake.json" quarter_synthetic.json
python3 -B quarter_prepare.py "$M4" Test "$W/test"
python3 -B quarter_score.py "$W/sense" "$W/quarter" "$W/train/visible" "$W/fit" "$W/train/unseen" "$W/test" "$W/result" > "$W/score.json"
cmp "$W/score.json" quarter_score.json
python3 -B quarter_replay.py "$M4" "$W/fit" "$W/result" "$W/check"
python3 -B quarter_stability.py "$W/fit" "$W/result"
python3 -B quarter_optimism.py "$M4" "$W/fit" "$W/result"
python3 -B quarter_host_input.py "$W/train/visible" "$W/fit" "$W/train/unseen" "$W/test" "$W/result" "$W/cases.json"
python3 -B -S quarter_live.py "$W/sense" "$W/quarter" "$W/cases.json" "$W/expected.json"
cmp "$W/expected.json" quarter_expected.json
python3 -B -S quarter_live.py "$W/sense" "$W/quarter" "$W/cases.json" "$W/out.json" "$repo/codex-rs" "$W/expected.json"
```
