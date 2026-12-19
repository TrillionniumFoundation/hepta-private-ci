# loaded 跨进程测试结果通道修复

固定原测试源 e8732f21ade84a250128a8cf9a8cb3cf168d1da7 的 GitHub Actions run 50272875469 已完成实际编译和 just test：55 项中 54 项通过，唯一失败为 loaded::tests::distinct_process_load_changes_prediction_and_rolls_back_without_retraining。旧测试在子进程已成功退出后，无法从 libtest stdout 找到行首 tabular-observation 标记。实际日志未保存失败子进程的完整 stdout，因此具体前缀为源码支持的解释，不作为直接观测事实。

本次只修改 loaded_tests.rs 的测试夹具协议：每个真实子进程在载入固定 payload、执行预测并核对 expected 后，create_new 写入独立 observation 文件；父进程等待退出后解析 PID 和预测值，验证 1→7→1、三个不同子进程，以及载入前后 payload 摘要不变。保留真实载入、原 payload pins 和回滚行为，不删除、忽略或放宽失败断言，不改生产预测或训练代码。

原文件 Git 629b36757ff16637cd85030418afead577849dc5；新文件 Git f6481d1868e9930059e7317c2bfc586d37e6c7d2，11137 B，SHA256 10a77c15e18aa4bced1acabec6d54c5e5f4cd1e6b47ba3138f2bfc8fd212c16e。独立静态审阅见同目录 LOADED_HARNESS_FIX_PEER_ZH.md。

此提交发布待执行的新源码。新源码必须和已实现的 owner-terminal→joint 接口一起重新固定完整 workspace source，并运行新的 just test → just fix → just fmt 工程门；旧 E873 的 54/55 结果不能当作本次修复或新 owner 接口已通过。旧失败原件单独保留，不重写为通过结果。新门同时纠正 JUnit 收件路径为 source/codex-rs/target/nextest/local/junit.xml；不会伪造旧运行缺失的 XML。
