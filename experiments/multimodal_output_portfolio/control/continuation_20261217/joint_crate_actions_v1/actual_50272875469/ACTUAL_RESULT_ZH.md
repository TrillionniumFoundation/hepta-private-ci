# 固定 E873：实际联合 crate 工程门，54/55 通过

## 已完成的执行与实际失败

GitHub Actions run 50272875469、job 155059401550、attempt 1，事件提交 e85af9ebb13b8cf3196f0061ab999da97b67c5a1，实际测试源 e8732f21ade84a250128a8cf9a8cb3cf168d1da7、完整树 baf1251583cd220da0e597e4580f5a049231a74e。工程门实际运行于 2026-12-18 11:07:02–11:07:45 UTC。完整原 workspace 的 crate 及依赖成功编译；nextest 报告 55 项测试中 54 项通过、1 项失败、0 项跳过。6 项 joint_entropic 与 6 项 joint_world_model 测试全部通过。

唯一失败为 loaded::tests::distinct_process_load_changes_prediction_and_rolls_back_without_retraining，在 loaded_tests.rs:247 的 expect("observed prediction")。本仓 local nextest profile 自动再试一次，第二次在相同位置失败；这是原配置的同次门内自动重试，不是重新启动工程门。子进程成功退出断言已经通过；旧失败信息没有保留 child stdout，不能声称实际看到了某一种 libtest 前缀。

实际 just test --locked -p codex-hepta-bellman-operator 退出 100，进程组已不在；fmt 没有进入。最终 diff/status/exit 检查均退出 0、原源码工作树干净。accepted=false、tests_passed=false、fmt_exit_zero=false。聚合已回收 CPU 42.729091 秒，发布前 wall 42.515098718 秒；child 峰值 RSS 398118912 B，各 RSS 峰值不能相加当并发实测。工具与各命令原件见 execution_receipt.json 及完整 ZIP。旧门不覆盖随后新增的 4 项 owner-terminal→joint 测试。

## 接收端完整性

原 Actions artifact 17221075519，ZIP 574682 B，SHA256 6b0a1f2c50a549b32046119869489f89d3b3d2938f6be9f128c280b81d1fc565，Git blob b44d1dde39a9c6f41086f02a16e45896200f2134。接收端实际核验 97 个成员 CRC，manifest 声明的 91 个文件均与大小、SHA256、Git blob 匹配。完整原包和选出的原始 receipt/test stderr 同时保留；RECEIVING_VERIFICATION.json 记录实际逐件核验。临时下载授权 URL 不进入仓库。

ZIP 内确实没有 JUnit/XML。独立审阅按 nextest 0.9.143 固定源核得 store 相对 workspace 根，因此新门应收 source/codex-rs/target/nextest/local/junit.xml；旧 collector 所取 out/work/target 路径不正确。这里直接引用原 test stderr 的 55 项统计，不补造旧 XML，不用缺 XML 否认实际编译与测试。

## 已推进的后续

跨进程测试协议修复已发布在 bc450909458a68e53d38d0dfb5d0023eb1411456：每个子进程 create_new 写独立观测文件，父进程验证真实 PID、1→7→1 预测及 payload 不变。旧断言和真实载入保留。修复与新的 owner-terminal 接口需要以新固定 source 运行一次完整 just test → just fix → just fmt，并保存格式化前后身份；本页只记录上述旧源真实结果，不把静态修复当成通过。
