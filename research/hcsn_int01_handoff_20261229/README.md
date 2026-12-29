# 八路 VM 输出的完整移交

本实验针对[上轮发现的部分写入](../hcsn_int01_hiaexec_20261229/README.md)。单路时间步会在返回前先写三个 8 字节字。此次将这些写入限制在独立子进程的 VM 存储中，每个批次只有一次 192 字节的正式移交。整批接收方使用旧状态和原始请求自行复算，八路 Q61 与 Q24 全部匹配后，才通过一次独占赋值替换序号、状态及投影。

[本地捕获](CAPTURE.json)由 27 个独立的 HIA 子进程实际产生。[Rust 回执](RUST.json)来自另一台机器，使用 rustc 1.95.0 编译独立接收程序，输入为这 27 份原始请求、退出码和实际响应。两端分开执行，中间以定长记录和公开档案转送。没有在两机间建立服务或使用在线流量。

## 观察

[原有三档 HIA 请求](../hcsn_int01_native_20261229/ABI.jsonl)按 0.1B、0.5B、1B 和 Memory、Prediction 分成 6 路，均取第 2 代第 2 步和第 3 步。每步 8 个输入，每个输入 40 字节。第 3 步的 48 个前态全都具有非零低 37 位。本地 12 批全部通过，独立 Rust 接收端逐批保留新前态并检查下步连续性。两端返回的 2,304 字节与档案相同，SHA-256 为 `9f38178cb602afc4fb2b8ced4d5754295969a74e86c20ea4ae5aa87aebf78a52`。

0.1B 第 2 代第 3 步的 Memory 请求在正常重试前做 15 次失败注入。每次都保持原来的第 2 步前态。

| 实际子进程停止点 | 次数 | 对外字节 | 结果 |
|---|---:|---:|---|
| 末路预算 9,801、9,802、9,804、9,806、9,876 | 5 | 0 | 前七路已暂存 168 字节，末路有 0、1、2、3、3 次 VM 写入 |
| 首路或第 5 路预算耗尽 | 2 | 0 | VM 已有 1 或 2 次写入 |
| 末路堆 63 字节、调用深度 1、两次分配分别失败 | 4 | 0 | 不出具整批 |
| 末路 dt 置零 | 1 | 0 | VM 完整返回状态 5，拒绝整批 |
| 八路暂存完成后进程退出 | 1 | 0 | 不提交 |
| 输出 81 字节后进程退出 | 1 | 81 | 丢弃不完整响应 |
| 发出 192 字节后进程异常退出 | 1 | 192 | 内容数值正确，退出失败仍拒绝 |

另在 Rust 内对 12 个成功响应逐项生成 4,692 个失败分支。包含 2,304 次从 0 到 191 的截断长度，1,536 次逐字节更改状态低一位，768 次逐字节更改投影低一位，84 次多余字节、非零退出、请求截断、错误前态、无效时钟、驱动越界及同序号重放。每个分支断言具体错误类型，并比较拒绝前后的整个接收状态。六项本地单元测试通过。

## 机制与边界

* [provider.py](../../tools/hcsn/int01_handoff_20261229/provider.py)对每个批次启动的新 VM 固定模块来源、程序摘要、操作完成、原输入回读、状态零和资源释放。观察器只记内核写入次数和 ticks，不提供预期数值。单次失败只产生诊断，先前暂存的成功路不会交付。进程中断时可能已经在管道写了一部分，接收必须等待整帧和退出结果。三个强制退出仅作用于实验自己创建的子进程。
* [receiver.rs](../../tools/hcsn/int01_handoff_20261229/receiver.rs)由[组装器](../../tools/hcsn/int01_handoff_20261229/issue.py)填入[旧 probe 的原始八路解码](../../tools/hcsn/int01_native_20261229/probe.rs)及 [32528c1 的精确常量与 integrate_q61](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/32528c196ee265ecb0bd835e0e3dc9c51b3a5ce5/codex-rs/hepta-neuron/src/temporal_trace_v2.rs)。原接收器的直接失败退出改成显式拒绝。Rust 编译单元只带原始请求和实际响应，不附预期解。Python 在 Rust 退出之后检查接收态的串联摘要。
* Python 捕获方只保证传输完整和失败时不推进。对内容的独立数值判定在 Rust 接收方完成。受信边界含父进程掌握的请求、顺序、进程退出码、管道及固定源码。没有检验恶意调度者、持久存储、设备重启或并发写者。单批独占赋值足以避免本实验中的脏写。完整 Cell owner、生产 journal 和模型前向没有在这次重放重新执行。实际部署还需把正式交接与持久提交、代际授权及外部见证绑定。

## 复算

使用 CPython 3.12、前次固定的 [Hepta 解释器源码](https://github.com/TrillionniumFoundation/Hepta/tree/11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc)以及上列 32528c1 的原始源码树。纯验收只需当前仓和原始 Rust 源文件。运行目录位于当前仓根，`HEPTA_ROOT`、`SOURCE_ROOT` 分别指向前述两棵树。以下脚本不会改写原档案。

```bash
export REPO_ROOT="$PWD"
D=tools/hcsn/int01_handoff_20261229
python3 -I -B "$D/check.py" "$REPO_ROOT" "$SOURCE_ROOT"
python3 -I -B "$D/test_handoff.py" -v
python3 -I -B "$D/capture.py" "$REPO_ROOT" "$HEPTA_ROOT"
work="$(mktemp -d)"
python3 -I -B "$D/issue.py" "$REPO_ROOT" "$SOURCE_ROOT" "$work/standalone.py"
python3 -I -B "$work/standalone.py"
sha256sum -c research/hcsn_int01_handoff_20261229/SHA256SUMS
```

单档离线作业源码长 24,968 字节，SHA-256 为 `324745375163d482c55ce2552f62f11e5665d5f8b4a73c9c46c65522a9328f9b`。只需本地 rustc 标准库，无 Cargo 下载。接收端记录共 11,379 字节，每条为档位、分区、步号、退出码各 u8，响应长度 u16 大端，随后是 320 字节原请求和对应响应。单档封装和编译产物无需归档。
