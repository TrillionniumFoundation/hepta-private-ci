# 去中心化在线训练审计：连续推进记录，2026-12-04

本目录接续 `hepta-private-ci` 与 `Trillionnium-Chain` 的同一任务，不是新的定时研究任务，也没有以长时间空跑抵扣研究时长。目标仍是实际授权会话 → 有效来源 → 训练行与持久尝试 → Cell 候选 → 独立收益 → Circuit/组织 → 可核验的采用。

## 当前可确认的边界

2026-12-04 05:28:39 UTC 的只读核对中，Hepta main 仍为 `494689d10dde0883f9140b9ed6c42f1c97833fac`，Chain main 仍为 `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`。已提交的 shared membership 改动仍位于 [8456afe2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8456afe2fd6b645cb6e9f2118b36c1d1e359f35e)。这些分支保存不等于已合并、已部署或已证明模型质量。

临时执行目录在会话恢复时被清空。恢复工作从固定 Git 对象、Mac 上保存的原提交输入和远端原始回执开始；没有因为这个目录重置重跑已通过的训练或测试。当前新建的审阅仓库恢复了精确树元数据及所需源文件；未读取的文件正文不算已审计。未恢复的旧报告副本不能凭记忆声称字节完全一致。

## 正在关闭的实际缺口

| 工作 | 当前已得到的证据 | 尚不能宣称的结果 |
| --- | --- | --- |
| 网络策略测试的确定性 DNS fixture | 原 full package 测试为 220/220、零跳过；初始 fmt、test、fix、最终 fmt 均 exit 0，2168 输入始终相同 | 不是 #7994 整个历史 CI 的重跑，也不是学习质量验证 |
| Replay 冷撤回与显式 grant/revoke | 原 12 文件已格式化；Memory/UDS 分层 source 仍保存于远端 | 尚无完整新 native 资格；捕获不自动授予 Replay |
| 普通会话 → 原 Memory writer | 实际 caller/原事务已定位；历史 ACK V3 独立审查发现匹配域行可先提交、通用日志可后补的来源反例；V3 冻结并停止资格运行 | V3 不能证明同一原子事务；默认 Agentd 安装生产 writer、跨租约冷恢复、训练 row 仍未接通 |
| Artifact witness 发布 | 已确认原 Host 在撤回预验之前可能先写 CURRENT；最小预验修复及四个真实目录测试定义已获两人源码复核，原件已保全 | 尚未执行新原生资格；不将该修复等同 pending 发布活性闭合 |
| 持久训练统计与失败尝试 | 原 artifact service 可恢复多阶段发布；Cell 参数/矩缓存与其实际连接仍需实现 | 不把进程内 Vec/BTreeMap 或一个 digest 称为持久训练 owner |
| Worker 原生资格 | 固定组合源及失败回执仍在；精确 v8 crate 获取存在未决原操作 | 不重开独立下载或把已有静态库误当缺失 crate |

这些是当前推进面的摘要，不替代旧完整 blocker 账。`all_blockers_closed` 仍为 false；当前没有整套训练闭环、奖励启用或 foundation model 成功结论。DNS 的四门总墙钟 986.160459 秒、cgroup CPU 976.277354 秒，峰值内存 2,091,929,600 字节；没有重跑测试。完整准备记录见 [发布就绪回执](dns-fixture/PUBLICATION_READY.json)。

### 新发现的 Memory 来源反例

V3 的查询会检查真实 Memory/source/KG 行、原 journal 链、相邻事件及完整 write digest，但公开 `CognitiveStore::remember_with_kg` 可以先提交同样的域行，合法 writer 随后仍可通过公开 generic `admit/apply` 补出匹配的相邻日志。因此，匹配的最终状态不足以证明原 `remember` 的单次事务来源。这个序列是已经完整审阅的源码反例，尚未作为 native 测试执行；也不据此声称新增权限提升漏洞。

完整独立审查保存在 [V3 反例审查](source-review/memory-readback/INDEPENDENT_CHAIN_REVIEW.json)。原四个测试定义只包含域行缺失的通用终态负例，缺少“此前已写入匹配域行”的情形，故没有把它们当作这一缺口的证明。下一版在原同库、同事务内部写入私有语义提交标记，绑定原事件和域对象；历史无标记记录必须明确标为未证明，不回填历史、不返回伪 ACK。标记尚在实现，当前记录没有将此设计计为完成。

## 已恢复的原生资格证据

本轮从三个原始归档逐块固定文件版本读取，再校验全部非自引用成员与原始 stderr。没有重新执行这些测试；三个包也不能把互相包含的测试数量相加为一个新套件。

| 原始资格 | 原始测试结果 | 发布与字节范围 |
| --- | --- | --- |
| 数值 Cell | 316/316、零跳过 | 407 输入；被测 `032bc7d7` 的树与已发表 `e3b801af` 相同；fix/fmt 无源差 |
| shared membership | 319/319、零跳过 | 407 输入；已发表 `8456afe2`；包含前述数值测试，不重复计数 |
| material infer-core | 74/74、零跳过 | 实际包含原 ignored bounded-history 测试；随后 fix 有测试代码机械清理、fmt 有格式变化，未在最终字节上重跑测试；不称最终全字节重测通过 |

原 gzip 到 xz 的无损重封装保留在历史证据中。当前 [完整成员回读](native-evidence/FULL_MEMBER_VERIFICATION.json) 核对了 numeric 91、core 101、membership 79 个非自引用成员；原始失败、测试日志、输入清单和控制脚本仍随归档保留。归档仅包含各自资格范围所需内容，不是所有工作区源文件的副本。

Memory 的原 ignored 项另须按原编排处理：崩溃子入口由带环境的父 harness 启动，不能独立跑后将失败改成 PASS；容量测试也不能被普通单元测试结果替代。当前仍在准备其实际资源与完整包资格。

## 本目录保存的研究增量

- [权重编程与完整成本](WEIGHT_PROGRAMMING_UPDATE.zh-CN.md)：补充 CoreWSP、生物模型受控研究、解码对照与 WADE 的一手证据；明确可闭式求解的范围和同预算实验。
- [原 Circuit 条件收益推导](historical-notes/CIRCUIT_CANDIDATE_GAIN.zh-CN.md)：从 Mac 原件逐 SHA 恢复，包含交叉矩不能由局部自矩替代的反例。
- [原 dense teacher 来源关系审计](historical-notes/DENSE_TEACHER_RELATION_AUDIT.json)：固定 main 的现有 owner 与新训练行所缺的真实关系。
- [已提交在线 ridge 推导](../online_ridge_recurrence_20261203_3f50/README.zh-CN.md)：精确先验/正则/增删行条件；原检查结果是历史证据，不计作本轮新训练实验。

后续资格记录按实际 source、测试、fix、fmt、Git 提交和生产使用分别更新。失败与不确定操作保留原身份；不改门槛、不复写成功记录、不按名义持续时长认定目标完成。
