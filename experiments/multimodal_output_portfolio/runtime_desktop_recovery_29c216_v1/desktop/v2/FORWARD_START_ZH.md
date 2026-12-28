# 两行 F 的最小控制交接

科学包保持 `1fbd42eaedb4e8a6ecb3a612c021a7eecc403b63976d84b421369cec566c48b1` 原字。本文及 `controls/BUILD_FORWARD_METADATA.py` 位于科学包外，不改变已安装的 39 个 payload、任何模型调用、费用或资源门。

## 输入和来源

V1 准备作业 `1a2bc4a9910-49c7-73ec` 已真实失败，不用于本入口。V2 本地填充器要求根显式提供新实际 preparation job ID，并与完整 preparation binding 相同，字段模板在 `metadata/PREPARATION_ACTUAL_BINDING.template.json`。必须以真实原件填写所有大小和 SHA，并在 desktop 对应绝对路径保留四份 normal 原字、REPORT、SHARED_INVENTORY、RECEIPT 及完整 ZIP。null 模板不是成功记录。填充器本身不声称验证了远端准备成功；冻结的 `DESKTOP_ENTRY.py` 在导入模型之前完整核这些原件、当前共享环境和模型身份。

两行 packet identity 原字来自 `provenance/PACKET_BINDING.original.json`：02 为 `d5b3e58e7e560371c82bfde44b0154e457820b210aa151cd6ec75db01fecce90`，03 为 `3236ca1723131ea42faabc1e558de9cce550f4a635e846a9afa50292c360b406`。它们是此前真实 GC 的已准入标签；本次只复制并逐项核对四份 observed 的原路径、长度及 SHA。`new_packet_admissions=0` 保持。后续 NDU caller 仍须用同一 raw/class 做自己的真实 `admit_packet`，并核新 F 票据，不能把本次标签复制当成新准入。

## 唯一本地元数据填充

根在准备原件完整且成功后，将实际 binding 保存成一个本地 JSON 并计算其整 SHA。执行下面这一项仅生成控制元数据，不调用 H、模型、processor、梯度或任何候选函数：

```bash
python3 /workspace/scratch/29c21622cfa1/runtime_hia_desktop_projection_v2/controls/BUILD_FORWARD_METADATA.py \
  --preparation-binding /ABSOLUTE/ACTUAL_PREPARATION_BINDING.json \
  --preparation-job-id ACTUAL_V2_PREPARATION_JOB_ID \
  --preparation-binding-sha256 ACTUAL_COMPLETE_SHA256 \
  --output /ABSOLUTE/NEW_FORWARD_METADATA_OUTPUT
```

输出包含两份 `FORWARD_02_INTENT.json` / `FORWARD_03_INTENT.json`、两份 `FORWARD_<row>_CONTROL.NORMAL_REQUEST.json`、完整原输入及库存。`UPLOAD_MANIFEST.json` 给出两 intent 的固定 desktop 目的路径。只准 create-only；如文件已存在，要求全字节相同，不覆盖。填充器不生成或冒充任何 START、status、logs、receipt。

## 根执行顺序

1. 在 desktop 固定位置保全准备的四份真实 normal 原件；REPORT、库存、receipt、ZIP 留在原准备输出位置。
2. 依输出 manifest 原字写入两个 intent。分别执行完整 `FORWARD_<row>_CONTROL.NORMAL_REQUEST.json`，保存实际请求、START、完整终态与两流。这个 CONTROL 只生成文件；没有模型调用。
3. 完整读取 CONTROL 实际生成的 `unit_<row>/forward.BINDING.json` 和 `unit_<row>/forward.NORMAL_REQUEST.json`，核 stdout/RESULT 中的原字 pin，根再启动该真实 F normal 请求。先 02 后 03，固定 key 不换名重试。
4. 保存 F 完整 normal、源前后、receipt、96 MiB 上限内完整 ZIP 和 typed 读回。失败保留原前缀；不以成功摘要替代原件。

F02 的科学 key 是 `ndu-desktop-projection-29c21622-v2-02-forward-first`；F03 是 `ndu-desktop-projection-29c21622-v2-03-forward-first`。cwd 分别为固定 ROOT 下 `unit_02` / `unit_03`；输出各为 `forward_once_v1`。每个 F 的原合同仍为 4 个 foundation forwards、12 个 named calls、42 个 typed captures、44 个 typed frames；内部 1200+180 秒、16 GiB AS，normal 1440 秒、1 CPU，不因本元数据填充器改变。

## 后续 R 边界

每行的五个 R 分别为 J、H_T、H_I、H_A、H_V，有独立 cwd、key 和输出。两 F 使用相同 W 原字；每个 R 仍为 4 次 projection replay、4 次 pooling、1 次共享 W VJP，共 9 个 named calls / 29 captures / 29 frames。新 NDU caller 一次真实 N2 图提供十个原 common-return/ACK 票据，列身份必须与真实 source/phase/normal/typed ledger 联结。目录名或 `column` 字段不证明 cotangent 的语义。这里不提前构造 R seed，不重做 F 或 NDU 图，也不声称新的自然质量结果。
