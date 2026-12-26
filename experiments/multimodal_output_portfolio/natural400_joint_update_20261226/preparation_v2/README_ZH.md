# Joint 训练容量 v2：原失败保留，科学矩阵不变

原 commit 69dc71ead822d48c82151f353f67f1a420b070d4 / source 53bc2826 的首次联合训练整体退出 1。在 eval_dynamic_score 的 decode 前置意图写入后，3 GiB 主日志上限触发；该次 decode 尚未调用。后续 complete_return_index 又超过原 1 MiB 管理事件预留。RESULT 不存在，已保存选择不能把整体失败改称成功。

本次独立只读审计逐字扫描原 3,221,301,735 B RETURNS.frames，验证全文件 SHA、每条记录 SHA、长度与帧链。共有 77,498 帧、49,948 capture、27,550 event；27,528 个返回完整保留。正常剩余固定调用 1,041 次。该审计不导入模型或解码语义数组，不重放训练或用 eval 修改选择。

新版本只调整实际资源和保全准入：主 raw 5 GiB、管理预留 64 MiB、reader MAX_LOG 5.125 GiB、实际 RLIMIT_FSIZE 6 GiB、science ZIP 6 GiB、outer ZIP 12 GiB、新启动可用空间 32 GiB。40 个原科学 Python 完全原字；另外四个原科学 Python 和一个执行器只改已列资源常量。模型、提案、原六组、固定矩阵、所有门、历史 B、选择规则、输入、环境、CPU/AS/时间合同不变。没有在本片引入 delta ledger。

CAPACITY_PROOF_ZH.md 区分三类事实：已实测字节、基于原前缀的保守完成预测、实际 writer/reader 的硬范围。剩余调用按观察到的每类最大 frame 外推约 120 MB，只是预测依据。1 GiB 余下调用额度加 256 MiB 回调/读回余量不是普遍完成证明；到达新的固定门仍失败，禁止自动扩大。

四个新小型存储组只覆盖这次变化：实际写入大于旧预留的固定最坏标签索引；预留耗尽时拒绝且文件不变；主 raw 越界事件完整保留后停止；实际源码/协议/reader/FSIZE/ZIP 的统一边界。它们不分配 5 GiB、不调用模型、不重跑原六组，也不能证明训练必然完成。必须在新 source 完整发布后由根代理单次执行；根核 normal terminal、CASE/RESULT/PROCESS、完整归档后，再单独授权训练。

实际静态准备 job 1a2b19ddcf1-d253-2e135 已 exit 0，49 Python AST/compile-only。原源 packet、完整静态 ZIP、源码差异与原始进程返回均保留。STATIC_PREPARATION 的 passed 仅指静态准备；资格和新训练此刻均为零。最终调用模板和 publication receipt 的精确结构见 FINAL_HANDOFF.json。

大文件归档只接受完整写入后按固定 cap 核验，不能把 cap 描述为绝对磁盘峰值截断器。32 GiB free 只核本任务的预定同时存在体量，不保证共享主机其他作业不占用空间。原来失败的全量归档独立保留，不计作新版本成功。
