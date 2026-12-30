# 最小固定输入与正式执行合同

## 1. 固定 namespace

- host: desktop。
- task root: `/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-W-shared-actor-training-29c21622-v1`。
- source: task root 下 `source_package`。
- training output: `first_train_v1`；saved output: `first_saved_v1`。
- 训练 key: `ndu-fixed-W-shared-actor-training-29c21622-v1-first`。
- 保存验收 key: `ndu-fixed-W-shared-actor-training-29c21622-v1-saved-first`。

模板的 executable 保持 null，必须由 root 填入已经资格化的实际 Python 绝对路径；执行时强制与 `sys.executable` 相等。两阶段均 `-I -B -u`，cwd 为 task root，唯一 env 为 PYTHONHASHSEED=0，nice=15，单 CPU，normal memory=1536MiB、timeout=1950 秒。不能在 argv 外偷偷换 source 或 output。

## 2. 训练输入

只需原 7787 extraction 的完整成功 RESULT/RECEIPT descriptor、完整已存在提取目录、独立 root review，以及正式 normal_contract（不含 argv）。每个 descriptor 严格三个字段 path/bytes/sha256。新程序按 OUTPUT_MANIFEST 完整读取原提取目录，不复制或重新消费 DS 的大 segmented archive。原提取目录自身已包含原 reader/producer source、正常退出与完整大档准入的选中原件；这些准入依旧是必须的真实前提。

新程序将完整 extraction 文件复制到本次 `extract/`，包括原 manifest/receipt，故训练的保存验收只依赖同一新训练目录，不假装重新跑过 DS 全部物理核。5 个 root flag 逐项对应：

| flag | root 必须核的证据 |
|---|---|
| exact_DS_and_7787_extraction_success_reviewed | bfd325 producer 和独立 reader 的真实成功、7787 完整提取成功，原 source/normal/whole archive 身份 |
| fixed_graph_mu_owner_and_offline_teacher_scope_reviewed | 同 W、全部两 row/合法 children、固定 μ、原费用/target 身份，teacher 只是 interval-max-lower |
| new_training_source_and_all_32_candidate_retention_reviewed | 本包完整源、16轮/32候选上限、两个同 origin、HOLD/FAILED 完整保留 |
| ordinary_J_not_redefined_and_not_joint_W_training_reviewed | 原 ordinary J 不变、没有新 shared-W 更新或新生成质量断言 |
| finite_parent_child_CPU_memory_storage_and_close_reviewed | source/输入/输出帽、最多33 gate 子进程、总时钟和拥有权关闭 |

`root_review.input_identity` 是删除输入顶层 root_review 后，以 sort_keys=True、separators=(',',':')、ensure_ascii=True、allow_nan=False 和末尾 LF 的 UTF8 JSON 的 SHA256。root review 的 source_manifest_sha256 填本包最终 MF。`actual_training` 必须 null；未来工作不得假填成功。

## 3. 保存验收输入

训练 RESULT/RECEIPT descriptor、原 H 四记录 request/start/status/logs descriptor、独立 saved root review、自己的 normal_contract。原 H 必须提供完整唯一 content text 或直接原 JSON 文本，拒绝仅 structuredContent 的再序列化代用品。所有 u64 用 Python int 解析；所有 streams 的 bytes_hex/size/offset/next_offset/EOF 与真实 status 保持一致。saved root review 绑定真实 training job_id，不 dispatch、不复用旧失败 key。

训练 receipt 直接 pin OUTPUT_MANIFEST，后者 pin 每个输出文件。saved reader 完整读全 namespace，拒绝缺件、额外文件、link、失败记录、source close 不同、缺失候选或伪造选择；再对每份已保存 witness 调用同一原 gate。只忽略 gate 的 elapsed 字段比较新旧结果，其他字段与真实计数完整核对。

## 4. 最小命令

下列仅展示模板，不是已运行命令。`PYTHON`、输入 SHA 和本包 MF 由 root 实际填入。

```text
PYTHON -I -B -u TASK_ROOT/source_package/source/RUN_TRAIN.py --input TRAIN_INPUT --input-sha TRAIN_SHA --source-sha SOURCE_MF --output TASK_ROOT/first_train_v1
PYTHON -I -B -u TASK_ROOT/source_package/source/READ_TRAIN_SAVED.py --input SAVED_INPUT --input-sha SAVED_SHA --source-sha SOURCE_MF --output TASK_ROOT/first_saved_v1
```

两 normal 与两个输入均在 `templates/`。源码模板不含未来 actual、不代 root 勾选任何 flag。派发必须使用完整正式 normal，而非此说明中的占位命令。

## 5. 当前已有与尚缺

已有：冻结 7787 全源、原数学 gate、bfd325 精确来源、完整新学习/保存验收源码和有限模板。

尚缺：原 DS producer 的成功实际、原 DS saved reader 的成功实际、原 7787 extraction 实际、新安装/输入/root flags、训练实际、训练独立保存验收实际。已知 DS 一次启动不改变这些待定项。无未来 job_id、结果值或接受次数被写入模板。
