# 六模块审计：不同模型与代码来源

本轮 GitHub connector 读取的 `hepta-private-ci` main 是 `6007681c4e37a4d99ea03890a670628737e0cb5f`。本目录 `source/weight_edit.main.rs`、`source/planner_weight.main.rs` 是原字节，Git blob 重新校验为 `3deb8df3bb722d27858d9dd0929b35af0ba8ed06`、`e5771d11c1d9d130e2082a105d04b6d8cded7d20`，大小和 SHA-256 见 `LATEST_SOURCE_PINS.json`。这只验证这两个 main 接口；HCSN/J196 归档实验不是 main 已集成的证明。

本轮 E6 / residual 是保存的 HeptaRuntime 研究工件。`joint-policy-v1` 具有 85→48→4 tanh 网络，共 4,324 network 参数，结合固定 renewal 表和公开状态生成六动作分数。E6 checkpoint SHA-256 为 `e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4`。新增门另有 86 个方向/偏置自由度和固定 alpha=1，仅增 WAIT。

历史六模块 `EVIDENCE_MAP.json` 记录源码 commit `57a4a9f0fbe59946dc7c233f9d171eb3a35d0551`、结果 commit `16510cce4f7962a0d71410b9bbcd6767b240b336`、源 KIT `935f651f2602bc159613c9ef3bdf91d710901af4`。这是归档身份。本地 `runtime-wsp` 恢复目录缺 Git 元数据，本轮未独立核实历史 branch 名。新 E6、597 残差、177 世界按 archive member、SHA 和收据绑定，不补造 Git commit。

Pocket4 约 321M 参数的真实 Laya 由根任务独立核对，不是上述 4,324 参数图。旧资料中不同 adapter 数量属于不同工件身份。ACT/ESCALATE 与 SUBMIT/WAIT/READ 尚无已证实的一一映射；本子任务未修改真实 Laya，研究收益不等于交易收益。

## 六模块作用路径

| 模块 | 已核实作用路径 | 可修复范围与尚缺证据 |
|---|---|---|
| 状态表示 | public43 加 mass33、bank9；renewal 表、prior、完成观测 likelihood、归一化产生物理表示；W1/b1 产生 h48 | 固定状态/物理 artifact/环境下整个 network 都不影响 mass/bank；网络编辑不能恢复它们的历史字差异。尚未证明实际状态别名必须增加记忆 |
| First-Passage / Reset | 当前 target 是 sign(X6)，观测在完成边界生成；物理 reset、GRU reset、图 first-hit 是不同对象 | 需先绑定事件、table、历史充分性；尚未定位 physical first-passage/reset 实际 bug，不能用假设的 ever-hit 反例代替 |
| Call / Put | 当前 SUBMIT 分数为 1−2p、2p−1，二元终点符号支付 | survival first-hit 需三分量，ever-hit 可需独立二概率/联合四事件；但生产金融 Call/Put 映射未绑定，不能任意破坏当前 endpoint 互补关系 |
| Belief | learned p=σ(logit)，来自第四输出行；与 physical posterior 不同 | 可作用于 W2 第四行/b2 或 trunk；旧 first98 冻结此行，本轮 WAIT 门也不改变。没有证明 decoder 与历史字实际不相容 |
| Continuation Q | WAIT/READ/REPAIR 决定合法 argmax；实际价值由固定 law、费用、后继和策略给出 | 已实测旧四点修复零根暴露、同门全177每law12负根；新门按双law正优势及正root占用选目标，实际门和DP另验 |
| NDU | 绑定 quality/cost owner、generation、objective、normalization、pricing；缺绑定返回 Unpriced | 研究任务fee不等于新增推理费用；break-even仅条件成本分析。最小范数编辑不构成全权重空间全局最优 |

## main 原语范围与证据位置

weight_edit.rs 是冻结仿射特征的两次重正交 QR，限制256特征、16输出、512约束。最小Frobenius范数结论仅针对该线性问题，调用方仍绑定checkpoint、feature、target、evaluator。typed目标区分EndpointSign(1)、FirstHit含survival(3)、独立EverHit(2)/联合EverHit(4)、ContinuationQ(1…16)、NduValue(1)。planner_weight.rs明确全权重空间最优未建立、缺pricing/context/cost时Unpriced；只读比较不授予激活/交易/回滚。

历史证据是 /workspace/scratch/51771058d29e/six_module_causal_audit_v215/REPORT.zh.md 和 EVIDENCE_MAP.json。本轮原图为 /workspace/scratch/601614ff46a5/wsp_v57_recovery/residual_relu597_preparation_v1/source_references/original_joint_deploy.py、original_joint_task.py、original_legacy_task.py；checkpoint在其上级inputs/parent_e6.json.gz。完整177源资产及本轮失败/正收益结果分别绑定到同级residual_all177、residual_value_exposure、root_aware_edit目录的协议、SHA和完整便携包。

未证明任意大模型电路理解、六模块全部缺陷定位、免标签能力提升或生产NDU全局最优。

main weight_edit 是256特征/16输出/512约束的冻结仿射QR，语义区分EndpointSign、含survival的FirstHit、独立/联合EverHit、ContinuationQ与NduValue；最小范数仅针对冻结线性问题。planner_weight明确全权重空间最优未建立、缺pricing/context/cost时Unpriced。源身份在LATEST_SOURCE_PINS，历史详细模块证据在/workspace/scratch/51771058d29e/six_module_causal_audit_v215/{REPORT.zh.md,EVIDENCE_MAP.json}；本轮图源在/workspace/scratch/601614ff46a5/wsp_v57_recovery/residual_relu597_preparation_v1/source_references。原177输入/输出的全资产身份由相邻residual_all177便携包绑定；当前正收益新事件在root_aware_edit，不覆盖旧失败。
