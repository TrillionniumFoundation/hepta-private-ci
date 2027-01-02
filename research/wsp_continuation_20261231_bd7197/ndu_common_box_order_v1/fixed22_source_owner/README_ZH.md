# Common-box 22 例：独立有限 owner 源码包

新执行身份：wsp-bd719729-ndu-common-box-fixed22-once-v1。原十文件数学/参考/22例全部原字。

运行入口为 run_once.py metadata 或 run，由冻结 root_outer.py 启动。metadata 只哈希源与运行时；run 必须有独立审查、真实 metadata 身份和 Root 新准入。actual_once 与 run_outer 必须未提交。不要复用 mixed18 的准入或输出目录。

直接调用原 analyze 共22次，预期16返回/6拒绝。原 verify_hand_case 不调用，以便先保存完整实际返回/异常，再断言手写预期；不会重复调用 analyze。所有结果仍是公共数学组件资格，不是业务支付/策略/部署资格。

保留原提议 AS128MiB、总输出128KiB，CPU5/6秒。内工作7秒、CPython直接退出alarm8秒；外部10秒是child成功门，超时清理最多另3秒，不冒总outer收尾硬时限。

源码已准备；目前目标计算0。Root唯一派发与ref写入。
