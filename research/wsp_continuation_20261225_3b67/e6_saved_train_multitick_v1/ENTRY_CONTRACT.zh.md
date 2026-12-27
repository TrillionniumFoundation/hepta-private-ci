# 两阶段只读组合诊断入口

本目录处于 source preparation。原 frozen 协议的 `state=PREPARED_NOT_EXECUTED` 保持历史含义；批准通过独立 `ROOT_TINY_APPROVAL.json` / `ROOT_DATA_APPROVAL.json` 给出，不改冻结源码或协议。

正式 argv 为 `/usr/bin/python3 -I -S -B ENTRY.py tiny|data <protocol-sha> <freeze-sha> <approval-sha>`。外层 process request 的 idempotency key 必须与协议及批准中的 operation_key 完全相同。只能对原未知 job 做状态对账；不得换新 key 重试。输出目录 `tiny_q1` / `data_q1` create-only，原失败和已写前缀保留。

独立批准至少包含 approved=true、mode、operation_key、protocol_sha256、freeze_sha256、ENTRY.py 的 bytes/SHA。data 批准还绑定同一精确冻结的 tiny RESULT、可信终态和原 job_id。data 仅在该 tiny 的 12 方法及 29/6/23 计数、完整 after 和可信 exit0 门全部成功后允许打开原活动 TRAIN 输入。

ENTRY 只读一次协议字节，先对外层参数 SHA 验证，再解析同一 bytes。helper 模块由该已绑定协议的 pin 读入，后续所有研究模块均从完整冻结树的已核原字 exec，不再次从路径 import 未校验源码。原 3 个数学/IO 模块原字复制，未修改其算术。标准库以指定 `-I -S -B` 解释器运行；不得加载 NumPy、Torch、GPU 或外部插件。协议继承旧源实际 Python 身份，运行前后再次验证解释器文件及 binary64 来源字格式。

文件读取拒绝非绝对/非 canonical 路径、symlink、非 regular、多 hardlink、读取中 metadata 改变、尺寸或 SHA 不符。数据读取仅限固定 384 个原 TRAIN 文件和 518 个原保存工件。WORLD IDs 固定 0000…0127；不存在随机采样、追加世界、路径覆盖或对 TEST 的访问。数据本体前/后共 902 项，实际解析的每次 read 另核同 pin。原七张单 tick plan 只核原分区与来源，原 PMF 字符串不做运算。

tiny 模式仅执行人工图/人工记录；来源元数据的原字会随冻结树作哈希检查，但不会打开外部 TRAIN/world/NPZ，也不会解析原实际 PMF。本模式没有 external data after；该字段 true 仅表示外部输入集合为空，不能被报告为“902 个源世界输入已核”。

资源以协议中的两套限额分别配置。入口实读 RLIMIT_AS/CPU/FSIZE、affinity、nice、实际 cgroup memory.max/cpu.max；cgroup 不吻合即停止。SIGXCPU 或 alarm 只终止计算并进入有界证据收尾，不继续科学循环。最后取消内部 alarm，硬 CPU 与外限继续约束最终 after/序列化；不能把内层计时当作完整外层耗时。

所有原件 source/protocol/freeze/approval/tiny-result/tiny-terminal 和科学输入在完成前重新核原字。任何源门失败不能输出 completed。异常捕获将计算标记为 NOT_COMPLETED；文件写入或硬杀连 RESULT 都无法产生时，以真实外层终态和前缀为准，不补零工作计数。原方法 counts 只统计已完成步骤；`worlds_completed` 不含途中失败世界。

Artifacts 的每笔写入受 per-file/total 预算约束；最终 RESULT/MANIFEST 写入前重新扫描已有输出，并检查“已有文件总字节+最终两件字节”≤总 cap。最终两件也分别不超过 per-file cap。全目录输出上限包含最终回执，不把 pre-result 上限冒充完整总量。

资格成功只授予本次保存 TRAIN 的精确诊断结果；不是模型质量签署、权重采纳、真实动作 guard 放行或生产交易权限。`decision=null` 永远不由该入口改为 ACCEPT。
