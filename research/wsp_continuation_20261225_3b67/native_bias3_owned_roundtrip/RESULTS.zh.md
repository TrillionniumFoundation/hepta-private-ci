# 三偏置候选的 owned 正向与逆向调用：源码准备

本包完成了正式 owned 入口及外层来源门的源码准备和独立静审，尚未绑定实际候选，也没有执行正向或逆向调用。已限定研究内核的旧资格来自另一个已封存组件，不能记作本包的新调用或实际模型收益。

## 已准备的完整路线

入口消费实际 threshold、完整 event 曲线和固定 R=1 半径选择所产生的候选。三对 old/new 偏置与半径构成56字节输入；原四字偏置共32字节，其中 belief 第四字必须保持。内核验证完整 parent4 字节、前三对来源和精确平方距离，只有全部通过才写前三字。

外层从已关闭的旧资格服务归档建立新的任务私有副本，核对311项 Hepta 源、204项支持文件和121项依赖。它使用正式 HIAAgentService、实际 adopt 和 owned lease API，记录原 intent/completion 和对应 SQL 字节，最多执行两次 native invoke。该研究 slot 的 adopt 不授予任何生产模型或交易采纳权限。

正向完成且返回字节精确等于实际候选后，第二次调用使用实际返回的32字节和交换后的三对偏置，核对完整原32字节恢复。两个调用使用独立的 native 子进程分配；这是有证据的字节来源链及逆操作，不是同一个 live allocation 的跨进程原子事务，也不是质量失败回滚实验。

## 未知状态与资源边界

任何调用结果未知时不自动重试、不执行逆操作、不释放未知 lease、不把错误称作模型质量 REJECT。仅两次明确成功及元数据/字节核对通过后正常关闭 owner。输出目录最后需要原任务可信终态及独立闭目录回查。

父进程固定45/65秒 CPU、60秒 alarm、75秒外层、1 CPU和512 MiB请求，地址空间1 GiB。旧内核的实际 native context 每次10秒、256 MiB保持不变。每文件8 MiB、总输出32 MiB包含RESULT；这些是预定上限，不是实测性能或整机资源证明。

## 当前真实状态

八项实际输入仍为空；没有合成候选填补。准备源码复制请求只包含34个冻结文件，共580,488字节，不恢复服务、不导入Hepta。最初请求RPC超时，随后官方分页清单返回 durable inventory source entry bound exceeded；这段 UNKNOWN、原始启动超时、全部分页失败和文件观察均原样保留，不据清单或文件缺失推断从未执行。

此后依正式API的幂等合同和独立批准，以完全相同 key、executable、argv、cwd、limits 和 stdin 原字做了一次 exact reconciliation。返回 reused=false，因此记录为本次新建立的 source-only job `1a2b167f0d5-d253-2db96`，不声称此前已执行。该 job 已取得可信 succeeded / exit 0、完整且持久终态；34份复制文件逐字读回与原冻结及本地来源一致。原协议、科学源码和8项空输入均未改变。当前 source stage 为 passed。

这只闭合了源码传输和来源回读。本包仍为0次实际 owned invoke、0新模型/PMF/TEST、0生产写入，decision=null；source stage 成功不能替代实际 roundtrip 资格。

公开六份运行源码均与原冻结文件逐字相同。PUBLIC_PROTOCOL.json是非可执行投影；实际私人归档、输入原件、环境及root授权仍需完整绑定。此包供来源审查，不是可直接部署的模型补丁。
