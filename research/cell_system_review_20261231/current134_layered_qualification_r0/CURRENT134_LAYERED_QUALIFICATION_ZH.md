# Current134：原失败与补充验证分层结果

## 适用源码

本记录只适用于固定上游 `3c3ad76133539a319d9687719cbee6719d52f203` 的明确工程投影：codex-rs tree `c1054335de35b5f8aa5bb07b7618d45d93591f4c`，134 个候选文件、57 个原父文件、17,421 个完整工程输入。完整源码胶囊为 3,089,264 字节，SHA256 `bd38d938a0413a2f3c59ad9085a5ddf31bd64ade528b23d1c7582fffd2fa0d43`。平台为 Linux x86_64 / Rust 1.96.0；使用明确的 Gaussian worker 与 hia-native features。

## 实际执行记录

| 阶段 | 实际测试 | 原终态 | 解释 |
|---|---:|---:|---|
| R0 | 0 | outer 1 | 两个标准同源生产二进制已构建；资格清单漏列原 worker bin target，身份守卫拒绝。 |
| R1 七库 | 2,362 PASS / 12 FAIL | 原 just test 非零 | 另保留 7 个原 ignored；12 个失败均先遇到原资格 fixture 环境缺失。 |
| R1 完整 worker bin | 12 PASS | 0 | 全目标执行，未删减原 CLI 测试。 |
| R1 三个 integration target | 9 PASS | 0 | 另保留 1 个原 ignored。 |
| R1 整体 | 2,383 PASS / 12 FAIL | outer 1 | 原失败完整保留。 |
| 原 fixture 准备 | 7 个引擎正例 + 2 个坏 payload 检查 | outer 0 | 使用仓库原程序与固定真实 tokenizer；没有 Rust 测试、模型训练或托管模型调用。 |
| R2 原 12 失败补充 | 12 PASS | outer 0 | 只选择原 12 个完整身份；没有重跑已通过的 2,383 项。 |

R2 的完整 JUnit 为 4,792 字节，SHA256 `099b76ac1c024a1d1c8f6394456aad4ff9a30808fe404d6d398ccb6bf9ff4c0c`。独立只读检查确认它与 R1 的 12 个失败身份逐项相等、无 failure/error/skipped/retry 元素；原命令退出 0，原 child 已回收。R2 的 nextest 汇总中 2,369 个 skipped 是明确筛掉的 2,362 个原成功项加 7 个原 ignored，不能把它们写成本轮执行。原 ignored helper 可能由其他用例内部调用，不能仅由 ignored 属性推断它们从未执行。

## 原因与修复边界

原 `GenerationFixture::load` 要求 `HEPTA_CANONICAL_GENERATION_QUALIFICATION_INPUT` 和对应 SHA256 环境变量。R1 没有提供这两个实际输入。固定上游已有 `hia/prepare_agentd_fixture_inputs.py`，Git blob `56b4cbbc252fb6f4ca189600e92f8b05f36e3ca5`；本次直接使用原程序，原源码 SHA256 为 `fd7da135c6a6512e01a440c41920be895da896dabe86e36e3597c168d207ae34`。

准备程序核对固定 tokenizers 0.22.1 官方 wheel 的 3,250,221 字节与 SHA256 `e2ef6063d7a84994129732b47e7915e8710f27f99f3a3260b8a38fc7ccd083f4`，核对全部 25 个运行时文件，运行原 7+2 引擎检查及当前 inspect，再发布原输入和受保护短 socket 根。实际资格输入 SHA256 为 `1fdb03b7fb158297a45200185b50785ed6ce71b1377e9f6623e05162108af952`。这是明确的测试模型资产，不是生产模型绑定或学习收益资格。

恢复过程中没有修改 Rust 源码、测试断言、owner 权限或业务拒绝条件；没有新建生产二进制。R2 保留原 2 个生产二进制、11 个测试 ELF 和故障 fixture 的完整身份检查，沿用原绝对时间预算、2 线程、0 自动 retry、完整源及独占资源前后守卫，并完成 fmt-check。时间只描述本次执行，不用于性能优劣结论。

## 可作与不可作的结论

同一份冻结 Rust 源码的全部 2,395 个原非忽略身份已有分层通过证据；其中 12 项是在补齐原 fixture 环境后获得通过。没有发生一次 2,395 项全部通过的统一执行，R1 的 outer 1 和 12 个失败不会被改写。

本记录不替新 Gaussian refusal 七文件候选、后续 main、默认真实生产采用或持续学习收益提供资格。七文件与 current134 的交集与最小合并后验证另行记录。

## 原件保管状态

原主机已将 R1、R2 与 fixture 准备的全部 196 个原始记录文件保管为 197 成员（含清单）的完整包，158,454,079 个原始字节；包为 29,312,816 字节，SHA256 `72a86c36bc5744d372af59b3e79e378c27bb7e689b16c585e3ff69f60a867a67`。所有成员均逐字回读，R1 失败仍存在，R2 和 fixture 的 FAILURE/CUSTODY_FAILURE 均不存在。此稿冻结时大包正在传至本地和 Library，因此不把“远端已保管”写成“本地已经完整收齐”。源码胶囊已独立保存 Library。细项见同目录 `CURRENT134_LAYERED_QUALIFICATION_RESULT_R0.json`；此稿和该 JSON 都只解释保存结果，没有重跑测试。
