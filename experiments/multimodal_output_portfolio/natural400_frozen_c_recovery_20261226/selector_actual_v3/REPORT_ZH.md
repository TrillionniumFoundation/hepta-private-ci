# C 恢复记录名称选择：实际六组资格

源 commit `72c76b209883a7ab4fc22af4e3c4efb91d0a8353` 的实际 AST 选择表达式与紧随的唯一性拒绝条件共被调用 11 次，6 组全部通过。正常 h 作业 `1a2b174cf7d-d253-2dd25` 返回 exit 0，完整持久 stdout 1731 B、stderr 0。

原表达式对 `snapshot_004464_train_observations` 与 `snapshot_004465_case_complete_train_observations` 的碰撞被实际复现。新表达式精确选出训练与 eval 原观测；五个标签全部可选；缺失和两个精确匹配均拒绝；前缀/后缀污染和过短编号拒绝，七位数字编号接受。

完整 19 件输出原字与 SHA 已由 root 逐件读回，11 次返回或拒绝在断言前写入。本资格没有导入任务模块、读 frame、读银行、运行模型或完整恢复 C。原 pilot 首败保持 FAILED，完整 C 恢复与科学结果仍需后续新作业。
