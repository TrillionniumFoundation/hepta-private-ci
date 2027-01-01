# 固定 C v4 资源延续的独立静态审查

结论：已读冻结协议、resource map、新 metadata 模块、controller/seal 改动、六份 helper/driver diff 及构造和审计控制器，未发现本次资源延续的阻断。执行仍以根的授权与每个新请求自己的正式 plan/当前账户资格为准；本审查不证明云资源现在可用或科学结果通过。

输入协议为 4267 B，SHA `dbed7693bd4a6aa707b65cd87878e5f8a46807ba93d49e108eca9b1d75d1a4f6`。完整审查输入及独立字节比较见 `FIXED_C_V4_RESOURCE_INPUT_PINS.json`。未导入或运行被审查模块；未解开任何 PAYLOAD/CODE ZIP、candidate gzip 或图；Actor、LP、DP、采样和 provider 调用均为 0。只对既存源/元数据及不透明 ZIP 做身份检查。

## 已核闭合链

- 科学 entry、六模块、CODE.zip 与父 v3 manifest 一致；原候选、payoff、risk、目标、305 世界轴及最终门保持原合同。
- 构造 0..9 保留原 request 与全部旧回执路径；新的 driver 在派发后十批之前逐项核 first160 的 VERIFIED、ITEM、九类原回执及每个 ZIP_STORED 成员身份。它不把 first160 复用称作新科学执行。
- 构造 10..19 使用显式 frozen map；独立比较其 BATCH 原字发现，原 JSON 仅替换 request_id 后与实际字节相等。不透明 PAYLOAD 完整 SHA 未变，区间仍是 160..304，20 批共 305 项无丢失或重复。审计 a00..a19 的 request 轴不变。
- 原 c10 的正式 `REJECTED / allocation_absent` 记录和两次 absence 观察保留；runtime submit 1、kernel submit 0，历史 allocation outcome 仍 unknown，不宣称未来不可能出现，也不重放旧 request。新请求是根独立批准的资源封套。
- 每批依次 plan→验证 exact intent/account/entry/private inventory/lease/current ready 及 0 active→execute 一次→正式 durable success/stopped→collect/release→原九类回执校验。任一非零、超时或未知都会停止后续批；没有备用账户或自动换 key。
- `TimeoutExpired` 的输出已正确标为 prefix；只有本地 router 进程正常返回才记该进程 stdout/stderr 完整。这不代替远端执行的独立终态和原日志。

## 全局封存与表述边界

seal 仍要求选中的全部 20 个成功科学派发及完整 305 项后才释放 independent-law 审计。新增历史字段解释 `unknown_jobs=[]` 仅针对这 20 个入选派发；退休 c10 的 historical unknown 在旁边明确保留，未被新成功覆盖。部分 160 项不提供整体质量结论。

后续审计 source 与批次 receipt 路径仍绑定同一 GLOBAL_SEAL，最终聚合门与数值算法不改。单批已验证、全部批完成和最终质量门通过是三个不同状态；控制器的结束记录对此有所区分。

资源限制保持原科学子进程合同：45/46 CPU 秒、60 秒监督、1 GiB AS、单 CPU affinity、nice 15，以及原文件/输出限制。它没有 cgroup aggregate quota 的资格，协议已明确不宣称。外层 metadata driver 的 CPU 快照排除 subprocess，不能拿来代替科学总算力或 NDU 成本；原失败分配和新阶段成本必须并列保留。

本结论是静态方法与身份审查。没有运行“证明可执行”的测试，也没有提前认定剩余145构造、305审计、全局硬门或生产准入成功。
