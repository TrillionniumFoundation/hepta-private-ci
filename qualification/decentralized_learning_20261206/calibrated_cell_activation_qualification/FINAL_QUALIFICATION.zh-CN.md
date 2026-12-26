# 固定两候选编码器：最终原生验证

修订版在真实 desktop Rust 1.96.0 工具链完成 **8/8 测试通过**，另外 268 项未选择。没有向整个现有 agentd 测试集外推通过结论。对应 durable job 为 `1a24b4448a1-e37d-13d33`，原进程已确认 succeeded / exit 0，输出完整持久化；这轮没有重复已经成功的自动修复。

## 精确产品候选

| 文件 | SHA256 | Git blob |
| --- | --- | --- |
| calibrated_cell_activation.rs | `5cae6b9e4d9f59471d5a01f0ccfe814c2e42d208b30fe675b89640b35a4f0a7c` | `a14577cddc62166f09b4909166c545629edf9761` |
| calibrated_cell_activation_tests.rs | `ceb9c6b10430d333e4b6642ac1dc0872724271472b498457703fe69114816279` | `22b500c1975e6f674bee28adb39970f45fa07423` |
| calibrated_cell_activation_learning_tests.rs | `70fcf5fcff1201385184d6565d76efbb2068292d56f9c1213489401c98acb330` | `dae6c7e8cb760a3ec0c63f847058cf823122a5f4` |

三个文件安装到 `codex-rs/hepta-agentd/src`。公共集成只需在当前 lib.rs 合并 `LIB_EXPORTS.rs.txt` 的私有 module 与六项明确导出，不覆盖并行工作者已有的 lib.rs。资格档案内的完整 lib.rs 是所测试副本的证据，SHA256 `8ed2b29e23370ec6a4c28a8f85fc6a698b0eadc70b99f9c07933880ceeb41fd1`，不作为强制覆盖当前分支的指令。

测试使用原基线 `9c0dd24a40723fb1b4529530eb35d4c2bf11928f` 的 11434 个非资格文件完整投影与小 overlay。副本没有沿用上游 .git，后来生成的本地 projection commit `415b8f42cbc1f35e2ae942e3cae91d1db35653e2` 明确不是上游提交。最终所有非本次 overlay 的基线文件哈希一致，测试前后四个本次文件均未变化。

## 通过的行为

1. 14 维坐标、单位、概率舍入端点与 ties-up、risk one-hot 符合定义。
2. request ID、support、assignment propensity 和独立 teacher 标签不进入特征；完整 request commitment 单独变化。
3. 错误 action order/count、policy/generation/class、OOD 阈值、候选遗漏与随机 assignment 被拒绝。
4. 完整 i64 utility 区间映射在 i128 中安全，区间外拒绝，不隐式 clipping。
5. 真实 identity owner 在相邻 generation 生成相同数值与 ABI，但保留代际约束；实际 Q24 head 拒绝错误代际。
6. 改动作含义、评分语义、utility 单位或 OOD 阈值不能复用原 owner。
7. 原 `decide_calibrated_v2` 的确定性选择可以在相同 Q24 特征上不同，明确验证不可辨识反例。
8. 实际 action-only SourceSet 用两个原始 source scope、8 条训练行、4 条逐 source retention 行运行一次 proposal；重复 proposal 不重复 fit。冷解码后的原生 Q24 head 在另 4 条输入上选择正确目标，且 value、uncertainty、threshold 冻结，每个 source 的 retention SSE 严格改善。

第八项的全部数据是明确标记的人工结构化输入。其结果证明数值接口可组合与规定保留性，不证明已经采集真人轨迹、已有来源许可、已得到 ModelUpdate/adoption/FinalUse、或有独立 useful gain。

## 所有尝试与实际成本

| 尝试 | 真实结果 | 已保存的限定 |
| --- | --- | --- |
| attempt_01 | just fmt 因副本没有 Git baseline 退出 | 设置失败，未运行 Rust 测试 |
| attempt_02 的首次启动 | SSH 上传失败后 runner 文件不存在，原 job exit 2 | 已明确核对原进程终态，未以新 key 重试不确定执行；运输失败独立保存 |
| attempt_02 已上传后的明确新执行 | 原初版 6/6 通过 | 不包含后来的 OOD pin、alias 与 SourceSet 测试 |
| attempt_03 | just fix、fmt 均成功，但范围守卫中止 | 自动修复触及两个旧文件；8 tests 尚未运行；完整 diff、日志与源保留 |
| attempt_04 | 仅还原两个旧文件后 fmt + 8/8 tests 成功 | 新的三个源与 attempt_03 格式化哈希完全相同；无额外 baseline 变化 |

attempt_03 的自动修复耗时 92.602167 秒，CPU user 84.960808 / system 10.786172 秒；格式化 0.540608 秒，整轮 99.884011 秒。范围外修改仅为旧测试的 clone 消除与旧 cognitive_context 嵌套 if 合并；最终按已核验 projection bytes 精确还原，不作为本次产品改动。

attempt_04 格式化 0.405522 秒；包含编译的测试命令 88.532430 秒，CPU user 73.133712 / system 7.593031 秒；整轮 91.224536 秒。nextest 内 8 项测试总调度时间为 0.085 秒，集成项显示 0.036 秒。这些是软件资格成本，不能当作单独训练耗时，也不是与 BP 的性能比较。

原 `runner.lock` 的 device/inode `(2050, 55876396)` 全程 pin 验证，排他非阻塞取得；测试结束已释放，没有归档占锁。receipt、完整 stdout/stderr、原进程状态、两个还原前文件与精确 diff 都在 attempt_04 档案；前三次的失败与原始六项通过证据继续保留。

## 后续实际接入

完整数值合同及 utility margin 分层见 README。真实输入必须与真实调用的 prompt/输出建立同一私有因果关联，再按既有 Memory/strict journal/ModelUpdate owner 边界接入。这个已验证的纯编码模块没有绕过这些边界；任意文本哈希也不会因此成为它已经解释的数值语义。
