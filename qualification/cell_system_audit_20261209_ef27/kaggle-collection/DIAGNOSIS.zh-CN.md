# HeptaRuntime Kaggle collect 超时：定位与官方恢复

## 固定任务身份

| 项目 | 原件中的值 |
|---|---|
| Router request | `hepta-cell-feedback-ef27-20261209-v1` |
| Provider request | `hc-ef93589a693b701a4c4f3974e233f900ea3725b6` |
| Provider / account | Kaggle / `tomas`；`adoption=false` |
| 科学源 SHA-256 | `3a7910c8cb27aa40ba3550280f4d877eb84ae3599c10c50d3f6206a22aae1278` |
| Router intent digest | `8e2ac935f701dd675d89e7f890540871319329fc7230eb3a8e747f5f79eddf69` |
| Adapter input digest | `b60ee7b58ebf17ea55c63f37fff4cbffe52cda187e5409bf10867d7298a35602` |
| 原 kernel / version | `150745572` / `1` |
| 诊断时状态 | Router `REMOTE_TERMINAL`；adapter `ACCEPTED`、`COMPLETE`、`identity_verified=true`、`artifacts=null` |
| 本轮采集字节上限 | `10485760`（10 MiB） |

原任务没有重跑。诊断读取时日志已经落地：`stdout.log` 1,500 字节，`provider-log-pages.json` 2,014 字节。Router 的 `outputs` 尚为空。

## 实际发布调用链

`/home/qian-qi/.local/bin/hepta-compute` 进入固定 `v12-colab-live-capacity-6660/bootstrap_fixed.py`。该 bootstrap 验证固定发布路径、隔离解释器和 runtime-files 哈希后导入 `hepta_compute_adoption`。`hepta_compute_adoption.py:288–290` 对没有 adoption 的本任务调用 `super().collect`。

真正的 provider 调用并不使用 v12 目录内那一份 `kaggle_jobs.py`：`hepta-kaggle-account` 的普通 batch 分支进入 `ordinary-account-private-inputs-196d-20261203-v3/account_launcher.py`；其第 8、71–87 行选择 `batch-private-inputs-196d-20261203-v3`，通过固定账户配置启动该目录的 `hepta_kaggle.py`。

| 实际读取源码 | SHA-256 |
|---|---|
| v12 `hepta_compute_base.py` | `c718f2d067d634e6aa930d93ecf136fe3c93c601945487aae9eaaf134e559b2b` |
| ordinary `account_launcher.py` | `ddcaeaea5f7d52c029962b0824ce6f8a29421af6d0a934964d3e40c620752bf2` |
| 实际 batch `kaggle_jobs.py` | `5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef` |
| 实际 batch `kaggle_create_only.py` | `cf47a57c22447a2b018d9613dc4b52a6b7bfa30eb76a6a0f930a8d5a11f7d5d1` |
| 实际 batch `kaggle_transport.py` | `28f4183a8c541077c85c3a0e04d7a0a2b84b7e6736ad06ddf79a9226155e710a` |
| 实际 batch `hepta_kaggle.py` | `a7c0f17d16f1f7cde6a8687998f1d471f1b5f20db35a5bb2905ef862e0efc3de` |

## 超时机制与实际目录证据

`hepta_compute_base.py:849–861` 的 `Launcher.call` 使用 `subprocess.run(timeout=...)`，把 `TimeoutExpired` 统一转换成没有阶段详情的 `PROVIDER_OBSERVATION_TIMEOUT`。`collect:1757–1776` 先 observe、再收 logs，最后以固定 `timeout=180` 调用 `batch artifacts`。外层命令等待 600 秒不会改变这个内部 180 秒预算。

`kaggle_execution_source:615–673` 对工作目录执行完整 `os.walk`。意图中的 `--artifact feedback_budget_evidence.tar.gz` 在第 663 行只是必需产物的子集检查；它不是下载白名单。实际 batch CLI 第 63–67 行也没有 artifact 选择参数。

实际 adapter 的 `artifacts:833–953` 先验证当前账户、原固定版本状态及科学 source，再完整列举固定版本输出、逐个下载，要求 manifest 精确覆盖全部输出。`CreateOnlyKaggleAdapter` 没有覆盖 `artifacts`，只在 `_artifact_catalog:236–274` 中处理 provider display basename 歧义，仍保持固定版本全路径 catalog 和 manifest 约束。只有全部文件核验完成，才发布目录及 `.hepta-download-receipt.json`。已有完整 receipt 可以复用；普通超时遗留的部分下载目录不会自动变成完成结果。

原 provider request 目录中保留两次下载暂存：

| 暂存目录 | 已有文件数 | 已有字节数 |
|---|---:|---:|
| `.download-j12jpzxx` | 12 | 1,321,717 |
| `.download-l06vh73z` | 15 | 2,315,841 |

两份实际下载的 `hepta-execution-manifest.json` 都是 161,107 字节，SHA-256 为 `5ddd24e84bdbc5dce991eac8a01b370545f4f6e75591b47aca241cb205945fa0`。该清单声明 **895 项 payload，共 3,291,250 字节，其中 780 项路径含 `.git/`**。目标 tar 只有 639,050 字节，其 SHA-256 为 `c25006f4dcd68ec0aa3140f63a7ab958ae706cc4813eb67f8f079b0ac83d834d`。

这些原件把问题定位到全量 artifact 收取与内部固定时限的配合：任务计算已完成，日志已收回，artifact 下载已开始但尚未发布完整 receipt。单独的脱敏错误码不能指出某一个 HTTP 请求；本结论结合了实际源码、持久状态和两次部分下载目录，不把超时解释为科学任务失败。

