# Chain required baseline 的三个失败：固定源码与原始日志核查

**三个失败实际落在同一项业务确认验收：`CONFIRMATION_TARGET`。五个指定 Rust native tests 在三个 job 中均正常执行并通过；无攻击 baseline 均在原定 4 秒窗口内确认一笔业务交易，而 16 个 from-zero 压力 worker 下均未在该窗口内确认该交易。外层 gate 根据原始报告正确拒绝，不是 Cargo 编译失败，也不能当作“已经通过、只剩一个任意 HOLD 标记”。**

此次仅读取 GitHub 原始日志、固定 run 的三个观察 artifacts 和相同提交的源码。没有重跑 CI，没有修改测试、时间窗口或 gate。

## 固定来源

- 仓库：`TrillionniumFoundation/Trillionnium-Chain`。
- 主干提交：`59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`。
- Tree：`4c554367bbbff5a8a7183b30eb37a7e321a561cb`。
- [Workflow run 43729710156，attempt 1](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/43729710156)，事件为 `push`，2026-11-15 15:24:31 UTC 创建，结论为 `failure`。
- 原始 API 响应、三个原始 job 日志、artifact 元数据、下载后的完整 ZIP、选取的小日志与 manifest，保留在本文件同目录的 `baseline-failure-evidence/`。

| Job | 固定 job ID | 实际失败步骤 | Artifact ID |
|---|---:|---|---:|
| [protocol-contract](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/43729710156/job/132859243682) | 132859243682 | Run actual protocol-contract checks 内部的 from-zero native service | 14170447697 |
| [cross-arch-cost (x64)](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/43729710156/job/132859243670) | 132859243670 | Execute exact native from-zero service controls | 14167774072 |
| [cross-arch-cost (arm64)](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/43729710156/job/132859243865) | 132859243865 | Execute exact native from-zero service controls | 14168246168 |

三个 ZIP 的压缩大小分别约 7.27 MB、10.29 MB、9.98 MB，合计 27,540,881 字节；逐个匹配 GitHub API 返回的 `sha256`。没有下载 183 MB 的 quality artifact，也没有运行 artifact 中保留的二进制文件。

## 真正触发失败的语句

固定版本 [`scripts/ci/run_from_zero_native.py`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/scripts/ci/run_from_zero_native.py) 的 `validate_confirmation_report` 在第 836 行开始要求三个顶层字段都为真：

```python
flags(doc, yes=('finite_target_met', 'invariant_target_met',
                'same_packet_sequence_in_both_runs'), ...)
```

同文件第 502 行的 `ConfirmationReportChecks.flags` 对任意缺失或非 `True` 的正向字段抛出：

```python
require(all(value.get(key) is True for key in yes),
        'CONFIRMATION_TARGET')
```

三个原始 `from-zero-native/confirmation/report.json` 都是：

```json
{
  "finite_target_met": false,
  "invariant_target_met": true,
  "same_packet_sequence_in_both_runs": true
}
```

因此实际失败字段是 **`finite_target_met`**，不需要猜测同名错误码的其他可能分支。原始 report SHA-256 均与 manifest 的验证前、保留后身份及确认观察摘要一致。

三个 `from-zero-native/manifest.json` 均记录：`all_named_tests_passed: true`、`format_passed: true`、`failures: ["CONFIRMATION_TARGET"]`。其 terminal 记录显示所有五次 native invocation 已正常返回，无超时；`service_report`、`sustained_report` 阶段通过，`confirmation_report` 阶段失败。Host 子进程记录 `host_errors: []`、`native_child_exit: 1`，外层 controller 记录 `systemd_run_exit: 1`、`final_host_errors: []`。

## 失败对应的业务观测

每个 phase 的原定窗口都是 4,000,000,000 ns；baseline 没有压力 worker，pressure 有 16 个。每个 phase 的业务目标是一笔有签名交易经独立 native 验证客户端完成确认。表中的 baseline 延迟从该业务开始计算；pressure 未确认时列出从业务开始到窗口结束的观测下界，不把它伪装成成功延迟。

