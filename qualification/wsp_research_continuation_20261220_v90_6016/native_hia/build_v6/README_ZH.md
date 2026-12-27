# V6：已安装旧版 proof 契约的显式兼容与实际离线资格

原 V5 一字生命周期已真实提交一次 `hia_verify`：旧 worker 正常完成 Core admission，controller 随后拒绝其报告，因为旧 producer 不产生现代 `native_selection_sha256` 字段。该失败保留为 1 次 verify、0 emit/evaluate/patch/model，不能写成链路已通。V6 仅在编译选择的 `legacy61325-owned-v1` 分支承认明确的旧契约，现代显式 None 摘要、安装身份比对和 native-helper 摘要要求均保留。

## 实现范围

新增私有 Rust 模块绑定完整 10 字段 InstallationProfile、固定 catalogue/worker/backend，拒绝其余 39 个未选择扩展字段。实际 producer 的四件完整 Python 原源码与完整报告、请求和 profile 作为精确 fixtures 随源保存；报告必须恰有 9 个 envelope 字段，checker 必须恰有 6 个字段，未知扩展以及新增 null helper 字段都不能静默归一化。

允许的旧证明分为 Core admission 和同一实现的 native encoding 重推导。验证绑定原 request/profile/source/context/target/property/安装身份；lowering、behavior、混合声明和独立 native 语义精化不在兼容范围，在派发前拒绝。encoding 重推导不冒称独立语义证明。新版显式 None 与已选择 helper 摘要的精确比较作为独立谓词继续覆盖；这些有限测试不构成 live modern runtime 资格。

## 实际结果

原 controller `1a29d64ca35-d253-9a63` 权威 `succeeded / exit 0`，stdout 827 字节、stderr 0、完整持久化。实际 wall 456.59338494809344 秒，13/13 冻结测试名称逐项符合：10 个新增 proof binder 用例、3 个既有完整 catalogue/profile 契约用例。新增用例覆盖原完整报告、六对原域结果的端到端 prepare/report/binder、完整 profile 字段与 absence、未知扩展、现代摘要、request/source/property/target 错配及证明类别边界。两组测试和 binary build 的全部原 stdout/stderr 均按实际 RESULT 逐件核过字节数与 SHA；没有重跑无关 412 项。

二进制 123,507,216 字节、SHA-256 `a93e3bdea5bc0fd94709074ba5c8384449dc75894c135933886cf36efee65e98`，在隔离 qualified-build 目录，正常 file_info 核为 0700、单链接和相同 SHA，未下载或安装。41 个候选文件和既有受保护源前后保持一致。此构建的 HIA、native 参数、模型调用、旧源码/配置/二进制写入均为 0；未运行新一字生命周期，也未证明 3,072 字接合、有效 BA 范数、NDU 或模型质量。

## 来源与复现

`SOURCE_STAGE_BUNDLE.zip` 为实际原始 272,507 字节闭包，SHA-256 `bc8fc56114c377ab34bd9e7768d9980ab23ec3421633e51bb4d5cd8e6c280b01`。44 成员含 41 件完整 overlay/fixtures、driver、协议和索引。`SOURCE_CANDIDATE_MANIFEST.json` 和协议记录每件 overlay 对应的真实 Git 路径、完整来源和 84 个编译期外部输入。固定 base commit `588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1`、tree `4296da4b33b9e0b3c737d1c643cb73d63908d549`，Cargo.lock 与默认 features 不变。

采用 Cargo/Rust 1.95，dev opt0/debug0/incremental0、2 jobs，`cargo test/build --locked --offline`，正常进程上限 2 CPU、8 GiB、nice 15、3900 秒。正常固定 Git checkout 仍可能使用网络，因此不把整个来源获取称为断网构建。缺 Cargo 缓存时不会在线自动下载。

`RESULT.original.json` 和 `finite_tests.stdout` 为完整实际原字。控制回执为非秘密投影。测试中含必要的固定原 InstallationProfile 10 字段，仅为原生产者契约证据，不包含完整私人 runtime 配置、凭据、旧 owner 或二进制。原 V4/V5 失败、此前构建与费用继续分别保留。
