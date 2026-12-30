# R350 生产 Bellman 正常验证冻结
独立准备阶段 rog/1a2c46a4217-49c7-1b889 已成功，完整 durable 双流与第二次 EOF 已核。
真实 Git HEAD 保持 eaac72ba2daba939a1f36bec9d8d29e540379995。
scoped index 为 97f7c5a38e15ff2ef1a4c407ae076e7f12569cfd。
整个 codex-rs 为 f314c16d18531bf83b7e8c1bc4f6a7ee93588f27，与 PR8844 提交 2ac049222255c8dae42539d47faa805053a2d722 相同。
这不是完整 main 工作树；13 文件的 before/after 与五个正常 runner 合同全部保留。
本次先核完整准备回执、HEAD/index、tracked/untracked 差异、13 文件和五个合同，再记录实际 rustc/nextest/just 版本及 nextest 配置文件身份。
随后以 os.execvpe 执行仓库正常 just test；继承 H 进程组，不另开会话，不绕开测试入口。
固定命令：just test --locked --offline -p codex-hepta-bellman-operator --success-output final。
固定新 target；不复制或写旧 target。Cargo/rustup 原安装正常复用，离线且不改依赖锁。
H 上限 850 秒、CPU 200%、6 GiB、nice15；保持仓库原 nextest profile、超时、重试，无额外测试过滤。
本冻结提交时该测试尚未 dispatch。normal_test_exec_admitted 仅表示入口核验通过，实际测试成功必须以随后原始终态与输出为据。
必须确认新测试 op_05_strict_wrappers_preserve_full_artifact_for_reordered_valid_inputs 实际 PASS。
全部正常完成、完整 durable 双流及语义成功后，才按顺序 just fix -p codex-hepta-bellman-operator、just fmt、只读 capture。
遵守仓库规则：fix/fmt 后不重测。若有源码改变，完整保留差异并单独推送，明确测试对应修复前源码。
旧 304 passed/2 skipped 依原源码范围继承，不叠加计数或声称本次重跑。
准备原始请求、start/status/完整双流全部在同目录保存；本次只做生产验证，无科学重放。
前置本地 patch 的一次格式拒绝已原样保留；未执行任何远程测试。最后 guard 仅作 AST 解析，未本地导入/运行。
