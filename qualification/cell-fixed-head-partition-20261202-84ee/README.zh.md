# #7926 固定 Cell 头本地分区：原生包资格记录

**环境记录更正：实际 test/fix 工具链为 Rust/Cargo 1.96.0。**
初始 `environment.json` 在 `codex-rs` 之外查询版本，记录成主机默认 1.95.0。
原始文件与测试日志保留；[environment-correction](environment-correction/README.zh.md)
用固定 toolchain、明确工作目录的查询及两套专用 target 的实际编译器缓存明确
替代这两项版本描述，也覆盖 #7956 的同类元数据错误。256/260 项测试结果不变。

这份记录补上 #7926 的原生编译与包测试执行证据。被测源码精确固定为
`e74adcb76798ae45e5a03ce026c97648ba42367d`，来自
`research/cell-head-local-partition-20261201-fadf`。本提交只增加证据文件，
不改变候选实现和接受门槛。

## 执行及结果

在 desktop 的独立 checkout 中，以 4 个构建任务、4 个测试线程和独立
`CARGO_TARGET_DIR` 运行：

```sh
just test -p codex-hepta-neuron --offline --test-threads 4
```

原始 nextest 末行是：

```text
Summary [  28.914s] 256 tests run: 256 passed, 0 skipped
```

命令退出码为 0，包含构建的外层计时为 49.764042207971215 秒。该计时是
本次资格命令的经过时间，未执行训练或速度对照，不能作训练加速证据。
运行前后检查了整个 `codex-rs/hepta-neuron/` 下 96 个已跟踪路径的
SHA256，全部字节保持一致。测试后唯一未跟踪路径为本次独立构建目录。

工具链为 Rust/Cargo 1.96.0、cargo-nextest 0.9.137、just 1.51.0，
具体编译器证据见 [environment-correction](environment-correction/README.zh.md)；
初始主机查询和内核记录仍保留在 [environment.json](environment.json)。当前 local profile
没有生成 JUnit XML；完整原生输出已无损压缩保留，未用自制 XML 替代。

## #7926 新增的六个测试均真实执行

- 全部输出行、bias 与 abstain 边界保持一致。
- 分区必须覆盖每个准确区间及 slot，恰好一次。
- 原有身份拒绝规则及分区上界保持有效。
- 构造器对前缀整数安全证明所需的上界仍生效。
- 不均匀分区和最终有符号截断与原实现逐位一致。
- 大的未舍入局部和可以在归并时抵消，无提前 i64 截断或输出裁剪。

具体测试名、每项 PASS 及其余 250 项结果均在
[native-tests.log.gz](native-tests.log.gz)。

## 证据绑定

| 文件 | 用途 |
| --- | --- |
| [source-manifest.json](source-manifest.json) | 被测 Git SHA 与 96 个包路径内容哈希 |
| [native-tests-summary.json](native-tests-summary.json) | 原始命令、退出码、外层时间、源文件未变化及原始日志 SHA256 |
| [native-tests.log.gz](native-tests.log.gz) | 原始构建和 nextest 输出的无损压缩 |
| [environment.json](environment.json) | 运行环境、工具链及测试后 Git 状态 |
| [SHA256SUMS.json](SHA256SUMS.json) | 本目录实际提交文件的 SHA256 |

解压后的日志 SHA256 必须为
`61d469fb5cf481da2d54d40b2c0c492511ee581dde477e79babfcbca43c40713`。

## 解释边界

该候选实现是在同一进程中对固定 Q24 仿射头执行 1/2/4 份列分区和
精确归并。测试闭合的是该包在此精确源码上的编译、行为与回归资格。
它没有执行跨机器 RPC，也没有测得通信成本、分布式吞吐或训练质量，
不能据此宣称学得新 Circuit、共享用户知识，或达到 proof-of-useful-work。
