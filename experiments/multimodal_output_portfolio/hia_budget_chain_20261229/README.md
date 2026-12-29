# HIA 实际返回值与结转预算串接

本阶段完成了预声明的 **20 个早期调用 → 主机读取实际返回的 u32 余额 → 80 个条件晚期调用**。正式 provider 对 baseline、candidate 两条执行路径分别运行，因此 100 个逻辑案例对应 200 次实际原生调用。冻结 helper 的最终核验全部通过，全部实际返回值与独立整数参考一致。

这里的四个晚期案例是同一早期计划下四种互斥目标的反事实分支；结果不表示在一个生成轨迹上重复支出四次结转预算。

## 验证了什么

原始输入来自上一阶段固定的整数预算导出：5 个预声明策略索引 `0,4,32,55,59`，各自使用 `1,12,24,4294967295` 个预算单位。原始 100 案例及映射逐字固定，SHA 分别是 `cb65e264efd4717793acb4ffb0cdc3cc0f7f55d7e7ab10280e0fd951d27938b3` 和 `e53f6e40909f68326c1d9c6926ec0391fa09564c5881ab75030ff3bb6ae754d3`。

预注册选择 baseline 为 carry lane。早期测量中的 `native_runs.baseline.normal.report.observations[i].values[0]` 直接提供晚期参数中的预算值。独立映射只检验这些观察值，没有用于生成晚期预算。两条 lane 均检查 ELF 身份、完整执行、返回状态、无 mismatch、精确 u32、案例数、warmup 与 repetitions。随后，最终 verify 再次从正式早期原件重建晚期输入，并逐字段检查已实际提交的 workload 与 derivation，最后检查两条 lane 的全部 80 个晚期返回值。

冻结的原生 ELF 为 `e907d3d6879bf9af68d74d472a070d2b589af5a2321a5e473d2f95d8b5bbdd1d`。本阶段使用 warmup=0、repetitions=1；原导出 warmup=1 的变更已经预注册，两个派生 workload 都保存了实际内容。

| 实际对象 | 数量 / 结果 |
|---|---:|
| 早期计划 | 20 |
| 条件晚期案例 | 80 |
| baseline 原生返回 | 100，全部匹配 |
| candidate 原生返回 | 100，全部匹配 |
| 实际 carry 到晚期预算接线 | 80 / 80 一致 |
| 训练更新 | 0 |

## 固定源、真实执行与可复核文件

科学源 freeze 为 `6d94b9da1a98bca1577e5a8ea49c7b7ba53157f85bf31c7a4a486e4d58e7c752`。`chain.py`、协议、两个原始输入和五个派生结果都包含在本小包；所有文件的精确身份在 `HELPER_PUBLICATION_MANIFEST.json`。

最终 `actual/chain/CHAIN_RESULT.json` 为 6808 字节，SHA `0b627c78f1c373b0a414ebba3c39a6425eecd93f3f4f8085aa4c0a1095447070`。它绑定早晚两个正式 measurement、官方 artifact 引用、context 响应、原生 ELF、实际输入和推导记录。正式 provider 的四项门禁与完整 context/workload 绑定由另一个明确白名单保存，helper 小包不取代这些 provider 原件。

最终 helper 作业 `1a2c1a78728-49c7-1563a` authoritative exit 0；实际子进程为一个 CPU、128 MiB 地址空间、一个线程、10 秒硬截止。核验耗时 0.19736655 秒，子进程峰值 RSS 为 23068 KiB，源和输入前后哈希均未变化。这是主机核验的成本，不是两次 provider 执行的总成本。prepare、derive、verify 的 runner、实际资源回读、stdout、stderr、receipt 均原样保留。receipt 中 `native_executed=false` 表示 helper 本身没有重新调用原生程序；`CHAIN_RESULT` 则记录正式 provider 已产生的 200 次实际返回。

完整原测量留存位置：

```text
/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/hia_budget_chain_actual_v2/early_provider/MEASUREMENT.json
/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/hia_budget_chain_actual_v2/late_provider/MEASUREMENT.json
```

早期原件 78109 字节，官方 SHA `595038a2c982aa03f517eafaba9c0e4963e058f4f6165825c44c40fd75993195`；晚期原件 297699 字节，官方 SHA `20a91ea4a56dd60039e1d40639a2a48719e666fa2c867a9dd7f97d5131363e2f`。小包只引用这些完整原件，不将任意读取前缀冒充完整文件。

## 完整保留的修复记录

首次 prepare 在外层 1 CPU quota / 256 MiB / 30 秒限制下功能性退出 0，但 wrapper 漏了子进程 affinity 与 128 MiB 地址空间的实际设置，故不计作通过资源门。其 runner、输出和 receipt 保存在 `history/unqualified_prepare_v1`。修正后的 prepare 在新目录运行，原冻结科学源、案例集和阈值不变。

首次 derive 因转录的 context SHA 多出一个字符，在启动 helper 子进程前被身份门拒绝；保留于 `history/metadata_rejected_derive_v1`。随后从原始 `ARTIFACT_REVIEW.json` 和文件实际字节独立核对正确 SHA，新的 derive 通过。本次 verify 直接读取晚期机器清单核对精确三件身份，避免手抄摘要成为依据。以上失败均未触发重复原生执行。

## 成本与科学范围

provider 暴露的 `full_cost_ledger` 是从 sequence 1 开始的服务累计历史，含不属于本实验的记录；它不是本 context 专属账本。本阶段保留本次返回的 ledger URI / SHA 及范围说明，不公开服务累计前缀，不把前缀拼为完整 ledger，也不声称已经量出完整端到端成本。预算串接结论依赖实际 context、workload、measurement 与返回值，不依赖这份服务历史。

结果证明本固定预算接口的实际返回值能经过主机正确成为下一次原生输入。它没有将 HIA 变为自然多模态输出的已训练全局控制器，也没有新增完整机器 refinement 证明；两个范围字段在原结果中明确为 false。此前连续优化、整数下取整损失和原 actor 失败记录继续保持各自边界。量化导出、实际串接、自然输出质量和方法整体最优性是不同的验收对象。
