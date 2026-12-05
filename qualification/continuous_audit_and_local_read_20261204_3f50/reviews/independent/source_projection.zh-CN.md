# 完整 LocalRead 后继投影与 formatter 输入独立核验

**结论：MATCHED，SOURCE_ONLY。** 两份新目录中的完整层投影和 formatter 输入相互一致；没有发现前像遗漏、源正文身份不符、旧层丢失或支持件回退。未安装源码、未执行作者脚本、formatter、Cargo、Bazel、项目测试或模型。当前远端源码在先前 UNKNOWN 后的状态仍未断言。

## 核验范围

独立校验从最后已核的 10,337 行 `652ab2c6…` 记录输入开始，读取 19 个实际冻结 manifest、全部声明 before/after 正文及完整 patch。共核 174 行、11,992,065 B 前后像；每个正文的大小、SHA-256、Git blob、mode 都与 manifest 一致。每个 hunk 按原 old/new 坐标和完整上下文回构，没有 fuzz、offset 或相似文本搜索。

前 12 层的全部 132 行、原 V4 layer record、每层中间 digest 和最终 V4 全表均与原件完全相等。追加的是 CAS 2 路径、OneHot numerical/B1/B2/B3/B4 五层、Hepta LocalRead export 9 路径。交叠文件始终以刚完成的前层实际 after 作为下一层 before；新增文件仅声称在已记录父表中缺席，实际安装仍须按原控制重查。

| 项目 | 独立核验结果 |
|---|---:|
| 层数 / 声明行数 | 19 / 174 |
| 原 V4 层数 / 行数 | 12 / 132，全部保留 |
| 最终不同 overlay 路径 | 119 |
| 其中 Rust / 非 Rust | 117 / 2 |
| 相对记录基线新增路径 | 52 |
| 完整记录投影文件 / 字节 | 10,389 / 108,736,652 |
| Rust formatter 输入 / 字节 | 117 / 3,707,785 |
| formatter 支持件 | 13 |

最终 logical SHA-256 为 `d89da37a1a3f502754ce80d7258d6bbf147f6c5a77ab8e31cefa7c027b4011e9`。119 路径以外的记录输入全部保持基线身份。这是完整**已记录输入集合**的投影，不是新扫描的当前远端 workspace、完整仓库 Git tree 或编译资格。

## Formatter 与依赖上下文

实际压缩 packet 为 1,201,484 B，SHA `2064b857490258bf7b548fdcb1775add100e76ff8ca53e7638cd087b8c75f8ca`。两片 900,000 + 301,484 B 的偏移、各片 SHA 和逐字拼合均核实；解压 5,176,857 B。嵌入的 source manifest 与独立文件完全相同。

所有 117 个 base64 解码 Rust 正文逐字等最终实际 overlay；它们的 flattened before 等记录基线，after/last_layer 等逐层最终结果。13 supports 恰为 AGENTS、原 format.py、workspace Cargo、toolchain、rustfmt，以及这 8 个受影响 package 的 Cargo。原 12 件来源与已保留 formatter packet/实际后继逐项一致，新 Contracts Cargo 也逐正文匹配投影。

- Contracts Cargo：946 B，`aea1dc99aee81bcabf8c8515f3ccfcdbe20cae9334720da298d2092dc9b9db92`。
- Worker Cargo：1,582 B，`b9afb13b30b0df41a97c0d57e7ec1970ab005cad0d9780c98f3fc41d61fe5a13`。
- Cargo.lock：421,195 B，`334629d5d50269bdcf9ae7f8679d6c2e7890279fa1d9bf3ecaac693f400c1170`。

两个非 Rust overlay 是 Worker Cargo 和 Cargo.lock；Cargo.lock 保留在完整投影上下文中，**不是**第 14 个 formatter support。实际 TOML 静态解析确认 Worker 的 pretty_assertions workspace 边存在，workspace 与 lock 都为 1.4.1，Worker lock package 也有该边。此检查没有执行 Cargo resolver，不给完整依赖图或 Bazel 门赋予通过。

## 资格与原门

13 个 OneHot 声明与实际最终测试文件大小/SHA/blob 及函数定义逐项匹配，仍为 `NOT_DISCOVERED_NOT_RUN`。其 metadata 明确保留原完整 package 命令、ignored 和 crash-parent 合同。此次两个数据目录没有执行门或改变旧门；实际 formatter 选择、完整 initial/final 格式、原测试、fix、依赖/Bazel要求继续由原控制和 sole runner承担。

原 B1/B2 OPEN 只能由显式 B4 源层追加关闭；本投影没有重判旧原件。Hepta LocalRead exporter 仍严格 Dual-only，数值 OneHot 并未因此成为 Worker FitPlan 或可冒用的 export profile。所有原 FAIL/UNKNOWN、生产 bootstrap/issuer 边界与无继承资格均保留。

本次不重复审阅所有旧业务函数；完整读的是组合/输入生成逻辑、字段和声明合同，并独立核所有声明源码字节和补丁。详细路径与逐层证据在 READBACK.json。持久小包保存审查及精确输入元数据，不重复包装整个源码仓库或 formatter 大 packet。
