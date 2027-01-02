# R5 原科学任务：跨仓执行状态更新

日期：2027-01-02，America/New_York。本说明接续本仓的 R5 冻结材料，将后续已保存的实际执行与证明回链到当前入口。历史科学源码、原预算、已暴露数据和既有失败保持原样；本次仅修改研究说明，没有重新运行 R5、训练或生成。

## 已完成的原执行

[R5 实际执行及完整读回](https://github.com/TrillionniumFoundation/NDU/blob/c4d226e9f37ddb06f2a72ea28251d76d0191fef7/research/ndu_rl_continuation_20270101/incremental_control_20270102_e789/input_recovery/ORIGINAL_EXECUTION_READBACK_ZH.md)已在 NDU 固定提交 c4d226e9 所含原件中保存。此前缺少的11件输入从授权原位置找回后，17/17输入共859,559字节均匹配原哈希，116科学源和九件包装源沿原字节使用。原 stage 与 science 请求实际执行，science exit0，全部所属进程静止。没有把重构字节当作缺失输入，也没有改用新种子替换原运行。

两个正常请求和一次预定崩溃恢复共完成：

| 工作 | 实际记录 |
|---|---:|
| 逆根 | 27 |
| 残差求值 | 7,641 |
| 神经调用 | 30 |
| 声明 MAC | 7,518,720 |
| 事件 | 1,428 |
| 逻辑输出字节 | 156,864 |
| 训练参数更新 | 0 |

恢复使用新的实际进程，复用15,424字节已提交前缀，没有重新神经生成该前缀。54条预定正常拒绝不改变owner，不触发额外模型或逆根。科学监督wall为48.525194941秒；与包装/收集时间存在包含关系，不能相加当作完整硬件成本比较。

102私有原件与70个公开成员已独立核验；所有公开投影由私件按冻结规则重新生成，逐字节一致。私有媒体、模型、bank和原请求留在Library；Git公开报告及归档不携带这些私件。本仓不另复制私有原包。

## 功能完成后的真实研究距离

三条路径均选image1_video4，两条正常query同属cell0。该运行完成原响应、付费调用、输出后崩溃恢复与读回，不形成跨Cell策略改善或生成质量优势。

[目录内统一最优性证明](https://github.com/TrillionniumFoundation/NDU/blob/c4d226e9f37ddb06f2a72ea28251d76d0191fef7/research/ndu_rl_continuation_20270101/incremental_control_20270102_e789/input_recovery/selector_law_followup/UNIFORM_OPTIMALITY_AND_NEXT_GATE_ZH.md)进一步固定原十候选、损失盒、费用、量化及八层递归：image1_video4对另外九项均有严格正下界，最小下界约0.093971553684。因此，继续只编辑这一目录内的选择器不能改善该固定问题的最优动作。

已有[copy与任务对齐审计](content_conditional_control_20270101/image_atoms_recovery_and_task_audit_20270101/COPY_TASK_ALIGNMENT_ZH.md)仍有效：合法known-frame3 copy是实际执行过的更省声明成本参考，却不在原十项selector目录。把copy加入新目录必须明确新task/catalog/binding，并保留原目录与结果；未来图像/视频任务也需独立的合法信息、输出/评分及配对law。目录纠正、生成器学习与未知条件分布校准各有自己的证据要求。

## 来源和更新范围

- NDU原科学执行发布提交：961a927fdc9b90d3f10507052bc7ca3cccf5b06f。
- 后续目录证明及回执发布提交：c4d226e9f37ddb06f2a72ea28251d76d0191fef7。
- 原冻结输入源身份d21d06dd…保持原执行记录中的完整绑定。
- 原Library续接状态已基于version7更新至version8；本文件只指向公开证据，不携带私有状态或授权。
- 本次修改README_ORIGINAL_GOAL、RESEARCH_CONTINUITY和copy审计中的过时R5状态。旧审计“当时尚缺输入”的历史事实保留为明确历史截点，不用于当前重复派发。

当前生成质量、真实未来任务净收益、全模态训练及生产采用没有因R5功能通过而自动完成。
