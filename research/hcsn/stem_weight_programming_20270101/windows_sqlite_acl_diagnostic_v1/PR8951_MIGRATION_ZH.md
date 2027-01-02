# PR 8951 合并后一次性入口（尚未执行）

本候选的源码父提交为 `2eadb0889d28bdbdb4121770419dedff8b3efcd4`。它已保留主分支与原 PR 8950 的正常三方聚合内容；本阶段仅更新 Windows 专用 workflow 和其直接输入锁，并附入既有零调度记录及静态检查。

入口严格限定 PR 8951、同仓库 `synchronize`、`before=703718b8808df99c9e36f888d806ea12d1e6aa20`、`run_attempt=1`，实际检出该事件的 PR head。没有 dispatch、重试或 ref 修改。临时输出路径改为 pr8951 标签。

33 个直接输入的路径集合不变。相对原冻结锁，只有 workflow、`codex-rs/utils/hia-native/build.rs` 与 cognitive.store `IMPLEMENTATION_MAP.json` 的字节身份改变，其余 30 项完全相同。新锁把实际聚合源 `2eadb088…`、真实源祖先 `54978922…`/tree `30e0e9e9…` 及既定 84 项 exact_blob 映射身份记录完整；没有修改 Map、放宽来源规则或更改旧探针四项锁。

原 Python 观察器、PowerShell runner、实际用例计数器、原 Rust 测试和 SQLite 拒绝策略均不变。仍是同一新鲜 TEMP 根的初始/末尾观察及一个既有精确 Rust 用例；结果必须由实际 RUN、原始输出与 TEST_EXECUTION 判定，调度绿灯不代替用例计数。

`first_configuration_failure_53269770348/` 保留无 job 的配置失败；`first_preparation_failure_53270144638/` 保留 33 输入前后相同、尚未运行实验 setup/initial/Rust test 的 Windows 准备失败。`unscheduled_dirty_42a425/` 保留其后的 dirty PR 原 JSON 和三份空 run 查询；该事件没有 workflow/job/test 可报告。

`STATIC_PR8951_REBIND.json` 仅记录本地 YAML/JSON、事件边界、锁路径及摘要检查；没有执行 Windows 程序、原测试、闭集扫描器或模型。后续若执行，仅由根代理审阅后的一次普通 CAS 产生，不自动重试；尚不能据此闭合历史共享 TEMP 污染假说。
