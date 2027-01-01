# 架构与测量决策 V37

## 当前工程方向

保留原Owner/currentness/revocation、持久Ledger/Witness、不可变模型版本与有界内容读取。把可并行的训练/编辑、权重传输和验证任务，与需要一致顺序的发布/授权/采用记录分开；这种职责划分是下一阶段设计，不是当前已部署的替代共识。

建议明确三个结果层次：提交事实（Ledger）、持久见证（Witness）、外部客户端已知结果（ACK）。一次网络失败或后置权限拒绝不能抹去已有提交；历史回执也不能恢复当前权限。共享writer的新typed结果应完整保留原错误，不能把所有Err压成“未提交”。

## 吞吐的可测定义

分别报告输入接纳率、已完成验证率、持久提交率、见证确认率、普通请求实际采用率，以及合格效用增量/真实时间。每项有不同分子。完整成本包含全部成功/失败/未知尝试、重复验证、CPU/GPU、网络获取、版本激活、状态持久化和回收。

先固定同一观察阶段与原身份集合；N为尚未首次确认该阶段明确终态的未结项，A为首次入集，D为首次确认终态（含失败）。仅当入集、终态和边界项完整时，N_start+A=D+N_end。该观察账不证明未结项仍在物理运行，实际存活、Ledger提交、Witness确认与ACK分列。未知任务保留在未解决账里，不因下载失败或日志缺席自动归为零成本。若合格采用数为0，报告实际消耗与0采用，不输出虚假的有限单次成功成本。

同一writer的互斥区间应计并集及每次持有时间；基于单writer串行服务成本的容量估计需要稳态/负载假设。把编码或错误格式化移出锁可减少锁内工作，但没有实测就不报加速。group commit、分区writer、并行验证若改变原提交/失败语义，必须先定义新的生命周期合同。

固定R1索引已有九对保存计时和完整回读证据：收益主要来自元数据查找；额外构造成本和未计费用仍计入完整比较。新有限算术104次/220检查及上游1800组结果不是TPS实验。新的两遍矩形方案78,814,264是条件工作量界，不是墙钟或吞吐值。

## Cell/权重数据面

每个模型版本需固定完整manifest：模型架构与状态schema、Cell坐标、dtype/shape/layout、内容身份、依赖根、版本关系和加载合同。客户端先锁定一个版本，再按索引定位、获取、验证并组装必要Cell；版本切换通过原发布与当前许可门。不同版本的随机Cell集合不能因各块内容校验通过就被称为完整兼容模型。

BT的互相上传、分块校验、断点续传与按需获取可以借鉴；BEP52还描述文件树与分块Merkle根。传输内容可定位不等于持续可取，内容完整不等于模型正确或更有用。长期分发仍需独立保存者、冗余与修复、版本保留/回收、热块缓存、故障域和恶意或离线提供方下的服务验收。已有固定LAN与3-of-6恢复结果只资格化原测试域。

## 可借鉴的研究

Bitcoin-NG拆分leader election与序列化；Prism拆分提议、投票和交易传播；Narwhal/Tusk以及Bullshark提供数据传播和排序分离的研究依据。可以比较这些职责划分在同一模型更新负载中的表现；论文的吞吐数值、节点/网络假设和证明不转移到PoN。项目原边界不允许外部/备用共识引擎，本次未增加runtime fallback。

这里给出的是工程架构与功能验证方向。涉及破解密码保护、原语困难性或量子攻击算法的研究不开展；相关原门保留为未闭合。标准密码库的编码、协商、验证、轮换、恢复互操作继续按原逐consumer合同进行。

主要来源：[Bitcoin-NG NSDI2016](https://www.usenix.org/conference/nsdi16/technical-sessions/presentation/eyal)、[Prism CCS2019](https://doi.org/10.1145/3319535.3363213)、[Prism作者公开说明](https://simons.berkeley.edu/talks/scaling-bitcoin-physical-limits)、[Narwhal/Tusk EuroSys2022](https://research-explorer.ista.ac.at/record/11331)、[Bullshark CCS2022](https://research-explorer.ista.ac.at/record/12229)、[BEP3](https://www.bittorrent.org/beps/bep_0003.html)、[BEP52](https://www.bittorrent.org/beps/bep_0052.html)、[NIST FIPS204](https://csrc.nist.gov/pubs/fips/204/final)。本轮重新打开主要原始来源；Prism DOI打开失败后以会议检索与作者说明补核。架构取舍为本审计建议，未写成已实现功能。
