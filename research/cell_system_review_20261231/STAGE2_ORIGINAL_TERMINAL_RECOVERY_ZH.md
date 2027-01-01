# Stage2 原终态恢复

原唯一执行已恢复为 **exit100：942 run、928 passed、14 failed，另7 skipped**。完整905B stdout与236366B stderr按原字节偏移全部取回，外层没有timeout、cancel或retry。旧文档的 launched/unobserved 现由本记录更新；恢复没有重跑测试。[机器记录](STAGE2_ORIGINAL_TERMINAL_RECOVERY.json)列出34份overlay、4项构建输入、完整失败名称和原来源身份。

固定源码为9e729709548e47714dac2fb6bd0cd24b0893f2f8加34overlay，stage基础5a39f8609ba5156515c840f826b86f1e5830f970。原fmt exit0、1.5425019168760628秒；三crate test命令exit100、414.7832624169532秒，nextest summary112.129秒。构建输入及受测overlay未变。14个失败均保留TRY1/TRY2；测试数、尝试数和摘要重复名称不累加。

## 十二项目录 fixture

五个测试文件把macOS TempDir路径直接交给要求canonical的fleet/learning descriptor/checkpoint。最小候选五文件+8/−4，只canonicalize已存在、由测试持有的父目录，再派生目标文件。TempDir生命周期、原断言和生产规则不变。后续新隔离source/target仅选12个原失败名称，禁用retry；验收12项全部实际PASS且无所选项skip/ignored/缺失，其余未选项的raw filtered/skipped照实保留。结果另行验收。

## 两项旧外部 worker

冻结parser和原两测试均已全文审读，当前源码支持hcsn-lattice-query与hcsn-stopping-comparison。恢复检查发现旧fallback worker为73,977,456B，SHA256 948b953553d011dc61d1e7fd9431a90c5d501ff10c2d4ce58f3c16d7583c0845，不含两个profile，depfile对应旧CLI源。原request没pin worker；历史继承env不完整，不能以当前env为空证明当时为空。

新资格将从同一冻结源构建独立worker，核Cargo报告的路径/真实SHA/profile，再显式HEPTA_TEST_LATTICE_WORKER_EXE绑定，只跑原两项exact测试。生产parser和测试断言不改。

## 结果边界

原928通过、14失败和之后两个修复组是不同执行。不能累计成一次942/942，更不能转授[PR8921](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8921)或[PR8922](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8922)资格。这两项源码候选仍需自己的Rust门。
