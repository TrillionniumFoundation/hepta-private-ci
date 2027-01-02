# R2 Root 准入

R1 53262756103 / job 164945284359 的原件确认：构建、新 7 项和本次 JUnit 通过；original_list 因继承 CPU hard 85 却要求 130 被 prlimit 拒绝，原 23 项未执行。原失败保留，不 rerun。

Root 审阅原失败报告、完整差异和继承表，并从 21,635 B 原源按三处文字替换重建 21,901 B 新 owner，逐字匹配。其余 15 个固定 Git blob 共 303,997 B 全文读回，原 SHA256 全匹配。

两个 list 独立使用 CPU 5/8、AS 256 MiB、FSIZE 1 MiB、NOFILE 64；父 CPU 80/85 保持。两组真实 run 预算不变，original 仍为 CPU 120/130、AS 4 GiB、FSIZE 16 MiB、NOFILE 512。各维均不超过父 hard 限。新增 list_target_runner 记录字段。

7+23 名单、锁、Rust/nextest 版本、五份 overlay、retries=0、终态/cleanup/EOF 门不改。namespace/schema 兼容保留 v1，交付路径、workflow、任务目录使用 v1r2。用户已授权持续修复验证及自动推送，本次内部准入置 true；expected_before 固定 d5300d1f15541c1861b54f405ea782fcae91d471，仅一次 attempt=1 新资格。尚无 R2 实际结果；不部署、不调用真实 host/provider，不重复科学实验。
