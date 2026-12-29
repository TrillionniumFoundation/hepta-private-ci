# Durable forward owner：原子状态与 Colab 事务实证

本阶段实现 `hepta.durable-forward-state.v1`：实际状态字节、frontier、操作结果、
待确认输出outbox及完成事件在同一个数据库事务中提交。2026年12月29日，固定
源码在HeptaRuntime的Colab sunfo完成一次科学执行，17项资格全部通过。本组使用
不透明字节状态夹具，实际神经模型调用与训练更新均为0。

科学结果与资源生命周期各有原始回执。科学资格及产物采集通过；最后正式回收
观察仍是 `RELEASE_PENDING / FIXED_RUNTIME_NOT_FOUND`，`complete_lifecycle=false`。
这个返回不能独立证明实际资源已被删除。发布保留未确认项及全部原始阶段，没有
重新提交科学计算，也没有修改router、账户或provider限制。

## 原子提交与恢复

若先提交预算/状态摘要，再另写tensor snapshot，进程可能在两者之间退出，造成
数据库已经前进而实际snapshot仍旧。新profile将实际字节和outbox一并纳入完成
事务，闭合该profile内的这一提交窗口。

1. `register_state` 验证不可变binding、摘要和有界实际字节，再原子建立初态。
2. `admit` 先占用共享操作名额及四维资源，获得绑定epoch/revision的ticket。
3. forward执行后，`complete_state` 原子提交payload、frontier、outbox、操作结果
   与完成事件。调用者之后才能把输出视为已提交。
4. 新进程通过 `restore_state` 从数据库读取已提交字节，先核完整性，再增加epoch
   以排除旧worker。恢复不退还已付资源。
5. `read_committed` 可以重复读取尚未确认的outbox；`acknowledge` 只确认本地
   消费者接管输出，释放对应存储份额。重复确认不改变预算。

执行失败、完成事务回滚和未知pending状态都没有免费重跑入口。`fail_pending`
保留扣费并标记失败；仅active且已提交的状态允许恢复。旧profile及其register、
complete、restore入口不能混用新数据库。

owner把payload视为不透明私有字节。具体adapter还须验证tensor dtype、shape、
语义摘要、随机数状态与真实输出单位；本17项事务资格不替代真实三模态的数值、
计量及全新OS进程恢复资格。

## 资源与存储边界

每个payload/outbox blob最多4MiB；每run默认保留64MiB、允许上限512MiB，另有
独立操作数和最多64个process的限制。保留额度等于“各process最新snapshot字节
之和，加尚未确认outbox字节之和”，不是SQLite文件、journal、RSS或设备写入量。
旧状态被替换后按字节差调整额度；确认outbox只释放存储，不退神经计算资源。
存储超额回滚完成事务，已付资源保留。

既有SQLite事务与同步设置的保证依赖实际文件系统和存储。本轮实施真实OS进程
退出，没有把它称为断电测试、分布式事务或外部网络端exactly-once交付。

## 17项实际资格

| 类别 | 数量 | 核验内容 |
| --- | ---: | --- |
| 基本状态与拒绝门 | 10 | 原子恢复；旧入口/stale epoch拒绝；幂等本地确认；终态输出；存储回滚；共享操作上限；非法blob；状态及outbox改动拒绝；多revision独立输出 |
| 指定退出窗口 | 3 | admit后退出43、commit前退出41、commit后退出42；第三种由另一个新OS进程恢复 |
| 并发争抢 | 4 | 每轮两个真实OS进程从相同frontier出发，恰好一个获准并提交 |

前两个退出窗口保留已付pending、旧snapshot及空outbox。commit后退出的恢复
子进程返回0，manual snapshot读取数为0，恢复实际已提交payload和outbox。
四轮竞争共8个子进程，胜者仅执行一次夹具模拟操作，败者为0；模拟操作没有被
计为神经推理。

