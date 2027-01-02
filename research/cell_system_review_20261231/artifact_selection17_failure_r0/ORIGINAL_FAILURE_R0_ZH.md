# Artifact-selection17 首次资格：原始失败与下一修复范围

## 原始结果

[原 run 53304223597](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53304223597) 的 attempt 1、job 165076687394 在执行阶段失败。控制提交为 `b987e0703a9bc942e70d8ec011eadf9305238905`，固定生产源码基线为 `dcf5832b31b24b0d8463a5d5b29901f5515d0f44`。原任务未重新执行。

前七条命令，包括 `just fmt`、Cargo metadata 与 `just fix -p codex-hepta-intelligence-eval --locked --offline --no-default-features`，均实际退出 0，原进程组均已关闭。Clippy 日志报告对既有 `structural_comparison_tests.rs` 作了两处修复。原候选仅允许四个文件变化，因此后续完整源码检查以该文件 `git_blob` 不匹配拒绝继续。

**17 项目标测试的实际运行数为 0；此次资格失败。** 这不是目标测试失败，也不能以编译或 Clippy 成功替代测试资格。原 worker 到失败为 72.666835633 秒，外层到发布前为 72.87711378400002 秒；原服务退出 1，cgroup 已观察为空。没有新增 HIA 调用。

## 完整保管与已知缺口

原 artifact 18467863719 为 13,601,945 B，SHA-256 为 `bfd1047e3b608c6147ece40cefeb7c95be3187d82fc99ea249ad014a7ee2d70f`。72 个原成员全部读完并核对 CRC 与 SHA-256，完整工作流、协议和输入胶囊与已发布控制逐字相等。原 jobs、日志、artifact 元数据、原 ZIP 与读取记录保存在私密原件中；公开仓库仅收录此结论、可审阅的读取器和机器结果。

原 `fmt_initial` 的完整四源末态及差分仍在。`scoped_fix` 后的盘点先于捕获而抛错，因此**原归档没有那两处 lint 修复后的完整文件字节或差分**。本轮不猜测、不重构旧实际输出。

后继采用新身份，使用已保存的真实 `fmt_initial` 四源末态与固定基线中完整的 `structural_comparison_tests.rs` 第五源；保留原 17 项，再纳入该既有测试文件的三个精确用例，共 20 项。后继应先记录本次实际完整变更，再拒绝任何超出五文件范围的修改。它仍须保持原锁、完整源码、执行文件、进程组、资源上限和原始输出检查。发布本报告时后继尚未执行。

## 读取器范围

`read_original_failure_r0.py` 只读取原保存件；原 ZIP 和控制源目录由保管包提供。它验证原失败和来源，不执行候选、编译器、测试或模型。机器结果见 `ORIGINAL_FAILURE_READBACK_R0.json`。读取成功不改变原资格失败状态。
