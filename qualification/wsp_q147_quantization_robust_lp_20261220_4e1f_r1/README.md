# Q147 量化稳健 LP：唯一准备事件

固定原目标、R3 Belief与上游；用全域 RN-even 误差界收紧全部比较，并收缩 parent 半径内参数盒。仅构造一个 F32 可表示、精确提升 F64 的完整候选，经原 exact 与原 F64 Actor/DAG 依次验收。

本目录初始状态为准备完成，LP、模型转换、Actor、DP均尚未执行。执行还须root最终源码审阅；准备包必须先保存到Library。范围与证明见 PROOF_AND_SCOPE_ZH.md，迁移与输入映射见 REPRODUCTION_ZH.md。旧失败与F64成功不被改写，不读取Fresh16结果，不进入当前fresh四臂。
