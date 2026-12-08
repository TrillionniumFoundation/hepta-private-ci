# 有限目录正流效用资格：待审的运输实施契约

此文件是新研究的操作准备，不提交任务、不运行模型、不替代尚未完成的科学复审。科学原件目前为 `finite_catalog_qualification_draft_v1_bundle`：11 个 Python 源文件、4 个冻结输入、协议、执行计划和 README，共 19 个普通成员；四个原键将在仅修改协议状态后的新协议 SHA 上重新派生。已有动态 whole-root 研究、18+8 诊断及其全部失败、UNKNOWN 和成功记录均不改。

## 输入和实际命令

新研究使用固定 Git commit 上公开的四个祖先 MODEL.pt 与压缩 sidecar，连同原 279,759 字节 base archive。所有 URL、长度或已登记长度上界、SHA、sidecar 中的文件和模型身份都必须在第一次模型调用之前验收。无需私有 `kernel-source` 挂载；不把旧诊断中 Kaggle 的五个额外挂载文件问题隐式继承为此研究的输入规则。

每个 provider task 只执行一个祖先。完整 240 个情形在该 task 内构造一次，再执行两个预登记、不同种子的全局估计，H=2、共享 R=64。CLI 形状固定为：

```text
python -B <study>/source/run_finite_catalog_qualification_v1.py
  --protocol <study>/FINITE_CATALOG_PROTOCOL_V1.json
  --protocol-sha256 <final-protocol-sha256>
  --source-manifest <study>/source/FINITE_CATALOG_SOURCE_MANIFEST_V1.json
  --execution-plan <study>/EXECUTION_PLAN.json
  --execution-plan-sha256 <final-plan-sha256>
  --base-archive <raw>/inputs/SEALED_BASE.tar.gz
  --base-source-manifest <raw>/inputs/temporal-logmass-v2/source/TEMPORAL_SOURCE_MANIFEST_V2.json
  --ancestor-root <raw>/inputs/original_ancestors
  --ancestor <one-original-label>
  --execution-key <one-final-original-key>
  --output <raw>/scientific_result
```

这里的换行仅供阅读，实际 structured argv 使用独立参数。`<raw>` 必须是新 task-owned `/tmp` 目录；所有预准备、已开始输入下载、原 stdout/stderr、成功或失败的科学前缀都进入完整 raw 原树。不得把模型、媒体、目录输入或失败前缀移出原件以压低 export 体积。

## 复用路径和必须改动的操作身份

允许以已实际四任务通过的动态资格操作源为基线，复制成独立新文件。原源一字不动。基线如下：

| 角色 | 基线文件 | 原 SHA-256 |
|---|---|---|
| Producer | `dynamic_actor_kaggle_envelope_v1.py.in` | `b8af6b86671fd689c4da545ebc73d145145aafada72b43d963a99259e6d26d58` |
| 通用 16 片函数 | `dynamic_actor_transport_primitives_v1.py` | `712579923ddadb0e4bcb7ff08536943cf198f4ea2846437ba91b1989f4ca4a20` |
| 公共文件门 | `dynamic_actor_retention_common_v1.py` | `f00e734bf5c0dfb161fb757525a07844da98d2c74549c67b8c0aeaf5648cfe80` |
| Retainer | `retain_dynamic_actor_kaggle_v1.py` | `a24cd456ec2580d36b7e218d395e5842291ac8cedcff66fef4a13a51542c38b8` |
| 官方总门 | `collect_dynamic_actor_original_profile_v1.py` | `58fff3aeba7f727f73da3ece4ed5ab9385891d1d84692567ad9f3fe0489f1948` |

16 片通用函数可以按完整 SHA 原样导入；其内容不执行旧科学任务或旧科学 gate。新 common/producer/retainer/collector 必须改为本研究的源、协议、plan、contract、runner、archive/root/member-count 和四个新原键，不能通过修改或 monkeypatch 旧模块来绕过 guard。新 archive root 是 `finite-catalog-qualification-v1`。新状态字段按真实 `native_counts`、目录构造成本与估计人口读取；旧 `completed_root_queries/root_counts` 不适用于共享 primitive sampler。

科学契约中 480 秒字段是 `input_and_science_seconds`。Producer 必须显式使用该字段；不可误读旧 `science_seconds` 或把 480 秒重新从 child 启动时计起。

## 时间、存储和完整保全

每个原 provider job 上限 600 秒。输入准备及科学子进程共享从最初开始时间起算的 480 秒绝对截止；输入阶段使用该 producer 已审的 owned SIGALRM，启动 child 前清除，异常及 finally 清除并恢复原 handler。child 只能得到剩余的 `480 - elapsed`。其余 120 秒用于完整索引、归档和输出。超时必须保留原 prefix；provider 硬终止若未留下完整原件，不能称保全已闭合。

原完整归档拆成 **16** 个固定均分片 `PAIRED.part00..15`，每片不超过 8 MiB；完整归档的操作预留界为 127 MiB。`/kaggle/working` 只放这 16 片及 `PROVIDER_INTENT.json`、`ARCHIVE_MANIFEST.json`、`PAIRED_RESULT.json`。官方随后生成执行 manifest 和完整日志，常见为 21 件；以官方实际全部产出计量，**总量不得超过 128 MiB、32 件**。所有额外 provider 文件也完整保留、计量和绑定，不能假定 `--artifact` 是过滤器。

任何预算问题不允许选择性裁剪本次科学原件。原完整归档超 127 MiB 时遵循保留完整原树和超限归档的失败路径；若受 provider 总界影响无法完整收取，必须报告 retention 未闭合。归档压缩率尚未实际观察，不把 240 个 typed 输入的静态 payload 估计称为压缩上界。

启动磁盘自由空间须至少 8 GiB；本次 raw、完整 archive、分片、所有输入及复制件的实际总量须在 2 GiB 内。该门是实测 admission，不宣称实现了磁盘 quota。最终 producer 存储补计 `PAIRED_RESULT` 与官方 working 执行 manifest；完整 stdout 计入 export，不假定它物理位于 working。

## 官方身份和科学身份两道门

四个原任务每个只允许一个原 plan/execute 身份，要求官方 ACK 的 request/kernel/ref/version、原始 source/input digest 和最终 collection 完全相同。所有历史观察错误保留为运输证据；它们不是额外科学样本。失败或 UNKNOWN 不换键补跑。

Retainer 先验证完整官方 provider 文件与日志，再验证两个真实 router sidecar：`logs/provider-log-pages.json` 和 `router-receipt.json`。二者完整保全并计本地存储；不算 provider 原 export。所有分片的 offset、bytes、SHA、整 archive identity、safe extraction、完整 `COMPLETE_TREE` exact set 与每个原件字节均须通过。最后调用新科学 contract 的纯文件 `verify_task`，不导入 Torch，不执行生成器。

科学门完整复核 240 情形的 typed public/target 原字节分组、重复质量、所有 r/C/O/L/coin/media 成本以及两个估计原身份。O=0、无 mixed-posterior leaf 或没有 cap 时，报告未观察，不能追加抽样或宣称相应 native branch 已被覆盖。四任务总体以同一 18 字段环境、不同原键、同一完整目录内容身份、全部实际 owned seeds 不重复为准；最后再结合四原 official attempted-ledger 得到总门。

provider 计算并发最多 2，跨研究共享这一限制。提交串行，同账户 `collect/artifacts/fetch` 串行，由 runtime owner 统一执行。新科学 seal 和本运输草案均不构成 dispatch GO。
