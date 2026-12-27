# 应用资格 V1：私有输入容量口径补充

保留原 EXECUTION_PLAN_V1.json 与 SOURCE_MANIFEST_V1.json 原字节。计划字段 single_private_input_cap_bytes=4,194,304 和 total_private_input_cap_bytes=8,388,608 表示本任务主动采用的更严拒绝上限，不表示当前 HeptaRuntime release 的全局最大容量。根代理最新只读发现指出当前总私有输入上限为64 MiB；本片不会因此增大输入、改变profile或提高继承限额。两份实际输入仍只允许已固定120,102 B包与≤16,384 B根scope文件，总量≤136,486 B。

本次正常plan必须另行保留实际release/profile/ready与最终input摘要；此前build时点的readiness和旧容量观察不能代替本次计划。原FSIZE=4 MiB是独立的实际进程文件限额，不能与private-input总容量混为一谈。此补充不改变370行云包装、17科学源、220+6、120秒子资格或16 MiB原资格目录界。0应用/编译/数值执行。
