# HCSN baseline 已存实际结果的独立只读审计 V1

本审计针对主线程唯一执行、已收集并释放的 `pft971240-hcsn-async-baseline-colab-v1`。
固定生产 source freeze 为 `f2cdc7492e20a7627d72f1293be1a7c1ce4432ae105ac556abe95bb039dc2523`。
输入身份在执行本审计前保存于 `AUDIT_INPUTS_V1.json`；审计源码另行冻结。

## 允许的计算与明确边界

仅使用 Python 标准库读取已有文件、验证 SHA256/ZIP 成员/传输块、解析 JSON、对已存有理数区间和状态执行精确 Fraction 运算。
不导入或执行任何生产 Python 文件，不导入 mpmath/NumPy，不求图点、不调用 Hessian、旧求解器、模型、资格测试或云服务。
因此本审计是已有证据的复核，不是另一次 HCSN 实际实验。

独立重算覆盖：完整来源链、clean_d2 与 49 个非零预条件矩阵项、context 和逻辑 packet 编码、26 次 owner/读龄/历史/单坐标更新、nearest-even 2^-48 网格、坐标总误差门、中心门、13/26 提交后的两个诊断、原始与预条件残差、后验和先验界、物理尺度、29 点的资产方法账目、journal、显式文件 I/O、资源限制和已知终态。
使用已有 graph 返回区间作为证据输入，不重新证明 mpmath 或重建未保存的原始 `_mpi_` 内存元组。q=.3 继续依赖已冻结原整盒结果和显示加宽假设。

## 单次执行和失败保留

审计脚本只允许写入一个新目录。先记录本次开始和源码/输入清单身份，再读完整固定输入；每组失败保留，后续独立组仍检查。末尾重新核对全部输入 SHA。
任何普通异常均保存类型和当前部分检查；不因失败覆写或自动重跑。同一输入的后续修订必须另命名并保留本次。
本地审计自身设单 CPU affinity、地址空间 512 MiB、CPU 30/31 秒、单文件 8 MiB；计量自己的 wall/CPU/RSS，不归入原科学任务成本。

## 成本口径

graph/asset/constructor 成本是 core/child 的子集；child prefix 和完整 wait4 不能相加。
outer parent self CPU 与完整 owned-child CPU 可相加，但 outer 的时间止于 receipt 写入之前，不称全部 provider 成本。
两个 RSS 是分别进程高水位，不加成同时峰值。事件时间戳仅用于描述 orchestration 阶段，不等于账单时间。
逻辑编码字节只含七份 context packet 与 query/reply/commit；显式 read 字节不含全部 Python/库导入及原 loader I/O，也不是磁盘或物理网络总字节。

## 公开与私有

公开材料包含审计源码/协议/清单、检查结果、中文报告、脱敏 provider 事实，以及核对后可公开的原数值轨迹和结果。
原始 `REMOTE_RECEIPTS.private.json` 与 `TRANSFER.private.json` 保留在完整私有归档；不公开其账户、endpoint、远端路径和完整请求。
科学结论限于固定 7 参数 clean_d2、7 个逻辑 owner、一个物理进程；不声称一般 LLM 权重恢复或多主机加速。
