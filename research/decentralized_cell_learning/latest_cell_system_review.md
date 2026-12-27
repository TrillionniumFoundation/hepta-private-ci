# 最新 cell-system 专项复核

复核版本：`TrillionniumFoundation/hepta-private-ci@49252e9003648c8d6923136d78770a603a5b11d5`。本次实读四篇报告和主要结果 JSON，独立核算保留的任务均值及 consumer 的整数返回；未重跑云训练或 SMT 查询，也未修改或合并该分支源码。

## T3 信用：实测进展仍依赖反向时间传播

固定两状态模型、32 个 seed、每任务 16 条训练轨迹与 64 条后生成评估轨迹、每方法 64 次更新。128 次拟合、8192 次更新、16384 次真 Q32 调用且零不一致。四方法均改善全部32个初值。平均评估损失：精确伴随0.024432084，对角eligibility 0.025460042，末步0.028620850，共享广播0.046592429；冻结初值0.070593980。精确伴随对角30胜2负，对另外两方法均32胜。独立从32行原始结果求均值，与报告差异至多3.47e-18。

独立审计重建相同调用数、参数链和trace，评估损失复算残差零。跨Python版本的10项重放比较通过，其中7个文件逐字节相同；这是同任务复现，不是新增独立任务证据。

伴随lambda[t]=A[t]^T lambda[t+1]仍是BPTT式反向信用，使用完整Jacobian及终局损失。HIA仅执行已由Python浮点计算的梯度的Q32乘法与clamp；不是HIA替代表示学习或消除BP。广播对照也先计算真伴随再平均，不代表廉价在线标量reward算法。同更新数不等于同计算预算。

推导独立复核：望远镜梯度恒等式正确；共享广播反例损失5/2+eta+17eta²/8，真实梯度更新损失5/2−8eta+10eta²，后者在0<eta<4/5改善。它否定该平均规则，不否定条件成立的随机eligibility/标量reward学习。本批方向错误/上升方向实际全部为零，不能把反例写成本批已观察故障。投影下降不等式正确，但未知全局L下的固定步长、量化与clamp仍需另证。

有限模型A的行/列范数均≤0.9，故状态<10、教师状态<20/3、终端误差<50/3、梯度<5000/3的界成立；2048 admission上限覆盖此界。定点调用一致不推出浮点动力学精确或全部384输入位的plasticity_delta证明。

计时边界核实：cloud/RESULT.json内部CPU/wall为3.092529814/3.097271856秒；CLOUD_RECEIPT.json外层observed_execution为3.185807/3.233095407秒，和报告一致。服务资源申请/保持/提交/释放仍另计，3.23秒不是全端到端成本。

来源：`research/cell_system_continuation_20261227/t3/CLOUD_RESULTS.zh-CN.md`、`CREDIT_DERIVATION.md`、`cloud/RESULT.json`、`cloud/CLOUD_RECEIPT.json`、`analysis/RECORD_AUDIT.json`、`analysis/REPLAY_COMPARISON.json`。

## 固定q32_mul全128输入位一致性

四符号区覆盖两个任意64位输入。00/11原公式直接UNSAT，01/10使用逐条验证的limb改写和更强独立乘积命题UNSAT。分区覆盖、非空调用条件、模型内访问和除法异常、SysV保存寄存器/栈条件及返回或abort等义务有组合结果。

原JSON：all_four_partitions_passed=true，q32_export_128bit_return_or_abort_refinement=true；同时plasticity_delta_384bit_refinement=false、whole_elf_all_exports_qualified=false、checker_soundness_formally_proved=false、execution_authorized=false。

结论限于固定ELF导出、显式ABI/加载器/私有栈条件和受信Core/x86/Z3语义；没有小型内核核验Z3证书。原超时、抽象SAT和历史false均保留。00/11抽象SAT允许不一致乘积，是过近似伪反例，不是真实乘法错误。全六词plasticity_delta仍需内部指针ABI、frame condition、寄存器/flags/栈约束，不能直接套公开q32_mul包装器结论。

