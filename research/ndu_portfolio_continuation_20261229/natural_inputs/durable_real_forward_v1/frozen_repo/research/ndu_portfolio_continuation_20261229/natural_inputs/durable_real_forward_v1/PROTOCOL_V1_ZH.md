# 真实三模态模型的事务状态恢复资格

## 问题与本次契约

本版将已发布三模态实际 forward 接口接到独立 DurableOwner。旧模型源码、选中
checkpoint、64字节真实文本、Fashion-MNIST像素和FSDD语音数字保持原字节，
没有新的训练、采样选择或质量比较。三个请求仍相互独立，不是同一context。

旧bridge在提交摘要后另存snapshot，无法从摘要重建提交与存盘之间丢失的tensor。
本bridge在同一owner事务提交实际tensor state、私有RNG、历史、待反馈token、
frontier与outbox。通用owner的17项人工状态机资格另行执行；本版只检验真实
模型接线及指定提交后进程退出，不把两类资格相互替代。

新的resource profile将output_bytes定义为新产生并一次提交到durable outbox的
tensor逻辑字节。重复读取同一operation不代表新产生输出，不重新扣神经资源。
实际传输、用户接收和外部exactly-once效果不在此定义中。新的profile绑定owner
和bridge源码身份，既有仅“bridge返回字节”的profile保持原样。预留在执行前
扣除，失败也不退款，预留本身仍不代表物理执行。

## 固定执行路径与退出位置

先运行原历史模型直接forward参考，再运行完整36动作的durable对照。另起一个
真正的新OS进程，按相同输入初始化图片、语音、文本，再生成前5个文本字节。
在operation `text:009`（文本第5次readout）的complete_state已经提交并返回、
DurableProcess尚未得到其返回值之前，固定以`os._exit(61)`退出。该child只写
计数、摘要、frontier和owner观察，不写任何手工tensor snapshot。

第二个全新OS进程收到新的输入目录，只有原6个weights/config/manifest文件、
有hash绑定的metadata request及owner数据库路径。四个raw input文件在该目录
不存在；raw_inputs方法被固定替换为记录并拒绝调用。恢复路径只从owner读取
最新状态，三个epoch分别从0升为1。该输入约束是实际程序路径约束，不宣称
操作系统阻止进程访问用户所有其他文件。

恢复进程先两次读回丢失的1字节outbox，确认与当前history末字节一致且未调用
任何模型；本地消费者确认一次、重复确认一次，余额和operation数均不变。
旧epoch和重复operation的admit分别应在预算变化与模型执行前拒绝。随后执行
图片/语音两次真实decoder readout及剩余11次文本反馈、11次采样，共24动作。

## 预声明计数和判定

| 路径 | dense MAC | 根神经调用 | HCSN events | 新产生逻辑输出字节 |
| --- | ---: | ---: | ---: | ---: |
| 一个完整36动作过程 | 2532864 | 20 | 171 | 19536 |
| 退出child的12动作前缀 | 2023936 | 7 | 160 | 5 |
| 恢复child的24动作后缀 | 508928 | 13 | 11 | 19531 |

完整资格含原模型参考、durable不中断对照、实际退出与恢复两段，预计真实forward
共7598592 MAC、60根调用、513events；必须由各进程GlobalMeter实测再求和。
这些物理计数不含加载、序列化、验证、采样、SQLite和I/O，墙钟单独记录。原模型
参考不经过owner，因此不能藏入某一个run的预留中。本版没有梯度更新。

真实状态、RNG、历史通过规范tree_digest逐项精确比较；原模型参考数值门沿用
已冻结的1e-6，实际误差完整报告。每个成功run须有36项唯一reservation、四轴
余额为0、3个terminal过程；admit/complete_state因果投影各72项顺序相同。
投影移除run_id、管理epoch、时间和序列化容器身份，只保留实际动作、成本、
revision和语义state_digest。恢复run多出的3次restore和本地ack事件不伪装成
模型动作。所有退出码、失败trace、原始子进程stdout/stderr及数据库保留。

每run最多64项operation，额外保留blob上限64MiB，每blob最多4MiB。该存储
额度独立于4轴，统计的是最新状态加未确认outbox的实际序列化长度，不是SQLite
文件、journal或进程内存大小。主进程和子进程均2 CPU affinity、Torch线程2、
interop1、每进程AS2GiB；外部完整科学进程树截止120秒，每child等待45秒。
运行前核验冻结全部源文件，正常返回前再次核验；outer transport另记录进程树
内存峰值与包括打包的完整时间。Cloud资源契约不匹配时保持本协议不变。

## 条件性结论与后续接入

若SQLite及文件系统履行既有事务/FULL同步契约，已提交的frontier与其实际state
和outbox不可在本应用协议中分离。这里以真实进程退出验证指定窗口；物理断电、
数据库回滚/损坏和任意时刻pending工作的安全重执行仍不由该实验保证。pending
计算可能已执行却没有提交，不能免费重试，也不能从旧snapshot恢复预算。

本版作为后续NDU调度器的可信执行底层：控制器要先admit动作，再调用bridge，
并且把自己的计算和存储成本加入其研究profile。它本身不学习效用，不把原NLL
与MSE直接相加，不证明全局NDU最优或四模态foundation model已经完成。
