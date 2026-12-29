# 在离线 CPU 上重建

使用 Linux、Python 3.12 和 NumPy。归档实测的 NumPy 为 2.3.5，脚本在导入 NumPy 前把常见计算线程数设为 1。仅使用已经取得的本地材料。REPO 是本研究检出根，WEIGHTS 是固定的压缩版 0.1B 目录根，须含 packed、drive、pred 三个目录。OLD、V2、HISTORY 为前一项[离线重建说明](../hcsn_learn_v2_20261229/REPLAY.md)规定的三个检出根。

## 完整物理回放

以下命令只向临时目录写入含逐例数据的文件。完成后应清除此目录。需要 Linux 常用工具和约 15 MiB 临时空间，不含已有的模型与单独的 Rust 构建空间。

~~~bash
cd "$REPO"
set -euo pipefail
T=tools/hcsn/learn_real_20261229
D=research/hcsn_learn_real_20261229
sha256sum -c "$D/SHA256SUMS"
sha256sum -c "$D/SOURCES.sha256"
work=$(mktemp -d)
python3 -B "$T/run.py" "$REPO" "$WEIGHTS" --local-packet "$work/replay.bin" > "$work/RESULT.json"
cmp "$D/RESULT.json" "$work/RESULT.json"
python3 -BS "$T/verify.py" "$REPO" "$work/replay.bin" --native "$D/native.json" > "$work/CHECK.json"
cmp "$D/CHECK.json" "$work/CHECK.json"
python3 -B "$T/test_real.py" "$REPO" -v
~~~

首步使用原 0.1B 输入、权重展开和七头读取程序。量化前的全网络主干为 F32。不同 BLAS、CPU 和 NumPy 可能产生不同的 F32 最低位。合成的物理重放包、隐藏向量和所有原生核验都按原始字节锁定。若复算不一致，保留差异，不以近似数值代替原记录。独立验证程序使用标准库有理数复算原始二元目标、十臂 Brier、剔除任意一仓及非恒定流结果。对数风险允许 1e-14 浮点差。模型文件、输入和逐条输出不在本目录重复收录。

## 隔离的原生 Rust 核验

须已安装 Rust、Git 和本机依赖缓存。继承 Q61 03 阶段使用的三包身份检查。先从固定检出重新构建 03，自校验后只改测试挂载点并增加一份测试源。作业生成不需要 Rust。临时目录中的数据与启动脚本分开校验。下例将 xz 包按 250,000 字节切成七片，与实测的分片传输格式相同。

~~~bash
python3 -BS "$T/bundle.py" "$REPO" "$OLD" "$V2" "$HISTORY" "$work/replay.bin" "$work/job" > "$work/JOB.json"
cmp "$D/JOB.json" "$work/JOB.json"
python3 -BS - "$work/job" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1])
buf=(p/'data.xz').read_bytes()
for i,j in enumerate(range(0,len(buf),250000)):
    (p/('block_'+str(i))).write_bytes(buf[j:j+250000])
PY
python3 -I -B - "$work/job" "$HISTORY/codex-rs" "$OLD/codex-rs" < "$work/job/run.py" > "$work/native.json"
python3 -BS "$T/verify.py" "$REPO" "$work/replay.bin" --native "$work/native.json"
~~~

作业只读取分片目录下固定文件及明确的源树路径。未给源树路径时，继承 03 的本地主目录下 hepta* 根查找。原生作业临时构造三包，Cargo 使用离线模式及独立 target。新增测试会独立打开父代和后继的临时 CJ03，读入 349 个去重后的 1024 维 Q24 隐藏向量，用实际 28 行头参数计算 1,472 步，再以本地身份提交、冷开与复算。该作业需要约 1 GiB 以上临时磁盘余量。默认只执行新增的一项测试。可在分片目录参数后加 --all 再跑同一二进制的整个库测集。日志含构建与运行时长，不要求两次逐字节一样。

原始 Rust 作业中的延时、时钟起点、外部见证和资源计数均为隔离测试条件。输出中 authority、production、deployment、online、full_trunk_in_rust 均为 false。检查 `JOB.json` 的属性，尤其应分别比较三包树、量化输入、信用增量、六臂分数和汇总，不能只检查退出状态。
