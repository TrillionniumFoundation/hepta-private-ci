# 双 HIA Cell：分裂、分化与冷恢复的有限资格

本次完成一个窄范围的研究 host 桥：父 Cell 在已提交的数值前沿分裂为两个具有独立身份和持久状态的子 Cell。后续观测分别调用真实 Memory 与 stopping HIA 镜像；一个子 Cell 显式切换到另一份完整 Head 权重。新进程通过外部最新锚恢复并完成剩余调用。

## 实际执行

| 项目 | 本次新增 |
|---|---:|
| 主进程 owned native | 9 |
| 新冷进程 owned native | 6 |
| Memory / stopping 核调用 | 7 / 8 |
| build-native / Core VM | 0 / 0 |
| 原 CPU Memory.ingest / stopping.reference | 0 / 0 |
| 自然任务样本 / 生产采纳 | 0 / 0 |

固定计划包含七个显式给定的二元观测、一条分裂事件和一条分化事件。日志有九条 Cell 事件、八条已提交数值 attempt。两个原服务的既有255条 owned调用保持不变，总数增加到270。两个进程各取得两个新 lease并完整关闭。分裂原样复制父节点分裂事件处的已提交状态；父节点后续更新不会倒灌到子节点。

独立审阅实际完成3,003项检查：1,551个原始成员及冻结源闭包、15次真实调用、37个返回buffer引用及全部字节、父子账本、完整新Head、冷恢复锚和五项执行前拒绝均对齐。审阅新增candidate import、reference、native调用均为零。首次SQLite内存读取限制单独保留，正式审阅使用完整原件只读副本。独审文件位于相邻研究目录。

最终停止状态为P=2、A=6、B=4。A处于该固定头的终止动作，P和B仍处于观察动作。各Cell自己新增的模型费用为P=3/64、A=2/64、B=2/37；共同祖先观测不向子Cell再收费。共享祖先历史不构成统计独立样本。

## 分化、故障与恢复边界

共享不可变genome保留原Memory Gene和两份完整Head，观察费用为1/64与1/37。分裂不改Gene或表达。分化显式记录目标表达与objective lineage，并实际调用stopping镜像读取新Head。两份Head的阈值三动作策略相同，价值权重不同；不同费用对应不同objective，不能算同一目标下的效用提升。费用只是模型约定观察费用，不是实际设备时间、能耗或货币成本。

数值执行前持久记录pending attempt；双核成功后才提交状态、事件和费用。核成功而SQL提交失败时，数值调用可能已经发生；未决attempt封锁继续执行，不自动重放。本桥不声称外部执行exactly-once。

外部最新锚绑定runtime、genome、root、序号、前沿、状态和表达；拒绝整段旧DB依赖调用者保管的最新锚。这不是正式生产账本的防回滚保证。内容哈希也不独立证明历史执行，必须联合真实HIA owner/service原日志审阅。

p01尚未执行时，独立审阅发现lease/ref部分字段类型未严格检查。p02补齐字段、固定角色slot与实际acquired lease相等绑定，通过20项机械检查。p01原源、旧19项机械结果及修订历史均保留；p01新native为零。

## 可复核身份

- p02协议SHA256：`e977d3b17271ff6e99a1f5ba5b51c55a08b8fb0b0b266950ccd1a8f8161484bb`。
- 组合runtime：`a29772b5a1c64579373c462feed61b8cd18ef3be5fbc267d4422b674f8a18a2e`。
- 完整原始ZIP SHA256：`c24922fc27811760c8506843bb05fc7fd7d8378917b7688517673d03bf0db6fc`。
- 公开证据ZIP SHA256：`238740487d19cac4597b711c4e1c8e417587ff3b4ac5a207257aff9cc84ccb09`。
- 完整原件逐成员tar.xz SHA256：`0ce3fab47bae7fadcc7834f5959ecc5958b4ce7fab982c6ba8316fb1559dd425`。

`EVIDENCE.zip`有263个成员：完整源码快照、Gene/Head、镜像、所有新增输入和返回字节、公开事件/锚/服务记录、修复历史及派生清单。11个新桥源码与p02原件逐字节相同。仅明确私有保管元数据被替换；`DERIVATION.json`与`PRIVATE_FIELD_SUBSTITUTIONS.json`逐项记录。替换后的公开JSON不冒充原私有journal commit可重哈希字节。完整原件另行持久保留，tar.xz保留全部1,551原ZIP成员字节并附容器重编码说明；原ZIP不改。

## 尚未覆盖

NativePair原资格仍绑定main9→cold6固定调用表。脱离该表的普通worker适配器需要新runtime和单独资格，不能重标旧15条历史。当前固定二元观测、事件Memory与停止头并未证明一般语言、全模态输出、设备任务、真实独立outcome、生产Cell/ledger接入或自动RSI采纳。后续接口须完整保留Gene/Head、镜像、表达和状态身份，真实任务结果由独立Observer提供。
