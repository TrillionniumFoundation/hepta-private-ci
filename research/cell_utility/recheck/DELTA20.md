# 第二十次回归中断后的变更覆盖

**固定快照新增的 112 个 test_*.py 模块共 296 项均通过，零跳过。** 两个快照之间子树内改动 677 条，只有 README.md 是旧路径，另外 676 条是新增。此结论不覆盖旧模块，也不能和上次 4,410 项相加来声称一次全量通过。

* 基准 [d4bdac29](COVERAGE19.md)。云端在第一次扩大回归到 a3b83365 后断开，主清单和 SDK 完整日志没有回收。已读到的 Torch 128、原生表 2、HIA 8 只属于那个版本。
* 重连取得 bcbcb2bc，非宿主 83 模块 216 项通过。25 个宿主模块中，option/test_ordinary.py 依赖的 audit.py 未在此前实现中同时提交，70 项通过并有一个导入错误。保留失败，不向旧版移植其他版本的文件以计通过。
* 使用[完整结果版](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b2b15d1ae2d5cbb5d17e8b142e21ce1f60af45ef)从头运行两组。整仓树 4cde567d3e3be1a34e7c2f2a8cd85d336e2f550c，研究子树 79cd16166e647530f963da96ddfe5997b655a02c。SDK 组在另一设备上按 Git 对象核对 1,039 个物化文件，包括 journal 的 238 个文件。使用真实 SDK 的合成服务与三个原生程序。

|测试名首段|模块|通过|秒|完整测试名 SHA256|
|---|---:|---:|---:|---|
|其余|85|219|32.528|ebbf17481b53ab4dba54ceb4fe68050f528a699c83fa7c3b241d1d578dca7bf4|
|host|27|77|22.843|b4c7c15bb995372f1901bac98ab64d3d35bda232c2e76ca2b1da096bebbc3c33|

在含两个提交对象的私库根目录运行，取下列两个清单。使用完整结果版子树作为工作目录。普通组设 TAU_REPO 为公开 tau2-bench 的 9daa383b5fe51615248e320759c86a9e100ba5fa。宿主组沿用 [SDK 依赖](COVERAGE19.md)，额外设置 HEPTA_REBIND_HEAD 并使用 [rebind](../host/native_cell/journal/weights/cross/active/delivery/feedback/rebind/README.md) 的本地环境。普通组和宿主组的日志应分别来自对应环境，计时不作比较。

~~~sh
git diff --name-only d4bdac291f723eac5c0f23f8a55ab126df670a2d b2b15d1ae2d5cbb5d17e8b142e21ce1f60af45ef -- research/cell_utility/ |
  sed -n '/\/test_[^/]*\.py$/ {s|^research/cell_utility/||;s/\.py$//;s|/|.|g;p;}' > "$out/modules"
cd research/cell_utility
export PYTHONPATH="$PWD:$PYTHONPATH"
export OPENAI_AGENTS_DISABLE_TRACING=1 SWITCH_SYNTHETIC_TEST=1
python -B -m unittest -v $(grep -v '^host\.' "$out/modules") > "$out/base" 2>&1
"$SDK_PYTHON" -B -m unittest -v $(grep '^host\.' "$out/modules") > "$out/host" 2>&1
python -B - "$out" <<'PY'
from pathlib import Path
import hashlib, sys
from recheck.suite import parse
for label in ("base","host"):
    names, skipped = parse(Path(sys.argv[1],label))
    assert not skipped
    print(label,len(names),hashlib.sha256("\n".join(sorted(names)).encode()).hexdigest())
PY
~~~
