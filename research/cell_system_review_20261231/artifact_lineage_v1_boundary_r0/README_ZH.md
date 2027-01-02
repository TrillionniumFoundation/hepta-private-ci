# Artifact 多父 lineage：V1 边界修复与原执行证据

修复基于 `5be885e8dd2ab7aa4e1e90c202dc28e2cdf5badb`，正常源码提交为 `57ac2ca1be5d1dd1f241b7101280578fe6861e4a`，源码树 `51ed7ba95d6a7a05bb3a5b7a3c0a8703e8cc82ea`。

V2 manifest 继续完整保存多父信息。向单父 V1 registry 投影的 owner 兼容边界现在显式返回 `UnsupportedCompatibilityLineage`，覆盖常规注册、所有共用落盘阶段、PFT 前置写、继续恢复、provenance 和 live dataset 绑定。历史 DENY_ALL ACK 仍可作为已经发生的事实读回。

## 实际执行

| 原记录 | 实际结果 | 范围 |
| --- | --- | --- |
| `native-001-red` | 1 项失败，334 跳过；默认两次尝试均复现 | 原基线 owner 对两个父的丢失投影返回成功 ACK |
| `native-002-candidate` | 编译退出 101，测试未执行 | 新测试空向量类型推断 E0282，原失败保留 |
| `native-003-candidate` | 340 项通过，1 项原有跳过；23.674 s | 完整默认 `codex-hepta-learning-artifacts`；源码前后不变 |
| `tooling-004` | 包装器前置断言失败，Rust 命令未启动 | porcelain 首行空白解析错误，原 supervisor 错误保留 |
| `tooling-005` | `just fix` 退出 0，`just fmt` 退出 0 | fix 无源码变动；fmt 仅机械格式变化，之后未重测 |

7 个新增回归覆盖 0/1/2/3/64 父、完整 rich preimage、已有 ACK/文件目录不变、被拒请求无 ACK、拒绝后同 owner 继续合法发布、直接 phase API、旧 payload、live binding 和单父祖先撤销。

完整原日志、源码前后 manifest、三版候选、独立审查、post-tooling 差异与正常 Git 提交回执保存在 `ANCESTRY_EVIDENCE.json.gz`。`PUBLICATION_FORMAT.json` 固定压缩和解压后字节的长度与 SHA256。压缩 JSON 的每个 member 都保存独立长度、SHA256 和原始 bytes 的 base64；它是原件容器，不是重跑产生的新实验。

`LINEAGE_BOUNDARY_PROOF_ZH.md` 给出部分转换、实际效果边界和证据口径。独立 reviewer 没有运行 native 测试，340 项执行来自本轮 ROG 原日志；原测试包含的低层 fixture 不应被改称真实用户训练。

## 保留的边界

本修复关闭“多父被静默当根”的错误接受，不实现通用 DAG registry，也不把历史 lossy V1 数据自动迁移成完整图。后续 phase 回归从纯 Prepared preview 加既有 payload 开始，验证早拒绝和无副作用；不声称执行了持久 RegistryDurable/WitnessDurable 的冷恢复面板。

只接收 V1 manifest 的低层 registry/storage API 不携带 rich 父集合；本修复不为这类调用恢复调用者未声明的 ancestry，也不把它们改称全局训练准入门。

撤销使用资格不等于从权重中删除历史训练贡献；Gaussian adoption/migration、typed retrieval V2 到 Observer Outcome、完整数据撤销重建仍各有独立任务。没有增加 HIA feature、Windows、整树 main 或真实 checkpoint 训练资格。

源码提交使用正常 Git 和原主机已有身份；源仓与隔离仓的可执行非 sample hooks 均为 0，未禁用 hooks。发布时只读检查 main `b4b0e1fdfcf21a8c1809a10e42817ac3380c1500` 的七个原路径均仍与冻结基线同 blob，新测试路径不存在；测试资格仍绑定冻结基线，未重基移动 main。
