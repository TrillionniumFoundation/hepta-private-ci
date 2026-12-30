# 有限状态 jump NDU：108 例公共运输协议 V1

本文件仅冻结运输。原科学十二文件、108 个固定记录、数值阈值与源码身份不变；最终科学执行仍需 ROOT 审阅实际 RUN 与正式准入。本包没有私有输入、Torch、模型、native ELF、训练或新的样本。

## 入口、监督与失败

公共 source.py 只解出四份已绑定字节并启动全新的 OS driver。所有 affinity、AS、FSIZE 和 subreaper 设置都发生在该独立进程，不修改 notebook kernel。driver 在 source identity 门后，以 -I -S -B 启动原 qualify_jump.py，传入冻结科学目录和全新输出目录。

复用原 8ab67a16… baseline_setup_supervisor_v1.py 全部字节，向其传入 120 秒科学树时限。它以 Linux subreaper 收养和清理全部后代，以内核 ECHILD 作为树已停止的依据。没有 ECHILD 时禁止读取科学结果、计算其摘要或归档；控制错误回执仍可写入。正常或失败都不重跑科学。已有原件和部分归档不覆盖、不删除。

科学保持内部 110 秒、全树 120 秒、单 CPU affinity、逐进程 AS 256 MiB、科学 FSIZE 4 MiB；原 evidence 另有单逻辑文件 3 MiB、总 24 MiB 门。driver 从 run 入口计 180 秒，清理监督器单次最多 5 秒；平台 task 请求 300 秒，位于已安装公共 profile 600 秒上限内。driver 的 32 MiB FSIZE 只供生成合法归档，科学入口会独立降低到原 4 MiB。AS 不是整树内存限制，本轮不声称已验证 aggregate memory cap。

## 已安装的普通公共合同

使用 public-ml-600s-work1g-art32m-v1 的正常 Colab 路径，不使用 private-owned 合同，不改 profile 或 provider 源码。已读 resource_profiles.py 与实际 remote_runner.py 的完整身份列于 PROFILE_COMPATIBILITY_V1.json。后者所在 release 名称含 private-owned，但本轮执行的是它的普通公共分支。

原 profile 的 max_artifact_bytes=33554432 是每个返回文件的上限；普通分支逐文件检查，不能当作整个返回集合 32 MiB。平台 stdout 和 stderr 每件上限 8 MiB。原工作文件上限 1 GiB 不被提高；本 driver 自行使用更小的 32 MiB 工作文件限制。输入 source.py 和 PACKET.json 均在构包时限制为 256 KiB。最终 collect 的 64 MiB 是调用方明确总收取预算，不修改逐文件 profile 门。

## 三种容量与实际核对

| 范围 | 原件和计入项 | 冻结上限 |
| --- | --- | --- |
| worker 的 finite_jump_work 全文件树 | 科学原件、运输源/控制回执/两日志/packet、两个 ZIP、manifest，均保留双份 | 80 MiB |
| 返回用户 artifacts | finite_jump_results.zip、finite_jump_transport.zip、delivery_manifest.json | 合计 40 MiB；每个 ZIP 32 MiB，manifest 1 MiB |
| 最终 collect 集合 | 上述三个文件，加平台 stdout/stderr 两个保留文件 | collect 总预算 64 MiB；平台两日志分别最多 8 MiB |

worker 上限不是平台全机或 notebook 的磁盘上限；它不含平台维护在工作目录外的 bootstrap、原 source.py 和平台日志。工作树内每件 regular file 必须属于明确原件或两个归档集合，最终 manifest 加入后再次统计整棵树。返回用户 artifacts 的 40 MiB 名称不代表 worker 原件加归档总量。

科学原件最多 24 MiB；运输原件最多 10 MiB（其中科学 stdout/stderr 各最多 4 MiB）。两个归档使用 ZIP_STORED，不依赖压缩率。每卷最多 512 成员、ASCII 成员名最多 512 字节，普通 ZIP 结构上界每卷 512 × (76 + 2 × 512) + 22 = 563222 字节。故两卷加 1 MiB manifest 的静态上界小于 36.1 MiB，落在 40 MiB 用户返回门内；worker 原始 34 MiB 加返回最多 40 MiB，小于 80 MiB。实际按字节检查；越界保留原件并报告失败，绝不删内容或拆成多次科学任务。

manifest 自身以长度固定点计入返回总量和 worker 总量，避免自身 hash 递归。平台两日志实际字节只能在正式 collect 后确认；collector 必须独立逐件核三个用户文件和两个平台文件，计完整总量、原件 SHA、ZIP CRC 与成员 SHA。不能仅凭预计上界声称已完成实际交付。

## 科学与运输验收

科学通过要求唯一子进程 exit 0、监督通过、原 QUALIFICATION/RUN_RECEIPT/terminal 三者通过、qualification pin 完全相同、108 计数和 3725/2553/1172/24584/24576 固定工作量、源前后一致、原科学 ARTIFACT_MANIFEST 每件和总量精确一致，并读回单 affinity、AS 256 MiB、FSIZE 4 MiB。未知 roundoff_bound 继续为 null，不改成数值误差定理。

归档必须在 ECHILD 后完成；两个 ZIP 均做成员集合、CRC/SHA/字节和原件前后复核。RUN_RECEIPT 在归档前封存科学结果，其 artifact_collection_complete=false 不冒充最终交付。最终 delivery_manifest 和 driver stdout 记录实际归档结论；平台正式终态和 collect 再独立闭合外层。失败、超时、缺终态、源漂移或容量失败不被 outer 成功覆盖。

## 唯一正式路线

拟使用 qiqian / Colab / cpu，普通 plan → execute → collect；readiness 在本文件冻结时尚未查询，不把未知标为可用或拒绝。只声明上述三个用户 artifacts，不重复声明平台保留文件。唯一 request 与精确 argv 在最终 route freeze 中绑定；未知状态仅观察原请求，任何科学失败不自动重试。历史 metric UNKNOWN / submit1 保持独立且不操作。
