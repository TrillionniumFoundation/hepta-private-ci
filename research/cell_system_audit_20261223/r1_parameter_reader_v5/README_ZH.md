# R1：实际参数载荷到 Agentd 的读取闭环（V5）

本批次把三个实际发布的参数载荷、原始 owner 与 CURRENT 版本校验接入既有 Agentd 路径。产品源码已发布到 `555b6055d7ff17abf1e503821dd95f9839213511`，tree `ca426884ddc476d3f5e091b69c0751b9f1121537`，父版本为 `47067a56e3dfdb2196e694e8fbbd7bf5037cd43c`。17 个最终文件共 204,013 字节，差异为 2,404 行新增、6 行删除。

## 实际行为

读取器校验三份完整 V2 manifest、每个真实 payload 的身份与预算，并在 I/O 后复查原始 CURRENT。head 上限为 64 KiB；每份 payload 上限为 64 MiB；三份总量还必须满足调用者提供的 maximum_bytes。总预算不是固定 64 MiB。原始 owner 的时钟、try-lock 的 busy/poison 处理、六种编码/布局/运行时绑定均参与校验。

Ready 结果在 dispatch 前仍需 currentness 检查。pending 或旧 readback 不重新 dispatch；已经 ACK 的提交在后续发现过期时保留原提交并拒绝评分。外部 base/adapter 的字节身份保留，但这不构成 encoder 或 adapter forward 的执行。

测试中的真实 Sequence Reader 值进入实际选取路径：高值轴 10,485,760、confidence 2,684,354,560 选择 action.read；低值轴 7,340,032、confidence 1,879,048,192 选择字面 action “abstain”。后者仍是 Selected 结果，不是枚举 Abstained。这些数值来自通过测试实际执行的断言；没有另造独立 capture trace。

## 原始验证

| 原始阶段 | 唯一 job | 实际结果 |
| --- | --- | --- |
| V5 targeted | 1a2a48f2c2d-d253-15916 | 5 PASS，0 skip；命令 952.358 秒，Nextest 56.757 秒 |
| V5 owner/worker full | 1a2a49dfcd2-d253-15ab2 | 386 PASS、2 skip；195 learning-artifacts + 191 worker-host；448.083 秒 |
| V5 Agentd library | 1a2a4a526ea-d253-15b79 | 310 PASS、2 skip；97.410 秒 |

targeted 子集包含在完整范围内，不相加。这里的 386 是 learning-artifacts/worker-host 两个范围，不能与较早 CJ05 的 386 Neuron 测试混同。所有通过记录均发生在本阶段最终 fix/fmt 之前。

较早的原始失败完整保留：V2 Agentd 编译九个重复 Q24 诊断、零测试；V3 五项中四项 StateLocked；V4 五项中一项 evaluation-binding 失败。V2 owner 的五项通过与 V5 targeted 是不同原始调用，不重写为同一次通过。

## 最终化与独立复核

scoped just fix 的内部退出码为 0；外层范围检查因两处不属于候选的 baseline 自动编辑而退出 1。这两处编辑的 before/after、完整 diff 与失败记录均保留，随后只恢复这两处父版本原件。17 个候选文件在 fix 中未变化。

最终 fmt/diff 检查退出 0。17 个最终文件中，5 个与被测版本完全一致，12 个有格式化差异。root 与独立 architecture reviewer 已逐个读完 12 份非空差异，确认只是换行、空白、尾逗号、闭包/匹配包裹及 import/mod 排序，没有修改常量、判定条件、断言或调用顺序。最终 fix/fmt 开始后测试执行数为 0。

产品提交按范围拆分：
- a924f6ab73c1509685870d4866830612f6eb1552：learning-artifacts
- 482a8a99765dffd9e37f4f80deba6394e0b3f4d5：Agentd
- e7b4a9f0225e7370609cf7c9a8833a7371e7e934：worker-host
- 5d1960539f597d12ac7c7992bbd4e3fcdac97eed：测试辅助
- 555b6055d7ff17abf1e503821dd95f9839213511：测试目标及 BUILD

每个提交少于 800 行；只在完整链建立后一次 CAS 更新产品分支。Git 返回的 17 个 blob ID 均与原始最终清单一致。

## 原始证据与重组

原 archive 为 3,094,742 字节、601 members，其中 600 个被独立 member 清单固定；SHA256：
`e80896b7d0ca575d9c27c4a95fb78f4bbdbac018224c0c453e58739140828444`。
归档包含 V2/V3/V4 原始失败、V5 三阶段日志、最终源码、fix 的范围失败与两处恢复、fmt 差异。两个最终静态 review 在归档冻结后产生，作为同目录独立 sidecar 保留。

`raw/` 的七个 part 依照 `TRANSFER_MANIFEST.json` 中 chunks 顺序连接，逐个检查 bytes 与 sha256，再检查整体 archive 的 bytes 与 sha256。前六份各 480,000 字节，最后一份 214,742 字节。这是无损传输分片，不是七次实验。首次分片在七份均写出后发生 Path 下标错误；原始失败保留。后续只验证已有分片并写元数据，原 archive 未重写。

`FINAL_SOURCE_MANIFEST.json` 固定最终源码与被测源码；`RESULT_SUMMARY_V5.json` 和 `RESULTS_V5.md` 保留原执行与最终化明细；`COLLECTION_V1.json` 固定原 archive。此目录的发布本身不新增测试或科学调用。

## 当前科学边界

这是实际参数消费和 currentness 闭环，仍使用明确的研究 authority、scorer 与 evaluator fixture。它不证明生产 RunStart/default 安装、CLI 发行、实际 encoder/adapter 执行、任务学习收益或 RSI。后续 A2 必须从实际被接受的 owner payload 读取完整 head 字节，经过同一真实消费路径，形成两代更新与独立 E 的证据；不能用重新编码的等值数字代替实际 adopted payload。
