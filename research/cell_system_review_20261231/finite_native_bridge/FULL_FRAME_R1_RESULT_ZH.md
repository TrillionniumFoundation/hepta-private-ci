# Bulk HIA 全帧 R1：实际结果

**唯一冻结请求已通过：原 outer exit 0，2 次编译发射、6 个 CoreVM case、6 次 admission native 调用和 1 次原 owner native 调用。没有重试。** 这份资格仅覆盖固定完整 head 的 root 查询，不代表整个 ABI、Agentd 或 RSI 通过。

## 固定结果

| 字段 | 原实际结果 |
|---|---|
| Head / 查询 | 原完整 head，row 9，(k,h)=(0,3) |
| 参数 | belief=1/2，p=3/4，cost=1/64，hazard=0，discount=1，不裁剪 |
| Root Q | [1/2, 1/2, 413/512] |
| Value / action | 413/512 / 2（observe） |
| 完整帧 | 15 个路径节点、10 个唯一 head 坐标 |
| 两角色各自 CoreVM steps | [6,663,754, 807, 2,445] |
| 每 case 原上限 | 10,000,000，未改 |
| Output | 106,136 字节，SHA256 8316b4980f5bcf6300d5e95d9aca5d3e749f0942f5088221b1416faad49fad21 |

Hepta pin 4959d90065628ef211531e7272e74d4f980d11b3、bulk HIA 源和原 ABI 未变。两次发射的 ELF 均严格匹配此前的 150,008 字节 / e3848ba6d5064a141ab3fbdfd90136dddf9dbc464695c168ae8cbf30bd2959f2。此前 numeric context 没有被重用；新 proof、evaluation、adoption 与 owner 都属于新 context。

逐节点核对包括整数质量递推、total/scale、score、全部 counterfactual observe Q、停止优先及 terminal tie、原 rank/child ranks。h=0 的 observe 保持不可用和 Q=None。k 来自冻结路径映射，不是 native ABI 输出。E[T]=19/8 和 success=27/32 仍仅是原 finite oracle 理论值，没有被标成直接原生测量。

## 原 owner 与关闭

返回 receipt 的完整 artifact 引用和 generation 与原 acquired lease 匹配。三个 buffer 通过原 store 的 invocation-buffer 类型读取，其 lease、generation、artifact、function、argument、termination_confirmed 全部核对；两个只读输入不变。

原 owner 观察为 complete=1、pending=[]、state=closed；原 lease 已释放，service 与 journal close 返回。原 INTENT、receipt、buffer metadata、全部字节与关闭记录均保留。纯 bridge 仍不自行认证来源或赋权；此次外层资格只描述这一原执行，没有赋予未来调用权限。

## 实际成本

Provider 从创建到终态为 20.542 秒；wrapper 写结果前为 19.825921493 秒。Owned invoke 加宿主解码与保管为 0.269662071 秒，不能当 FFI-only 内核时间。父 CPU user/system 为 4.518502/0.320027 秒；已回收子进程为 13.975686/0.151854 秒。

原两角色 admission native 共用 5,000 ms；另外一次 owned call 使用独立 5,000 ms。Context 600,000 ms、wrapper 620 秒 trigger 和 outer 720 秒保持冻结合同。逐进程资源限制和输出监测不冒称累计 CPU 或硬目录 quota；能源、计费与完整研究成本不在资格内。

R1 仅对 adapter 的 Git pin 读取增加 10 秒、输出各 16 KiB、异常 reap 最多 2 秒的边界。原 outer 在首次 pin 前设置 GIT_OPTIONAL_LOCKS=0，后续继承；未修改 checkout、旧 adapter 或服务安装。

## 原件复核与保管

结束后，独立 stdlib 收集器按固定 offset 解码原二进制整数，使用 Fraction 对照原 frame JSON、冻结 head/path、receipt、metadata 与 owner。**272 项只读核对通过；候选/Hepta import、HIA/VM/native 重执行均为 0。** 大整数保留原 UTF-8 和 Python 任意精度整数，没有经 JavaScript Number 往返。

私密 ZIP：1,343,620 字节 / SHA256 a04e5e77d36529db02098e625c8e3f59be7209041a2926eadb29f90be129ce77，162 成员、161 成员 hash 与全部 CRC 均已核。Manifest 为 8d117d36c2a7b50787185f3532942d05611c452ae168b686ebd0281dd5d7227b。

报告冻结时，共享 executor offline，后续 h 只读通道也出现 UNAVAILABLE；不把观察失败解释成原件丢失或原作业失败。原成功终态及已读完整原件有效，私密 ZIP 已在远端保留，但这里**没有声称本地下载或 Library 新版上传完成**。旧 failed R2、旧 cloud/AI395 R1 native0 和既有 numeric 成绩均未改。

仍未证明整个 H≤64 / 任意 p、cost、mass 数值域、物理观察、Cell/Agentd 当前权限、production policy 或 RSI 改善。原编码 reemission 也不是独立 ISA refinement 或编译器全域正确性证明。
