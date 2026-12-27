# Q147 V75/V76 本地入口与失败原件闭合

日期标签：2026-12-20，America/New_York。两个版本已结束，原请求没有重投。私有完整包保留 805 个原文件、24,348,106 B，包括固定输入包、原始传输片、磁盘不足时保留的旧部分传输、所有源码版本、实际元数据、控制请求/意图/终态、日志、完整证据分包和失败原因。

## 已完成与未完成

固定输入来自同一原 SHA：3,286,876 B 的原始 ZIP，经 247 个成员逐字核验，包含 236 个科学输入及八份原源码、manifest 和 selection。数据选择仍为原有 99 个 support group、129 个成员状态、61 个世界；五个预定语义特征各接 Q1/Q2，共十列。没有增添新样本、Fresh6 或后验选择。

| 请求 | 实际结果 | 已进入的工作 | 未进入的工作 |
|---|---|---|---|
| V75 metadata | exit 0 | 实际解释器、文件映像、fenv、资源与子进程身份 | 科学输入、模型、特征 |
| V75 science | exit 2，完整收集 | 入口与原分包记录 | ZIP 名称 codec 的懒 import 被拒绝，尚未读取科学输入 |
| V76 metadata | exit 0 | 显式 cp437 预载与注册；85 个 runtime 文件、29,000,110 B 的真实身份 | 科学输入、模型、特征 |
| V76 science | exit 2，完整收集 | 236 输入、2,825,968 B 及 8 原源码逐字核验 | 既有证明状态字段映射错误导致未进入世界解码和特征算术 |

两次失败都不是十列 mean/L/U 的科学结果。迄今本分支没有得到“均值为零”或“某列破坏原 support 阻碍”的实测结论，也没有模型质量改进或部署资格。

## 已定位的具体缺陷

V75 的固定 ZIP 中 247 个文件名均未置 UTF8 flag。标准库 zipfile 在扫描目录时按 cp437 解码，encodings 在此前未注册时进行懒 import；原 audit 禁止新 import。V76 仅预载并登记该实际标准库 codec，没有放开动态导入或改变科学预算。V76 实际 `runtime_denials=[]`，并成功核对全部输入，证明已越过这一入口问题。

V76 binder 将聚合结果的 `report.status=EXACT_ORIGINAL_LINEAR_CONTRACT_OBSTRUCTION` 错用于比较独立文件的 `status`。后者实际为 `INDEPENDENT_ORIGINAL_BYTE_FARKAS_CHECK_COMPLETE`。对应的全部 147 adjoints 零、normalization=1、原 O 层正 gap 与排除声明均满足，聚合内嵌对象与独立文件完整相等。此错误属于状态字段接口，不是原数学证明失效。

后继 V77 应分别绑定聚合状态、独立完成状态和 primary 状态，同时保留全部原数学谓词；不能删除门禁、篡改旧失败或扩大预算。该后继需要独立源冻结与审阅，本文不声称其已运行。

## 完整性与成本

V75 保留一个完整逻辑记录，V76 保留两个完整逻辑记录。两者的八个分包均保留，包括空分包；decoder 对全部实际字节逐帧核验，没有丢弃失败前缀。两次 science 都未触及合作 CPU 上限，分别记录自身 CPU 0.15650568 和 0.169369378 秒；监督器、完整子进程 rusage 和元数据成本另外保存，不把入口计时冒充全部运行成本。

V76 child 的 PID 由 Popen、原意图、session/start-ticks 及只读收集文件绑定；科学 RESULT 没有自己的独立 PID 字段，故监督器的 `child_identity_bound=false` 原样保留，不宣称已完成跨 RESULT 进程身份核验。metadata 的独立实际 PID 交叉绑定则已经通过。

私有完整归档 `Q147_V75_V76_Closed_Inputs_Receipts_Private.zip`：8,896,271 B，SHA256 `2f97c359574c61993f04b0b8c1a30ab6b4d7c799aa16ee4ccdbdeaa9d341406c`。归档完成后所有成员已解出并逐尺寸/SHA 核验；原文件未删除。归档内的私有输入不应直接进入公开摘要。
