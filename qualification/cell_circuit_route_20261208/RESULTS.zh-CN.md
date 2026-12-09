# 本轮原生 Cell → Circuit 增量证据

本目录保存实际执行和失败记录。它闭合的是冻结 Cell 数值选择、真实子 Circuit 执行和进程恢复这一组有限义务；新教师训练、独立泛化、原始授权与自动结构增长分别继续推进。

## 可审查改动

| 阶段 | 内容 | Draft PR | 精确远端 commit |
|---|---|---|---|
| 1 | 原生路由、输入切面绑定、正分差弃权 | #8134 | `4cc6193391912473bdcb0eb906e32ee04e69ea93` |
| 2 | 专家效用平分规则与其余负控 | #8135 | `26a4f3b11ffb9b60ecfe1e7c33f0b000059835b5` |
| 3 | 不可变 profile 与实际父子图 | #8136 | `3f5672ab557b5f5758db612bfd51f3ebe2041dcf` |
| 4 | 双进程执行、恢复、原生库链接 | #8137 | `be4370bd4802082686539b87c0ccd72b2d1c9d80` |

均是叠放的 draft，未合并 main。第一阶段 449 行；第二阶段 232 增、3 删；profile/graph 441 行；执行器与构建器另列一阶段。完整验证材料与后续精确导出身份接线另外归档，不把大型证据包混进基础 API diff。

## 原生验证结果

严格规则的实现通过了 scoped 92/92 测试；增加显式效用平分规则后，通过 93/93，均无跳过。使用仓库 `just test` 入口，在实际还原的 main 源码 `494689d10dde0883f9140b9ed6c42f1c97833fac` 之上编译。

后续 scoped `just fix`、`just fmt` 已完成，按 AGENTS 要求没有格式化后重跑测试。测试 fixture 构造中的 `expect` 被明确限定为失败即终止测试；生产代码不放宽 lint。Clippy 顺手改动的一个既存无关 closure 已恢复原样，差异留在证据中。格式化前的源码和 hash 与格式化后的源码分别保留。

实际双进程 qualification：

| 项目 | 严格规则实际结果 |
|---|---:|
| 已知输入行 | 9 |
| 不重复 feature 向量 | 8 |
| 两进程合计原生 router 计算 | 18 |
| 实际执行的 child head | 7 |
| SQLite 中真实父子 Circuit runs | 16 |
| 完成的 activations | 39 |
| 弃权父 Circuit | 2 |

第 9 行刻意复用 feature，但采用不同 request。原生 head action digest 因此相同，新的路由 decision digest 必须不同。这个检查曾发现真实绑定缺口，修复后才通过。

另一个负控移除未选择的 Cell，保持相同 request/feature 与所选 Cell；新的 ordered-roster 绑定让旧 decision 无法复用。它避免“参数和数值相同”掩盖调用切面变化。

另外两个已知平分案例采用事前冻结的 `first_maximum` profile，均真实执行第一个 child。它们是机制重放，不是新增独立学习样本。原始严格规则仍在相同平分输入上弃权。

五类执行负控全部通过：已完成 Circuit 不再派发；profile 被替换后拒绝恢复；SQLite 中持久化的选择被篡改后拒绝继续；未选择的坏 child 不执行；选择该坏 child 时产生原生 `OutputRangeViolation`，父子运行保持未完成。

## 成本读数与限制

V2 qualification 一共启动 12 个实际进程：8 个成功、4 个按预期拒绝。合计 wall 1.570505041 秒、子进程 CPU 约 0.36 秒。这个总数包含负控，不是单次推理时间。

严格规则恢复阶段，7 次 child 数值计算各为约 25–36 微秒；9 次 router 重算各约 35–46 微秒；9 行完整恢复执行合计约 50.59 毫秒。构建 native libraries 用 1.262 秒，链接 research binary 用 5.082 秒。完整原始纳秒数组保存在 `native/NATIVE_QUALIFICATION_COST_V2.json`。

这些是 **2 维已知资格输入、本机 native 数值与持久化** 的读数，不能外推成 3072 维学习任务的吞吐，更不能外推成广域网系统性能。记录特征读取没有执行新的 Qwen forward。教师、真实编码、工具、训练、授权和发布成本在其各自的真实实验中记录。

## 证据完整性

| 包 | 字节 | SHA-256 | 本地逐文件复核 |
|---|---:|---|---:|
| `native/NATIVE_CIRCUIT_EVIDENCE_V1.tar.xz` | 2,277,624 | `4019ca48c29f74b0dd4bb092ad349d56b402244b9a457816b25ae7b5a0b79f24` | 84 文件 |
| `native/NATIVE_CIRCUIT_EVIDENCE_V2.tar.xz` | 98,880 | `c09f7a15aa354bbde09068700ae74cab27f7b0238a2fd014085b3feec343296c` | 100 文件 |

Manifest 本身单独包含在对应包中。V1 包还包含调试符号，因此较大；两包都不携带约 51 MB 的 native executable，精确 binary hash、compiler、Cargo artifacts、linker 输入、源码和远端保留位置均记录在 build receipt 中。V2 binary SHA-256 为 `a9c262aa8adfd9ebdf2c175807fa8c5a288d5e45210e933dcf0c512810df4fa9`。

建库过程中遇到的 fetch 超时、缺失 MODULES compile input、host/application rlib 歧义等均保留。最终 build 使用 Cargo application profile 的原始 rlib，排除另一类型宇宙中的 host/build-dependency Tokio/serde。没有新增依赖，也没有把旧 checkout 冒充当前 main。

## 仍需分别证明的命题

数值正确和可恢复，不等于原始发布授权或独立学习收益。这里的 Fleet/fence/resource 是明确标注的本地 qualification fixture。当前真实路由仍是冻结图内的一次专家选择；它不是已经实现的自发 CellSplit、器官成长或独立 foundation model。

`ROUTING_BOUND.zh-CN.md` 给出了可观察信息、router 误差、平分弃权、候选增长、ridge pooling、Q24 量化及累计成本的条件推导。未知的未来分布、路由泛化误差和完整资源成本没有被设成零。
