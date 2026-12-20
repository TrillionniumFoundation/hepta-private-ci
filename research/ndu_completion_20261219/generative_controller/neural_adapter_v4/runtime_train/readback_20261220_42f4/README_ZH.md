# 原 v4 云身份的只读回查：连接恢复后的业务行观察

**更新至 2026-12-20 11:40 UTC：** 新的独立只读观察已读到原业务行；controller 记录仍为 `RECONCILIATION_REQUIRED`，更新时间仍是 05:39 UTC。原 observer 的历史执行继续 unknown，provider 的实际训练、费用及释放尚未取得权威终态。下文各历史观察按当时证据保留，最新结果见末节。

本目录只核对原训练业务 `ndu-adapter-train-cbdf-20261219-v4` 及其原 provision key `hc-3e7ddac0429a22b7d7c7ba4d19e01fbe99e0c632`。它与小随机 Qwen CPU 资格是不同工作；CPU 通过不改变这里的云业务状态。

## 两个观察身份

| 身份 | 本轮获得的证据 | 不能推出的结论 |
| --- | --- | --- |
| 原 provider observer：`rog/1a29201670b-774e-b676` | 当前 native status/read 取回其同一历史终态：failed、exit 2，terminal publication/output durable/output complete 均为真；原 stdout 仍是 `FIXED_RUNTIME_NOT_FOUND` | 不是本轮新 provider 查询；不证明原训练失败、从未执行或资源已释放 |
| 新单行只读 observer：`rog/1a292899d7e-774e-bd35` | launch receipt 为 `launch_unknown`；随后同身份 status 返回绑定 job 目录缺失，read 返回配置宿主连接关闭；未拿到 SQLite 行结果或权威终态 | 目录缺失或连接错误不证明观察进程从未执行，更不证明原训练副作用不存在 |

完整脱敏派生事实见 [STATUS.json](STATUS.json)。新 observer 的唯一 operation key 为 `ndu-42f4-v4-readonly-router-row-20261220-v1`，请求 digest 为 `8c43ea7bfd0c8113027b91292f09cbf9ef7db0e55f6be3272c0816278ff259f9`。启动创建时间为 **2026-12-20 08:20:22.014 UTC**，两次同身份回读的结果在 **08:21:21 UTC** 留存。没有另起 observer、换训练/provision key，或重复 start。

## 新观察的限定范围

只读已安装来源确认，router 的业务记录位于 SQLite 的 `jobs.data`，由 `request_id` 定位。为避免导出全库或扫描无关业务，准备的观察程序只请求：

```sql
SELECT data FROM jobs WHERE request_id = ?
```

参数固定为原业务 ID。程序使用 SQLite URI `mode=ro`、`query_only=ON`，不使用 `immutable=1`，因此不绕过正常 WAL 语义；没有导入或执行 router、provider 控制模块。输出设计仅投影原行的状态、effect 状态、provider 绑定哈希和 artifact 身份 metadata，不输出完整业务行或数据库。原业务与 provision 身份必须同时匹配，才允许生成投影。

程序源为 5,507 字节，SHA-256 `8510a787abc2f4fa5592e0286c2fd6a76f1adef6ba72c9166ba701ec891fde16`，已核对与原 observer job 回执 argv 中的源逐字节一致。使用现成隔离 Python 的 `-I -B`，限制 30 秒和 128 MiB。见 [OBSERVER_SOURCE_IDENTITY.json](OBSERVER_SOURCE_IDENTITY.json)。这些是提交代码的属性，**不是程序已经成功运行或 SQL 已经执行的证明**。

## 当前可说与不可说的状态

本轮没有取得新的业务行。原训练最后可引用的 router 历史观察仍为 `RECONCILIATION_REQUIRED`，其更新时间是 **2026-12-20 05:39:09.390622 UTC**，来源为既有 [INSPECT_RECEIPT.json](../recovery_20261220/INSPECT_RECEIPT.json)。不得把这个旧更新时间改写成本轮的新查询时间。

原工作目录的限定一层查看只返回 `source.py`。这是该工具返回的目录列表，不是所有 provider artifact 不存在、任务从未执行或训练已失败的证明。没有新增合格 checkpoint；此前留存的合格 checkpoint 数仍为 0，但实际完成的训练轨迹、优化器步骤、GPU 秒数与分配费用仍未知。

本轮没有 provision、submit、reconcile、release，没有改变原业务状态或分配新云资源。新只读 observer 的实际查询执行同样保留为 unknown，不能通过换操作 key 隐藏其不确定性。后续若继续回读，必须保留这个原 observer 身份并与原训练业务身份区分。

公开文件仅保留脱敏派生事实、身份和源摘要。私有原始工具返回表示另行保留；`private_receipt_representations` 中的 SHA 是这些 JSON 表示文件的身份，不是新云训练产物或新 provider 执行成功的证据。

## 同一 observer 的后续限定回读

