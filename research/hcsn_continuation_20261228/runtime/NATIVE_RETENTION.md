# 原生 renewal 返回留存：真实调用资格与保存字节复核

## 本轮结论

固定的 Q24 renewal ELF 在 Pocket4 CPU 上实际完成了原有完整资格任务，新增返回日志没有改变冻结轨迹字节。本轮保留了每一次原生调用的请求与返回、完整长序列、原始进程退出状态和全部标准输出。随后分别在远端和取回后的本地只读复算保存数据，两次均通过；复核过程没有重新调用原生算子、神经步骤或训练模型。

这是指定 ELF、profile、输入范围和宿主上的集成证据。原生运行的 14.511 秒包含 Python 驱动、全部参考检查及逐条持久写入，不能解释成纯算子吞吐量或与另一后端的速度比较。

## 实际执行与工作量

| 项目 | 实际记录 |
| --- | ---: |
| 原始资格进程 | `1a2bea1ba7a-49c7-d3cf`，succeeded，exit 0 |
| 驱动内完整资格墙钟时间 | 14.510979868995491 s |
| 长序列 | 12 × 512 = 6,144 状态步 |
| 服务链路序列 | 4 × 32 = 128 状态步 |
| Torch 衔接序列 | 2 × 77 = 154 状态步 |
| 合计状态对 | 6,426 |
| 实际原生标量返回 | 12,852 |
| 请求、返回、头与终止日志记录 | 25,706 |
| 完整返回日志 | 5,966,326 bytes |
| FFI 前拒绝的非法输入 | 12 |
| 远端保存字节复核进程 | `1a2bea29b72-49c7-d3fb`，succeeded，exit 0 |

原资格的最大边界误差为 `1.3383468335792514e-6`，ready 误差为 `1.274517831273414e-6`；原 RK4 与仿射参考差为 `2.6225910332300373e-11`。这些数值沿用原资格定义及其输入范围，完整字段位于 [QUALIFICATION_PUBLIC.json](native_retention/QUALIFICATION_PUBLIC.json)。

## 留存与复核契约

预先冻结的 [NATIVE_RETENTION_PROTOCOL.md](../../../tools/hcsn/runtime_continuation_20261228/NATIVE_RETENTION_PROTOCOL.md) 规定原资格只执行一次，任何失败都保留。新驱动将原算子与九项原始依赖、三项本轮协议/工具绑定，执行前后核对 12 项来源，并要求 Python 优化级别为零。

保存字节复核检查规范 JSON、SHA 链、连续记录编号、调用与返回配对、终止确认、整数公式、同一步的旧状态一致性，以及后一步确实读取上一步保存的实际返回值。它还核对 12 条长序列、4 条服务序列、2 条 Torch 序列的完整长度和每一项轨迹值，而不是只检查最后状态或误差摘要。复核结果分别保存于 [SAVED_BYTE_VERIFICATION.json](native_retention/SAVED_BYTE_VERIFICATION.json) 和 [LOCAL_SAVED_BYTE_VERIFICATION.json](native_retention/LOCAL_SAVED_BYTE_VERIFICATION.json)。

完整公开原件包 [NATIVE_PUBLIC_EVIDENCE.zip](native_retention/NATIVE_PUBLIC_EVIDENCE.zip) 含完整日志、完整轨迹、来源清单、运行控制、资格公开投影、投影说明及归档清单。取回采用 26 个版本锁定的二进制块；每块 SHA、整包 SHA、ZIP CRC 以及七个证据成员的 SHA 均通过。详细传输记录见 [TRANSFER_VERIFICATION.json](native_retention/TRANSFER_VERIFICATION.json)。

原资格 JSON 中仅两个私有目录字段 `artifact_directory`、`output_directory` 替换为公开占位符。原始文件 SHA 和两个替换位置都保留在 [QUALIFICATION_PROJECTION.json](native_retention/QUALIFICATION_PROJECTION.json)，公开投影的字节 SHA 不冒充原始 SHA。其他数值和字段保持原样；原始私有 JSON 另行保存，没有放入公开仓库。

## 关键身份

| 对象 | SHA256 |
| --- | --- |
| 固定 native_renewal.py | `48a55c78400ecb5a5d83e7310f5a9e78585f5355e11c79baec588560320e5bbf` |
| 原生 ELF | `2f2ee4cbc8bb4f4cd9b1c4589057ca07f61b5c16e79a02ab7efc84ddd642e028` |
| Profile | `a086dc550d29ad61c09636cffe908c67ebe57f82336c3513ca7f022b5d39f14b` |
| 完整返回日志 | `d3af301134eb55c9c4424b23bc1212cefc0522648c7c0b27ebe87cc774103c5d` |
| 完整轨迹（725,001 bytes） | `26327a1e89b56620bd27d52ee9f509b1caf18902cf7165421238b74c86c5bc5b` |
| 原始资格 JSON | `69b9f474f9448ddb7df1543e8e7014f5b32aababe14604e2c1212255ea3cfdc2` |
| 完整公开 ZIP（1,677,486 bytes） | `8d6b52e5e98c31cf509ec82444fe026e745a0c231b4d27da6fca65fd1c6cd454` |

完整轨迹 SHA 与既有冻结轨迹完全一致。代码来源以 [RUN_CONTROL.json](native_retention/RUN_CONTROL.json) 和 ZIP 内 `SOURCE_MANIFEST.json` 为准；进程权威终态另见 [OUTER_PROCESS_PUBLIC.json](native_retention/OUTER_PROCESS_PUBLIC.json)。

## 能力范围

本结果闭合的是所选整数定点 renewal 核的真实返回留存与全序列接入核验。它没有测量 HIA 浮点算术 emitter、通用矩阵图编译、完整模型原生训练或跨后端性能。历史 HIA 的真实 F64 字节事务与当前所选 profile 的整数算术能力应分别记录；精确传递 F64 payload 本身不等于执行 F64 算术。
