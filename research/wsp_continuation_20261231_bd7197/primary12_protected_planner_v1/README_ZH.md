# 原12系数保护域与有限KKT规划源码

本包是未执行的源码/数学交付。它将原 two_parameter_contract.py 的同一354条保护、原parent L1预算4、当前old24及12个非负有效系数扩展到完整12维连续外域。没有删除原wrong-sign行，也不把二维 alpha_min 接近1推广为全空间无解。

## 已完成的设计

- 379条：原367条（12非负、1预算、354保护）加12个有限F32物理范围上界。
- 每表示固定两种分析目标：最小posterior L1成本、最小parent相对posterior加权L2平方。两表示合计最多4个连续有理提案。
- 原current a0是同源起点。每提案最多64轮、24阶有理线性系统，迭代/位宽/时间失败不等于不可行。
- 独立构造检查从四个物理词的基系数重新分组，逐项对回379条；独立KKT检查不导入求解器，核全部原行、站立性、互补与原始/对偶值。
- 两个已保存alpha=0冲突行可以给全12维“系数差异不能为零”的有理下界。这不是质量界，也不排除其余方向。
- 20个固定手写checker病例源码齐备：8个预期返回、12个预期拒绝。没有执行。

## 文件入口

- PROOF_ZH.md：物理映射、原硬保护、12维域、KKT、有限active-set及量词。
- PROTOCOL_DRAFT.json：四提案、计量上限、失败保存和待闭合条件。
- AGENT_GOAL_CONTRACT.json：目标限定返回；缺语义身份一律不提升为生产资格。
- source/primary12_algebra.py：输入→完整多面体。
- source/independent_input_check.py：独立四物理词构造核对。
- source/exact_active_set.py：有界确定性提案事件生成器。
- source/independent_kkt_check.py：独立原行/对偶与两行差异下界核验。
- source/fixed_checker_cases.py：未运行的固定手写病例。
- source/two_parameter_contract.py：7754B原helper完整保留。
- ALTER_SCOPE_NOTE_ZH.md：已读作者源码的后续提案参考，当前不增加一臂。

将source目录作为包导入即可调用库函数；当前不提供自动执行命令或最终owner。普通私有Colab60秒只是拟定正常路线，须另冻结实际输入/runtime/owner并由Root独占派发。语法检查若在元数据记录中列出，只说明源码可解析，不是函数/fixture已经通过。

## 不能据此宣称

连续最优不是F32可达，也不是原consumer通过。这里不物化权重、不运行两个F64 dot、不生成特征、不读64已暴露流、不更新标签、不训练。Brier、NLL、ACT/ESCALATE、Call/Put、交易费用与完整NDU未由最小范数目标解决。真正物理阶段仍须原parent预算、全部354guard、量化后的实际原读出及AlwaysRestore。

当前SOURCE_FREEZE只冻结本包；不是actual input/runtime freeze。旧failed v1、remaining v2成功与原stageA chain exit3保持独立，原证据不改。所有Git仅immutable对象，引用ref由Root处理。
