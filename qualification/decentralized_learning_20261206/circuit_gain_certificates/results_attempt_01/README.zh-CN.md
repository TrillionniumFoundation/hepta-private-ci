# Circuit 增益证书：精确算术资格

源和协议已在 0db1caa9c8ca7dc1bba9e9fd1fbb249df73092a5 冻结。本次唯一真正的计算 job 为 1a24c688665-e37d-14842，已确认 succeeded/exit0、原输出 complete/durable。原完整 archive 含 11 members，39,032 B，SHA256 91ef18edc989153886139887301cd45608717e9d2adfcb4a304abb63c238eeb6。

计算使用 Fraction 精确有理数，检查的是已声明定理的有限见证、边界与反例，不是训练或模型效果 benchmark。8 个 bounded-delay 情景保留 520 个 prefix（包含 t=0，实际动态不等式 512 项）；q=0 情景保留9个prefix（实际动态8项）；33个switching cycle、33个local-growth prefix和25个有限时域有序矩阵乘积等式。fit/provider/backward调用均为0。完整435,751 B RESULTS.json和源/协议/审查均在无损 archive 内。

外层 wall 0.2721200210507959 秒，child user 0.224803 / system 0.023979 秒，maxRSS 23436 KiB。内层 wall 0.16995352297089994 秒、CPU 0.169958192 秒；这是所执行精确计算的实测时间，不以填充等待延长。

## 推导得到的设计约束

- 固定非负增益矩阵必须有同一个正权重向量和严格 q<1，才能用加权最大范数给出网络级收缩。逐 Cell 单独稳定、每次更新前后分别稳定，都不足以担保切换后的稳定。
- 新增 Cell/边时必须重验包含反馈回路的共同证书；小参数范数变化也能越过稳定边界。精确构造同时保留通过与拒绝情形，不能只保留一个成功拓扑。
- 有界延迟的异步窗口收缩依赖共同权重、已声明的最大延迟与更新公平性。没有这些条件时，有限测试样本不能扩称所有调度保证。
- 无反馈 DAG 的谱半径可为0，但仍出现很大的有限时域放大；延迟、噪声、状态迁移与动态范围必须按有序乘积和实际路径估算。
- 证书算法可检查输入的实际增益，但这次没有证明真实 HCSN 的增益满足这些条件。当前 HCSN 参数的独立保守区间资格失败仍保留，不以本精确算例替代。

## 原 preflight 失败

更早的 job 1a24c635513-e37d-14808 在启动数学计算前拒绝了一份 mode0660 的 source-review 元数据；未创建 attempt-01、未执行 calculator。随后按原 SHA、同 UID/regular/single-link/inode 核对，仅将原文件权限收紧为0600，内容未变。PRELAUNCH_FAILURE_01.json、REVIEW_MODE_CORRECTION.json 与独立新 scientific job 身份全部保留。没有降低 guard 或把原失败覆盖成成功。
