# Gen3 实际发布入点的来源与锁顺序

状态：PRETEST；本阶段不执行 Artifact 写入。

source-session 的当前签名检查拆出不借用 Artifact RefCell 的私有 native/role/time 部分；旧完整方法依旧再验原 parent 时间，语义不放宽。新的 `ContinuedReadoutLiveV2.check_current_for_owner` 只接同一实际 publisher 的引用：先 current Memory 和实际 parent signed CURRENT/withdrawal，再持真实 learning writer 校验新 Dataset 与历史 native parent，最后真实 Memory protected clock、原角色/新普通签名/两个源窗口/实际 parent 时间。真实指针配对保持。

实际 effect 前用另一个闭合 `with_publication_source` 持有同一 learning writer 与两份实际 backend/witness source cuts。其私有 gate 最后检查 actual Memory/cut/Registry/Replay、当前新 Evaluator、原 Observer 及新 session 的普通使用窗口。Artifact publisher 只能在这个回调内做最后原 parent/Artifact 时间比较及具体 `LearningArtifactOwnerService.publish`；不能在持锁期间再次进入 `namespace.current`。完整 Artifact/floor I/O 必须先完成，真实 mutable owner 借用防止同一对象被另一个 publisher 替换。

新 material 的 `require_live_source` 比对整个实际 source-intent / source-return、当前新 native Dataset、完整 parent Artifact / manifests，不能把另一个自洽数据包套进这次活跃来源。调用后的 ACK 及各后置失败会由下一 publisher 阶段分别保留。该 gate 既不为旧签名续命，也不提供训练或选择权限。
