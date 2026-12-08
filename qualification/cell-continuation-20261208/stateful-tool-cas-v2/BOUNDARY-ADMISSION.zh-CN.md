# v2 八进程边界冻结

core implementation 固定在 `59fe8850233ffe5b984dd722ecbcdb820436ba02`，完整增量 bundle 为85991 bytes / SHA `771884f4a802bb5622df24043453592b177a1e06df13efdbbc591a55df57ba85`，已成功持久至原ROG目录。GitHub publication状态仍另列待核；工程执行不把暂未出现的ref当作源码丢失或成功发布。

本阶段冻结 `boundary_io.py` 的全部23条精确原request和8个批次，`boundary.py` 的真实启动与逐条ATTEMPT/RESPONSE落盘，以及故意丢失第17条commit回应后的只读原操作readback。三个前置测试通过：修改原plan SHA拒绝；对相同output不再次启动；把ABA请求偷换成第一次旧拒绝的精确replay，即使重新计算plan SHA也在任何API调用前拒绝。该测试阶段工具调用/额外OS worker为0，CPU 0.260898452秒、wall 0.349427315秒。

实际worker使用独立CPython `-I -S -B`，环境只给LANG/LC_ALL；完整CLI参数、原source/runtime、plan与每条pre-call尝试都保存。正常调用的handler时间是完整worker CPU里的小计；第17条真实commit后使用 `os._exit(0)` 故意不保存/不返回handler成本与回应，因此caller原状态为NO_REPLY_UNKNOWN、handler成本null。父进程能观察其完整OS CPU；二者不能混淆。

在worker8之前，父线必须从同一真实SQLite journal按第17条完整原request作一次只读lookup；若没有RECORDED原receipt或实际v2/r7 outcome，后续dispatch停止。此readback仍标historical_only。然后新的read操作才建立当前world观测。最后逐条核对23条原请求/SQLite exposures/22份正常回应/第17条原readback，保存完整history与所有副作用。源与运行时不一致或任一门失败都保留失败，不能自动重发新key。

此阶段只修复明确并发正确性与恢复，不新增科学cohort。新世界的暂存/持久版本不迁移到旧世界，旧六文件公开学习ABI不改。公开ToolObservation v2、共享普通planner、native Memory/Artifact及后续任务使用仍是随后的接线工作。