来源：`tools/cells/hia_plasticity_q32_20261226/independent_refinement/REFINEMENT_V4.zh-CN.md`、`all_input_v4/ALL_INPUT_Q32_RESULT.json`。

## 真HIA consumer：数值API接通，产品学习尚未授权闭环

独立干净Hepta@5d680b82367d77337b17fabf0f61dec6d2edb057实际acquire/invoke/release固定89f1...f099映像，6次精确返回、2次预期trap，release后调用实际E_HIA_LEASE。本次用独立BigInt三次向零截断、每步i64溢出检查及最终clamp复算保留八组参数，8/8状态及值吻合；未重新调用服务。

管理员配置固定源码、安装身份、路径、slot/generation、ABI及限额，模型请求不能选任意executable/symbol。SQLite WAL/FULL保存意图和调用/释放，同请求完整重放返回历史结果，冲突/中间态被阻断；旧API仍有acquire成功与本地receipt落盘之间的崩溃窗口，未证明exactly-once acquisition。历史重放也不证明当前frontier仍有效。

原结果明示profile_binding_verified=false、learning=false、product_owner_adoption=false、same_program_activation=true。只产生numeric_observation_only；完整V3 profile/信号与scale顺序、owner/frontier、Generator/Observer证明、proposal selection/adoption仍需接通。

elapsed limit是调用间及最终release后检查的合作式预算，不能硬杀正在执行调用。1ms实测在native调用前耗尽预算并确认release；未强制实测最后一次调用跨时限。wall_ns还排除journal终结、stdout、启动和外部编译/激活成本。

来源：`tools/cells/hia_q32_consumer_20261226/README.md`、`evidence/qualification-v2/RESULT.json`。

建议审计状态升级为：固定q32_mul数值一致性研究证明、真服务消费链、有限时序信用均有新证据。仍保留全plasticity_delta证明、Agentd profile/owner/adoption、一般递归效用与部分观测信用、可学习调制器、独立真实任务、多代收益及全成本优势未闭合。HIA的价值在可约束和可审计执行，不是语言本身提供新训练算法。

## 固定版本直接来源

- [T3 CLOUD_RESULTS.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49252e9003648c8d6923136d78770a603a5b11d5/research/cell_system_continuation_20261227/t3/CLOUD_RESULTS.zh-CN.md) 与 [CREDIT_DERIVATION.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49252e9003648c8d6923136d78770a603a5b11d5/research/cell_system_continuation_20261227/t3/CREDIT_DERIVATION.md)。
- [T3 原始 RESULT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49252e9003648c8d6923136d78770a603a5b11d5/research/cell_system_continuation_20261227/t3/cloud/RESULT.json) 与 [外层 CLOUD_RECEIPT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49252e9003648c8d6923136d78770a603a5b11d5/research/cell_system_continuation_20261227/t3/cloud/CLOUD_RECEIPT.json)。
- [RECORD_AUDIT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49252e9003648c8d6923136d78770a603a5b11d5/research/cell_system_continuation_20261227/t3/analysis/RECORD_AUDIT.json) 与 [REPLAY_COMPARISON.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49252e9003648c8d6923136d78770a603a5b11d5/research/cell_system_continuation_20261227/t3/analysis/REPLAY_COMPARISON.json)。
- [REFINEMENT_V4.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49252e9003648c8d6923136d78770a603a5b11d5/tools/cells/hia_plasticity_q32_20261226/independent_refinement/REFINEMENT_V4.zh-CN.md) 与 [ALL_INPUT_Q32_RESULT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49252e9003648c8d6923136d78770a603a5b11d5/tools/cells/hia_plasticity_q32_20261226/independent_refinement/all_input_v4/ALL_INPUT_Q32_RESULT.json)。
- [HIA consumer README.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49252e9003648c8d6923136d78770a603a5b11d5/tools/cells/hia_q32_consumer_20261226/README.md) 与 [真实服务 qualification-v2/RESULT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49252e9003648c8d6923136d78770a603a5b11d5/tools/cells/hia_q32_consumer_20261226/evidence/qualification-v2/RESULT.json)。
