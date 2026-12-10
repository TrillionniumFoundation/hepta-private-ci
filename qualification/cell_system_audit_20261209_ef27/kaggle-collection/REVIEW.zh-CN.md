# Kaggle 原任务恢复核验

**同一个原科学任务已经完成官方 artifact 验证，统一 Router 的保存原件也确认 `COLLECTED`。** 原 request 为 `hepta-cell-feedback-ef27-20261209-v1`，provider request 为 `hc-ef93589a693b701a4c4f3974e233f900ea3725b6`，kernel/version 为 `150745572/1`，科学源 SHA 为 `3a7910c8cb27aa40ba3550280f4d877eb84ae3599c10c50d3f6206a22aae1278`。没有重新执行科学任务，没有改 live 发布代码、账号配置或 guards。

## 为什么会超时

外层第一次等待 180 秒超时，第二次外层等待 600 秒得到 `PROVIDER_OBSERVATION_TIMEOUT`；这两项外层结果由根代理保留。源码证实 Router 对 artifact 子进程固定使用 180 秒。原执行清单包含 895 项 payload，780 项含 `.git/`；`--artifact` 在这个版本只检查所需产物存在，并不选择性下载。

实际 partial 目录 `.download-j12jpzxx` / `.download-l06vh73z` 分别有 12 / 15 个文件，二者原 manifest 均为 `5ddd24e84bdbc5dce991eac8a01b370545f4f6e75591b47aca241cb205945fa0`。两次失败目录及其文件均保留。完整诊断及实际发布代码的路径、行号、哈希见 `DIAGNOSIS.zh-CN.md`。

## 恢复方法和完成结果

第二个 partial 中的原 tar 有 894 个普通成员，与原 partial 字节合并后，895 项全部可按原路径、长度、SHA 获取。创建独立的 `/home/qian-qi/hepta-feedback-recovery-ef27-20261209-v1/payloads`；目录 0700、文件 0600，复制后逐项读回核验，并将来源清单保存于 payload 根之外。

随后调用已发布的 `hepta-kaggle-account tomas batch artifacts`，固定原 provider request、`--manifest-name hepta-execution-manifest.json`、原 manifest SHA pin、官方 `--cache-root` 与 `--cache-manifest-sha256`，继续使用 **10485760 字节**采集上限。正式 adapter 重新核验在线账户、source、kernel、version、COMPLETE 与 fresh HTTP manifest，验证所有缓存项后才发布 receipt，并明确标记 `fresh-manifest-and-recovered-cache-v1`。该调用实际 exit 0，耗时 103.083 秒；正式发布 896 文件（895 payload + manifest）、3,452,357 字节。

根代理随后对原 Router request 执行 collect。本子任务再次读取原保存的 `outputs/router-receipt.json`，独立确认 `COLLECTED`、原科学源 SHA 和 896 个输出条目。

| 原件 | 字节数 | SHA-256 |
|---|---:|---|
| `reconstruction-provenance.json` | 767056 | `a8d0c545ce286cb2177680b86f73d0dc90dd95b20c559cbd21ec29f3ce1168b3` |
| `official-artifacts.stdout.json` | 721812 | `cd4ff3f8e15ce30ff7929518de0a24a09daa6a0891da69b0f08e54065b827613` |
| 正式 provider retained receipt | 829201 | `0fef227f1b3707f64422f681c1bb691ea5df9e85fde49e999e12041901b50c85` |
| 统一 Router COLLECTED receipt | 以归档清单为准 | `83cedfae415081f002d9425ad9a25f41fae0d3ffb09a273258e09b825e9b1c49` |
| 原目标 `feedback_budget_evidence.tar.gz` | 639050 | `c25006f4dcd68ec0aa3140f63a7ab958ae706cc4813eb67f8f079b0ac83d834d` |

来源和官方 stdout 均位于 `/home/qian-qi/hepta-feedback-recovery-ef27-20261209-v1/`。正式 provider 产物位于 `/home/qian-qi/.local/state/hepta-kaggle/requests/hc-ef93589a693b701a4c4f3974e233f900ea3725b6/artifacts/v1/`。

## 小归档

路径：`/home/qian-qi/hepta-feedback-recovery-ef27-20261209-v1/recovery-originals-no-payloads.tar.gz`

大小 **209578 字节**；SHA-256 **`a9e0bbce175d37f127c488489a42a07e66e08ab19118eb1103f9d46c8047e93b`**。

归档含 10 个完整原始文件与 1 个说明摘要，共保留 3,166,317 字节原件；已逐成员读回比较，原始文件内容完全一致。包括 provenance、原 manifest、官方调用 intent/stdout/stderr/result、正式 provider receipt、Router COLLECTED receipt、两次 partial 原 manifest。没有重复打包 payload 或科学 tar。外层两次 runner 的原始失败日志不在该归档；摘要明确注明，未把根代理先前报告改写成此次独立读取的原件。

准备、官方恢复、归档操作分别保留稳定幂等身份及原 job；未知的只读启动结果也只查询原 job，没有换 key 重放科学计算。该完成结论限于原任务的取回、身份和完整性；科学方法本身的效果由原数据另行分析。
