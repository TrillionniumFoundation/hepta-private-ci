# 接受文本 owner：一次 static8 与完整 dynamic8

## 固定目的

从已发布实际成功 single-j 的完整 capture 恢复 owner
`d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3`。
来源 result commit `e7106124bdf9aa75a50d07619d4819e454976270`，原科学 source commit `184531b5a00f9a0ccb4a7728b02d5ebf8ecac618`。

本片只比较同一 owner 的一次真实 static8 与一次完整 depth2 dynamic8。17 块825327参数、原 encoder/body/driver/actor、原创新 kernel 全部固定。没有初始化、更新、VJP、提案、QP、单位置搜索、eval 或旧资格重跑；原 C 的 B 仍独立，不替换为新 static。

## 调用与真实图

`npe_study.run` 调原 `core.forward(...,static=True/False)`，随后 `core.emit_all`、`terminal.score_tree` 与 `objective.evaluate_actual`。动态直接完整生成21节点，不使用静态专属生成器冒充 dynamic，也不从旧 Tree 缓存取值。这里明确是离线反事实全树，不是之前 online-prefix 接口。

同一 N=8 输入先完成两批全部硬输出，再打开32个原 train targets。原已知 C/B 的质量作为恢复材料可在此前读入；所选 candidate 的旧质量语义延至新两批生成完成后读取。没有将后验目标或 private history 送给 actor/K。

完整 C0 隐式递归使用原 frozen adapter；80 个 scalar forward 的请求、状态、features、概率、fees、返回均保全。外部 CE 按原完整物理路径概率与硬四模态质量计算。二者都不是新 real/IEEE 区间证明。

## 原件准入

`ACCEPTED_TEXT_BINDING.json` 是从已发布原记录逐值构成的新冻结 binding，**不冒称旧 root 文件的原序列化**。它绑定原普通 operator 终态及字节日志、原 source/executor/science manifests、完整 frame、外层 receipt/archive、所选 owner17块与原C来源。
代码逐原文件 SHA 复核，完整实际成功必须成立。此前完整 ZIP CRC/SHA 的 root 事实是明确继承的前置条件；本代码没有把 source-only 文档当实际成功。

原 owner capture 名精确为 `snapshot_001114_selected_complete_owner_after_cohort_gate`。候选 emissions/scores 使用原固定全 frame SHA 下的唯一 fullmatch 名称，不以宽 suffix 匹配派生 readback。data-only 解码不 pickle、不动态导入任意类；只通过原 owner 工厂恢复原字，核全部 seals/NPY identity。不构造旧 Tree。

## 结果解释

输出包括两种完整 metrics、21终端路径/每8行四模态质量和 payload hashes、历史 B、原已接受 static 与新 static/dynamic 的 F64 words、逐有理数差、全部实际计数。原 static 硬 bytes/精确质量/fee 要求相等；CE/NDU 原 F64 words 的精确相等单列，数值复现门事前固定1e−12，不事后放宽。

动态胜过 static、满足历史B、NDU改善分别单列为**观测结果**；不是执行成功的条件，不自动选择或部署 dynamic。曝光过的 train8 只供此比较，不叫样本外验证或全模型最优。

## 源闭包与运行

39 个继承文件逐字等于成功 single-j 的 source；所有数学/物理/媒体/计数/记录器保持原字。新模块仅绑定/恢复已选 owner、固定两批装配、对照、结果和独立成功门。详见 PROTOCOL 和 CAPACITY_AND_COUNTS。

唯一正式入口为 execution/supervise.py，参数与固定 OPERATOR_REQUEST_TEMPLATE/PLAN 一致。实际 Git commit、完整 publication receipt 由 root 发布后填入；调用前仅 source/AST。子程序用 -I -B；外层 -I -S -B，完整快照前置，迟到 launch 拒绝，单 job 单 output，无自动重试。

每次返回先完整保全；结果、PROCESS、manifest、归档均须通过。外层还检查全部 child ZIP 成员 CRC/SHA 和完整现场文件集合、实际 limits、源/环境连续性、3188 个实际调用与独立 retention acknowledgement。最后正常 operator 的 exit0/complete/durable/原 stdout+stderr 仍需 root 直接核验。任何失败均保留第一前缀，不改过去成功或当前源。
