# CellHead raw Q48 column partials

基线：`ec70fb3a26f3639112c0467bbd89fc0006bdef36`。该变更增加 `CellHeadV1::evaluate_partial` 与 `merge_partials`，把列分片求值接入真实 `SharedFeatureBatchV1` 和原 canonical action digest。

每片保留未加 bias、未截断的 i128 Q48 点积；收到 `[0,input_width)` 的完整、无重叠覆盖后，加一次 bias 并向零截断一次。片段绑定 cell、head、encoder、generation、request、input 与 feature；错配、缺失、重复、重叠、形状和范围错误会被拒绝。

在原许可域 `Q=2^24`、`d<=4096`、`|x|,|w|,|b|<=8Q` 内，绝对累加界为 `2^66+2^51`，i128 足够。2048 列的同号片可达 `2^65`，所以局部 i64 在最终结果可抵消为零时仍可能不够。两片各为 `Q-1` 的反例说明逐片先截断会丢失最终的一单位。先求和再截断在既有双 peer 研究中已验证；本次增加的是一般分片的主线类型接口和回归。

## 原生验证

使用固定基线的完整 `hepta-neuron`、`hepta-infer-core`、`hepta-types` 源码和全部 fixture，建立独立最小 workspace。原三个 crate 的 Cargo.toml 不变。依赖固定为原锁中的 serde 1.0.229、serde_json 1.0.157、sha2 0.10.9、pretty_assertions 1.4.1；隔离锁只裁剪未使用的包，没有引入新版本。

- Linux、Rust 1.96.0；原 `just fmt`、`just fix -p codex-hepta-neuron --offline` 完成，四个目标源码在 fmt 后、fix 后和最终测试时 SHA-256 一致。
- `just test -p codex-hepta-neuron --locked --offline --config-file ../harness-nextest.toml`：303/303 通过，0 跳过。配置保留本地 nextest 超时与重试设置，去除不在最小 workspace 中的其他包过滤项。
- 新增七项测试，包括 210 个确定性分片实例，比较整个 native 输出及 action digest。
- 独立 driver 的 219 个冻结实例与原 `evaluate` 的整个 Result 相同：217 成功输出、2 输出域负例。driver stdout 也与之前独立 Python 整数 oracle 逐字节一致。
- 归档部分为 49 hidden 位置 × 36 实际 edited 词表行；没有新模型调用或全词表新实验。
- `just fix` 保留七个未修改测试文件中的既有 unwrap/expect 警告；新四文件没有这些诊断。此处不宣称整个仓库 Clippy 无警告。

`VALIDATION.json` 记录最终源、冻结输入、输出和日志摘要。完整日志及独立 driver 已随研究附件保留。原 canonical head/action digest 函数逐字未变，已有单体数值循环保持原样。

## 范围

这是原生 crate 接口集成和可审阅候选。当前 producer 仍持有完整 CellHead 和 SharedFeatureBatch；片段字段不可外部构造，也没有网络解码入口。远端 shard 身份认证、计算真实性、只持部分参数的物理 owner、当前授权 frontier、分布式可用性、实际采用及跨主机撤回仍需要单独集成。

generation 相同只说明材料版本相同，不证明该版本此刻仍获授权。生产使用继续依赖 owner 的 registry、lease 和使用时 fence。未运行完整 workspace / Bazel / 所有平台 CI，未激活生产参数；不能从数值一致推导普遍学习收益或全参数 FBSDE 可识别性。
