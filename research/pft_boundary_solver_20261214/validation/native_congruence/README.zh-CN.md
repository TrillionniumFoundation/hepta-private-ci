# Congruence 原生实际验证

固定源码 `a06881fde377c0fd875db6b84f28ab9e2830dd12` 在 ROG 的新隔离 checkout 实际完成 `just test -p codex-hepta-neuron`：原始 nextest 总结为 **338 tests run: 338 passed, 0 skipped**。这不是预计计数。控制进程 `1a275acb006-10ced-1a76d` 退出 0，日志完整回收。

随后按仓库要求实际执行 scoped `just fix -p codex-hepta-neuron` 和 `just fmt --base 331ec2959cdca50a78e6abac70f7a48448565e0d`，两者均退出 0；fix/fmt 后没有重跑测试。测试命令墙时 13.829074 s，nextest 自身总结 6.795 s；fix 8.408998 s，fmt 0.158958 s。控制脚本自身记录的验证阶段 span 22.599995 s，不含 checkout、回收或审阅。

`validation_bundle.zip` 为 46,329 bytes，SHA256 `193f248dad97815cfc0a1948363a8770635921de46a97ba7ef80d147e42a6415`。其 23 个成员全部按原 manifest 的长度与 SHA 核验后解压，见 `READBACK.json`。原远端 manifest 是 7,021 bytes，SHA256 `334286feefa262af2dfe6f0652462f67185c69f8929930c571bb52434b60c893`。

`extracted/fix-fmt.patch` 为 9,790 bytes，SHA256 `b3aad5f4b0d3aca2247558bd7b66359ec81c0dceb85f1504f42ae932737020d9`。逐 hunk 读回只见 tests 的排版/等价 closure 排版及 lib 导出排序；新生产 congruence 模块与 ridge 模块字节未变。前后四份源以 `.txt` 保存原字节；`SOURCE_STAGE_ATTESTATION.json` 区分实际测试前源码与格式化后源码，不声称后者重新执行过。

工具链为 rustc/cargo 1.96.0、cargo-nextest 0.9.111、just 1.58.0。完整版本、stdout/stderr、命令、退出码与实际源码身份均在原包内。没有修改 Rust 锁、其他进程、main 或 HIA 分支；没有重跑已通过的云科学 worker。