2026-12-20 **08:49:39.826 UTC**，仅对现存 `rog/1a292899d7e-774e-bd35` 各执行一次 native status/read。status 于 **08:50:18.578 UTC** 返回原 SSH 截止时间耗尽，read 于 **08:50:25.808 UTC** 返回连接关闭。未取得原业务行或 observer 权威终态；observer 与原训练的当前状态仍为 unknown，不能据连接错误推断未运行、训练失败或资源已释放。

脱敏补充见 [FOLLOWUP_SAME_OBSERVER.json](FOLLOWUP_SAME_OBSERVER.json)。本次未另起 observer、换 key、重发原训练或执行 provision/submit/reconcile/release；回读已停止。原 `STATUS.json` 与 observer 源摘要保持原字节，历史 `RECONCILIATION_REQUIRED` 观察没有被改写为本次的新查询结果。

## 连接恢复后的同身份限定回读

其他独立原生任务恢复了连接与读回，这只是再次限定观察的理由，不是原 v4 业务状态的证据。2026-12-20 **09:41:39.681 UTC**，仅对同一个 `rog/1a292899d7e-774e-bd35` 各执行一次 status/read。status 于 **09:41:54.737 UTC** 返回原 SSH 截止时间耗尽；read 于 **09:41:58.164 UTC** 返回绑定 observer 的 job 目录缺失。未取得原业务行或 observer 权威终态，本次查询至此停止。

脱敏记录见 [FOLLOWUP_SAME_OBSERVER_20261220T094139Z.json](FOLLOWUP_SAME_OBSERVER_20261220T094139Z.json)。两份完整新工具表示分别保留，并以 SHA-256/字节数绑定；旧表示和旧脱敏观察均保留。没有重建 observer、重发训练或执行 provision/submit/reconcile/release。observer 与原训练的当前状态继续为 unknown；最后可引用的原业务历史状态仍是此前的 `RECONCILIATION_REQUIRED`，不能将此次回读失败或其他任务成功改写成原训练的成功、失败、未运行或资源已释放。

## 第四次同身份限定回读

2026-12-20 **10:31:12.499 UTC**，仅对同一个 observer 各执行一次 status/read。两项分别于 **10:31:37.783 / 10:31:37.751 UTC** 返回 `INVALID_ARGUMENT` / `connection_closed`。完整原工具表示已独立保存，派生身份与错误类别见 [第四次回读](FOLLOWUP_SAME_OBSERVER_20261220T103112Z.json)。

仍未获得原业务行或权威终态。原训练的实际执行、checkpoint、费用与释放继续未知；本次没有启动 observer 或任何 provision、submit、reconcile、release。连接关闭不改变原业务历史状态，后续回读已停止。

## 主机恢复后的原业务行读取

2026-12-20 11:38 UTC，配置宿主 `rog` 的固定只读健康检查返回 authenticated/reachable。随后对原 `1a292899d7e-774e-bd35` 各作一次 status/read，均返回其绑定 job 目录的 `FileNotFoundError`。旧 observer 没有因此变成已成功或未执行；原历史不确定性继续保留。

基于可达性恢复和旧回读目录缺失，另建一个只读观察身份 `1a29340b1ae-774e-c354`，复用同一 5,507-byte 已审阅程序，仅查询同一个原业务行。新调用采用 `/usr/bin/python3 -c`，30 秒上限；它并未继承旧启动的 `-I -B` 或额外内存参数。最初非绝对可执行名在创建 job 前被明确拒绝，修正绝对路径时保留了同一观察操作 key。没有重放旧 observer、变更训练/provision key，或调用 allocate、submit、reconcile、release。

新观察于 **11:40:21.251786–11:40:21.275430 UTC** 实际完成，查询阶段约 **0.023660 秒**；进程 exit 0，两个流 complete/durable，stdout **4,915 bytes**、stderr 0。SQLite 以 `mode=ro`、`query_only=1` 运行，原业务 ID 与 provision ID 双重校验成功。该进程的成功仅指读取成功。

原行内容的 SHA-256 为 `b6d109244df5a515b4313e1e202ac5a642c710394df1d01979a3ed669c597f9e`，共 6,073 bytes；公开产物只保存程序的有界投影，不导出完整业务行。当前读取到的 controller 状态仍为 `RECONCILIATION_REQUIRED`，行更新时间保持 **2026-12-20 05:39:09.390622 UTC**。其中 allocate/bind 的确认、`submit_local=unknown`、`DISPATCH_LEDGER_INVALID` 和 submit lookup 都是这行已有的历史记录，不是 11:40 的新 provider API 观察。该行的 outcome 为空、outputs 未登记，也未得到可验证 checkpoint。

完整公开投影见 [原业务行观察](ORIGINAL_ROW_OBSERVATION_20261220T114021Z.json)，进程终态、公开/私有身份与解释范围见 [读取恢复记录](READONLY_RECOVERY_20261220T114021Z.json)。新观察的 provider API 调用和模型调用均为 0；原训练的实际更新、GPU 工作量、费用和释放仍未知。此次恢复了对 controller 原行的读取，不证明云端训练已完成或从未运行。
