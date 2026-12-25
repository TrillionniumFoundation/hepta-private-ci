# Theta 官方 LAPE 索引完整读取：四个固定键均缺席

## 结果

独立 v2 公开元数据事件已完整成功。官方 `weightspacelabs/theta-200M` revision `f7e7f518f777035b8cb0dedf835603145c3caedf` 的 `preprocessing/lape_index.json` 共 **117,610,114 B**；本次观察到 EOF，完整 SHA-256 与事前固定值一致，并完成 **1,589,944 行** JSON string-array 解析。四个预定精确键均为零次出现。[原 RESULT](output/RESULT.json) · [原 stdout](execution/stdout.log)

| 现有键 | 按官方接口构成的精确字符串 | 出现次数 | present | 官方最后行 |
|---|---|---:|---|---|
| w1 | `name: w1, shape: (48, 85)` | 0 | false | null |
| b1 | `name: b1, shape: (48,)` | 0 | false | null |
| w2 | `name: w2, shape: (4, 48)` | 0 | false | null |
| b2 | `name: b2, shape: (4,)` | 0 | false | null |

`null` 表示没有匹配行，不是行号 0。完整扫描保留官方重复字符串最后一行生效的语义，没有增加别名、重命名或形状变换。

这确定了一个具体输入缺口：保持这四个名称和形状、仅依靠该固定官方索引，不能取得所需的四项 LAPE 映射。已钉官方源码的 `LAPEStore.lookup` 只返回索引中存在的项；未提供相应显式向量且缓存也没有该项时，`LAPEResolver.resolve` 对 missing 项抛出 `ValueError`。本次没有调用这些 Torch 路径；该接口判断来自已保存的源码身份。[输入与官方源绑定](control/INPUT_BINDING.json)

**本结论仅限该 revision 的索引 membership。** 没有下载 LAPE 向量、权重或 target payload，没有生成 embedding，也没有模型、训练、神经兼容性或生产准入检验。不能将四键缺席写成 Theta 表征质量或功能无效，也没有检验其他键、其他 revision 或显式向量路径。

## 原执行与完整性

唯一事件为 `wsp0b80-theta-lape-index-membership-v2`，原 H **`1a29f3a297c-d253-c567`**，durable succeeded、exit 0；完整 stdout **776 B**、stderr **0 B**，两流均同步、未截断，首次有效准入 `reused=false`。[原请求](control/H_REQUEST_FROZEN.json) · [原启动](execution/H_START_ORIGINAL.json) · [原终态](execution/H_STATUS_ORIGINAL.json) · [原完整日志](execution/H_LOGS_ORIGINAL.json)

- 索引完整 SHA-256：`b654ac413a57ae8324119bc1677ed066efb83c6dc8bc9f43325d25a91784d535`。
- RESULT：3,062 B，`e233fc2585bdff643e1e99d19e0df280b6815a6299a4434784abd049a5c8638b`。
- OUTPUT_MANIFEST：883 B，`323870a6690dadb55507d4db308aa90576081536ff43e20b8da80d8305afe31e`。
- 冻结协议：3,388 B，`8a1347e162d60780db466c5ef7689d7de03e05a603cda5a6b1ca32ef572b93c3`。

六个原输出共 **26,709 B**，已在工作区离线前完整取回并逐件核对原字、长度、SHA 和原 manifest；stdout 中的 result/manifest 引用也逐项相等。实际运行源、协议及输入与冻结原字一致。[完整原件映射](PUBLIC_ARTIFACT_MAP.json) · [原本地字节核验回执](execution/PRIOR_LOCAL_READBACK_EXEC_ORIGINAL.json) · [云端恢复接线记录](execution/CLOUD_RECOVERY_READBACK.json)

## 资源与保留的失败

| 指标 | 保存的实际值 |
|---|---:|
| CPU，全部输出 fsync 后快照 | 1.609944367 s |
| Python main wall，全部输出 fsync 后快照 | 95.68208301905543 s |
| Max RSS | 25,952 KiB |
| 读取调用 / 非空块 | 1,796 / 1,795 |
| 初始 GET / 重定向 GET | 1 / 1 |
| 应用自动重试 | 0 |

时间快照先于终末 stdout 序列化/flush；成功另须 postflush CPU/wall 门及原 H durable 0。网络计数只含索引正文，不含 DNS、TLS、HTTP 头和传输开销。完整正文没有落盘，只保留六件小输出。

首次 v1 原 H `1a29f1a9297-d253-c2c8` 仍是 durable failed、exit 1：90 秒时仅读到 61,997,056 B，无 EOF，不能作缺席声明。该失败已固定发布于 [0a9d908303766a80680d81d434873d182f639bbd](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0a9d908303766a80680d81d434873d182f639bbd)，本次没有改写或重放它。

v2 相对旧源仅改 EVENT/root 身份以及 wall 声明、alarm、postflush 三处 90→300 秒；H timeout 为 310 秒。CPU 12/13 秒、AS 128 MiB、H 192 MiB/25%/nice19、单核、32 KiB 单文件/128 KiB 总输出及解析、重定向、socket 帽均不变。四行逆替换由 ROOT 和 HIA 静审确认完整恢复旧源；2,591 B 输入原字不变。[完整运行源](source/inspect_index.py) · [四行差异](SOURCE_DELTA.json) · [冻结协议](control/PROTOCOL_FROZEN.json)

本地 freeze 准备曾遇 ENOSPC，仅留下 0 B 协议，H 尚未派发；失败和空文件保留，移走本任务已有远端固定身份的可恢复重复缓存后继续同一已批准冻结。另有工具调用在 dispatch 前取消，均不算索引执行；随后原 H 首次有效准入的身份已保存。没有自动再开 v2 请求。

## 离线交付说明

执行与六原件完整核验后，工作区转为 offline。此 README 是基于已保存原对象新写的公开恢复稿，源/协议/输入及三个结果原件直接取自仍在函数内存中的完整 H 文件响应；原 H 请求和响应按保存对象序列化。没有为恢复交付重新读取 117 MB 索引或运行目标。

`PUBLIC_ARTIFACT_MAP.json` 将六个远端原件映射到本目录同字节文件，避免重复发布相同源/协议/输入。原输出仍在 `/home/qian-qi/wsp0b80-theta-lape-index-membership-v2`。ROOT 的独立原 H 回读由其总交付目录另存，本目录保留其明确确认。[ROOT 确认](ROOT_INDEPENDENT_READBACK_CONFIRMATION.json)

原本地准备稿、最小 diff 和 ENOSPC 原记录保留在 `theta_lape_metadata_continuation_v2/`，没有冒称离线后已再次读取或发布这些额外本地文件。此次没有新增 Library 上传。到此封口，不据结果追加向量、模型或新的查询事件。
