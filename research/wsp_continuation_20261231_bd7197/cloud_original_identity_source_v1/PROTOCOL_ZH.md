# 原 UNKNOWN 身份恢复：先读取已存控制事实

本包只准备有界数据库观察源码；没有 H、provider、模型、solver 或训练执行。Root 持唯一派发权。现有用户授权涵盖日常资源恢复，不因正常 bookkeeping 写回另向用户索要许可；每个恢复动作仍须准确说明效果，不能重放原 UNKNOWN 科学任务。

## 已知身份

原 EWMA-only request_id 为 `wsp-bd719729-primary12-ewma-private-colab-v1`，来自原源码树的 inspect 模板。tomas 是 Root 既有报告，尚非本包新观察。当前 provider job、provision key、profile、digest、输入摘要和提交次数仍待原件核对。

更早的 `wsp-bd719729-primary12-private-colab-v1` 是已收集的 full-run journal-cap 失败任务，不能替代 EWMA-only UNKNOWN。当前材料没有 Kaggle 原 task/job ID；历史三个账号 401 不等于没有远端任务。本包不枚举其他任务来猜身份。

## 第一阶段：只读单条数据库记录

先用文件 metadata API 核固定 wrapper、bootstrap、runtime manifest 与数据库路径。SOURCE_BASIS 中的历史 installed capture 不是当前安装身份。

`source/observe_original_router_row.py` 只读固定 request 的 jobs row，另查该同一 request 是否已被 operator retired。SQLite 使用 mode=ro、query_only、固定 SELECT 和 authorizer；不 import Router/Store。原 Store 构造/connection 会建目录、CREATE TABLE、设置 WAL/FULL，故不能借它声称纯读取。

同一 read transaction 内检查数据库六个身份列与 JSON 一致，并以原 canonical 规则复核 intent digest。输出 metadata 白名单和 SQL TEXT 的 UTF-8 长度/SHA，不输出整行、认证材料、endpoint URL、账户配置、数组或标签。缺字段保持 null。missing row 不证明 never-dispatched；本地 state 不替代 provider 当前状态。

资源：1 CPU、nice15、CPU5/6秒、AS256MiB；work15秒、alarm17秒、H20秒。单 row≤1MiB，单 stdout 行≤128KiB，最多 INTENT＋OBSERVATION 或 INTENT＋FAILURE。脚本不产生任何新文件、子进程或 provider 请求；SQLite 自身的 WAL/SHM 协调不是“全部宿主字节不变”的承诺。WAL 模式要求 sidecar 已存在，不切换 journal、不用 immutable/nolock、不复制遗漏 WAL 的裸数据库。常规失败及硬超时均不自动重试，原 UNKNOWN 保留。

前后 stat 是观察，不把正常 owner 的并发更新当成源修改或丢失；事务内值是一致快照。Python alarm 仅在可处理信号处触发，实际外部终态由 Root 的 H20 合同确认。

## 为什么 inspect 不能直接叫只读

历史 v24 的 Router.inspect 可写事件/状态、退休已验证 absent 的 reservation。Kaggle observe_locked 可从 unknown submit 或某些 status 响应进入 batch resume。Colab 分支可能调用原 key 的 run status、manage reconcile、inspect-key，再写回原 ledger。collect 还包括制品收集与正常资源释放。

这些副作用不必然表示重跑科学，也不因 bookkeeping 就被禁止。但当前 provider status/reconcile/resume 的部署实现尚未在本包完整核定，不能预签“零提交”。本包只执行数据库层方案，不调上述命令。

## 后续正常恢复的判定

取得原件后，逐项绑定 request/digest/provider/account、source/profile/private-input 摘要、provision/provider key、adapter job、effect intent/return 和实际提交次数。工具包装 exit、router state、provider state、计算是否停止、owned lease 是否释放分别报告。

- 已有原 adapter job：核当前 status 实现，再沿原 key/job 观察。
- allocate UNKNOWN 且无 job：核原 key 的 reconcile/inspect-key 与真实提交历史。runtime 存在本身不证明计算运行。
- 已终止但释放不明：仅按同一原 owner/key 的正常合同恢复，保留原释放失败史。
- Kaggle：先取得原 request/job；若 resume 可推进提交，先证明它沿原身份与幂等边界，不能把名字当“纯 status”。
- 身份冲突、认证失败、缺 descriptor 或未知提交次数：保留 UNKNOWN/不完整，不更换账号、key、profile、selector 或任务意图。

本包不调用 plan/execute/allocate/bind/run/resume/collect/release/cancel；不创建替代云任务。后续具体请求仍由 Root 审读与调度，既有用户授权持续有效。

## 来源及验证范围

SOURCE_BASIS.json 给出已读历史 installed blob、完整字节/SHA和相关函数。SQLite 官方依据：
https://sqlite.org/wal.html
https://sqlite.org/uri.html

本包仅源码、字节哈希和 AST/compile-only。SQL连接、H、provider、科学调用均0。false 请求模板不替代实际执行审查。
