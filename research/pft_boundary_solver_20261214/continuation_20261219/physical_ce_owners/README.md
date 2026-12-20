# Physical CE owners：science v3 身份登记修复

SOURCE_FREEZE：`20d94a790c94888dcfd78dd29d7181190499d096ea7f19e5e8f029165d8ae7a6`。

五份 Python 运行源与 v2 逐字相同。仅协议的 owner pair/key 和版本、失败证据改变；旧核心七文件精确保存在 `version_history/v2`。

v5 的真实 preparation 通过原 Q 门，但 coordinator 收到实际 cloud-v2 origin，而科学协议仍登记 cloud-v1，因而在创建 controller 目录前拒绝。两条命令已知以 0/1 退出且组停止；没有 owner、云 key/job。这不是云执行失败或训练结果。v3 显式登记实际已绑定的 cloud-v2；不会把它冒标为旧 origin，也不创建或替换资源。

TRAIN SHA、固定 64/32/16 子问题、128 features、完整 50,304 类归一化、rho/beta/原 trace 尺度、分片、alpha 域和停止门全部保持。原同 Q、最多五次 longdouble residual correction、首次过原 F64 门停止的准备规则未改。新 alpha 仍由两份新的 owner 响应驱动。小问题与完整问题分别报告，不读旧解、模型、calibration 或 final/test。

`test_owner_registration.py` 的 3 项实际本地检查已通过，unittest 1.261 秒，外层 2.248058167999261 秒：真实冻结 guard/coordinator init 在合成 metadata 上接受新 pair，旧 v2 保持拒绝，新 v3 拒绝旧/未知 key。没有数组、owner、模型或 provider 调用。

随后环境重连清空临时 checkout。运行七文件、新测试源和原日志都已按原 SHA 精确恢复；原日志 SHA 为 `9d7d445d4ec92d9aba0a1de0daad6aa412f9f60c5e8743d325382366799f8a6a`。恢复没有重跑测试；`LOCAL_VALIDATION.json` 明示其记录元数据为重建。旧数值回归属于 v2 历史，不重新标成新实跑。

root 审阅后部署六源和 SOURCE_FREEZE，搭配 transport v6 从新输出重新准备。旧 packet、响应和输出不复用。本地契约通过不预先证明真实两主机求解、全参数逆解或训练加速。
