# 固定终态 job 的本地 typed receipt 投影

状态：SOURCE ONLY；本包未 import、AST、运行 H、查询 SQL 或调用 provider。Root 审阅后唯一派发 REQUEST.json。本源以已实际成功的 query_selection.v2.py 为父，只将查询面收窄为固定 job 的 typed receipt 与同 endpoint 未决行；20 release pins 和原 read_only_ledger 均不变。

## 固定范围与原身份

父源：/home/qian-qi/.cache/ndu-colab-existing-selection-local-observation-282018167c22-v1/source_v1/query_selection.v2.py，10872 B，SHA256 38a099faf47f19cc7ed4bf057ab5e3f29e097c696076e98083ff1f6330653efc；Git f4939b15c2ad5a929294782e85d1da7f209085f6。父 v1 的 regular_size_cap 失败保留；父 v2 实际 H 1a2a8d0b8c0-d253-1e0c5 成功原件在 Git 65f168f403319acffa2b91478c7b2dbaa6171354。

只读取 qiqian 固定 jobs.sqlite3、当前新 key 与已知同 endpoint 的 OTHER 非 secret 业务 record；不读取 credentials、session/token envelope、任务 payload/profile_json/code/private_input_json、事件正文或其他账号。当前 key 为 ndu-omni-protected-reference-282018167c22-v1，初始 record SHA 固定 a8cbaaff697e7b1f9ca304eab599e2d4e965edcd10a11ea1a0cfc8f10bf5914b。

唯一完整 receipt 取自 job 4863f1ae-187c-401d-a8b1-8346a9dc848e。原 five identity 是 job_id、payload_sha256、endpoint、kernel_id、session_id。原 adapter 在成功 reconciliation 时把 canonical(receipt) 存入 receipt_json；这里 SHA/length 覆盖这个原 SQLite 列的完整 UTF-8 字节，不声称恢复未保留的 provider HTTP status.json 排版。

## typed 投影与失败含义

同一 BEGIN 事务内先取 receipt 的 JSON validity、BLOB length 与最多65536 B完整值，再用 json_type + json_extract 检查下列项。错误对象/数组或任意字符串不回显；五身份只输出类型、两边 SHA 与 equality。

| 项 | 精确要求 |
| --- | --- |
| 原 job 行 | state=succeeded；submit_attempts 是整数1；固定 job 唯一 |
| receipt.state | JSON text 且 succeeded |
| receipt.exit_code | JSON integer 且 Python int，值0；false、0.0、字符串0均不通过 |
| receipt.cloud_execution_stopped | JSON true，提取值1 |
| receipt.cloud_process_group_alive | JSON false，提取值0 |
| 五身份 | JSON text，逐字与原 job 列一致；原值有界 |
| 关联 | endpoint 同当前 selection，kernel/profile 同已知 OTHER；runner SHA 同固定已审 release |
| 未决作业 | 同 endpoint 的 queued/dispatched/running/cancel_requested/unknown 全集合，最多512行 |

H0只表示本地观察完整结束。original_job_stop_proof_complete 是上述 stop/identity 检查合取；local_reuse_prerequisites_observed 再要求同 endpoint 未决集合为空。任一 false 均原样保留，不能翻成 idle/adoption/science success。OTHER record 的首末相等单独输出，Root 准入还须要求该字段 true。

原 release 20件、当前 record 均完整首末回读；OTHER 两次完整读取并比较。当前 record 非 runtime_ready 或已绑定、字节改变、错误来源 SHA、重复/缺失 job、receipt 超限/非 JSON、私有 DB/sidecar 身份不符均使本地观察非0。无自动 retry、补建 DB 或 fallback。

## 预声明资源与输出

REQUEST 固定30 s /256 MiB/CPU100/nice19；脚本20 s cooperative deadline，输出 flush 后再次检查。普通文件完整 read 上限逐文件预先检查；源码19件每件131072 B、固定原 colab_private_owned_encoder.py 为149178 B，首末各一遍；pins≤16384 B，业务 record每次≤16384 B，共4次。最多45次完成普通整读；实际 returned bytes（含失败已返回部分/EOF probe）逐次登记。解释器和 import 机制自身读取不冒称计入 regular_bytes_returned。

SQLite现存 main/WAL/journal各≤64 MiB，SHM≤4 MiB；连接 cache≤1 MiB、mmap=0、每1000 VM指令 progress callback、最多5000次 callback并核20 s。这里只限定现存大小/VM回调/进程资源，不宣称逐 SQLite page IO 已计量或数据库全字节快照 SHA。receipt完整列≤64 KiB；active投影≤512行；stdout≤256 KiB。没有新的磁盘结果写入器，Root保留实际 H 原输出与终态。

沿原 mode=ro/query_only/BEGIN 与私有父目录/DB/WAL/SHM/journal门，不调用 Ledger constructor。SQLite 只读连接仍可能参与 WAL读锁及共享内存行为，不能称绝对零 filesystem effect；不用 immutable=1 忽略 WAL。原 primary 与 close_error 分开，close 失败仅在无主错时成为主错。若H被外部超时，保留实际失败与不完整输出。

该观察不查询或控制 ba1f、5e、任何旧 UNKNOWN route，也不证明全 runtime idle。后继只按另一份明确的共享 runtime 合同，由 Root 决定是否进入正常 bind。
