# 跨后端误差界源码检查点

状态：SOURCE_ONLY，未执行新矩阵控制，完整证明随后补齐，just fmt 尚未执行。

旧本地目录与旧 functions store 键在执行器重建后不可读。本检查点依据工具调用中可见的草稿恢复并整理为新源码；没有冒称恢复了旧 SHA 或执行回执。实际新环境 Python 3.12.16；这只是只读版本观察，不是新模型执行。

核心接口处理两层固定 normalizer → 528 项上三角乘积 → 560 维 ridge → simplex projection 与 uniform mix。所有 norm、谱下界、误差上界均须由调用方给出真实证据；有理数计算不会认证这些前提。

原 COMPARISON 字节直接复用 root 提交 748eedbc5a47ae640fc84c212842c2188a591cb0 的 Git blob 67a242cd29bc958f7e12c88fb44824316605dca5；SHA256 为 43497af057b9e4c7830069c8cfd93d9e585c0e2c33417961689550d5af562fc9。A 复现 r3，B DEFAULT 不等于历史缓存。本读取器没有完整原数组；也不推定历史根因。

原参考源码固定 06e933869d4a2e0323e6959dbc0013595f159525：quadratic_readout.py blob8c6d1790fd2d29be388a673269692b44a90effb6，ridge_readout.py blob08166c6d0816f3173f70a9b1b07554f3e7b21de8，PROTOCOL.json blob41356ed33a071846fb5d77591efdb2f5fceda903。

原来的逐 seed cache、moment、validation 精确门完全未改。原科学 4 seed fit 未因本检查点运行；0 新模型前向、0 新科学拟合。参考函数不是生产 CellUpdatePort、不是统计覆盖证书、不是硬件等价或 BP 优势证据。
