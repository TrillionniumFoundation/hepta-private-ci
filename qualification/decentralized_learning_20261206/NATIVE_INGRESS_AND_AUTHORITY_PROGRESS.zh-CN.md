# 原生入口、真实采集与权限持久化的后续进度

日期：2026-12-06。本记录继续原审计，不把组件通过、测试 provider 与实际用户训练混为一谈。

## 两台实际机器

x230 主机与 Mac fallback 已分别构建同一精确源码提交 `22e1d3ddd5817519451fcd27f14a05970a0958dd`、树 `53c13e858c09036286b713066a884231e00e4c5a` 的 hepta、codex-hepta-agentd、hepta-infer-worker。x230 原 build_attempt_01 因稀疏 checkout 缺 docs/modules/MODULES.json 返回 cargo101，外层 job wrapper 当时却返回0；这个失败明确保留，不能计成构建成功。补齐原 tracked source 后，attempt02 child0，244.1117秒。Mac 的 first build 因非登录 PATH 没有 rustc shim 而101；显式用现有 rustup 的实际 toolchain bin 后，attempt02 child0，1624.2413秒。最终三二进制各自的 SHA256、CPU/wall time 和干净源码状态见 BUILD_EXECUTIONS.json。

Mac 源码通过原已配置的 x230-ts SSH 路线传输 tracked Git code，12,165项逐Git blob/mode验证，原commit对象和tree完整复原。没有搬运凭据或运行时数据。旧Mac Git网络fetch超时的原attempt也保留，没有把时间耗尽误写为成功。

## 已发布的实际组件

| PR | 内容 | 已执行的组件验证 |
|---|---|---|
| [#8055](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8055) | 原始私有 NativeObservedTurn 的 opt-in CLI 导出 | 9/9 |
| [#8056](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8056) | 独立 custody 下的文件持久 frontier | contracts 包185/185，含新增7项 |
| [#8057](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8057) | 同原 capture/operation 的实际 Unix Observer owner | 5/5 |
| [#8058](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8058) | 冻结语义的14维Q24输入编码器 | 8/8，保留真实 policy alias 反例 |
| [#8059](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8059) | OS/操作者信任下的持久时间下界与当前性检查 | 9/9 |
| [#8060](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8060) | 同连接/回合的真实显式 final-answer 能力 | 10/10 |
| [#8062](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8062) | 已知关键 lifecycle 解码失败时关闭原接收流 | 5客户端+1实际驱动 |

[组合草稿#8061](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8061) 当前快照 `e2ca84135f0dba6307087ff7649470ea08c71e7d`，树 `dca07998677afbcf753499b8b129272b80c6abb1`。初始86个变更路径和追加decoder的61个路径逐Git blob远端读回一致。组件数字不是这份组合的测试结果。真实组合已经发现Observer fixture缺新messages字段，正在修正并实际执行operator/action/Observer集成。

## 原有 Hepta 的真实采集已经成功

[外部CLI资格记录](../external_cli_action_ingress_20261206_dcd2/README.zh-CN.md) 记录 Mac 原有登录 provider 的一次真实调用。输入任务在模型调用前冻结，输出是同一回合的完整 action_id，原私有记录按内容摘要互相绑定。实际wall time约30.1秒；CLI报告20,303输入token和68输出token。采集器先在Mac通过8项定向故障回归，保留三次主机夹具时限失败和一次云端夹具互等失败。

这次来源权限仍为DENY_ALL。它没有被伪装成原生私有capture、Memory grant或ModelUpdate；没有新增独立utility，也没有训练或计酬。新原生hepta的默认home与原provider不同，实际login status仍需解决；同机合法auth引用与isolated Agentd入口正在排查，不向用户重复索要启动命令。

## 下一段实际闭环正在实现

组合host明确冻结task/动作语义、训练与保持划分、实际provider、source owner及原parent。在模型调用前fsync prepared记录；同一私有final答案产生标签；先保存原capture与pair再构建dataset。实际 Memory create/grant→source replay preview→释放Memory锁→持久preview→管理员颁发精确ModelUpdate→重新进入相同真实sources→strict journal run→原journal冷回读。source_postcheck与内部结果分别保存，不把后验失败解释成“没有执行”。原生合成provider集成正在编译/测试，尚未报告真实用户训练成功。

Memory 冷恢复还存在必须处理的崩溃窗口：本地commit后再更新外部裸anchor，会允许崩溃期间的旧数据库被误当current。实现正改为任何mutation前外部Current→Pending，再本地commit、capture新anchor、Pending→Current后才ack；重启Pending拒绝自动恢复。ProductionAuthority桥接必须实际验证registry与当前时间，不能用Allow closure或反序列化metadata替代不透明授权。

## 推导进展和仍未成立的主张

[多教师信息条件](multi_teacher_information/MULTI_TEACHER_INFORMATION_LIMITS.zh-CN.md) 给出14项条件公式及反例：可见输入相同但动作不同带来不可约错误；teacher ID只能解决复述哪个teacher，不能在观测相同而真实正确性相反的两个世界中识别最佳teacher；pooled均值随新用户改善仍可能使原来源完全失败。文档同时推导固定基底Ridge、精确保留约束的可编辑子空间、逐域router误差上界、有限消息的必要信息量，以及独立paired holdout的非劣门槛。全部注明适用范围，没有新增拟合或模型前向的虚假声明。

真实基础模型能力增长、独立useful gain和Chain共识13项证明义务仍没有被这些组件替代。Chain PR#1070继续HOLD_NO_GO/activation=false。主机时钟和持久anchor只在其操作者与独立custody假设下成立；16MiB frontier没有无限在线历史或恶意OS抵抗的声明。
