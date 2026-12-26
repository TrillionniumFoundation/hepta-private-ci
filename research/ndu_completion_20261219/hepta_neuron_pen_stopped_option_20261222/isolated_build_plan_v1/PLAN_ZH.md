# PEN trace：真实三 crate 隔离构建方案

状态：仅源码与固定计划，未物化、编译或运行。Root 最终批准新目录与有限预算后才能派发。

## 源码闭包

固定研究 ref 5831f971882a1abd851f056bb004de94cd2ea25a 的三个完整 src 树：hepta-neuron 99 文件 / 1106593 B、hepta-infer-core 32 / 457249 B、hepta-types 38 / 327122 B，共 169 / 1890964 B。本次逐件完整读回并算 SHA。91 个显式 path 指令均指向已列原 src；无 build.rs 或外部 include!/include_str!/include_bytes!/env!/option_env! 引用。这是源码闭包核对，不是编译通过。

三个 package Cargo.toml 原字保留。仅覆盖已独审 neuron hcsn_pen_phase.rs/lib.rs，新增唯一 integration test hcsn_pen_trace.rs。原 PEN 模型10664 B、八行数据500 B及说明2047 B均保留。178 文件 / 1930018 B 全映射；没有替代 Digest32、sha2、推理核或模型。无关 QVI fixtures、examples、旧 integration tests 不纳入或宣称通过。

## 新 workspace 身份

新根只列三个真实 members，保留原 version/edition/license/resolver、serde rc/derive、serde_json、sha2、pretty_assertions、lints、dev 与 ci-test。剔除无关成员/patch，因此不称原大 workspace 未改。

新 Cargo.lock 从 Golden 已验6125 B锁投影：删除两个 digital workspace 包，为当前 infer-core 原 manifest 的 dev pretty_assertions 补一项。24 registry 块、版本、checksum 全原字。它是明确的新锁，尚未 Cargo 验证；实际必须 --locked --offline，不能运行时静默再生锁或联网。

24 archives 共2210471 B，固定路径/完整pin来自已发表 Golden plan：18件原v6 cache仅读、6件普通Cargo cache仅读，然后只创建新私有vendor/Cargo home。历史可用不代表当前存在，实际前后全读核验；不写 Native35 或 Golden 原source/target/cache/vendor/输出，无新增下载。

## 原 Owner 与实际门

STAGE_PLAN：一次 compile --no-run、一次完整 --list、三次独立 --exact，5个原Owner。inventory必须恰3名，Cargo JSON唯一产物须同时匹配package/target/src_path/profile及新target路径。之后全阶段锁同一artifact完整pin。

建议沿Golden有限帽：H600/work540/final580、8GiB/CPU200、compile420/list10/每例30、原8GiB读/2GiB新盘/512MiB单产物等；这些待Root批准，不证明一定够用。每命令还受剩余work deadline。沿既有close/kill/drain/wait/ECHILD/group absence/双EOF/完整receipt门，不新造进程Owner。

Root最终指定独立root/target/临时目录；AUTH/H/current profile/产物/结果均null。保存完整current compiler profile首末；已知历史pin64682B/76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4，若不同须明确epoch后继。禁止祖先Cargo配置或环境RUSTFLAGS隐入。

## 限定结论

原3测试共18完整forward尝试、6早期拒绝、9trace、23228 F32 words上界；load软正化、原算术、观察Vec/保存、验证加法/除法与序列化分别收费。实际hit次数/physical price/运行通过仍未知。完整trace已算完8点与decoder，不提供interrupt/resume，也不宣称省下后续计算。不能借此替代Native35/CLI/Native26或一般NDU全局结论。

依据：PEN最终cde669c0d5c14de42d472e9f0344520db825a55e；独审28de50e31c0294b8356a2148b9e3fce76bb78171；Golden实际9207d26de8269ce64c50f7861e61635dc5be1d9a。只借原依赖/Owner来源，不借Golden2/2充本轮3测试。Root已正常发表trace三源d1c91705aead6a68ed77806f51ce77954ab93ed9，候选pins仍原字。
