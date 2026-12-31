# 715eeac 独立资格：真实失败与保留的通过范围

## 固定执行

- source: `715eeac661dd2f7ecabdb610117ea41c7b3f591c`，tree `f92908ee0e695864320bbeb0ba1f9d2f929b5543`；唯一直接 production parent `1c8fd07d2ebb044cb909b44277afbf24723068c4`。
- GitHub push run `52906582492`，attempt 1，job `163793730201`，真实终态 **failure**。未重跑、未改原 SUMMARY。
- 14 个 Python 编排控制实际通过；这是编排控制，不是 Rust case。
- Neuron `trajectory_external_mcp::tests::` 实际 **4/4 passed**，官方 Summary 为 4 tests run / 4 passed / 461 skipped。
- 同源 Codex CLI 实际 build exit 0，411.114324466 s；CLI build 是 0 tests。原 CLI_BINARY 和四次 AFTER 身份随原件保留。
- 其余四个 Agentd 目标均在编译阶段 exit 101；27 个计划 case **没有执行**。不能把它们计为测试失败或测试通过。
- 原全部测试/源码/CLI 门未通过，因此 **just fix 未执行，just fmt 未执行**。POSTPROCESS.patch 为 0 bytes。原锁文件、HEAD/tree 及工作树未变。

## 三项诊断、两个根因

每个 Agentd 目标完整日志均保留相同诊断：

1. `external_mcp_public.rs:139` 的 `bounded` 为 `pub(super)`，而 `external_mcp_capture.rs:20` 尝试以 `pub(crate)` 重导出，产生 E0364；`external_mcp_replay.rs:14` 导入该别名产生 E0603。
2. `external_mcp_capture.rs:133–135` 对上下文 tuple 调用有界 serde 序列化时直接放入 `self.namespace: Digest32`，但该原类型没有 Serialize，产生 E0277。

这是实际编译诊断。原运行没有进入外部工具、MCP、adoption 或 model-only 的对应断言，不能据此判断那些路径的行为是否通过。后继修复须使用明确 wire 表示及合适内部可见性；本证据不修改生产源码、权限、原 profile 或门槛。

## 原件

原 GitHub artifact `18307311486` 为 66,239 bytes，SHA256
`d25a780d5e7b651bcd401920b845541786f93ab2fef0bc35bc5f7ba85a30c981`。
本地实际解 ZIP、检查 CRC，得到 **35/35 原成员**；每个成员 bytes/SHA256 固定在 ARCHIVE_VERIFICATION.json。七个执行回执逐项与完整 raw log 的 bytes/SHA256、source、run、attempt 一致，见 RECEIPT_VERIFICATION.json。零内容重建、零科学/原生重跑。

original/ 目录保留原35件；ORIGINAL_ARTIFACT.zip 为原 ZIP。ACTUAL_JOB.log 为 GitHub 原 job 日志工具返回的完整 UTF-8 文本，未删掉失败、重试或编译信息。ACTUAL_RUN.json、ACTUAL_JOBS.json、ARTIFACTS.json 绑定真实终态。原件和 ZIP 已在本地解码校验后完整保存在 functions store；随后执行环境出现 reconnecting，Git 归档仍使用同一批实际原件。

## 仍未闭合

这不是 31 项通过，不是完整默认七阶段通过，不是历史 Mac 任务回执。bundle-only journal 的 `d18ca70` 是另一固定源码对象，本次没有编译/执行它。原 Agentd 编译缺口及后继范围保持 open，后续固定源的任何成功也不能覆盖本次失败。
