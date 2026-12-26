# Stage A V1 编译失败与唯一行修复

原受影响两包完整门 h `1a2a7035060-d253-198f4` 退出 **101**；编译器在 `cell_mem_credit_parameters.rs:67` 报 E0631：迭代器给 `&Digest32`，而 `Digest32::is_zero` 方法取值。原参数源为 5,947 B / `c8500fb8a2d22356b9d1408b735d99d5f5d821cfe0de17ab17704cdbbd03bb02`。Nextest 尚未启动，实际 Rust 测试执行为 **0**，不能继承旧报告或称测试失败一项。

原完整 stderr 42,620 B / `79159ab69dd6e45eb6153d4b5bbb5d1f56e54dc20ca5a69932a07d0716bf3fdb`，stdout 0 B。失败 collection h `1a2a70f4282-d253-19b18` 实际 exit 0；旧 12 源、原 runtime 请求/进程证据/日志及两份完整 18,479 路径 frontier 均保留。shared JUnit 不存在，collector 仅作 lstat，未消费旧结果。源及依赖锁未发生变化。

原证据包 `STAGE_A_COMPILE_FAILURE_V1.tar.gz` 为 4,476,006 B / `f97b7f6e4f3a1df603e401927f46d40a3bd37d436ba457cbaf649fb15555254a`。240 成员包括 211 原文件、26 目录和 3 生成说明/清单；9 片按编号拼接恢复原 gzip，全部成员已逐字回读。内部完整成员清单与来源范围由 TRANSFER_INDEX_V1.json 指向；部分其他准备阶段的大重复清单仅列原 pin，不混充包内原件。打包是独立 metadata 作业 `1a2a7195a3c-d253-19c7f`，0 新测试或模型执行。

## V2 源修复与身份

在原失败保全之后，仅把 `.any(Digest32::is_zero)` 改为 `.any(|digest| digest.is_zero())`。实际新参数源 5,955 B / `30cce052e95d13e485aee1e7ac34842827704773cbe2d241a2d970bbdd6d9726`。其余 11 源、6 项依赖/锁、脚本、Nextest 和实际 Rust/Cargo/Just 工具均保持原身份；前后共 28 项守卫只发现这一个预期变化。新源清单为 `7e36d6938c96e36fcd42341bae8bfb1fa5bdbd8191c1b726c78623f5be66f23d`。

V2 后续新完整门使用新 operation key 与 h `1a2a7195a3f-d253-19c80`，原 argv/env/限额不变。此运行的实际终态 exit 0，原日志 summary 为 583 passed / 0 skipped / 172.929 s；独立源/JUnit/六项新测试的归属收档另附后续提交。本失败包不把 V2 源或通过结果替换进 V1。相同 argv/env/cwd 产生相同 request digest，因此 digest 本身不作为源码版本；job ID、实际新源清单、原 UUID 与终态需一起绑定。

## 范围和成本

583 是后续该次完整门的计数，不与旧 545/386 等其他范围的门相加或互换。完整门包含现有 HCSN 数值与保留训练预测回归；collector 自身的 0 新科学调用不表示原完整门没有数值执行。本片没有执行 Stage B 的五项实际 owner 纵向测试。

V1 supervisor 的实时时间区间为 328,174 ms；已释放 systemd unit 无可归属 CPU/RSS/IO 数据，缺项保留 null，不用实时时间冒充单调活跃时间或科学成本。打包在末次索引写入前 493,053,763 ns，另计；不能加到原测试时长后冒称完整测量。
