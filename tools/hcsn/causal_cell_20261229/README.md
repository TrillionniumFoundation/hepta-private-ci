# 共享一次事件前向，按 Cell 名称绑定读出

来源为 [主线 CellFamilyV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_role.rs) 和 [INT-01 的接口审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca32d203333b5cd0478d8a35b9c03a2663ad7e87/research/hcsn_int01_20261229/BRIDGE.md)。本实现读取[本轮已封存模型](../causal_stem_20261229/README.md)。在每个事件上，模型的物理七头依次为 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN，Cell 示例中 ACT 位于 VERIFY 前面。按名称映射后的零基索引为 0、1、2、3、5、4、6。

每档执行 1 条 4 步 HCSN 轨迹。HIA v9 更新全宽双状态，原七头与改写过的 CI 七头共用完整隐藏值。新行仅影响第一项 PRED。每一帧读取 17 种合法绑定，拒绝 60 种错误绑定，另拒绝错序配置、过时代和错误读出身份。四档共 272 次合法读取、960 次非法组合拒绝及 48 次其他拒绝。所有角色读取前后终态摘要一致，没有按角色重复推进时钟。合成的第三步切换到候选读出，第三步仍用原第二步的预测，第四步才用新预测。总计 737,792 对主干状态、896 个输出标量，完整结果见 [RESULT.json](RESULT.json)。

| 档位 | 本实现首个 PRED 行（含偏置）的裸 F32 字节区间 |
|---|---|
| compact | [3588128,3588900) |
| 0.1B | [403210272,403214372) |
| 0.5B | [2014576672,2014584868) |
| 1B | [3986554912,3986565156) |

本实现无输入偏置，且将输出偏置置于每行末尾。禁止套用另一基座的权重偏移。上述偏移属于裸 F32 流，压缩 NPZ 不按这些偏移访问。帧绑定使用封存版本、档位、代次、位置、输入前缀和头摘要。这是离线数值及角色路由测试，没有实现 Rust 日志、外部见证、并发生产切换、上下文授权或 17 项角色能力训练。七头的业务目标仍需分别验证。模拟全程弃权。

用与基座相同的 Hepta 编译器版本，从本目录运行。复现过程在可信检出中执行，先按基座文档独立验证发布目录。

```bash
PYTHONPATH="$HEPTA_CHECKOUT" OPENBLAS_NUM_THREADS=2 python3 -B bridge.py compact 0.1B 0.5B 1B > /tmp/family-replay.json
cmp RESULT.json /tmp/family-replay.json
```
