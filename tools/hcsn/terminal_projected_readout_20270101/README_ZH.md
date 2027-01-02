# 显式终止查询的有界二次读出修复

状态：源码、数学和新192输入已冻结，尚未执行本策略资格。它是单独版本，直接依赖同级 quadratic_readout_fp32_20270101 的固定 source binding，不覆盖该旧版的事件保持失败。

## 执行行为

原 Stem 仍拥有完整状态、cursor 与 physical_time。调用者必须显式给 observation / terminal_query 和固定 task clock owner。64 个观测保持原输出；第 65 个、absolute time=65 的 terminal_query 才读固定 P3 符号。同号保持 parent，异号只在所需位移不超过 1/8 时投影到 ±ceil32(.020001)，否则记录拒绝并保持 parent。

运行时没有标签、episode/row 身份或输入哈希分支。原 637 个正确终点、COLD 与全部非查询事件保持；目标位移和旧事件预算的精确推导见 [THEORY_ZH.md](THEORY_ZH.md)。

## 一次有限资格

    python -m pip install -r tools/hcsn/terminal_projected_readout_20270101/requirements.txt
    python tools/hcsn/terminal_projected_readout_20270101/qualify.py --output /tmp/terminal-projection-result

输出目录必须不存在；Linux x86_64、小端、NumPy 2.3.5、SciPy 1.17.0、C11。执行前先核旧完整输入 SHA、新192输入与所有 source binding，再写 PRE_EVALUATION_FREEZE；此时模型/读出调用数仍为零。

- 旧阶段：原 768 条加 COLD，共 49,985 个真实 producer 步；核原 639 严格门、原 COLD/other767 RMSE<=.01、逐字节旧特征/teacher、原输出通道与时钟。
- 新阶段：同 generator 的三族、pairs384..415、镜像 ±1，共 192 条、12,480 步。输入 SHA 为 b024720e2a2dc8a25bc8bb828aee0cd4df5ee22cc84a3b5e40dc2a281676965f，已在本策略评价前固定。
- 两阶段合计 62,465 个实际 producer 调用与 961 个查询读出；额外的有限组件参考计算单独列明。没有 LP、QP、训练或旧版全事件读出重跑。
- 新阶段报告版本配对正确/错误转移及 96 个镜像种子对；无新增错误、事件保持和严格净增益是不同字段。流程成功也不能代替净增益。

## 结果与边界

[PROTOCOL.json](PROTOCOL.json) 定义全部门与退出条件。[INPUT_PRE_REGISTRATION.json](INPUT_PRE_REGISTRATION.json) 保存新输入的首次冻结身份。运行保留 FINITE_PROJECTION_RESULT、COMPONENT_REFERENCE_639、OWNER_REFUSALS、两个 PANEL_RESULT、完整 ACTUAL_ARRAYS 和总 RESULT。失败与部分数组一并保留，任何修复另立版本。

新192仅称相对 P3 暴露面板预冻结的同族新输入；不声称全仓无人用过、跨任务泛化或统计独立的 192 个样本。新增 projection 逻辑和原 producer 均保留 F64；这是双字 binary32 提议读出的复合策略，不是整个核心 FP32 化。旧 RMSE 理论上界也不是任意新输入的全域保证。设备/HIA、真实任务效用和 live adoption 仍待单独资格。
