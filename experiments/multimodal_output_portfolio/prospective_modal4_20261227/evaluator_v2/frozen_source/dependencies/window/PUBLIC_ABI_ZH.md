# 七视频公共 ABI

固定 producer 的 collect 输出 `public/OBSERVED_MANIFEST.json`：schema `ndu.modal4.prospective-observed-seven.v2`，含冻结identity、source manifest、selection identity、七个有序rows。

每row字段为 `episode_id, participant_id, source_asset_identity, window_identity, public_producer_identity, observed, private_descriptor_commitment, context_weight`。`observed`严格四个 `{path,bytes,sha256}`，TIAV模式顺序0..3。private字段只含descriptor的bytes/SHA，无标签、正文或路径。

GPU专用 `public/GPU_INPUT_MANIFEST.json` schema为 `ndu.modal4.prospective-gpu-input-seven.v2`。rows删去private承诺及weight，并增加 `observation_source_identity`，它由四份bytes/SHA有序集合计算，不代替 Memory.packet.identity。顶层 `source_public_manifest` 绑定原公共manifest、`model_freeze_identity`绑定已导出模式，`expected_encoder_pairs=28`。跨主机运输需保留原公共manifest原字，并通过单独映射声明目的路径，不静默修改其SHA。

GPU返回每row/mode需要：完整6144字节F32文件pin、raw_f32_sha256、unit_f32_sha256、原observed input_sha256、mode以及实际processor/model/hook/pool返回来源。为对齐冻结N7 `pe_public`，后续显式公共admission投影为 embeddings[4]，每项 `{file:{path,bytes,sha256},raw_f32_sha256,unit_f32_sha256,input_sha256,mode}`。该admission必须先验证真实GPU正常终态、模型资产/环境锁和全部保存返回；此文件未填任何假成功或未来SHA。

实际 packet.identity、F32→F64 promotion及四模态missing均由 N7原source现场计算/留存，绝不从本manifest猜造。每个participant权重的含义与目标时序见完整协议。
