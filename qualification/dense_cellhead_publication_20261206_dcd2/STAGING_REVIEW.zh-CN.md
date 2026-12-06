# Dense publication：拆分审阅与组合边界

实际受测单元是 b93fdebbc7253ac300cc1e8879595bc2bde6b5b5 产品投影 + 最终 20 路径，不是每一个下面的逻辑层分别被测试。最终 pack 345c335d8f12f5b3d90c1f64d35003f85f58cfa3 保存全部准确字节；复核 1/1 PASS 后源未变化。建议保持顺序的三个审阅层，并保留同一完整资格证据。

## 1. 原 journal 与当前来源能力的窄接线

- hepta-neuron/src/cell_head_source_set_training.rs：+26，completed journal 的真实原 material 只读访问。
- hepta-agentd/src/cell_head_memory_source.rs：+42，完整训练 Use 核对与原有 additional_current 字段的 crate-private 安装入口。
- hepta-agentd/src/cognitive_current_cut_host.rs：+9/-5，原 with_replay 内注入实际 CurrentCut 检查。b93 中已有的两个 guarded read API 保持不变。

这个层不从 JSON 生成 private Use，不运行 fit，不发行 ModelUpdate。原 additional_current 字段在既有 common780 已存在；这里补实际接线，不把字段归属改写为本次成果。公开调用者不能传递一个任意 boolean 来替代 CurrentCut authority。

## 2. Dense Artifact publication 与逐次 shadow

- cell_head_artifact_lineage.rs：156 行；有界真实 V2 ancestor 闭包。
- cell_head_artifact_publication.rs：407 行；完成 journal + 实际 Memory replay、parent/profile/order/rows/grants 绑定、真实 Artifact publisher、历史 ACK 与后置失效分别保存。
- cell_head_artifact_shadow.rs：144 行；真实 CURRENT cache、durable admission、FrozenCellActionHeadV1 数值调用、source/artifact postcheck 与 stale instance 永久拒绝。
- hepta-agentd/src/lib.rs：+10，仅对应模块与 typed exports。

三个主体共 707 行；合并第一层与 lib，产品 Rust 改动为 794 additions、5 deletions；BUILD.bazel 的 fixture data 一行替换另列。不存在 Cargo 依赖、协议阈值、solver 参数或全局容量变更。

这些是可被明确 embedding 调用的 library API。本次没有新增 CLI flag，也没有把旧 --inspect/--predict 或普通 operator runtime 改成自动发布、采用或执行动作。qualification 的新 integration target 是唯一调用这些新模块的执行路径；不能把测试入口等同已经部署到 live agent 的在线消费。

## 3. 一份有界实际 owner integration 资格

- 主 integration test 563 行；
- support：Memory 417 行、numeric 232 行、Artifact owner 290 行；
- 五份固定 fixture 文件；
- BUILD.bazel 仅加入固定 fixture data；
- 精确这个测试的 Nextest override +8 行，保留 source 60 秒实际过期门，运行器用例预算为 120 秒且 retries=0；
- 原 protocol、harness revision、所有失败和完整 raw archive。

测试体较大是因为真实 registry/frontier/clock/SQLite/journal/Artifact owner 的初始化与拒绝回执需要完整保留；没有把这些动作替成 mock authority 或 fixture grant。OS 随机 signer 是同一个合成 controller，私钥没有写盘，不能把 control-domain 目录当独立用户。

本次资格累计 2 fits，都是同一预先冻结的 6 输入（5 training、1 retention）；第一次用例超时 FAILED，第二次完整 PASS；第二次 fix 的 scope guard 又因两个旧文件 lint 改动 FAILED，最终只恢复这两个旧文件并 fmt0。所有原状态各自保存，不合并修改原 receipt。没有第三次 fit、没有 provider 调用或自动重试。

## 合并边界

Root 后续可把这 20 路径精确叠加到已发布 common405 上：本次固定测试基线仍是 b93，不能说未跑的 405 组合已经有同一次资格。CurrentCut 本次基底是 b93 内 b6aebe7a379e9b011c05354ac49da119e845dc9c，with_replay hunk 与 Hepta 的 guarded-read 增量已实际组合，不要整体换回更早 911a48… 版本。另任何新的 live Memory/runtime、launcher 或 provider 改动都保持独立来源，若与后续最终组合有重叠应逐 hunk 合并。

最终 archive 采用 xz 容器，仅压缩封存 tar；原 gzip archive 也在 native 保留。两个容器解压后 tar SHA256 相同，且 276 个归档条目逐项 SHA 校验完成。若按建议路径发布 native-qualification.tar.xz（1,791,752 B），需要在既有 blob-size allowlist 登记**这个精确资产路径和保留原失败/原生回执的理由**，不放大全局门槛、不改 CI 脚本。

结论仍限于合成 owner-backed Dense publication 与 CURRENT shadow。generic Revoke 发行、真正的 live selection/adoption/effect、独立 utility/PoUW 和 13 项 Chain HOLD 均不由该层闭合。