## 已有官方恢复能力

本发布版正式支持 `--cache-root` 与 `--cache-manifest-sha256`。入口在 `hepta_kaggle.py:63–67,127–128`，执行在 `kaggle_jobs.py:833–953`。这条路径继续要求：

- 原 accepted kernel/version 身份，当前账户一致，原版本 `COMPLETE`，重新拉取并验证冻结 source。
- 重新通过 HTTP 取得原版本 manifest；其 SHA 必须等于事先给出的精确 pin。
- 对所有 manifest payload 通过私有、非 symlink、single-link 的文件描述符读取，核对每项长度与 SHA，并检查读取期间文件身份不变。
- 完整输出集合一致后才发布 receipt；其中明确标记 `fresh-manifest-and-recovered-cache-v1`、`verified_local_cache` 与 fresh HTTP manifest，避免把恢复缓存冒充重新下载。
- 恢复缓存必须位于 adapter state 之外。不能把 `.download-*` 本身直接传作 cache root。

## 原始字节恢复的实际执行

只读检查确认两份 tar 均匹配原 manifest 的字节数与 SHA。tar 内有 894 个普通文件成员，展开共 2,652,200 字节，没有 symlink、绝对路径或目录穿越成员。第二次部分下载与 tar 的原路径内容合并后，manifest 的 **895/895 项**均能按原路径、长度和 SHA 完整取得，无须重新执行科学代码或重新生成结果。

经主执行者授权，`build_recovered_cache.py` 创建了独立目录：

`/home/qian-qi/hepta-feedback-recovery-ef27-20261209-v1/payloads`

所有目录为 0700，payload 文件为 0600。对复制后的 895 项再逐项读回核验，路径集合、字节数和 SHA 全部一致。原 partial、原 tar、原科学 source、live 发布代码、认证文件与 guards 均未改写。

来源及读回清单保存在 payload 根之外：

`/home/qian-qi/hepta-feedback-recovery-ef27-20261209-v1/reconstruction-provenance.json`

767,056 字节，SHA-256 `a8d0c545ce286cb2177680b86f73d0dc90dd95b20c559cbd21ec29f3ce1168b3`。准备 job `1a25ab64a24-e37d-22d1f` 进程退出 0；稳定幂等 key 为 `hepta-feedback-cache-ef27-20261209-v1`。这份清单只声明已恢复的原始字节，本身不代替 provider 验证或 Router 完成状态。

正式恢复调用使用稳定 key `hepta-feedback-artifacts-ef27-20261209-v1`、job `1a25ab85d9a-e37d-22d51`，执行命令为：

```sh
/home/qian-qi/.local/bin/hepta-kaggle-account tomas batch artifacts \
  --request-id hc-ef93589a693b701a4c4f3974e233f900ea3725b6 \
  --manifest-name hepta-execution-manifest.json \
  --max-bytes 10485760 \
  --cache-root /home/qian-qi/hepta-feedback-recovery-ef27-20261209-v1/payloads \
  --cache-manifest-sha256 5ddd24e84bdbc5dce991eac8a01b370545f4f6e75591b47aca241cb205945fa0
```

**该官方调用已实际成功，exit 0，耗时 103.083 秒，于 2026-12-09 07:14:26 EST 完成。** 返回并发布 896 项（895 payload + 1 fresh manifest），总计 3,452,357 字节，低于 10 MiB。固定 kernel/version、manifest pin、source/account 约束均保留；receipt 的 verification policy 为 `fresh-manifest-and-recovered-cache-v1`，没有重新执行科学任务。

| 正式原件 | 字节数 | SHA-256 |
|---|---:|---|
| 恢复目录 `official-artifacts.stdout.json` | 721,812 | `cd4ff3f8e15ce30ff7929518de0a24a09daa6a0891da69b0f08e54065b827613` |
| 原 adapter request 的 `artifacts/v1/.hepta-download-receipt.json` | 829,201 | `0fef227f1b3707f64422f681c1bb691ea5df9e85fde49e999e12041901b50c85` |
| 原 adapter request 的 `artifacts/v1/feedback_budget_evidence.tar.gz` | 639,050 | `c25006f4dcd68ec0aa3140f63a7ab958ae706cc4813eb67f8f079b0ac83d834d` |

正式目标 tar 路径为 `/home/qian-qi/.local/state/hepta-kaggle/requests/hc-ef93589a693b701a4c4f3974e233f900ea3725b6/artifacts/v1/feedback_budget_evidence.tar.gz`。成功后对该已发布文件又独立读回校验了长度和 SHA。

完整 stdout / stderr 以原始字节保存在恢复目录。`OFFICIAL_ARTIFACTS_RESULT.json` 保存调用结果摘要。统一 Router `hepta-compute collect` 由主执行者接续完成，仍保持原 request；本子任务没有替主执行者宣称 Router 已经 COLLECTED，也没有调用 execute。

## 产品层后续改进的边界

当前支持的恢复路径已解决这次 provider artifact 收取阻塞。后续若修改框架，适合单独审查的是：为大量小文件收取提供原 request 下的进度与可恢复状态、使总预算与有界分页/下载数量一致、在脱敏超时错误中注明观察阶段。若引入按请求白名单收取，应定义新的、明确的 subset 验证策略，不能在不修改契约的情况下把现有“完整 manifest 全覆盖”改成部分成功。

本诊断未部署上述代码改动，未重新执行数值实验，未把部分缓存当成已完成的正式输出。
