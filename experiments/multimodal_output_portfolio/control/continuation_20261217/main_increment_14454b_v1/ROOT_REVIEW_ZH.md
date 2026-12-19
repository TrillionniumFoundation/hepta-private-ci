# main 14454b 增量审计

固定比较 `430f7da79585611adc14e192c1c349aa822f37ee` → `14454b96147fb56f24b9ac83fc61c0b08a2cc6d7`：11 次提交，净 4 文件 +31/−16。Git 比较无截断；前后 8 个完整文件共 292,919 字节均按 Git blob 重算，完整身份、行数和 SHA256 见 ROOT_RECEPTION.json。

本次语义审阅范围：两个新增版本测试文件全文（native_capture_driver_host 469 行、final_use_process 120 行）；automation_effect_host 的 reconcile 完整函数及相邻上下文；authorized_effect 的恢复枚举/新 size 测试、recover 和 settle 完整函数及相邻上下文；四文件完整 12 行上下文 diff。其余生产源码在本增量中只做完整字节接收与身份核验，不声称逐行语义复审。第一次长 rg 输出被截断，未计入全文阅读覆盖。

生产变更将 `AuthorizedEffectRecoveryResult::Observed` 的 TaskFlow 回执装箱，并在原返回值边界解引用；Agentd 两处转交已有 Box，避免重复装箱。对 authorized_effect 新版本执行上述文本变换的逆操作并移除唯一新增 size 测试后，与旧版本逐字一致；未变更 durable observation、fence、provider lookup、ProvenAbsent/Indeterminate 判定。新 size≤32 断言是源码存在，不在这里宣称测试已运行。

测试支持变更使 Linux native capture 在既有显式目录之后可读取 Bazel socket 临时目录；final_use_process 可选择既有 native-capture 显式临时目录，否则仍用 /tmp，私有目录权限和真实进程身份检查保留。未修改运行时授权策略。

本净增量没有 NDU、神经生成、learning ledger 源码变化，也没有补上正在开发的 learner attempt 持久结算。此记录扩展既有仓库清单与审计范围，不把四文件增量审计称为全仓每行已审完；研究分支本次不合并或改写 main/HIA 分支。没有在本地执行 Rust、模型或测试。
