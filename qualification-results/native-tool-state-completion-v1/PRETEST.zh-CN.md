# 完整实际进程结果 → 数据 Artifact：PRETEST

CapturedPolicyToolStateUpdateV1::completed(config, admitted_request) 要求原共享传输、成功退出/完整stdin、原请求完全一致，才解析完整返回 Artifact。所有原来源与窗口、实际读取清单及顺序、prior 保持、restore 全字节状态、source/window 变化标记、完整重算次数与算术/枚举成本均逐项绑定。源码身份、原 Artifact digest 与长度不能由自报 hash 替代。

输出仍只是 CompletedPolicyToolStateUpdateV1 的完整数据，未授予 Dataset、独立 GoalError、科学样本或采用；原子进程 CPU/wall 字段明确只覆盖固定 child 已声明部分，不冒称整个进程 CPU。child wall 另不得超出实际传输区间。失败解析保留 Captured 原件，无自动重试。

三个数据边界测试读取旧 migrate/continue/restore 的六份原 STDIN/STDOUT（请求已上一阶段封存），未执行新 Python。变体覆盖改请求/先验、丢读取分母/换顺序、改计数/时间/权威、重 hash 后删完整来源。纯数据测试不构造假原生 capture；实际共享进程与 owner gate 待根端 just test，当前 PRETEST，随后运行 just fmt。
