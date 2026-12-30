# 原生 QVI PhaseFields 的附加采集接口

## 当前状态

Root 已完成源码审阅和独立静态构建：编译返回 0，原生源码前缀与编译器前后保持一致，产物为 1301424 字节的静态 x86-64 二进制。完整构建事实见 `ROOT_BUILD_RECEIPT.json`。R368 已经正常 Colab 完成一次 fresh 构造、105 字段采集和完整收集/release；保存位核验 124 项零失败，其中 3 项明确为 receipt-only。Root 独立核对 105 位往返及 88 字节 physical header，实际结果见 `../../../docs/research/ndu_closure_r368/native_fields_actual/ROOT_ACTUAL_JOIN.json`。归档合同中的 SOURCE_ONLY 状态保留其原始冻结含义。接口为既有完整曲线界补齐可审阅的常数来源，不改变 native v1.2.1 的 196 曲线/1920 检查菜单。

生产同义对象仍为完整 Rust `Model::forward`。基线 commit 为 `85f378d4738b655294ff3b31647a2817ba87232c`，文件 `codex-rs/hepta-neuron/src/hcsn_qvi.rs`，blob `2494aed61430e9b3b712dd669d8b1e8de253cc67`，18313 B / SHA256 `dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28`。完整 before 与 after 均随源码归档保留。

较早 native 二阶导数有限菜单及其独立保存审计以索引 blob `0950b9833e24ee8473ffbe1067204fe0f1a34b4b` 为据。本包新增字段实际执行另有完整正常来源：请求 `ndu-native-field-capture-r368-282018-colab-v1`，adapter `ce491a40-5621-4c25-90f4-4c1ff6a2e205`；`NATIVE_FIELDS.json` 5784 B / SHA256 `8b59b936dec9aa510584f9aa5d267ae8233c1c865345f8016cde83bbee6ac209`。两次运行身份不互相替代。

## 两种采集对象必须区分

`certificate_snapshot::from_model(&Model)` 对传入的**当前存活 Model** 内部字段作 f64 位拷贝，不调用构造器、exp、forward 或导数例程。未来如需证明某次模型调用确实使用了某组系数，应在该对象仍存活时调用这个接口，并保持对象/执行身份的正常来源关联。

`certificate_snapshot::capture_fresh()` 调用一次原生 `PhaseFields::new()`，取得**新构造实例**的字段。本包独立采集器只调用这一入口；不构造 Model，不计算 gain，不运行 forward 或导数。输出明确写 `prior_native_run_field_identity_claimed=false`。它不能恢复已释放旧 Colab 进程中未保存的字段，也不能因同一源函数名称就声明所有旧编译/运行环境的系数逐位相同。

这两个入口共享一个只复制字段的私有函数。增加 `from_model` 是为后续实例绑定提供接口；本次 standalone 模式不声称使用了该路径。

## 完整字段合同

按固定顺序记录 105 个 f64：

| 组 | 数量 | 顺序 |
|---|---:|---|
| 物理常数 | 11 | mu, sigma, rate, q, reset, tau, low, high, relax, length, spacing |
| 派生/字段标量 | 6 | span, dt, k, call_scale, delta, missing |
| call | 40 | 原数组索引 0..39 |
| psi | 40 | 原数组索引 0..39 |
| waiting | 8 | 原数组索引 0..7 |

每个值同时保存 exact hexadecimal floating string 和完整 16 位十六进制 u64 位模式，包含符号、指数和尾数。正常数编码为 `[-]0x1.mantissap(exp-1023)`，零与次正规数为 `[-]0x0.mantissap-1022`；尾数固定 13 个 hex digits。遇到非有限值即失败，不进行截断或替换。独立 Python 核验器以 `float.fromhex` 加 `struct.pack` 还原位模式，逐项核对 105 个值，并与冻结 .hcsnq 文件的 88 字节 physical header 接合。

输出 schema 与既有 `kernel_certificate.pinned_field_real_lift` 兼容：
`hepta.qvi.native-frozen-fields.v1`。
保留额外来源字段，不用 snapshot 中自报的 source SHA 代替 Root 对源、构建、二进制和正常收集结果的外部关联。

## 源码与状态改变

`STAGE_FIELDS_SOURCE.py` 只在新目录生成构建源。它验证原生 before 的完整字节，只在尾部增加以下 67 字节（含空行）：

```rust
#[path = "certificate_snapshot.rs"]
pub mod certificate_snapshot;
```

staged native 全文 18380 B / SHA256 `cd487fb910f2009c1354a077506d4f61406049715e2ac7e74da4cfed6fd68286`。所有原 forward、状态、观察、B3 和参数逻辑的原字节前缀完全保留。stager 不写原生输入文件，不修改仓库 ref，不编译或执行任何候选。追加模块仅出现在这个新构建目录。

新增 Rust 文件只有 `certificate_snapshot.rs` 和 `collect_fields.rs`，使用标准库，无新 crate 或安装步骤。Python stager 与 saved verifier 仅使用标准库。

