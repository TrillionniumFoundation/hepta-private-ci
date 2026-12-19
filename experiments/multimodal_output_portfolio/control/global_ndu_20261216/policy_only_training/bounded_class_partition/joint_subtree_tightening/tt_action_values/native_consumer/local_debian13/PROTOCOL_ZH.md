# TT2304：明确 Debian 13 的本地外层适配合同

## 1. 唯一范围

这是源候选，不是运行结果。新入口只把已冻结的 TT consumer 放入诚实的本地外层；原 34 输入、bounded_runner.py、2304 native + 2304 VM 请求、整数语义、Q、精度和费用全部不变。不得伪造 GITHUB_WORKSPACE、GITHUB_RUN_ID 或 Ubuntu 身份，不以旧 830 ELF 替代新构建。

原 frozen runner：`bf0d3e65af6165bbc601f2949866a02073b76517`，25,367 B，SHA256 `0e504b2889d4fd2436d00a42427a4db813add76efa2eaee395d50d1242cc0e8d`。
原 closure：`8c8304c3ce6f4d0ed8079dd8cd3fae929288ac6e`；34 输入 1,786,337 B，加 runner 共 1,811,704 B，不超过原 2 MiB 输入门。
新 outer：`ce705d42200f4f1b687113a39c78a96434d37995`，15,168 B，SHA256 `d5c3f6d4c4780314b03e7c3d5ff709e023b8c7736e85430ddfde39be8ac89352`。

原 Actions 外层 `fc588f4f40ec532e27d57aa2ed796dd2ecc2bdda` 的 require/identity/read/save 四函数逐字复用；实际进程监督仍 compile/load 原同字节 `frozen_phase.py` / `b6e6ffa8e1fad77d9f23b217582d38409198567e`，不另写放宽的 poll/cleanup 实现。本地 source/平台/归档接线有独立 schema，不伪装为原 CI 已通过。

## 2. 环境与不可替代项

本地已观察的 baseline 见 `6d3f232e2fe46c3d5932f80af77d2284e8d84a58`。本 adapter 将在实际调用时再次核：

- Linux x86-64、Debian ID=debian / VERSION_ID=13、Python3.12.16、-I -B、optimize0、LP64 little-endian。
- 解释器实际解析文件 SHA `ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796`。
- /usr/bin/ld 解析文件 SHA `d2766988b6a1b1d1518cdc09242e726d1f24e151e16410ada3092b11ffd9081b`；实际 worker 仍记录其版本/身份和本次 ELF。
- HEPTA_* helper 选择必须不存在；非空 LD_PRELOAD/LD_LIBRARY_PATH 拒绝。给 child 的普通环境去掉 GITHUB_*，不填造任何 CI 字段；其余环境不改变。
- 无安装，无 Torch/NumPy/Rust/LLVM 依赖，无网络动作。只需要冻结的 stdlib Hepta 源、GNU ld 与本机 libc。

原 Ubuntu ld2.42 与当前 Debian ld2.44 并非同一实现身份；允许的是原 worker 已声明的真实 compiler/linker 路由及新 ELF 记录，绝不声称旧 ELF 字节相等。当前 Seccomp 下 prctl/资源设置是否实际成功，仍由一次真实入口判定，不能用只读元数据预宣称成功。

## 3. 输入与预备材料

`--sources` 必须是规范、独占稳定父目录中的平坦目录，**恰好**含 SOURCE_CLOSURE.files 的 34 个 logical name，加原 bounded_runner.py。SOURCE_CLOSURE.json 置于该目录外，由 `--closure` 显式传入。每份文件须普通、nlink1、逐 bytes/SHA256/Git blob 匹配；不允许软链接、硬链接替代或改名漏件。

本次仅源检查时，在 /tmp/hepta-ndu-format-checkout-20261218 可读到 26 个原输入及原 runner；8 个未物化的文件是 upstream_bundle.json、两份 .hia、两份 .core.json、rational_odds_oracle.py、frozen_native_host.py、frozen_phase.py。这是该工作树缺文件，不是固定 Git 对象不存在。原 closure 给出了全部精确 repo path 和 blob，root 可用正常 Git 取回并 create-only 物化；不得以错误旧 830 source/archive 替代。

adapter 在新 output 内普通复制全部输入＋runner，保留 outer 自身与原 closure。实际 inner 再按其原合同生成 source_snapshot；两份保留副本都计入总 artifact 包络，不删除原件以腾出配额。路径 resolve/单文件稳定签名不构成抗恶意并发目录替换证明；调用方须保证独占稳定 source/output 父目录。

