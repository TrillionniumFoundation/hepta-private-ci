# 实际 owner 准入和公开 child 启动边界

`owner_admission.admit(database_path, expected_world_commitment, original_raw_request, actual_response, public_ids)` 只在私有 owner 端执行。它重新读取实际 v2 配置并匹配预冻结 world commitment；公开 context 的 deployment/revision/token 集合必须与当前 owner 一致。随后按实际 exposure 序号只读 SQLite，要求 request ID、完整原始 request UTF8、原 request SHA 和完整 response canonical JSON 全部逐项相等，才能从真实 observation 导出八字段公开 body。只比较调用方自报 hash 不够；本接口确实读取已有 durable journal 原字节。

产生的 `public_body` 与 `private_audit` 是两个独立返回值。public body 保留实际 request 参数、resolution/outcome 与 stage_revision；private audit 保存原请求/response/world 关联，只存 owner 目录，不进入 learner/planner 闭包或 stdin。公开 source/context/world/episode ID 在实际 run 开始前独立随机分配，不能由私有低熵状态或原 receipt SHA 推导。admit 仍不授予 native 签名或独立执行 custody。

只有完整成功 join 才发布对应的公开结果。实际调用缺回应或 join 失败时，用原 pre-attempt request 产生显式 UNKNOWN body，完整 exposure 仍保留，不能把它当 0 失败或补造功能标签。原始 private request、返回内容和异常照存；任何缺口都会令本 task 停止，不自动续样修饰结果。

`public_process.copy_public` 实际建立只含七个公开 Python 文件的新目录。`validate_copy` 在每次启动前后逐 SHA 核对，额外文件、目录、链接或改变的源码都拒绝。`run_public` 将完整公开 payload 原字节持久写入 STDIN.bin，以该 SHA 启动 `-I -S -B` 冷 CPython；cwd 和显式 import root 均为该公开目录，环境仅 LANG/LC_ALL。传给 child 的 argv 没有数据库、owner audit 或 private PLAN 路径。声明运行时 stdlib 仍由系统解释器加载，因此这不是 OS sandbox。

每次 launch 都在启动前记录完整 argv/环境/stdin，保存实际 stdout/stderr、退出、PID、rusage 子进程 CPU 与 wall；启动失败、超时或未 join 的回应保留 UNKNOWN，不重试。实际 child 不能通过此 ABI自行启动工具调用；下一真实工具动作由 owner 读取已验证的公开 proposal 后执行。完整子进程 CPU 包含进程内报告成本，两者不相加。

本次必要测试只读先前 CAS 完整 archive 中的原 SQLite 与原返回，另建临时逐 byte copy，验证原 fresh read/replay/conflict/quarantine 的导出、伪造 response/改原 request bytes/错 world 的拒绝，以及公开 copy 被额外私有文件污染时在启动前拒绝。旧二十三调用不重跑；第十七条丢失回应的 UNKNOWN 不改写。测试用 missing-response 构造只是类型边界，不是重新声明历史调用失败。实际新工具调用=0、实际 child=0、科学 N=0；原数据库文件 SHA 必须保持不变。
