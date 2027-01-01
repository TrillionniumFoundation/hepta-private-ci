# Native88 四份完整数组交付

四份捕获 NPZ 共 **17,754,984 字节**已从正常 COLLECTED 的原始归档按固定版本/offset 取回，逐件核对完整 SHA256 并创建 Git blob。本次补齐四件原始二进制，不重新计算任何 logits，也不运行模型、求解、舍入或资格任务。

来源归档：18,361,014 B，SHA256 `28c006b7db0b86a5626ea650523d2166f28c7b92bbca66a203860e6669185a8a`；其完整文件 SHA 已通过正常 file_info 核验。

| 原件 | 字节 | SHA256 | Git blob |
| --- | ---: | --- | --- |
| [KL_FREE.npz](archive/native/science/KL_FREE.npz) | 2421386 | 20343babc42eab1bc04a0509cf0e0b86f0df234fea11f3410267441a90695fe7 | ad566937dc01bebf43d6a74726a22ff9202957a9 |
| [KL_NEW32.npz](archive/native/science/KL_NEW32.npz) | 6456106 | 821f85c7f095df11d91721050d1c685621de636ebe09d3012bf3a9f8b2b14e0f | d6c05ea90e97754d3ff9f1cdfe94a71921ab9371 |
| [KL_PROTECT.npz](archive/native/science/KL_PROTECT.npz) | 6456106 | a4b5172e9e196e1d476d241c82233d5ac6846587c564b59d1af195414b85c4a1 | 75eb066bd3b85a2c3c495bf6f420b09cdd6abc9e |
| [KL_TEACHER.npz](archive/native/science/KL_TEACHER.npz) | 2421386 | 0be528f1711ed181b666602b31adef0a026df6e69adac1f16e39d9f038fe9224 | 3877506122b6fe35134cb8b62ce15c105265249e |

## 运输与回读范围

Root 负责 FREE 的 37 个成功范围；协作代理负责另外三件的235个唯一成功范围、15,333,598 B。每块最多65,536 B，原字节、路径、version、边界和块 SHA 均核对后才拼接。三件代理运输有一次 SSH Broken pipe 失败，无数据返回，按相同 version/offset/length 恢复成功。Root 早先并发范围运输有八次 SSH 连接失败，原返回保留；随后降低并发并按原范围恢复。Root 先前也读过 NEW32 前九块，共589,824 B，与协作读取重叠，不将两者相加写成唯一数据量。

四份 NPZ 已从固定 Git commit 49b780afed8afd4edc2e88f14f03412cb0bde6e0 通过正常公开 HTTP 接口逐件完整流式读回，共17,754,984 B，全部与冻结字节数及完整 SHA 一致；[完整读回结果](GIT_RAW_BODY_READBACK_V1.json)和[读取源码](git_raw_body_readback_v1.py)一并保留。正常 durable job 终态 succeeded、exit0，完整 stdout1494 B、stderr0，无日志截断。这一读回只进行原字节完整性核对，未解码NPZ或运行模型。此前 UTF-8-only 接口拒绝二进制、tree 不是 commit 的错误以及一次大响应 Transport closed 均保留，不把它们写成科学计算失败或已完成的正文回读。

本记录只公开科学原件及非敏感汇总，不包含正常生命周期中的账户、endpoint、session，也不复制原工具回执中可能存在的基础设施细节。文件名中的 private 不代表访问控制；本仓库为公开仓库。

## 科学意义与限制

每份 NPZ 保存完整 call_ids、128维 hidden 与50304维 logits。teacher 和 free 两份中的 hidden/logits 字节相同，call_ids 不同；二者对应 teacher 验证和实际递归链路记录，不能把重复前缀当作新增独立样本。

这次完整交付补齐实际数据的可复查性，不增加样本数或一般化证据。64个保护点仍是已用于开发的输入。新64输入的父/候选配对验证另设固定协议，保持原阈值并保留完整负结果。

五个绘图文件只根据已保存的有理数指标绘图；已检查图中文字和坐标，没有重算模型或原始数组。
