# Dynamic actor 独立资格：固定操作与完整回收

本文件只交接新的四任务操作。科学封包为 `d2fa85d009b6eb57c7997c35e28c5fdde5e9618f85f62968d4b92c662c3dcdb3`，九科学源、四祖先、每祖先两估计、H3/N8、同根三相关梯度均保持原封印。此时没有 provider plan/submit 或神经执行；正式执行由根代理给 GO 后由 runtime 单一 owner 完成。

## 原任务与调度

`cloud_evidence/dynamic_actor_operations_v1/OPERATIONS.json` SHA256 为 `6caa3a0f54ad18373ac7288f9bbe7931a86d62d2396d3f7ae6f1111a891b81d2`。四个目录 `task-00` 至 `task-03` 分别包含唯一原 `source.py`、`CONFIG.json`、`ORIGINAL_PLAN_REQUEST.json`、`ORIGINAL_EXECUTE_REQUEST.json`、`FIRST_READONLY_COLLECT_REQUEST.json`。请求已绑定公开不可变 Git URL、实际合法 `--internet`、Kaggle qiqian/CPU/600 秒。无需私有 kernel-source mount、dataset 或新环境探针。

| 目录 | 祖先 | 唯一原 execution key |
|---|---|---|
| task-00 | hepta-17-32 | ndu-dynamic-actor-88bf-90822b27cab9-00 |
| task-01 | ordinary-17-32 | ndu-dynamic-actor-88bf-90822b27cab9-01 |
| task-02 | hepta-29-32 | ndu-dynamic-actor-88bf-90822b27cab9-02 |
| task-03 | ordinary-29-32 | ndu-dynamic-actor-88bf-90822b27cab9-03 |

所有研究合计最多两个计算任务并发；提交串行；同一账户的 collect、artifacts、fetch 全部串行。科学 child 与输入准备共享从 producer 开始计的绝对 480 秒期限，随后最多留 120 秒给完整归档。新的 input SIGALRM 在 child 启动前清除，异常与 finally 均清除并恢复原 handler。该总输入 deadline 是此次新修复，未声称历史 producer 已有该能力。

## 16 片与资源

新 producer 固定 `PAIRED.part00` 至 `PAIRED.part15`，按整个归档的 `bytes*i//16` 均分，最大归档 127 MiB、每片不超过 8 MiB。请求另声明三份元数据；正常加上官方执行 manifest 与完整 stdout 共 21 件。实际额外 provider 文件仍全部保留并计量，最后依据全部实测输出执行 128 MiB、32 件硬门。两份 router 缓存元数据单列、计入本地存储；它们不是 provider exports。

全部本次 raw、完整压缩包、导出分片和留存副本按真实 bytes 执行 2 GiB 准入；它是验收界限，不是磁盘配额。初始两个文件系统实测可用空间至少 8 GiB。成功与失败原始树都在 owned `/tmp/<key>/raw`，working 只放完整分片和声明元数据。超限保留原件但不声称完整收取或科学资格通过。

原 26 片未执行草稿保留在 `dynamic_actor_26part_preexecution_preserved_v1` 和 `dynamic_actor_operations_26part_preexecution_v1`。旧 `retain_paired_global_kaggle_v2.py` 一字未改，也不修改其全局常量。新 `dynamic_actor_transport_primitives_v1.py` 独立承载 16 片常量，其 11 个通用函数逐字节、逐 AST 等于旧 8a64；来源在 `DYNAMIC_TRANSPORT16_PROVENANCE.json`。

## 执行端必须一同固定的本地工具

- `dynamic_actor_retention_common_v1.py`
- `dynamic_actor_transport_primitives_v1.py`：必须传这个新 16 片模块，不可传旧 26 片回收器。
- `retain_dynamic_actor_kaggle_v1.py`
- `collect_dynamic_actor_original_profile_v1.py`
- `collect_paired_global_original_profile_v1.py`：只复用固定 SHA `1fbd0773198a30741c617144ecbe08c3a9d2e2eebc7d077976212905595014a0` 的原 H 执行/官方账本通用验收函数，不调用其旧五任务科学门。

最终源 hashes、来源和实际文件检查结果全部在 `DYNAMIC_ACTOR_OPERATIONS_SEAL.json`。不要在复制时重建 source.py 或 CONFIG。

## 每原任务回收

官方原件按既有约定保存为 `ROUTER_PLAN.json`、`ROUTER_ACK.json`、`ROUTER_COLLECT.json`，并完整保存原 execute 的 H request/start/terminal/read、stdout 字节及 submit event history。只读错误原件保留；不借新科学 key 替代原 FAILED/UNKNOWN。

```bash
python -B retain_dynamic_actor_kaggle_v1.py \
  --original-plan TASK_DIR/ROUTER_PLAN.json \
  --original-ack TASK_DIR/ROUTER_ACK.json \
  --original-collect TASK_DIR/ROUTER_COLLECT.json \
  --submitted-source TASK_DIR/source.py \
  --transport-primitives dynamic_actor_transport_primitives_v1.py \
  --destination NEW_RETAINED_TASK_DIRECTORY
```

只有需要读取已经完整复制的官方 cache 镜像时，才加 `--download-root`；镜像必须包含所有 provider outputs、完整日志以及 `logs/provider-log-pages.json`、`router-receipt.json` 两个原 router 文件。任何校验失败保留原 prefix 和 `RETENTION_FAILED.json`。回收成功的 `VERIFIED.json` 区分 complete retention、scientific files 和尚待完成的全账本总门。

## 四任务总门

创建新纯元数据 map：`{"tasks": [{"execution_key": "...", "retained_root": "绝对路径", "verified_sha256": "..."}, ...四项]}`。逐任务字段只能来自原完整留存，不得从 provider exit code 推导科学通过。

```bash
python -B collect_dynamic_actor_original_profile_v1.py \
  --operations OPERATIONS_DIRECTORY/OPERATIONS.json \
  --operations-sha256 6caa3a0f54ad18373ac7288f9bbe7931a86d62d2396d3f7ae6f1111a891b81d2 \
  --task-map FOUR_ORIGINAL_RETAINED_TASKS.json \
  --transport-primitives dynamic_actor_transport_primitives_v1.py \
  --ledger-primitives collect_paired_global_original_profile_v1.py \
  --retainer retain_dynamic_actor_kaggle_v1.py \
  --output NEW_COLLECTION_DIRECTORY
```

输出目录必须位于全部原 input/retained/operations 目录之外。总门重新验收原全部 bytes、exact set、18 字段环境、资源、唯一原 submit/ACK/terminal 和 sealed 四任务科学集合。只有这一步成功，才产生整体 `QUALIFIED.json`。

## 已实际完成的文件资格

`dynamic_actor_file_checks_v1/RESULT.json` SHA `769fc587040fbb37ded666534ffc94a27fdc377604a4ed6c6c139784beb82894`：四个实际准备 CONFIG、未调用 producer main 的 sealed 九源/全部输入准入、实际 16 片 partitioner 与 retainer 对完整合成失败前缀的回收（含额外 provider output、完整 stdout、两份 router 元数据）、坏分片拒绝且保留失败。共七项，0 Torch/0 RNG/0 provider/0 神经/0 optimizer。该合成文件检查不能用作任何 native 数值结果。