## Root 正常资格命令

先全文审阅本包并接正常构建/执行入口，再在选定的独立构建目录进行：

```text
python3 STAGE_FIELDS_SOURCE.py \
  --native-input /EXACT_PINNED_NATIVE_SOURCE/hcsn_qvi.rs \
  --package-root /THIS_REVIEWED_PACKAGE \
  --stage /FRESH_FIELD_COLLECTOR_BUILD

rustc --edition=2021 -O -C strip=symbols \
  -C target-feature=+crt-static -C target-cpu=x86-64 \
  --crate-name qvi_fields_collect /FRESH_FIELD_COLLECTOR_BUILD/collect_fields.rs \
  -o /FRESH_FIELD_COLLECTOR_BUILD/qvi_fields_collect
```

以上是正常构建命令模板，不是已运行命令或 provider 绕行方案。使用 Root 已确认的现有 target；若 target 不可用则保留构建失败，不安装或改变原 profile。保存实际 rustc 版本、完整 argv、全部编译 stdout/stderr、源前后 pins、二进制完整长度/hash，以及正常 cloud 输入关联。

正常采集调用只有一次：

```text
/FULLY_PINNED_PREBUILT_BINARY/qvi_fields_collect /FRESH_OUTPUT/NATIVE_FIELDS.json
```

collector 输出上限固定 16 KiB，create_new 写入、sync_all、完整字节回读；不覆盖既有文件。source-level 回执计一次 fresh constructor，0 Model、0 forward、0 derivative、0 training、0 sampling、0 provider。实际构造器源码包含 1 个 sqrt、42 个 exp_m1、49 个 exp 调用位置/展开次数；编译器可内联或常量折叠，这不是硬件调用计数声明。

Root 正常收回后，用实际 byte length / SHA256 显式传给保存核验器：

```text
python3 VERIFY_FIELDS_SAVED.py \
  --snapshot /COLLECTED/NATIVE_FIELDS.json \
  --snapshot-bytes ACTUAL_COLLECTED_BYTES \
  --snapshot-sha256 ACTUAL_COLLECTED_SHA256 \
  --model-fixture /PINNED_SOURCE/fixtures/teacher.hcsnq \
  --output /FRESH_OUTPUT/FIELDS_SAVED_AUDIT.json
```

完整成功路径应产生 124 行检查，其中 105 行是独立 hex-to-bits 核对，3 行来源/调用声明明确标为 receipt-only。该数字最初是源码固定合同；R368 实际保存核验已经得到 124 项零失败、3 项 receipt-only，原冻结合同仍保留 SOURCE_ONLY 历史状态。任何失败保留全部行、错误类型与消息，状态为失败或不完整；禁止把缺失字段补成猜测值。

## 接入 whole-curve 证书

Root 已审阅的五模块 whole-curve 入口和 canonical Q1–Q10 证明不在本包改写。其原证明 blob 为 `bacf8d7e406eccaa96143689d606fec07c01b75b`，原完整 SOURCE_ONLY 包为 `2007639302ac0f0ef3ae38107e731451caa674d3`。

`--intended-real-spec` 使用理想有理物理规格，完全独立于本采集器。它不能标为实际冻结字段模式。

`--frozen-fields` 只能在实际字段已正常收回、外部长度/hash 已取得、源/构建/运行关联已接合后使用。本采集器的 fresh 模式使证书对象成为“该新快照所定义的固定系数实数图”；必须保留旧运行字段身份未证明这一范围。若要把证书绑定到一个具体生产 Model，可使用 `from_model` 采集同一实例；跨整个更新路径保持字段固定或证明所有重建实例的系数相同，仍是实现合同的一部分。

保存字段核验器的成功状态特意保留 `EXTERNAL_BUILD_JOIN_REQUIRED`。常量位一致不能证明浮点/libm 的导数误差，也不能把 f64 程序当成一个处处 C2 的实函数。snapshot 的 `floating_or_libm_error_certificate` 继续为 null。

物理常数在原 166 参数合同下固定。若以后训练 sigma、rate、reset 等物理参数，则 k、call_scale、数组系数以及 dt/span 等的参数导数和二阶交叉项必须另行提供；当前常数字段快照不能替代它们。encoder、anchor、受控 law、joint output covariance 与全局 NDU 的未闭合条件也保持不变。

## 发布划分

建议普通新源码目录为 `tools/hcsn/qvi_field_snapshot_v1/`。四个新源文件是完整自然模块，合计少于 499 行，可作为一个逻辑源码提交。README、合同与 pins 可另作一个文档提交。完整 541 行 before 与 544 行 after 仅保存在不可变源码归档/Library，不重复作为普通新增源文件提交；生产文件不需要为本 standalone 构建作直接修改。

原冻结源码包不含实际字段样本；新增实际字段、完整保存核验、构建/运行/收集接合与私有证据分别保存在 R368 actual 目录及对应 Library 包。字段采集未执行 Model/forward/derivative/training。
