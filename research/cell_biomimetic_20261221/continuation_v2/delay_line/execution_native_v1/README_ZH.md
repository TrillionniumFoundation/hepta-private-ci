# Ring delay V1：固定 B3 实际资格结果

本轮 **PASS**：真实固定 B3 编译成功，真实共享库完成一次固定的 **2,185 次 f0 调用**，与独立整数规格逐帧一致；**98 次拒绝均保持完整 output 不变**。source、workspace 和两侧 guard 检查全部通过。这是 MEM 内有界 delay 算子的功能资格，未重跑 native、未训练、未改变冻结源，未把本结果等同于持久 owner、完整任务质量、adoption 或 RSI。

## 实际执行身份

| 项目 | 实际值 |
|---|---|
| runtime host | rog，按父任务记录的云端不可用状态使用 CPU fallback |
| durable job | 1a2995d45f4-d253-458f |
| job 终态 | succeeded，exit_code=0，output_complete=true |
| 远端独立目录 | /home/qian-qi/hepta-cell-8250-delay-v1 |
| wrapper / build / qualification PID | 2788303 / 2788307 / 2788310 |
| 两个子进程退出码 | build=0，qualification=0 |
| 冻结源 | 原 13 文件，构建前后、归档与 publication 逐字节一致 |
| compiler source export | 原 254 个文件均保留，全部 SHA 核对 |
| ELF library | libcell_ring_delay_q24.so，33,576 字节 |

冻结清单 SHA256：

    a2fb307df4e0164ac185d6486c09197b0d294e64027aad39ef08cd04ce012416

实际 library SHA256：

    aaaf045d53b30fdf1d6f47f9b18aa25899395b5f9c00d6f41d7997b8b57121d0

实际 object SHA256：

    b8a11d008a4b03e0cb0eae4adcf67cdeb1fb35351d086e8b21901c52eee853bd

恢复回执路径从已完成 MEM 的实际 BUILD_INPUT.json 读取，并绑定该文件的完整 SHA。实际恢复回执为 /home/qian-qi/hepta-seven-cell-4f93-ordinary26/compiler_bootstrap_round3/RECOVERY_BUILD_RESULT.json；没有猜测或替换回执。原 B3、恢复回执、前驱 BUILD_INPUT 和全部 254 份 compiler source 都在归档中。

## 观测与覆盖

97 个预声明边界中，27 个成功、70 个拒绝。四条长轨迹各 257 次 PUSH、257 次 READ、1 次 RESET 和 7 次重复序号拒绝，共 2,088 次调用。因此总数 97+2,088=2,185，拒绝数 70+28=98。

| 容量 | PUSH | READ | RESET | 有历史 READ | 历史不足 READ | 重复序号拒绝 |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 257 | 257 | 1 | 257 | 0 | 7 |
| 2 | 257 | 257 | 1 | 257 | 0 | 7 |
| 5 | 257 | 257 | 1 | 249 | 8 | 7 |
| 64 | 257 | 257 | 1 | 209 | 48 | 7 |

每条最终 checkpoint 的 generation=7、epoch=2、revision=sequence=515。容量 5 前 128 个输入不重置；固定 lag 4，前 4 次 read_valid=0，后 124 次逐项精确匹配。中途 RESET 后又有 4 次历史不足，不能当作观测到数值零。

时序明确：完成第 n 次 PUSH 后，lag=0 对应 u[n−1]，lag=4 对应 u[n−5]。本轮仅使用冻结的整数资格轨迹，没有冒充原 fair-budget 的保存数据。

| 实际记录范围 | 纳秒 |
|---|---:|
| build.py 内部 wall | 125,803,522 |
| 包含启动的 build 子进程 | 167,997,992 |
| verify_native.py 内部 wall，含 oracle、buffer、日志 | 111,930,644 |
| 包含启动的 qualification 子进程 | 158,509,589 |
| 2,185 次真实 f0 调用计时总和 | 4,314,516 |

这些时间描述本次资格，不是其他模型的性能比较。完整状态校验与复制仍为 O(C)，每个输入后的 PUSH+READ 需要两次 f0 调用；后续成本比较必须完整计入。

## 完整证据与分片

原 EVIDENCE.tar.xz 为 986,440 字节，312 个普通文件成员：311 个 payload 和一个 ARTIFACT_MANIFEST.json。包括原 13 文件和 as-built source snapshot、原 B3、254 份 compiler source、恢复与编译回执、链接 argv、真实 object/library、两个子进程 stdout/stderr/argv/PID/退出码、4,370 条原始 before/after 帧记录和四份最终 checkpoint。

整个归档 SHA256：

    9c59a43078ece3c8460050ad2029735fdceb9f2361befaeabae2fa095e7d6790

原 gzip trace SHA256：

    1e671b399bb65260e74aea19a3ed274cc8f7a9bbc364c9f589b715e8e3500f73

为保持单 blob 小于 500 KiB，提交以下三片。按表中顺序连接即为完整原归档：

| 文件 | 字节数 | SHA256 |
|---|---:|---|
| EVIDENCE.tar.xz.part000 | 491,520 | a44691d91a604dd9c15ee2055a34498b14f838635ea4f81e1ede38538812135d |
| EVIDENCE.tar.xz.part001 | 491,520 | 0200ae6271bfaf21ec6e358ece9e9b85ff959c7c84b32e446d9a5f52642f400a |
| EVIDENCE.tar.xz.part002 | 3,400 | 2e1d43739c994b3980fc297a4a0a8e94eb03168bef26e836e63e873e0676b7fb |

全部 17 个远端读取块曾通过 version 绑定和 chunk SHA 校验，并已在本地 /tmp 完成全部成员和 4,370 条 trace 的读取复核。后因共享 executor offline，publication 使用原 ROG 归档再次进行完整只读身份与记录核对；ARCHIVE_VALIDATION.json 明确 validation_location=rog、new_native_calls=0，绑定原 native job，而不是把新核对当作再次执行 native。

本轮已验证三片、完整归档、312 个成员、源冻结、原 B3 和 254 份 compiler source、库/object、全部原始调用记录及最终 checkpoint。PREPARE_PUBLICATION.py 保存该读取核对及 publication 准备逻辑，不导入或执行 native library。它是一次性发布准备器；重新检查可阅读其验证部分，不能用同一已有目标目录冒充新执行。

## 本地运输故障的保留

远端所有科学执行和完整归档成功后，本地 /workspace 曾耗尽空间；part000 完整，part001 只创建了 0 字节文件。原 0 字节文件已改名为 EVIDENCE.tar.xz.part001.incomplete_enospc。随后父任务释放约 69 MB，但共享 executor 独立转为 offline，最后的本地恢复复制未能执行；不推断断线原因。

LOCAL_TRANSPORT_INCIDENT.json 记录以上已观察事实。publication 中同名 0 字节标记根据已观察空文件重建并明确标注，其作用只是在版本历史保留失败事实。它不是结果分片，也不参与归档连接、SHA 或科学判断。正确 part001/part002 直接来自已经验证的原 ROG 归档，没有重新运行测试或替换冻结源。

后续才对原 fair-budget 的 8 seed×4 family、每条 128 个输入做另行冻结的复用资格。不同 family 共享同一 seed 的原 codes；不能把这些前缀称作 32 个独立 seed。本次 PASS 不提前声称后续原数据实验、持久 owner 或完整任务改善完成。
