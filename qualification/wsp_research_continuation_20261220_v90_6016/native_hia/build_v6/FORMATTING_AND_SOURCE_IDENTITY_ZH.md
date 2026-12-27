# 实际构建原件与格式化副本

本目录两个单列 Rust 文件由仓库原 `just fmt` 实际格式化。命令在隔离 checkout 的 `codex-rs` 中正常 exit 0；它改变了两文件的布局和允许的尾逗号，其余 135 件冻结发布输入未变。完整前后 diff 随本目录保留。

| 文件 | 构建原件大小／SHA256 | 格式化副本大小／SHA256 |
| --- | --- | --- |
| hia_legacy_proof_selection_v6.rs | 8127 B / 7a66829a6c841313ec6d147a724f654472847b90328ae16b85fd1d8d1d42e59b | 8265 B / 40e7f55361d4b4e9f19d170dba5fe5484b2d069e48031826fdcceb56171ba6d6 |
| hia_legacy_proof_selection_v6_tests.rs | 12291 B / a5ec16778bfa66711fd31c79591823aa71e7f4affa330428a4223015b54be5be | 15244 B / ddd3c20c776275363ac577d4bc615aa18381374ef17d595b3c140e5d096b50d5 |

**13 项真实构建测试和已生成二进制仍绑定原 SOURCE_STAGE_BUNDLE.zip 与 SOURCE_CANDIDATE_MANIFEST.json。** 原 ZIP、manifest、构建结果和日志均未修改。复现时从原 ZIP 提取原源；不能把两个格式化副本的 SHA 当作此前实际构建的 SHA。本轮没有重新构建格式化副本，也没有重做原生或模型实验。

最初格式包装器要求所有字节不变，因此在六个命令成功后以 `source bytes changed` 返回 exit 2。实际失败保存在 [原回执](../../format_actual/RESULT.original.json)。根节点随后只读核对全部输入，确认差异仅限这两文件，取回完整输出并审读全部 diff。最终发布这些实际格式化副本，同时保留原实验身份；旧失败与测试结果未改写。

这是精确发布输入及必要仓库工具构成的隔离 checkout，不是全仓 checkout。格式后的说明、回执与更新发布 manifest 为新增元数据，不在原格式化输入内。
