# 固定候选 1801 的正式 NDU / proper-risk 联合主门

这一次唯一正式主门已完成。原平台 job `1a25bc863d9-e37d-23e8c` 成功退出；原决策在第 541 个完整输入块报告 `admitted_both_conditions`。候选为事先固定的 `cv_fixed_risk-seed202612091801`，模型身份 `c4b12b98…`。本次没有训练更新、重新挑选候选、部署参数或占用第二个 alpha 槽。

原科学入口随后完成全部数值/媒体读回、模型/Adam/全局 RNG/源/alpha 身份末检、完整原件 inventory 和最后 publication marker。独立只读进程又对原 205,451 个 inventory 成员逐一重算 SHA，并调用已封的 `main_lifecycle.admit_published` 验证 marker、成功平台退出和固定模型绑定。该独立读回成功；本地完整分层包也已逐成员验证。

## 唯一身份与统计范围

- 原执行 key：`ndu-f5db-qualified-primary-joint-gate-ai395-v1`。
- request digest：`4118e1a956676c5bb2e096eafbe0ad254ebb18383f61631b3237872de97c31ab`。
- 源 manifest：`c8824ff7e835d29f862ab7f482ce562467866b98081dcae7182cb7029d06bbbe`；53 个源文件均完整保留在源压缩包中。
- 固定生成 law：原 CPU float64、gradient-enabled v5；本次没有切换到另行资格的新 common-primal profile。
- 固定样本上限 2048，正 RR cap L=4，proper-risk 阈值 13/20。本次两门均越线后按预登记规则于 541 块停止。
- risk 资本在第 307 块首次越线，随后冻结该门资本；NDU 资本在第 541 块越线。阈值均为 80。
- 仅用持久 family 的 candidate 1 槽：候选 alpha=1/40，两门各 1/80；失败或正常耗尽均不退款。
- 既有 ROG 四槽 family 的 1/20 全部保留。本次槽加入后，两项已知研究的预算并合上界为 0.075；两套完整 family 的预算并合上界为 0.10。这里没有声称全项目总体错误率为 0.05。

判断仍以登记的输入分布、原数值生成 law 的总定义性以及 OS 随机源独立性为条件。完成这些实际样本与身份检查并未证明数值 law 在所有可达输入上总定义，也未证明自然数据泛化或全局最优。这次接受是针对固定候选的 NDU 改善和绝对 proper risk 约束，不是重新训练结果或部署声明。

## 完整实际人口与成本

| 项目 | 原结果 |
|---|---:|
| 完整输入块 | 541 |
| old/new 合计 roots | 4,328 |
| encode | 1,082 |
| shared/core transition | 14,672 |
| 实际 STOP / decoder / emission / delivery 各 | 5,188 |
| 四种媒体文件 | 20,752 |
| target 读回 | 541 |
| autograd / optimizer update | 0 / 0 |
| 原 readback 重算 native pairs | 18,228 |
| 科学 inventory 成员 | 205,451 |
| 连同 inventory 与最后 marker 的完整文件 | 205,453 |
| 完整原件字节 | 5,835,923,851 |

平台合同为 1 CPU、16 GiB、nice 5、45,000 秒。最后 marker 的实际计时为 wall 410.929334 秒、CPU 320.467804 秒；平台从 create 到 terminal 约 413.286 秒。最后完整 callback 的累计原生证据计数是 5,786,018,590 字节，此计数按已封协议不包括稍后 OBSERVATION、资源回执和外层汇总。完整实际字节以上表的 inventory 总量为准。

正式科学执行只有一次，0 个失败科学 block，0 次重试、换 seed、换候选或 alpha 退款。首次准备期组件 fixture 因遗漏 RR profile hash 被原 validator 拒绝；其失败记录和修正 fixture 后的 13 项纯组件通过记录独立保留，均不产生 NN 或 alpha。分块传输曾出现一次 SSH 255 connection-closed；随后对同一固定 version 只读续取，未重新运行科学入口。

## 分层原件

`OBSERVATIONS_AND_TERMINAL.tar.xz` 包含 561 个成员：全部 541 个原 OBSERVATION、原 RESULTS/READBACK/RESOURCES/decision/freeze/marker/准入与恢复记录、原 alpha 两文件、平台 request/exit/log 和独立读回。分数字符串与原文件字节均保留。

`ORIGINAL_INVENTORY.tar.xz` 只包含原 `output/ALL_FILES.json`，解压后 39,452,173 字节。全部原媒体与数值 packet 保留在 AI395：

`/home/qq/HeptaRuntimeTasks/ndu-joint-gate-main-f5db-ai395-v1/output`

以上两个小包不冒充完整 5.84 GB 媒体档案。原完整人口已经在该持久路径逐文件重验，其 hash 清单可由本地 archive 重现。私有模型与 Adam checkpoint 没有进入本地交付包。

| 对象 | SHA-256 |
|---|---|
| RESULTS | `1a4a055d3f80d60f656aeabe1aa5f8a6f59720a408f7aab700329d7a6e63ea74` |
| 最后 marker | `82f30e636b2fe9d2bc95b6c1f745ce8e1e1f175240fa0f69324d89d1b7772298` |
| 原 ALL_FILES | `1185f007aefc7c0b17cbcbca1ecddb0317b41739dcae28323a3761930db8bbb7` |
| 全 OBS 与终态包 | `9c1630ab4f5c74cfe62e577b5f50df89e02de607fbf76524340fd9c6fc2ca0e9` |
| 原 inventory 包 | `883995876aa80075e80855aaf6e421348d076dfce4f77f7633d7e8f2593f979e` |
| 独立完整 runtime 读回 | `f04e49bb79b8b02f3a291313c32d835ea202c7230fc16317a6dbb48e456a3d8d` |

## 可重现读回

在本目录运行：

```sh
python verify_layered_archives.py
```

该 stdlib reader 验证固定 archive hash、完整源 manifest、全部导出成员、所有 541 原 OBS 与全量 inventory 的关联、原平台终态、marker 及 alpha 身份。它明确区分本地已交付文件和远端完整媒体人口。完整远端只读程序为 `readback_primary.py`，其自己的成功平台回执也已保留。

执行与读回平台工具的原响应文本单独保存；早期 JSON 摘要曾把非科学字段 `request_fingerprint` 的 64 位整数经过 JavaScript Number 舍入。原响应和原 native request 从未改变；现摘要已用 Python 整数重建，旧摘要与更正记录留在 `transport-history`。该字段不是科学 seed；所有原 issued seed/分数/原文件均未经过这种数值重写。

效应幅度的后续区间计算使用同一资本过程的全部原 OBS 另行读回，不新增 alpha，不反向修改本次试验。
