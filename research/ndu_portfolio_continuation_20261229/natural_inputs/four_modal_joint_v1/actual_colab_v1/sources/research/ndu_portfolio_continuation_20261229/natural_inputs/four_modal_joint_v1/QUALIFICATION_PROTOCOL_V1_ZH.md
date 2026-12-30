# 四模态 functional joint 独立资格：首次执行前冻结

## 固定范围

只验证32round functional profile。复用核心冻结e2ad1fbe…的32件原字节，不改模型、权重、JointForward或JointOwner，不调用native、不训练，不解释为H36单动作NDU最优策略或质量提升。15件私有输入、原三模型selected100、video primary2993/validation-selected400均不变。Source-direct参考沿原容差1e-6；normal和fresh模型payload/RNG/history/pending/返回后缀要求bitwise相同。

5件新增资格Py为qualification_common/negatives/child/full/qualify_four_joint。只额外复用冻结qualification_helpers.py(0075122f…)和ForwardMeter(b9fa686b…)；不新增预算owner。全部源码在Torch导入前逐字核SHA，完成后复核。当前只AST，0候选导入/0模型/native/训练。

## 三份完整实际前向

| 分支 | 路径 | MAC/calls/events | 新逻辑输出bytes |
| --- | --- | --- | ---: |
| reference | 原三模型source-direct及原video方法 | 4726272/28/619 | 68688 |
| normal | 一个32round joint run | 4726272/28/619 | 68688 |
| crash+resume | 真退出前缀及新PID后缀 | 4726272/28/619 | 68688 |
| 科学合计 | 三个完整路径 | 14178816/84/1857 | 206064 |

Reference不是生产owner任务，其物理前向单列并纳入总计。两个owner run各自完整预算固定，成功各78admissions、34batches，物理扣费投影相同。

每个真实神经root入口，独立AdmissionMeter读取当前batch：controller和本round全部模型先pending，ticket集合/顺序正确，整批四轴费用已一次预留，5个成员epoch一致。首两个round各5张ticket，随后3或2张。原adapter meter、独立Linear/root/events hooks与返回quote/observed三者保留；预留不当作实际执行证据。

## 真提交后、bridge返回前崩溃

Crash实例仅在完成round0..3后退出。fixture包装该owner实例的complete_batch：先调用原方法真实提交，再在返回JointForward前核owner并os._exit(73)。旧源码和数值核不patch。此时local controller仍round3且pending，DB已round4、p=(4,2,2,4)，owner操作17；调用者未拿到CommittedBatch。

前缀物理3673600/10/477、逻辑输出44098；后缀1052672/18/142、逻辑输出24590。退出前只fsync JSON边界和上下文，不写Tensor快照。唯一恢复载体是原SQLite最新state、plan及outbox。普通失败exit1不得改标预期exit73。

Fresh只有10件权重/配置/manifest/seal。5件raw必须实际不存在：text.tokens.u8、image.pixels.u8、speech.pcm.s16le、speech.valid.u32le、video.context.u8；另装计数拒绝回调，实际raw读取/调用都为零。

仅一次restore_portfolio将5个epoch全0→1，含stopped image/speech。固定plan取自DB，从round4继续，不重做旧动作/采样/规划。第二个video frame及第二个text byte各从outbox读两次，与恢复history相等；各ack True、重复False。读/ack不增加NN、四轴扣账或admissions；释放真实serialized bytes，区别于12289逻辑重放bytes。外部delivery/exactly-once不在证明内。

## 19个预声明拒绝

Normal setup后14案：重复setup、提前close、重复batch、重复operation、恢复少一成员、错误video binding、旧单成员admit、旧单成员restore、6ticket批次、重复成员、错误coordinator顺序、物理预算溢出、与adapter不同的controller binding、缺必需video store。

Fresh恢复后2案：controller旧epoch、controller当前但video旧epoch。Normal终态后3案：继续dispatch、重复close、终态再次setup。每案逐条fsync，并核完整owner视图、独立meter、local state digest、raw计数、global Torch RNG全不变；可预声明消息的案还核错误guard。19案完整保留，不挑成功项。

## 状态与失败取证

每个已完成reference分支、normal真实Tensor、resume真实Tensor先私有落盘再断言。所有模式普通异常均保留累计meter/admission观察/raw计数/joint.history、可读取owner及最新提交Tensor；父进程另外保留reference、normal和两个child的已知计数。失败context最多1MiB紧凑JSON，超限字段留hash/长度与原件路径，不伪称完整。未观测hard-kill工作不补算、不免费重跑；取证写失败不盖原异常。

Controller计时保留在原JSON字符串，完整controller字节digest可不同；比较明确排除核/序列化秒数的语义投影，原始两份计时仍保留。epoch/日志时间等管理字段与真实model digest分开，最终4模型payload/private RNG严格bitwise相同。

## 资源与归档

优先合法Colab/Kaggle。Wrapper实际绑定1或2CPU并如实报告，Torch2threads/interop1；每进程继承2GiB AS；内部180s合作式完整期限，wrapper240s科学整树上限。Aggregate cgroup2GiB只有外层实际证明才声明，AS不代称总树限制。Runtime负责最终transport和唯一执行；旧Torch环境只读。

公开白名单：SOURCE_BEFORE/AFTER、ENTRY_RECEIPT、完整QUALIFICATION/NORMAL_RESULT、两child结果/边界/context、所有逐条partial/rejection、child stdout/stderr、包装/路由原件，失败时FAILED。所有.pt、SQLite/WAL/outbox、raw、weights、fresh_inputs私有留存。旧speech静音基线负结果及video MLP误差/耗时优势照常保留。

本文件不能当作passed回执。即使functional资格通过，仍未闭合四模态macro接线/数值gate/实际调度、自然语义效用校准或共同context训练。
