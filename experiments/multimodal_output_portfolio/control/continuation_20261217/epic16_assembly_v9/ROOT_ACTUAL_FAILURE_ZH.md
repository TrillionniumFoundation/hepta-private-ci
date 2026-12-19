# ROOT：V9 首次正常装配的实际拒绝与定位

V9 已按冻结 PROCESS 首次正常执行；job 1a28c476652-774e-71b3，request digest 12f554137bf329f3361969e3b7ecfb2a5f89848d6eada4976d28733ebdf8cb67。
实际状态 failed / exit1；完整 stdout 4271 B、stderr 0 B，终态与日志均完整、持久。没有自动重试。
源码和来源图均先正常 create-only 写入，再按原版本完整 binary_read，实际字节与 CREATE payload、SHA 完全相同。
原 START 的宽 u64 request_fingerprint 原字保留，未以 JS Number 重串。

## 已取得的实际结果

CPU 0.148872 s、worker wall 0.12951536709442735 s、RSS 23478272 B。
真实 cgroup memory.max=1073741824，cpu.max=100000 100000；冻结 outer900/shared840 未放宽。
error.code=EXTERNALLY_BOUND_COMPLETE_ORIGINAL_REQUIRED；objects为空、model_loaded=false、science_executed=false、network_requests=0。
已有8个 evidence文件136993 B；加实际 receipt4271 B共9文件141264 B，全由正常read_multiple_files完整取回。
每件 bytes/SHA/Git 与保存的 evidence相符；receipt正文逐字等同完整stdout。完整接收索引19bf14c2c18dd8e97a7950f9f44fa21e3a5a83fa。
这是失败原件的完整接收，不是16视频成功装配；没有声称P/E已准入。

## 首个具体根因

共享图 copy_original 的首行调用 pin_required；该函数只接受 bytes/sha256/git_blob 三键。
第一份phase10原receipt ba71174f5998b42da7199b86f83d64fc85a3249f的source/helper/plan均为这三键，prefix_receipt还带stat七元观测。
该历史观测对应相同完整prefix identity；额外stat字段使严格三键门先拒绝，尚未进入视频写入。
修复必须在明确的历史观测边界验证允许的附加字段，再提取三字段内容身份；原始receipt和stat保持原字保存，外部pin_required仍严格。
后续V10还须逐全部固定原receipt检查实际被消费的identity形状，避免只修首个命中。
旧V9失败与prepared合同/两路静审均保留；静审通过只能覆盖其明确范围，实际错误不能覆盖成成功。

## 后续边界

V10使用新的冻结源码、精确delta、新独立key和新目录；不重放或覆盖此失败attempt。
单源65536 B、单元数据262144 B、聚合1MiB与原资源上限保持，预算重新对照。
此提交主要机械保留实际原件及已冻结源码快照；没有执行新科学实验、HIA候选或再次ASM。
