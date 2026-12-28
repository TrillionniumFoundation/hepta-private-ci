# 备用计算入口：实际只读发现结果

mac、ai395、desktop 的三个原始 `/usr/bin/which hepta-compute hepta-runtime` 作业均已取回完整终态和双流；退出码均为 1，stdout/stderr 均为空。

这只说明两个命令没有出现在这些作业继承的 PATH 中，不证明主机没有安装相关软件。没有创建云资源、运行训练或重放任何原作业。

mac/ai395 的两次既有异步状态查询通过原 operation_id 取回并校验原始 native payload 的字节数和 SHA256；desktop 通过原 job_id 读取。先前终止的工具调用缺失的原 operation-start payload 没有被重造，仅保留可见 ID 观察记录。

ROG 的 Colab/Kaggle 入口此前分别受 keyring 锁定与网络/DNS 状态影响；这些备用发现结果未解除那些云端阻断。当前 Rust 验证继续使用已授权的桌面隔离 checkout。
