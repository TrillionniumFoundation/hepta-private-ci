# Worker v10 固定源码交付

本包只准备原40项的下一次有界运行。v9的13份完整失败原件与实际成功cache隔离r2分别绑定；v10实际结果为空。Root独占normal-ref发布、物化、AUTH和H。

- 原v6 checkout/cache/target复用，原MODULES只读；仅observed_path_tests.rs增加明确macro导入34 B，完整10461/110391927 B树仍需真实核。
- 原Owner/锁文件/default features/十命令/40精确名称不变；encoder8和薄caller4排除。
- 当前六名metadata先保存再比较；原全cache SHA/nlink末门保留。offline不保证Cargo不新建hardlink，实际编译结果与关闭结果分列。
- 新12根纳入同20/12GiB帽。retained基线取本v10首个完整观察，不重写v9失败metadata。
- 运行payload62+freeze1，BOOT连原独立Owner共64读；原4MiB/64帽不变。
- 核心patch单件459行；metadata patch按450行顺序分片，必须拼接全字节后作exact正反重构。旧core/index已冻结，不是可单独启动的请求。
- 原SOURCE_SELECTION有固定不可变blob及实际输入pin，但父map没有该单件normal-ref locator；NORMAL_REF_REUSE明确保留null。Root可把同769 B原文正常发布，不能编造来源路径。
- SOURCE_MANIFEST不自指；DELIVERY_INDEX汇总所有新源码/支持文件、重用原blob和唯一请求模板。尚未运行任何v10代码。
