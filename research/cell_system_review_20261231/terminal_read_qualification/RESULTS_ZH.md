# TerminalRead：原 owner 借用视图的实际限定资格

## 结论与范围

本轮唯一限定执行已取得权威外层 exit 0；七个阶段全部成功，日志完整。infer-core 库实际运行 **122 个用例，122 PASS**；两个 Agentd capture 集成目标实际运行 **2 个用例，2 PASS**。七个新增 TerminalRead 用例全部各运行一次，无重试、无所选用例跳过。原 core 汇总仍有 **1 个既有显式 ignored 历史测量用例**，本报告保留这一事实，不将其写成全 crate 零跳过。

资格输入是固定 `9e729709548e47714dac2fb6bd0cd24b0893f2f8` 的原工作区及此前冻结的阶段组合，加上本次五文件候选；它**不是 clean current-main 整合资格**。阶段组合的完整 34 项前后格式化索引为 Git blob `064e720d6c5b09beced4d1a659e1eec18e4b57af`。本次原始候选为 `338df50175d7b2118f26f8c48e97c5d3a11520ac`，执行协议为 `d1cec3972d7f0ca0b4316e9f4e22292658c0935f`。

## 本次实际检查了什么

新增类型从原 Native owner 借用 terminal record、dispatch、output 及 capture 状态；调用者不能用裸记录构造它。测试覆盖原请求的只读借用、真实文件写入失败后的 poison、缺失或非 terminal 状态、后续独立终态 B 对原 A 的影响、真实 usage revision 使旧 capture 失效，以及关闭原文件后重开的 pending/response 保留。失败、取消和权限丢失仍是原始历史事实，不会被只读视图改成成功或新增执行许可。

两项 Agentd 集成沿用真实的 source-built Codex、原 driver/journal/cold recovery 路径及既有本地测试 transport。实际断言包括 journal 先于 observer、冷恢复不再次提交或追加，以及原 outcome ACK 的保留。它们没有证明外部模型质量、生产 provider 可达性、关系采用资格或全系统 RSI。

## 执行与证据

| 阶段 | 真实终态 | 阶段耗时（秒） |
|---|---:|---:|
| 独立复制原源 | 0 | 0.976045 |
| 首次 just fmt | 0 | 2.274929 |
| infer-core 库测试 | 0，122 PASS | 41.126595 |
| 同源 Codex 构建 | 0 | 515.140509 |
| 两项 capture 集成 | 0，2 PASS | 299.787327 |
| 两 crate scoped just fix | 0 | 215.563856 |
| 最终 just fmt | 0 | 1.191902 |

外层记录耗时为 1086.018324 秒；这与 nextest 的纯测试计时分开：core 汇总 25.589 秒，capture 汇总 2.083 秒。执行采用原锁文件、Rust 1.96.0、offline、两编译/测试并发、零重试，独立初始空构建目录。实际保存日志 261,317 字节；原冻结上限为 7,200 秒和 16 MiB。没有新科学实验或外部 provider 作业。

core JUnit 的 UUID 为 `10fa8a27-cdc8-465e-8d12-8e875efdf574`，25,193 字节，SHA-256 `53d81fb2fed9cdc8980d9e7473422244214b86a4c8dcad7d929784b05acd051a`。capture JUnit 的 UUID 为 `af9ffe4c-4fd8-4d55-bbaf-c29e303cb24b`，983 字节，SHA-256 `d7dbf423774a35f31c14d52465fec1a56c5092462cb26f2a65603af9fa94fdb0`。机器结果保存全部 122+2 个名称，并独立核对无重复、所选无 failure/error/skip、七个新用例和两个集成用例各出现一次。

既有 ignored 用例位于 `codex-rs/hepta-infer-core/src/durable_history_tests.rs`，名称为 `bounded_single_writer_history_emits_append_update_recovery_memory_and_disk_curve`，原标注为 `explicit bounded real-filesystem history measurement`。本次未执行它。

## 格式、lint 与最终源身份

首次格式化仅改变两个新增文件 `native_terminal_read.rs` 和 `native_terminal_read_tests.rs` 的排版。已完整审读 11,281 字节差异，SHA-256 为 `788b4671934dc68d496118a552f73edd66a46e931d014c28199271fcbf399029`。随后的 scoped fix 和最终 fmt 都没有改变源文件，因此最终五文件与受测输入逐字相同。原源 10,807 项 inventory 前后均为 `fcd28949a6421f6f9e9828449bda91fdbb9b908ae586ee6b1003ebc3e282a5c4`；受测及最终 inventory 均为 `1e7425454365a68d1e496154b4a88584a0817f4b0cb072f1da9dae2bcfae8752`。

独立只读复核从实际 JUnit、原日志、最终文件重新计算名称、大小、SHA-256 和 Git blob，并核对三个真实集成 fixture 的原 Git 身份。没有再次运行测试。

同源 Codex 可执行文件为 610,724,024 字节，SHA-256 `9c5e410103a34dd8a19f2e34bdd8d5cddb2d25596cf4107efe60fe75f5d34537`；集成之后再次只读计算，大小和 SHA 相同，且为普通文件。此处只声明字节身份，不声明 inode 身份。大可执行文件保留在原执行目录，不包含在小型原始证据 ZIP 中。

## 保管与后续接线限制

原始私密 ZIP 共 56 成员，355,583 字节，SHA-256 `a805d963e42594992f69a500881838f615c0db41b95f7a6f53a76f4d66bbf684`。它包含原外层终态、七阶段回执和全部输出、两个 JUnit、原协议与 runner、受测/最终五源、真实集成 fixture、依赖身份与独立复核。远端创建后读取相等，下载后再次核对整包 SHA、CRC 和全部 manifest 成员；公开仓库只收录脱敏结果、源码和差异，私密路径及原调度请求不公开。

这一结果关闭的是上述固定阶段组合上的 TerminalRead 实现、宿主读取调用和限定回归。将其纳入更新后的主干仍须先匹配真实父文件、保留必要依赖并执行独立整合门；不能直接把旧阶段组合的通过移植成 clean-main 结论。
