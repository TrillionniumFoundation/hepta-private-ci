# GPU → N7 的已实现读回 API

`admit_encoder.py:admit_encoder(binding, output_root)` 只读实际原件，在新的 create-only 输出目录展开科学 archive。它不导入 Torch、模型或候选科学模块；唯一额外代码依赖是本包同字的 `science/gpu_io.py` 与 `science/gpu_returns.py`。Python 标准库负责完整 SHA/CRC/EOF、typed 图和 F32 输出检查。

## 输入 binding

由 root 在实际运行后填写精确路径 / bytes / SHA；未知值保留 null，不能产生通过结果。正常作业字段 `normal` 必须是执行 `owned_gpu_cli execute` 的真实终态和完整两流。`cloud_result` 为该 normal stdout 的完整原 JSON，不能拿后一次不同时间戳 status 偷换；后续 collect 的 artifact SHA 必须逐项与该完整 cloud manifest 一致。

| 字段 | 真实内容 |
|---|---|
| normal | job_id、status 和 logs 的原件 descriptor |
| cloud_result / archive | execute 原返回；完整 GPU_ENCODER.original.zip |
| endpoint / kernel_id / session_id / payload_sha256 / code_sha256 | 同一次真实云执行身份 |
| cloud_artifacts | 六个控制原件：input attestation、resource attestation、preparation、inventory、encoder receipt、source-after |
| gpu_binding / transport_manifest | 本次实际输入原件，不重建或删减字段 |
| input_manifest / source_public_manifest | 两份原公开 manifest 的完整 path / bytes / SHA |
| reader_source_root / reader_sources / science_sources | 精确同字 reader 与全部八个实际科学源 |
| resource_contract / process_profile / preparation_recipe_sha256 | 本包冻结完整合同，非只给 passed 标签 |
| source_manifest_sha256 / model_freeze_identity | 选择之前冻结的本 encoder 源身份和相同模型 freeze 身份 |

## 实际核验

读回器要求完整 normal succeeded/exit0，job、offset、eof、next_offset、两流全 hex、seen/stored/synced 和无截断一致。要求同一 cloud job 一次 submit、两阶段各成功、WNOWAIT 唯一 reap、进程组静止，不把本地退出推断为云端终止。

全部 scientific ZIP 先整 SHA，逐个 regular stored member 检查完整 SHA/CRC/EOF 与 manifest，无路径穿越、加密、符号链接、重复名字或未列成员。资源/输入原件核实际身份、完整 32 input 前后不变、精确 15 asset、实际资源作用域和源码 after-image。完整 372 graphs / CAS 字节重新读回，再检查 112 request/intent/return 三元组、tensor dtype/shape/stride/device/nbytes/SHA、28 pairs 与 28 个独立 F32 return。每次 tensor snapshot 都读取实际字节；CAS 只合并完全同字内容，不声称共享 Python/Torch 对象身份。

最终返回：

```text
schema = ndu.modal4.gpu-encoder-admission.v1
passed = true
model_freeze_identity
input_manifest = {path, bytes, sha256}
source_public_manifest = {path, bytes, sha256}
source_manifest_sha256
proof = {normal, cloud_result, archive, source_after}
complete_typed_readback = {records, content, raw_bytes, metadata_bytes, all_graphs_and_bytes_read}
rows[7] = {
  episode_id, participant_id, window_identity, source_asset_identity,
  public_producer_identity, observation_source_identity, observed[4],
  embeddings[4] = {
    file: {path, bytes, sha256}, raw_f32_sha256, unit_f32_sha256,
    input_sha256, mode
  }
}
actual_foundation_forwards = 28
output_pairs = 28
target_release_authorized = false
not_a_memory_packet_identity = true
```

rows 和 embeddings 均保持七视频 / TIAV 的固定顺序，不按 SHA 去重个体或研究臂。N7 仍要独立验证自己的 source/normal、公开 observed/window join，并只把已验证文件映射到实际 staged 路径；本 API 不开放目标，不能作为 N7 hard score/NDU 的成功证明。

## 必要资格和实际缺口

`qualify_gpu_contract.py` 是十三组新的纯保存/合同资格候选：完整 typed words（signed zero、1076-bit integer）、8 MiB content、内容篡改、截断、失败前缀、close 后拒绝、调用前容量拒绝、四个精确 owned 字段拒绝、单体大 asset 与小 output 分离、非法 key 拒绝，加 capture 父目录同步故障、close 目录同步故障、入口别名/resolved identity 五字段拒绝。它不导入 ML、SDK，不联网，不验证真实账户可用性。尚未执行。

十份当前 GPU Transformers 源及完整分发环境、安装 actual normal、该纯资格 actual、28 个实际 GPU 返回均尚未存在。候选只有 AST 成功不等于以上接口实际通过。旧 CPU 39-package lock、纯 group recorder 资格、曾经成功的只读 GPU metadata 均不替代这些缺口。

## V3 实际读回门

preparation 的 `details.python_identity` 必须与 `gpu_binding.environment.python` 逐字段同一，且 `details.python_executable` 原字等于其中 `executable`；该原字与 resolved `path` 是两个不同字段。读回器不在 ROG 上解析 Colab 路径。

ReturnStore 的每条已确认 capture 还必须有 `namespace_synced=true`，CLOSE 绑定 `file-fsync-readback-parent-fsync-root-chain-v1`。完整 typed 字节读回与真实 normal/PROCESS/archive 成功必须同时满足；任何单一关闭文件都不是管理成功证据。
