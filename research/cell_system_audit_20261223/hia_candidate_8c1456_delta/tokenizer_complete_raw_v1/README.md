# HIA tokenizer 修复完整原件

本目录交付已发布修复 commit `1991b4a27bbe99abb0cf9c2e0ec925537dcc28fb` / PR 8796 的完整原件归档。原 packaging 作业 `1a2a7ea0650-d253-1bcf7` 已权威 exit 0；日志完整持久，索引 COMPLETE，未产生 PACKAGING_FAILURE。归档中保留 16 个原作业、完整 stdout/stderr、六份源码观察、JUnit、原失败回归和已封存的非执行 ELF。

归档共 10,057,735 字节，SHA256 `4c37fd0c5ecea0c8c0f4f07ce12302884543f47178252e050515b311bcfd7522`。按 parts/part-0000.bin 至 part-0020.bin 顺序连接即可恢复 COMPLETE_ORIGINALS.tar.gz；前 20 片各 480,000 字节，末片 457,735 字节。每片上传后 Git 返回的 blob OID 与原索引逐一吻合。完整 tar 有 414 个成员：410 份原件、4 份包装元数据；原文件总 33,416,073 字节。归档逐成员复读与分片重拼核验通过。前后原件清单均为 SHA256 `2de9014a4635b7f221612f05cf525867aed3f0ac9ff2beb48460f731954e4bd4`。

原 Python before 为八项通过和唯一预期 pin 失败，after 为九项通过；原完整 Rust 套件 86 项通过；example 确为 fresh:false；五个 interoperability 情形通过。七载荷经过两个 trait 共 14 次计数，各自通过原单次一秒硬门。2.992941902 秒为它们的累计 burst，累计小于一秒的诊断仍为 false。没有单次延迟分布、生产模型或实际 Memory 消费窗口资格。

完整源修复、tested/post-fix/final 相同字节和既有 lint 警告均保留；fmt 后没有再次测试。打包过程没有新的模型、测试或原生执行。包装计时 801,321,334 ns 止于构建索引，原主管 started→terminal 为 855 ms；二者嵌套，不能相加，更不能当作全部研发成本。

官方 wheel/安装 payload、已撤回 archive 内容、整个 worktree/共享 target、正式研究数据和其他既有大包没有纳入。原 acquisition 的 URL、完整 SHA 和 25 文件身份清单已保留。原测试自行删除的临时夹具没有重建。JSON 原件中的纳秒整数保持原始文本，派生摘要使用十进制字符串。
