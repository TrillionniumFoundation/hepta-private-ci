# F32 Encoder 到联合输出 owner：Root 独立复核与代码交付

代码已推送到 `research/ndu-f32-encoder-joint-main-a09-282018-v1`，最终提交 `80c6fd8e5464e23587d62ad3c16ba2122ab88f7f`。
[PR #8828](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8828) 基于实际验证的 main `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`。尚未声称远端 CI 或合并完成。

## 实现与审阅

Root 全文审阅了 359 行生产 adapter、470 行新 sibling tests，以及原 owner/协议的差分。
入口执行 canonical F32 → 原 stem → 实际 SharedEncoderDriver 返回 → 四段 latent → 原联合选择 → 已付费 pending → 实际 refinement → 输出 bytes ACK。
公开 canonical 顺序为 text/image/audio/video，旧 owner 顺序为 text/audio/image/video；显式 [0,2,1,3] 映射经四个不同数值的真实矩阵 fixture 核对。
Refinement 仅替换所选 block，另外三段值及来源保留；新状态可以由不同实际 forward 的 block 组成。
实际输出 ACK 只接受已有 bytes，并不代替 decoder。完整 paired reward/successor law 仍由调用方准入。
当前 objective 是原固定 eta entropic CE；本交付不将它称作 Riccati NDU。

## 独立核对

Root 验证器完成 1,011 项检查：

- 全部 7 个交付成员、18 最终文件共 585,469 字节的长度和 SHA256。
- C1、F32、joint、adapter、两次 fixture 修正、fix/fmt，共 7 阶段 60 hunks 的逐字正向重建和反向还原。
- 八份原 F32 文件未变；MODULE.bazel.lock 与指定 main 全字节相同。
- 13 个原 H 的请求/start 身份与宽整数 fingerprint、完整 durable 终态、连续分页 bytes_hex、双流 EOF、全文 SHA256。
- 两次失败、nextest 自带重试及其重复 summary 行均保留；重复行只有全字节相同时才合并计数。

未执行新的 target、test 或模型。此处 Root 检查计数与原 agent 的检查计数分开。

## 实际正常验证

| 操作 | 原 job | 结果 |
|---|---|---|
| Bazel lock update | 1a2b9e61448-49c7-1b4e | H0 |
| 首次组合 tests | 1a2b9e9cba1-49c7-1b7c | 540 passed / 1 failed / 1 skipped |
| 第二次组合 tests | 1a2b9edfcaf-49c7-1bbc | 540 passed / 1 failed / 1 skipped |
| 最终受影响 NDU tests | 1a2b9f07729-49c7-1bdf | 194/194 H0 |
| just fix | 1a2b9f1e583-49c7-1bf4 | H0 |
| just fmt | 1a2b9f46aa7-49c7-1c1b | H0；之后零 tests |

未变 neuron 在前两次组合运行中均为 347/347。不能把这些分开的运行改写成一次 541/541。
首次新 fixture 重用 evidence，第二次新 fixture 越过 reward∈[-1,1]；两个原 guard 正确拒绝，修正仅涉及新 fixture。
原 private E64 测试仍 skipped，没有补造数据。

Bazel/test/fix/fmt 保持 CPU200%、8 GiB、nice15；辅助 cache/fixture 编辑实际使用更低的 256 MiB，源码捕获为 512 MiB。
Root 第一版检查器把所有 helper 都误套 8 GiB，第二版遗漏 nextest 的 TRY 2 FAIL 和重复 summary 语法；这两次 Root 审阅失败、源版本和修正说明也完整保留。
这些是观察器修正，原 H、源码、科学结果和资源合同未改变。

## 发布与可复核范围

八个代码提交的真实 Git diff 总行数依次为 483、469、478、372、447、496、470、377，均小于 500。
所有提交经预期父 SHA 的非强制更新、全文 readback 和实际 commit stats 检查。
552 行的继承测试文件在完整函数边界分两次落盘；中间提交只是发布步骤，不单独声称通过 build。
最后一次提交恢复实际 qualified 全部源码。

`ORIGINAL_DELIVERY_UTF8.json` 保存原完整交付文本，不改变其空白或对象顺序：
blob `fdbba1cc4902e1c0d993205eaefd8419ebde38f8`，3,001,567 字节，
SHA256 `0b1c1bb78dfac025adb0fe0bbf162f4bc06ddb3c70e8e913dc8b64d746cb3e69`。
其他 JSON 是便于检查的视图；原件以该完整文本为准。

## 剩余任务

已闭合的是 F32 实际 feature return 到原 owner 的正常入口和固定 fixture 验证。
自然四模态 learned projector/checkpoint/decoder、真实后继联合律、自然质量/风险评价、未来 holdout、全模型训练与物理成本校准仍需实现和证据。
Riccati/common-clock 目标、累计费用位置和区间最优选择正在独立 profile 下推进。
