# CURRENT_RESEARCH_STATUS 增量：生产接线与语义覆盖

固定 main `e97eadd75d6da5222614c97b18b021cb025544c8`；research 末次观察 `3aba60be3354d55f194799ace99cd9d326815ab2`。research 的 codex-rs/docs/experiments/scripts/tools 与本轮起点 `5831f971882a1abd851f056bb004de94cd2ea25a` 五树原字相同，新增回执未并入本轮实证认证。

- 定向库存：十个相关 crate 共 760 个路径（main 691 / research 753）；618 同 blob、66 改动、69 research 独有、7 main 独有。Neuron 137 路径两边全同。完整库存与语义阅读分开：54 blob / 656,344 B / 49 路径；43 全读、1 精确单行差量全覆盖、6 局部、2 符号扫描、2 只取回。
- 新核实的最具体生产缺项：AgentdNeuronOwner 拥有真实 inference-control→NeuronRuntime→journal/witness 路径，但 daemon bootstrap/run 尚未挂接；现有专属测试只有 type_name。下一小改动应复用原 owner，并验证真实 tick、当前模型失效与提交后 lost-ack 不重复 forward。
- 真实终端训练已存在：owner 从实际冻结 ledger 获取同单位、因果可观测的 selected-action terminal target，再作逐 cell 均值 Q32 拟合。HeadStatistics 只是 Gram/RHS；HCSN candidate 只绑定 TaskLossBackpropagation handoff 到原 publisher，测试用 synthetic checkpoint。尚需一条真实 trainer→独立接受/选用→新 run 实际加载的生产组合证据。
- NDU 目标逐口区分：候选 Q32 聚合/Pareto、零噪声单路径递归、有限图 ExpectedValue/Entropic DP、实验 η=5 root moment 均有不同合同。canonical_continuation 是生命周期暂停/恢复；不等同 continuation value。
- research Native 完整 continuation/provider API 已可消费全 g/c；现 CLI 仍调用 None/None 默认路径。最小宿主 opt-in 需要 current Cell/source port、已选数值模型、完整 future law 和 scope，不能由当前 head 或字段 mask 生成假未来。
- main joint_* 与 research Native/generation 实现仍需精确合流；当前 main native_joint experiment 明示合成单阶段，非真实四模态训练。正常 worker 树没有 audio_owner/audio_text overlay 那组源，不将隔离资格写成 CLI 多模态完成。
- 本轮 0 H / 0 宿主 / 0 Cargo / 0 模型 / 0 测试 / 0 ref mutation；不声称全仓语义读完。PEN 数值 trace/停止接口由 ndu_theory_v2 另审。

完整证据：REPORT_ZH.md、SOURCE_COVERAGE.json、SCOPED_INVENTORY.json、CALL_EDGES.json。各事实对应固定源码 blob，旧研究/资格/失败结果不变。
