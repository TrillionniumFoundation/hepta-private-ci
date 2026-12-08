# 可识别性与旧拒绝范围：只读推导完成

冻结源码/公开协议提交 `def1234`，随后单次运行 analyze.py。完整 ANAYLSIS 原件为 `ANALYSIS.json`：4626 B，SHA `729f6fda32d73cffbe320ba9cb56780b7c30cf70b00b969a346c802008cded1f`；工具执行原回执单独保存。分析进程 CPU 0.084352959 s、wall 0.08586639399800333 s，口径含导入已 pin 的项目模块、旧记录解码和公开有限空间枚举，排除最终序列化/写入。未执行环境操作、原工具任务、神经 forward 或新 heldout 分配；独立科学 N=0。

40320 个数学双射的完整枚举得到：四个不同 token 的 x=11 观察产生1680种响应，每种仍对应24个双射；全部八 token 的 x=0 观察仅产生336种响应，每种对应120个双射；全部八 token 的 x=11 观察产生40320种响应，每种唯一。固定四个已知 token 后的24个剩余双射中，一次未知 token 选择有6种成功，两次不同选择有12种成功，分别是条件均匀模型的1/4和1/2，未被转为实际任务概率校准。交换 double/negate 保持全部 x=0 观察相同，但同 k2 在新输入13的输出从26变为−13。

旧 SQLite 原23条暴露完整只读核验，resolution为new19、replayed2、conflicted1、quarantined1。全部23条原请求经原store.decode，并通过仅用于范围核查的内存内 public 格式投影；投影的context/world/source IDs用显式全零占位，不保存为新来源，不发送policy、不签名、不计准入。5条真实拒绝原件及完整request/response SHA均在ANALYSIS里。原call17丢ACK仍记录client UNKNOWN；内存中的journal结果不被改称新回读。Rust parser 执行数仍为0，本结果不代替主线Rust gate。

结果固定了两个不同结论。跨任务记忆确实能在下一任务只给四条当前probe时提供额外可识别信息，这是C1要验证的保持/失效机制。完全相同posterior、更新与planner对强普通agent也有效；将同一算法拆成七模块不会产生预测收益。若实际adapter只做这种重排，应记录H2相等/NULL，停止续跑这种满分候选。八槽、三套context/revision的C1尚未生成秘密mapping或任务抽签。

逐步等价命题对实际副作用克隆需要一个明确条件：world/episode/source等独立opaque ID按语义等价重命名，policy不能把随机nonce、Artifact SHA排序或序号当有意义的目标线索。若某实现用这些字节决定tie-break，则两臂原字节不相同，不能直接援用相等定理；未来协议须固定可审查的token tie-break和公共随机抽样法。各臂真实动作分歧后，信息轨迹也可能分歧，应完整报告，不能回头称全过程同信息。

进入真正任务前仍需闭合原生owner准入、policy-only当前Memory正文、真实Artifact采用与下一任务消费、独立goal/intention/execution join，以及模型提案在ingress验证前持久登记。这个数学结果没有自行补全这些端口，也没有给旧53d、外部历史数据或新常数零头授予风险/采用资格。