| Job | Baseline 窗口内确认 | Baseline 成功延迟 | Pressure 窗口内确认 | Pressure 未确认观测下界 |
|---|---:|---:|---:|---:|
| protocol-contract | 1/1 | 3.208801738 s | 0/1 | 3.905631044 s |
| cross-arch-cost (x64) | 1/1 | 2.799224340 s | 0/1 | 3.926664444 s |
| cross-arch-cost (arm64) | 1/1 | 1.805062533 s | 0/1 | 3.994299487 s |

三个 pressure phase 均有 `finite_business_target_met: false`、`independent_client_confirmation: null`；同时报告 `invariant_target_met: true`、`no_attack_accepted: true`。因此这组原始数据支持“本次有限窗口业务目标未达成”，没有报告攻击交易被接受或协议状态不变量遭破坏。

这不是全网 TPS、p95/p99 延迟或跨运营者 WAN 容量测量。固定 Rust 报告把范围明确限定在同一 host、同一控制方、独立 native 验证客户端，以及未延长的四秒流量窗口；没有窗口结束后的排空成功补记。

## 为什么 Rust tests 是 PASS，CI 仍应失败

固定版本 [`public_v3_from_zero.rs`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-pon-node/tests/public_v3_from_zero.rs) 第 1609 行将阶段业务目标定义为窗口内客户端确认、压力重叠成立、验证错误为空三者同时成立；第 1761 行组合 baseline 与 pressure 的业务目标，写入顶层 `finite_target_met`。

该 Rust test 的报告在第 1779 行明确声明：test success 只涵盖 native 协议及会计不变量，有限业务目标是另外保留的实际结果，不能从 Cargo 退出零推断通过。第 1791 行仅断言 `invariants_passed`。随后 Python acceptance gate 对实际业务目标再作检查并返回非零。

因此，**Cargo PASS 与 required baseline 失败是设计上分开的两层判断**。本次 gate 的拒绝有真实业务目标失败支撑，应该保留。源码没有显示“无论运行结果怎样都固定 HOLD”的实现；更不能通过删除 `finite_target_met` 检查、延长原窗口、事后排空补算或将未确认值改为成功来闭合该 blocker。

## 已定位与尚未定位的边界

已定位到固定提交、固定 job、固定 artifact、固定原始 report、具体失败字段及拒绝语句。原始构建、格式、指定 native test、Host 管理与源码身份没有在这些记录中失败。`protocol-contract` 的前置 crypto/root/witness/retained-receipts 记录也均为退出零。

尚未由本次只读核查确定：压力下未确认的系统内部主要瓶颈，以及哪一项运行时改动能在保持同一业务、窗口、主机预算和攻击负载条件下闭合该目标。现有证据不足以单独归因于 CPU 配额、服务排队、持久化、历史页重放或其他一项；也不足以从这三个有限运行推出普遍可利用的拒绝服务漏洞。

应保留的未闭合项是：**在原定压力与时间预算内完成业务确认的实际运行时能力**。本次完成了失败原因的证据定位，未声称完成运行时修复。

## 可复核证据

`baseline-failure-evidence/findings.json` 保存紧凑字段、job/artifact ID、原始报告 hash、各阶段结果和上述时延。`summarize_baseline_failures.py` 只读这三个已下载 ZIP，重新检查 GitHub artifact SHA-256 与 report SHA-256，再生成该摘要，不启动服务或测试。

`source-fetch.json` 记录固定提交的源码 Git blob ID；保存的三个源码文件重新计算 Git blob SHA-1 后全部吻合。其中 Rust test 的 SHA-256 为 `c20a1d34bcb4ad9d0f37a9b65815aac3c9e50b267edb9a65e856b3acd954064f`，也与三个 native manifest 中实际构建源文件身份一致。
