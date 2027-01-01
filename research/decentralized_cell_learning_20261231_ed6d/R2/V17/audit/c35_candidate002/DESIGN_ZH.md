# c35 整合候选 002

本版仅删除 CanonicalIntuitionAdmissionV2 同一 impl 中后加的重复 ready()。保留 main 原有穷尽匹配版本及其 Abstained/SlowPath 分支。重复定义是根任务静态审阅发现的确定编译阻断；原 001 完整保留，没有把它标成曾编译通过。

64 个源文件中恰好 1 个改变，其他 63 个逐字同 001。Native002 的 8 个源、HIA 原程序/ABI 和全部权限/容量/当前性门不变。源码身份与完整 main 差分见 MANIFEST 和 FULL_SOURCE_VS_C35；原十四接缝差分原字节另存 SEMANTIC_SEAMS_001_UNCHANGED.patch。

本版本仍为源码候选，0 Rust 编译/测试/格式、0 HIA、0 科学、0 ref 修改。词法重复声明扫描只用于寻找同类机械合并错误，不替代 Rust 编译。正常完整 checkout、依赖锁更新、五项目门与 hia-native 门仍须实际完成。