## 4. 生命周期与预算

| 层 | 固定合同 |
|---|---|
| inner parent/consumer | 原 60 秒 whole wall、CPU20/21、AS256MiB、one CPU、nice15、CORE0、单文件 FSIZE8MiB、原总已观察 CPU 成功门≤20秒 |
| outer | 从 import time 后首个 START 到最后 receipt/stdout 的90秒观察门；来源读取/复制/归档均在内 |
| outer phase | absolute START+84 截止；使用原共享2秒 cleanup，预留末端归档时间；启动前至少还余62秒，避免压缩 inner60合同 |
| 进程 | 唯一 outer guarded child 与同 PID exec 原 runner；原 runner 再唯一启动其原 consumer；不加重试/新 oracle |
| 保留制品 | 原8MiB，总计 inputs、全部 inner outputs、快照、日志、outer 源/closure 与末端 metadata |
| 日志 | outer phase 每流256KiB，原 inner caps不变 |
| 元数据 | inventory/outer_receipt 各256KiB，写前为两者预留512KiB |

outer guardian 设置 PDEATHSIG 并核父 PID 后，同 PID exec 原 runner；inner 自己的 parent-death、child 与 ld guard 都不修改。outer 的 metadata 开销不冒充包含在 inner 自己的 CPU20秒统计中；它单独记录 CPU/RSS，受同一90秒 whole deadline。没有新增 parent hard AS/CPU 冒称原 CI 具备该限制。

原 phase 总是 kill/reap 对应进程组，cleanup deadline 不重置。只看到 outer group_absent 不证明独立 inner group 已闭合：必须取得原 inner receipt 的 phase.complete/group_absent。缺原 receipt 时 inner cleanup 保留 unknown，不能成功。半途异常时 launch attempts 与是否取得实际 PID 分开；未返回 phase 的实际启动状态不填成0。

8MiB 是保留字节验收包络，不能冒称硬磁盘 quota。失败/超限文件原样保留，inventory 明确不完整或越界，不能删 prefix 以制造通过；它也不是下载 ZIP 已独立验收。完整逐文件三身份 inventory 与原 run_01 的 full case JSONL、verification、ELF、构建日志、源快照一并留下。本地普通文件可由 root 后续读回归档，不再转送 base64 到 CI 日志。

## 5. 结果与已知风险

成功同时要求外层原 phase 完成、只一次 runner、原 inner 通过且只一次 consumer、2304/2304/1152 schema、没有 Q 重算或旧 cohort 重放、原源与复制源末核一致、完整8MiB包络以及最后stdout后的90秒门。不另执行 validate、LP、CDF、host corner oracle 或统计实验；原 inner 本来包含的固定请求核对保持原样。

保留性能评估 `397d9900a24492699bb6651c78a7691eebd415ec`：旧830实例 CPU 不能证明2304在20秒内完成，比例情景约23.53秒不是时间上界。此本地尝试可能因 CPU 或任何原门失败；不得延长限额、重复、少跑 rows 或缓存跳过 VM 来补成成功。原队列 CI 的是否继续/取消及本地唯一执行选择由 root 统一协调，adapter 不查询、取消或重触发它。

本页不给新自然质量、全局最优、SafeCore证明或生产部署结论。接线只消费既有实际 Q 原件，不重新采样或计算 Q。

## 6. 供 root 审阅后的命令形状

建议新任务根 /tmp/hepta-tt-native-debian13-20261218-v1。sources 含原35件；SOURCE_CLOSURE.json、local_outer.py 在其旁。run_01 必须不存在。命令形状：

```text
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3 -I -B local_outer.py
  --sources /tmp/hepta-tt-native-debian13-20261218-v1/sources
  --closure /tmp/hepta-tt-native-debian13-20261218-v1/SOURCE_CLOSURE.json
  --output /tmp/hepta-tt-native-debian13-20261218-v1/run_01
  --adapter-sha256 d5c3f6d4c4780314b03e7c3d5ff709e023b8c7736e85430ddfde39be8ac89352
```

上面是 argv 展示，不是在本审计执行的命令。实际外部进程设施也须保留该 outer 最终状态/日志，不能用工具截断前的 summary 代替终态。

本次只做 source AST 与身份检查：新 outer 语法通过；四个复用函数逐字等于原 CI；没有 import 候选模块、设置资源/prctl、编译链接、native/VM/consumer/旧830、H 或 ref 变更。原 format gate 已由 root 独立完成，本 adapter 不重复 fmt，也不冒领它属于本次 TT 结果。

