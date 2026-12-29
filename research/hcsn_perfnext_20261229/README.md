# PERF-01 余量拆解及两项局部修改

**正式门槛仍未达到。本阶段没有运行完整 Agentd 双服务对照。** 本阶段复核出一个关键误差来源。原记录显示子进程 CPU 计数为零，实际单独读进程仍会占用 CPU。前阶段将三类进程计数从运行端总量直接扣减得到的 1.135 秒，不能当成尚能无损省去的时间。

## 原方案的来源与机器条件

[预注册](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG130_PLAN.md)所记初始送编子树为 44e42a6b3b95b6d2f619c699ec1175ea975f16b3。本次可查材料未恢复此树、已验证的同树签名配置、完整 CLI、测试程序和回归清单。缺源发生在本次原树编译开始之前。未据此编造编译错误或正式失败批次。新候选从 f564ad 的公开子树 ab87d5f02570dba8c1ce3901ff7e3648a93699dc 独立生成，不冒用原树身份。

三处独立 Linux 环境下真实运行系统用户服务并回读限制，均为每 100 毫秒可用 25 毫秒、固定逻辑 CPU 1、2 GiB、零交换和 256 任务，见 [limits.json](limits.json)。只测了单进程，尚未验证三机中转、完整签收和并发资源高峰。未收录主机名、路由、内部代码或私有清单。

## 为什么 1.135 秒不能直接分摊

1. REG96 的 T 组平均 2.3254235 CPU 秒。四秒内最多触及 41 个理想配额段，约 1.025 CPU 秒。若忽略调度误差，平均需减少约 1.3004 CPU 秒。原四个正式 T 的主窗口都超过四秒。
2. 减去准备、夹具和记忆三个区间的全部进程计数，余额 1.1354235 秒，距理想预算仍有 110.4235 毫秒。这已假设可以零成本删掉三类必需工作，每批 T 的生成、复制和独立校验实际都有成本。
3. [复算](review.json) 覆盖全部 128 路。末次 recovered 记录里，已等待子进程的用户态与系统态时钟计数每路都是零。每个进程记录四个 10 毫秒粒度的数。若每个数独立向下取整，16 路末值合计的低估可小于但接近 640 毫秒。这是理想取整模型中的范围，不是实际误差估计。相邻区间差还可能向两侧偏移。原 T 中限制组和进程总量的 305.4 毫秒差包含量化、采样边界、控制端工作和收尾等因素，不能全部归为驱动开销。

## 实测和实现

|独立测试|参考 R|候选 T|结果范围|
|---|---:|---:|---|
|同一原生测试程序串行启动 16 个冷读者，回收的子进程 CPU 均值|28.002 毫秒|22.803 毫秒|四对节省 5.054 至 5.529 毫秒|
|同一原生测试程序，16 次启动与结束的墙钟均值|54.343 毫秒|49.563 毫秒|未套用原 16 路并发窗口|
|静态 200 线程目录，每批三次采集和写出 CPU 均值|10.982 毫秒|3.443 毫秒|四对节省 6.672 至 8.094 毫秒|
|真实 /proc 单进程三次采集和写出 CPU 均值|0.304 毫秒|0.226 毫秒|只测单进程|

- [cold.py](../../tools/hcsn/perfnext_20261229/cold.py) 的单个 libtest 程序在两个分支均逐次启动新进程、读 14 个独立测试文件。R 先建立两线程 Tokio 运行时，T 在同步读者路径跳过这一步。正常拥有者分支各自验证多线程运行时和任务调度。变更文件两臂均拒绝。原生结果见 [cold.json](cold.json)。128 次冷读的进程末次用户和系统时钟全部是零，父进程回收却测得上述开销。该测试既没有原账本也没有 Agentd，不能据其估计原二进制的绝对成本。
- [profiles.py](../../tools/hcsn/perfnext_20261229/profiles.py) 使用真实上游采集函数，比对 scandir 和直接读取文件的实现。静态目录按原 REG96 的 B 阶段一份聚合分布重建，进程与线程的配对为模拟。另读真实 /proc 自身进程。每次比较输出字节。数据见 [profiles.json](profiles.json)。表中不含新增高精度读数的成本。
- [overlay.py](../../tools/hcsn/perfnext_20261229/overlay.py) 在独立目录生成二次修订。上一阶段按批共享空库的测试 helper 保留。另对 objective_published_commit_tests.rs 单个测试入口调整运行时位置，完整保留原 inspect_child、错误前沿拒绝、重开读取、原工作线程和证据检查。两臂都采用该修订，以维持本轮只改变模板策略。历史两版均不改写。
- [meter.py](../../tools/hcsn/perfnext_20261229/meter.py) 分开记录 Python 驱动自身、模板子进程和已等待全部工作者的 CPU，并在 B、B2、C 等待点按进程读取高精度时钟。原控制时钟和限制组统计继续保留，补充的读数仅作诊断。跨接口差额保留正负号。已通过真实子进程三阶段读数与 6 项错误输入拒绝。两项独立测试的节约不能相加，更不能从历史数字中扣掉后宣告时限满足。

## 离线复验

需要原固定 robust 检出目录 R 和上一阶段同仓的 perf130_20261229 工具目录。可执行以下命令。复核已有数据应字节相同。重跑计时需单独保留新值。

~~~bash
set -euo pipefail
T="$PWD/tools/hcsn/perfnext_20261229"
D="$PWD/research/hcsn_perfnext_20261229"
R="$ROBUST"
OUT="$(mktemp -d)"
export TMPDIR="$OUT"
python3 -BS "$T/review.py" "$R" "$D" | cmp - "$D/review.json"
python3 -BS "$T/overlay.py" "$R" "$OUT/next" > "$OUT/next.json"
python3 -BS "$T/profiles.py" "$R" > "$OUT/profiles.json"
(cd "$OUT" && python3 -BS "$T/cold.py" > cold.json)
~~~

原生探针需要 Linux、Cargo 离线缓存和 tokio。每次都在新目录中构建单一 libtest 二进制，先各 2 次预热，再按 RT、TR、TR、RT 执行各 16 次。复测单机配额可在已授权主机用以下无网络读数。

~~~bash
systemd-run --user --wait --quiet --collect --pipe --service-type=exec \
  -p CPUQuota=25% -p CPUQuotaPeriodSec=100ms -p MemoryMax=2G \
  -p MemorySwapMax=0 -p TasksMax=256 /usr/bin/taskset --cpu-list 1 \
  python3 -BS "$T/limits.py"
~~~

完整构建需在独立副本中只应用 next 下的两份 Rust 覆盖，改用该包内的 lock 来核验两文件差异和重建清单。其余参照[前阶段规定](../hcsn_perf130_20261229/REPLAY.md)的同树构建、同程序预跑、顺序和双端回放。对每次新构建记录新源码树、CLI、测试程序、修订驱动和真实运行清单。原三机的任一条件无法恢复时，禁止混用旧版本、缩为单机或把局部计时填入正式记录。
