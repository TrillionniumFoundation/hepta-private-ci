# 固定 C 原回执恢复：独立只读源审

完整阅读 export_formal_receipts.py，并对照已固定实际 adapter 的 Ledger.submit / Ledger.reconcile / Engine.run / _refresh 及 runner 的原子 status/manifest 构造块。未导入/运行提取器、未查 SQLite、未访问独立 law 或真实图。输入见 C00_INPUT_PINS.json。

## 核心结论

当前重建公式与指定实际源一致。必须区分 submission_request 的哈希与 dispatch_payload 对象本身的哈希：原 payload_sha256 来自 canonical({profile_hash, code, artifacts, wall_seconds, runner_sha256, adapter_schema=2, private_inputs, phase_capture})；exporter 正是先重建这个提交请求并核其摘要，不错误地拿包含endpoint/job_id等字段的 dispatch 字典去匹配。code 直接来自原单行、核 code_sha；private contract/phase_capture 从原保存 private_input_json 读取，不向当前可变 policy 重新求值。

Engine.run 的 dispatch 字典 identity五字段+code/code_sha/remote_dir/wall/artifacts/max_artifact/max_output/private_inputs/phase_capture 与 exporter 一致。私有 profile 的 resource_contract 为 None，因此原 resources.payload_fields 没有 public 字段；源显式核这一前提。单一原 job/succeeded/submit_attempts=1、provider_request_id、profile fingerprint、actual adapter/runner pins 均被绑定。

Ledger.reconcile 会 canonicalize 已解析的 receipt/manifest，再存为 UTF-8 字符串，故导出称 original retained canonical strings 准确。它们本身不能一般推定等于远端原始JSON排版；本源又要求 manifest 的字节 SHA/size 与原 status 声明一致，并要求原 phase 的 status_sha256 绑定 retained status bytes，固定本轮的这两个附加相等门补齐远端原字身份。不满足就失败，不能重排JSON或补换phase来通过。

五份原输出逐一对 manifest 摘要，连同 router/status/manifest/reconstructed payload 构成九role；最后仍交原冻结 verify_job 做完整资格。dispatch 明标 reconstructed，不伪装为取回的原 payload 文件。

## 两个非阻断增强建议

1. exporter可显式要求 status.state=succeeded、exit_code严格int0、cloud_execution_stopped=True、cloud_process_group_alive=False，以早拒内部不一致。当前这不是完整acceptor，原 verify_job仍承担这些门，故不据此判当前设计无效。
2. original_dispatch_payload_file_exists=False 更精确的解释应是“指定原持久工件合同没有该文件，当前没有可导出的原件”，而不是声称所有磁盘/历史记录都不存在任何副本。实际 adapter 源仅证明 Engine.run 内存构造，不证明全局文件不存在。

只读 mode=ro/query_only 事务及create-only导出没有adapter dispatch或修改原ledger。建议继续保留原不完整恢复路径和失败，避免让此导出替代科学回执门或被误称再次执行。
