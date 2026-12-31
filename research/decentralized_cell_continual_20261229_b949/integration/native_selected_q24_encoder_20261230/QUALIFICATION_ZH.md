# 固定 7b 源最小资格

源码 `7b768b4a8365e027998196fd8a45b06f5b493639`，tree `1e932e6072ccb7423061c23303d02017bcd0f191`。24/24 全文/Git blob 读回已完成；编译、测试、fix/fmt 均未执行。后续 strict 更新同次组合另行提交，不倒写本源覆盖。

唯一 root/provider 队列使用同源 CLI（沿原 HEPTA_COGNITIVE_TEST_CODEX_EXE）和现有 Rust/V8、短 socket 路径。在 codex-rs 中：

```sh
just test --locked -p codex-hepta-agentd --test native_q24_encoder --test-threads=1
```

Linux 源应发现 11 个顶层测试：10 owner + 1 真 Native 组合；内部断言不计为训练样本。macOS 为10 owner +1不支持物理 profile 的拒绝。Windows cfg(unix) 零测试不算支持。Linux物理入口实际检查 /proc/self/exe，无 source-only fallback。

无新增依赖或 Cargo/Bazel lock 改动；Worker BUILD 补六项 include_bytes。保留实际受测SHA、同源CLI、日志、stderr和退出状态；setup失败或0测试原样记失败。测试通过后依AGENTS运行有界 just fix 和 just fmt；最终fix/fmt后不重跑测试，分别记录受测与整理后SHA。当前8c队列保持原身份，不启动重复CI。

完成后来源撤回控制在已取得真实ACK之后撤回，检查后续读取拒绝；不声称强制了同次WAL append至final revalidate之间的精确竞态。真WAL关闭重开读回与独立矩阵输出预期保留。fixture参数/teacher/key不具备生产质量或收益含义。
