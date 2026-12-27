# 同内容解析复用只解释每次读取约两微秒

[判据和范围](MANIFEST_PLAN.md) · [Rust 读取实现](../../codex-rs/hepta-fleet/src/registry.rs) · [隔离测试](../../codex-rs/hepta-fleet/src/registry_isolation_tests.rs) · [测试结果](settle_manifest_tests.json) · [独立测试](settle_manifest_suite.json)

**作为研究分支内的局部优化保留。** 直接对比原有与修改后 FleetRegistry 的 load_agent，各八对，独立构建后再各八对。两轮完整读取的进程 CPU 和墙钟均为 8/8 降低。相同代码的独立构建产物摘要一致。一次完整学习中有约 720 次相关文件打开，即使全部都对应可复用的重复读，按中位数节约也只有约 1.5 至 1.8 毫秒。这是量级估计。并未观测每次均命中。完整程序在限额下仍有 1/32 超时，不能据此切换生产版本。

## 辨别可省的计算

[程序](manifest_micro.rs)为每个进程新建一个固定布局的独立私有注册表，写入一个合法清单。所有样本的清单都为 274 字节。预热 16 次，完整调用重复 2,048 次。另对同一文本做 32,768 次反序列化，或 32,768 次字节比较加结构体复制。每次核对输出对象。三个操作分进程计时。复制对照不含锁操作。每个进程只用一个逻辑核。旧新版本交错，轮换操作次序。下表给出每次调用的中位墙钟微秒。配对差指各对之差的中位数，通常不同于两个中位数相减。

| 构建与操作 | 原版 | 新版 | 配对差 |
|---|---:|---:|---:|
| [同一构建目录](manifest_micro.json)完整读取 | 19.849 | 17.725 | −2.106 |
| 只解析 | 2.023 | 2.030 | +0.008 |
| 字节比较和复制 | 0.023 | 0.022 | −0.001 |
| [分开构建](manifest_separate.json)完整读取 | 20.047 | 17.705 | −2.488 |
| 只解析 | 2.042 | 2.036 | −0.008 |
| 字节比较和复制 | 0.022 | 0.022 | 小于 0.001 |

进程 CPU 包括进程启动、私有试验目录内的注册、预热及进程退出，墙钟只覆盖循环。CPU 中位数和八对统计见[首轮](manifest_micro_summary.json)及[第二轮](manifest_separate_summary.json)。这些数据来自 ROG，Pocket4 复算两份记录。原始探测的首次手工链接在工作区外选用系统 Rust 1.100.0，无法链接仓库的库。将 rustc 和 Cargo 统一在仓库工作区内调用，使用固定的 1.96.0 后通过。独立构建脚本已采用这一方式。

## 边界

逐次读原文件和重新验证分别有各自的成本。缓存上限为一个小文件和一个解析结构，按注册表及克隆共用。不同代理交替读取可以使它连续不命中。命中时仍需做全字节比较、对象复制和所有现场有效性检查。注册表调试输出只含布局。过大文件不会取代已有项。多次读入同一字节串只消除了反序列化开销，未消除文件打开、目录检查和历史扫描，也未扩大宿主授权。

[独立构建脚本](manifest_build.py)需要已缓存的 Cargo 依赖、可用的 Rust 工具链和两个源码目录。OLD 使用[改动前](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5e63328e0d7ae539bd0881f07e31b238e4d08a0d)，NEW 包含本次两份 Rust 文件，FRESH 为新目录，CPU 为分配给试验的单个逻辑核。两条 cmp 命令仅用仓库记录复算。

~~~bash
set -euo pipefail
python3 -B -S manifest_build.py "$OLD" "$NEW" "$FRESH"
taskset --cpu-list "$CPU" python3 -B -S manifest_micro.py "$FRESH/read-prior" "$FRESH/read-next"
python3 -B -S manifest_micro.py | cmp - manifest_micro_summary.json
python3 -B -S -c 'import json,manifest_micro as m
print(json.dumps(m.review(json.load(open("manifest_separate.json"))),sort_keys=True,indent=2))' | cmp - manifest_separate_summary.json
(cd ../../codex-rs && just test --locked -p codex-hepta-fleet --retries 0 --test-threads 1)
