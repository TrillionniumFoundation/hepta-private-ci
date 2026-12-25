# 联合 worker v6 冻结交付

本包把原真实 worker-host 17 项与 audio 23 项接在同一编译产物上，共 10 条现有 Owner 命令；没有新增模型、AD、网络下载或另一套 Owner。
执行者为 Root。作者只读固定来源、做确定性 JS 字节/JSON/差分核对并创建不可变 Git blobs；没有 H、宿主、AST、Cargo 或 ref 写入。

## 固定入口

新根：/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6。
MATERIALIZATION_MAP.json 包含 56 件目标文件及精确 blob/长度/SHA，全部 create-only。SOURCE_FREEZE 的运行时 payload 为 55 件、外部固定身份 44 件。
Root 填 BUILD_AUTH.template.json 的唯一未绑定字段 source_freeze_sha256，另存 transport_v1/BUILD_AUTH.json，并把整 AUTH SHA 放进 REQUESTS.json 的 argv 占位。
模板里的 cadence H/RESULT/MF 已是实际固定值：Root normal publication facd942d3752a30064a06e92338bd2020e3f7e39。v6 准入/收尾重新消费完整 35 原件。
Root 仍需对全部发布路径、实际物化和请求做最终 normal-ref 验证；不可变 blob 不表示普通分支已发表。

## 改动与范围

11 件原 payload 显式修订，34 件 v5 payload 原字节复用；新增 10 件 audio payload。8 Python 与 3 元数据相对 v5 共 49 hunks、578 加 / 133 删，逐字正反重构。
新 owned_command 与已实际 6/6 的 cadence 候选同一全字节；原 wait/kill/ECHILD/EOF 段保持。共享 meter 按完整扫描完成时间间隔 10 秒，本命令峰值与历史最后样本分列。
七根总量 20 GiB、新根 12 GiB、构建前空闲 12 GiB；原 v1–v5 和原 assets 全部保留。H1800 / 工作1680 / 最后1760，两个 Cargo 共1500；RAM4GiB / CPU200。
这是一份明确有界新合同，不是完成时间/占用已被证明的上界。现有 IO、metadata、目录/项数和输出门都可真实拒绝。
v5 失败与六项实际完成保留，worker compile 失败且历史 process_group_absent=false；新的两个只读 proc 观察不把未知 cwd 当不存在、不证明无写者。
音频七件 overlay 的旧 lib 与六缺省路径来自已完整核 SHA 的 6,025,693 B 原构建 RESULT 投影 72d782a18efcfac0659b927e4a537a95870f0fb4；最终树 10,460 件 / 110,331,776 B。
audio 两命令完整新增 10 件 Owner 文件。上游 TEST_PLAN 的 6 件仅指 receipts/streams；两 argv 与两 stdin 同样保留。
原17精确名称、memory六内层边界及新23名称见 FIXED_CASE_PLAN；不重跑已闭 proc6/finish5/copy3/receipt8/cadence6。

## 复核与发布

作者完整末读了当前 56 runtime blobs（1,772,016 B），并核 SOURCE_FREEZE、目标 map、100 首末身份和 57 次 bootstrap/1,779,739 B 一致。
cadence 实际只独立读了 RESULT/MF 两件并核整 SHA、35 成员表及6案例/5 starts/3 returns；全流原件核收是 Root 与未来 v6 的范围。
NORMAL_REF_REUSE 保留34件已有普通分支路径/历史全文证据。新 audio 与 v6 源普通分支身份没有假填；PUBLICATION_PLAN 把待新建文件分成每组小于500实际行。
所有失败与部分费用、十条 command 原回执及二进制末端 SHA 都必须保留。完整40项、Cargo与物理后端结论均未预填；有限合成 driver/mailbox资格不等于全模态训练或 decoder 完成。
