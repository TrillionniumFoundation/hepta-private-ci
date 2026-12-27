# 两仓工作记录与验收边界

[联合结论](SYSTEM_DECISIONS.md) · [两仓提交及 UTC 时间](verification_history.json) · [技术进度](PROGRESS_2.md) · [试验索引](README.md)

## 截止点

此表在联合结论交付时截断。随后用于发布本索引的提交不计入试验时段。按 GitHub 的 committer 时间，两仓合计 455 个提交，首末相隔 **20 小时 32 分 17 秒**。将两列按 UTC 排序后，相邻提交间隔中位数 124.5 秒，最大值 31 分 9 秒。提交覆盖 21 个 UTC 自然小时，首尾为部分小时。可据此核实迭代先后与时间跨度。提交数包含文档、输入分片和预登记，不能当作独立实验数，时间戳也不能逐秒证明操作或设备运行。

| 仓库 | 首次提交 · 2026-12-26 UTC | 末次提交 · 2026-12-27 UTC | 提交数 | 相对该次审计的 main 落后数 |
|---|---|---|---:|---:|
| hepta-private-ci | [10:27:12](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a2c4f1d3cce96ee2a5bf5724cbd6b2080e2fc63a) | [06:59:29](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/db3aaf411e92bfc2c0120bf4ae255fc061e7d750) | 398 | 27 |
| Trillionnium-Chain | [10:28:04](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/a3343f9467d07f6f37362ef77b15a80b8376c405) | [06:53:43](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/00fe72e250e3745c6d1a20eba01783b82900ee91) | 57 | 0 |

两个 main 分别为 [d48fa0cc](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa) 和 [660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。Hepta 分支从较早的共同祖先分出。主线新增的研究已另行复查，未合入试验分支。两仓均保留独立分支。回读以上两个末次提交时，按 SHA 查询到的 GitHub Actions 工作流数均为零，不能据此声称整仓 CI 已通过。

## 如何查证持续迭代

下表中的时间段为左闭右开。每行挑出一条能从输入回到结论的线索，不把该时段的全部提交归入这一个实验。

| UTC 时段 | Hepta / Chain | 可核对的工作 |
|---|---:|---|
| 26 日 10 至 14 时 | 92 / 9 | [全树审计与假设](AUDIT.md)、[原生调用中的时间与重放](TEMPORAL_HIA.md) |
| 26 日 14 至 18 时 | 55 / 6 | [新任务上的失败](TALK.md)、[原生编辑与局部读出](NATIVE_EDIT.md) |
| 26 日 18 至 22 时 | 51 / 7 | [候选上界](SCORE_BOUND.md)、[四端统计是否一致](FIELD_WIRE.md) |
| 26 日 22 至 27 日 02 时 | 76 / 15 | [按来源分片和撤回](NATIVE_RIDGE.md)、[贡献复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/00fe72e250e3745c6d1a20eba01783b82900ee91/qualification/cell-routing-20261226/RIDGE_CREDIT.md) |
| 27 日 02 至 05 时 | 96 / 13 | [工具轨迹与额外观测](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/00fe72e250e3745c6d1a20eba01783b82900ee91/qualification/cell-routing-20261226/DESK_BUDGET.md)、[模型及数据来源](MASSIVE_DATA.md) |
| 27 日 05 至 07 时 | 28 / 7 | [四端询价](MASSIVE_BIDS.md)、[第四批保护对照](MASSIVE_GUARD.md)、[退出后保底金额](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/00fe72e250e3745c6d1a20eba01783b82900ee91/qualification/cell-routing-20261226/ARRIVAL_FOURTH.md) |

逐页读取每个仓库的 GitHub compare（审计主线到末次提交，每页 100 条），确认提交无重复，首项的唯一父提交是共同祖先，其后每一项均只承接前一项，末项与远端读回值相等。以下命令可在本目录执行，将 /path/to/Trillionnium-Chain 换成含对应研究分支和主线对象的本地 Chain 仓库路径。仅依赖 Git 和 Python 3.10 或更高版本的标准库。

~~~sh
python3 - . /path/to/Trillionnium-Chain <<'PY'
import datetime as dt
import json, pathlib, statistics, subprocess, sys
data = json.loads(pathlib.Path("verification_history.json").read_text())
times = []
for directory, r in zip(sys.argv[1:], data["repositories"], strict=True):
    def git(*args):
        return subprocess.check_output(["git", "-C", directory, *args], text=True).strip()
    base = git("merge-base", r["audited_main"], r["through"])
    assert base == r["merge_base"]
    rows = git("log", "--reverse", "--topo-order", "--format=%H %ct %P",
               base + ".." + r["through"]).splitlines()
    assert len(rows) == len(r["commits"])
    parent = base
    for line, (expected, utc) in zip(rows, r["commits"], strict=True):
        sha, stamp, ancestor = line.split()
        assert ancestor == parent and sha == expected
        assert int(stamp) == dt.datetime.fromisoformat(utc.replace("Z","+00:00")).timestamp()
        times.append(int(stamp))
        parent = sha
    assert parent == r["through"]
    print(r["repo"], len(rows), parent)
times.sort()
gaps = [b-a for a,b in zip(times, times[1:])]
assert sum(gaps) == data["span_seconds"]
assert max(gaps) == data["longest_gap_seconds"]
assert statistics.median(gaps) == data["median_gap_seconds"]
print(len(times), sum(gaps), max(gaps), statistics.median(gaps))
PY
~~~

## 交付后新增的 HIA 证据

Chain [#949 的独立 Binary64 接口](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/264d913257ba4ddd82f2d72ac03e1ce3c7e8c4f9/hia/qualification/binary64-standalone-byte-f0-v1-20261227)于 07:02:52 UTC 发布。逐个读回说明、观测和复现脚本并核对 Git 对象。本次复算新增样例 103,165 次加、103,019 次除、9,432 次转换及 103,165 次乘，共 318,781 次。加上原有 11,706 次调用得到 330,487，记录中的预期与实测摘要相同。这里复查的是候选记录，未重跑该库。该测试限于 x86-64 Direct 独立接口。未覆盖全套有符号浮点语义、实际 ARM64、Selfhost 或训练端到端计时，因此保留[联合结论](SYSTEM_DECISIONS.md)中的能力边界。

**未获得的证据**包括三位教师完整的无缓存现场复跑、普通用户对真实宿主的授权和持续使用、不同运营者之间的实际消费、撤回后旧副本拒绝，以及同预算跨域增长。研究分支没有开启准入或支付。