另外实际覆盖两个已提交revision分别保留输出、两次恢复使epoch到2、错误摘要
不能确认、损坏状态不能推进epoch、终态输出可读而终态process不能重启。
完整逐项结果和原始增量记录分别为 `actual/results/QUALIFICATION.json` 与
`actual/results/CASES.partial.jsonl`，两者均保留。

## 实际执行与成本

请求 `ndu-ca8ebade3ce1-durable-20261229-v1` 使用正式
`public-ml-600s-work1g-art32m-v1` profile，仅传输自有源码与合成事务夹具。
runtime、kernel、科学提交次数均为1，provider为Colab、account为sunfo。

| 观察项 | 实际结果 |
| --- | ---: |
| 通过项数 | 17 / 17 |
| 科学子进程墙钟 | 4.306286727秒 |
| 内部资格报告墙钟 | 4.141688857秒 |
| transport打包前墙钟 | 4.315207311秒 |
| CPU affinity | [0] |
| 每进程RLIMIT_AS | 268435456字节 |
| 资格进程最大RSS | 26744KiB |
| Python | 3.13.18 |
| 实际神经调用 / 训练更新 | 0 / 0 |

科学组有60秒外部截止，内部资格50秒，单子进程等待10秒。上述AS/RSS是每进程
观察，不能写成整个Colab环境的cgroup聚合内存界；几个时间字段覆盖范围不同。
完整transport时间保存在bundle回执中。

公开结果ZIP26668字节、14个成员；私有夹具ZIP45144字节、40个成员。产物审查
验证CRC、9个固定源码及结果身份。SQLite和字节状态留在私有产物目录；Git保存
源码、数字结果、日志与原件身份，避免再次放入重复ZIP或私有状态。

## 仍未确认的云资源回收

正式回收依次观察 `BOOTSTRAP_OPERATION_FAILED`、`COLAB_RELEASE_UNCONFIRMED`。
随后仅对本request走正式owned-runtime release，返回 `FIXED_RUNTIME_NOT_FOUND`；
最后正式collect仍未确认释放，观察时间2026-12-29 14:17:38 UTC。

`actual/FINAL_EXECUTION_RECEIPT.json`记录所有phase、原件身份和
`scientific_passed=true`、`resource_released_confirmed=false`。没有修改router状态、
配置或授权，没有触碰其他请求lease。该生命周期接口未确认项不改变已采集17项
科学原件的内容与摘要，也不能在汇总中被标为已闭合。

## 原件身份

| 原件 | 字节数 | SHA256 |
| --- | ---: | --- |
| SOURCE_FREEZE.json | 1810 | `0c42ccc620e3146ee9ae16e51ce0b7dd426ec458c906d4888ac08d2cf57e7d2c` |
| 实际transport source | 40813 | `3952df304d489cd852eb740f81b868628a3cdd3137d232c6709d7182e52c8d69` |
| QUALIFICATION.json | 24187 | `babb3de8cc21266ea62ba05847365e30531c40995871e0e44d00df28d1fa1373` |
| ARTIFACT_REVIEW.json | 3613 | `1592f994d25261bf494661a30842d6fbdc9e8a1ecf2bd6525dd7afe85543bc38` |
| FINAL_EXECUTION_RECEIPT.json | 17213 | `ae1a403cb0bc571ba3fd81735f886e369624dd59103d2ad558709a49268c1a31` |
| 公开ZIP | 26668 | `7d5b23bd1e15dc5ac8c881291dbb44f7ff5a4da953fe05a28351b5e37652426d` |
| 私有ZIP | 45144 | `df461f387990a0f452c8a5c01895adf10b7edf8be9d690366ceb4ae17e2b1912` |

实现使用Python标准库和SQLite。HIA原生实现、真实多模态质量效用、全局训练最优
与多机事务仍需各自的证明和实验；这组资格提供其中有明确边界的本地持久化协议。
