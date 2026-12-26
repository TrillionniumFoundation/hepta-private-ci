# HIA tokenizer 分段诊断：实际结果与下一性能边界

[产品提交 9c9603e](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9c9603ea36f9b67fdf19d69672e4c5358a9dafa0)已推入 [draft PR #8797](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8797)，叠放在 producer 修复 [PR #8796](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8796)上。三个源文件只增加分段观察和示例报告，原 1 秒逐调用、30 秒 session、2 秒 cleanup、身份校验与失败后永久拒绝规则保持。

## 实际资格

完整 Context Compiler 86 项通过，0 skip/retry。普通构建产出同源新 example ELF，1,994,584 B，Cargo fresh:false、opt-level=0；随后实际执行原五项互操作案例，全部通过。四种输入变动被拒绝，五个进程组均已回收并确认消失。

七份正向 payload 在两个 trait 上调用，共 14 次。每次都在原逐调用硬期限内返回；累计 burst 为 **3.258258953 秒**，累计 <1 秒诊断仍为 **false**。这两个结果分别回答单调用与共享窗口问题。真实生产模型绑定与 Memory 消费资格也仍为 false。

| 原分段 | 14 次观测总量（ns） |
|---|---:|
| host_verify_before | 1,573,753,537 |
| worker_request | 208,386,305 |
| host_verify_after | 1,475,264,185 |
| response_validate | 652,155 |

两个宿主校验阶段共占 burst 的 **93.5781%**。四段和为 3,258,091,476 ns，另有 167,477 ns 未分配到四段的 burst 尾部。以上是墙钟观察，不是独立 CPU 分摊或优化后的加速结果。

## 源码解释与可实施边界

独立静审确认：两个 Rust host_verify 阶段重读的是 **Python executable、producer、manifest 三项**。25 个 tokenizers runtime 文件和模型配置的校验发生在 Python worker_request 内，不能把 93.6% 归因到它们。

现有 PhysicalPin/PhysicalInputs 保存路径、摘要、metadata，未持有能排除既有写 FD、可写映射及对象替换的不可变内容能力。因此不能只缓存 mtime、inode 或上次 hash 后省略全文校验。要消除这部分重复读取，必须同时证明实际对象不可变、worker 消费同一组对象、原 physical/currentness 与目录 population 规则保持，并绑定原 attempt/worker/期限。当前没有完成该宿主能力实现。

可较小地研究 verification-only 流式 hash 以减少完整 Vec 分配，保持全字节摘要、两次物理身份核对和 deadline/cancellation。它不自动消除 IO，也没有实测收益。当前实现继续保留完整校验。

## 测试后源变更

scoped fix 与 fmt 均 exit0，保留九条已有 lint 提示。完整 10,971 源核对显示仅三个预期文件变化：两份只有格式，诊断 helper 的 Copy Option<Row> 收集等价改为 to_vec()。最终三源经完整静态差分审查后发布；没有在 fix/fmt 后复测、重建或执行旧 ELF。完整实际来源与派生计数见 [DERIVED_RESULTS.json](DERIVED_RESULTS.json)。
