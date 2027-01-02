# HCSN 全可见仓库分支清点与整合增量

日期：2027-01-02，America/New_York。

## 范围与结果

从连接实际可访问的41个仓库逐页读取分支：14个公开仓库、27个私有仓库，共165页、13,706个唯一仓库/分支对，分页错误0。公开仓库合计11,030个分支记录。每个仓库最后一页均已结束，读取不是原子快照；私有详情只保存在私有原件中。

全部分支名严格按HCSN/FBSDE字样选出286个不同head，跨5个仓库；其中273个公开head、13个私有head。广义名称筛选另包含neuron/cell/pft/stem/weight等边界词，共1,473个候选。名称不匹配或索引零命中不证明无相关内容。

286个严格head均完成与固定默认头的ancestry比较，API全部报告diverged。262个比较恰好返回300条文件记录，按可能截断处理，即使too_large为null。ahead或diverged不等于同量独有研究；主线可能已通过squash、重写或逐路径迁移保留相同内容。

主仓比较基线固定为 `8d6972479eb17090936be89e825d739fbb710138`，未把不同时点的main混为一个基线。[PUBLIC_SCOPE.json](PUBLIC_SCOPE.json)保留公开head、merge-base、ahead/behind与截断标记。此前273指定分支的完整路径/blob审计仍保留其原b648eab6时点，本次ancestry刷新不替代旧内容比较，也不转授到新head。

## 具体主线整合缺口

[Pair population分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0fcb844d1ecc84c1e65a1cbf356f7e2a772c7171)与[PR #8949](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8949)包含当前价值读取和精确子代接回原CellPopulationRun的12个源码改动。固定主线02c3b793中，六个新源不存在，六个旧源与分支不同；相关三组研究/资格目录也未进入该主线。

root取回12份分支源码与六份当前主线源码，匹配全部Git blob并核对完整差分。直接复制旧cell_kernel.rs会删除主线新增的gaussian_worker_binding、gaussian_request、gaussian_checkpoint三个方法。当前候选只插入Pair checkpoint借用方法，保留三方法；另外11份Pair源保持原分支字节。候选0执行，不继承旧测试资格。

Pair value从原owner当前独立witness重取checkpoint，再绑定operation、request、clock与head；子代genesis复用原journal的prepare/open/reopen/receipt。范围是当前状态消费和谱系续接，共享过去不算新增工作，不赋予动作权限；没有由此完成任意语义权重编辑或完整RSI。

## 后继原CI：局部成功与全局失败

旧专用run53251113773报告受测12源、定向7通过及默认neuron整包587通过/1既有跳过，并保留其后fix/fmt字节未测试的历史。

本次进一步回取[后继source-head job164935116811](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53258592775/job/164935116811)完整解码日志。受测head为0fcb844d，before/after干净且相同。实际PASS行有587个不同codex-hepta-neuron测试名，含七项Pair population；未观察到该crate的FAIL或FLAKY行。日志没有独立crate跳过汇总，因此不补造零跳过。这是旧运行回收，不是新测试，也不转给新主线Gaussian整合字节。

同一广泛CI报告23,341测试运行、23,340通过、1失败、92跳过，另有1项曾失败后重试通过的flaky。最终失败为owner_service_invalid_durable_drain_does_not_acknowledge_or_reopen，两次尝试均失败。全局CI required仍failure，局部PASS不抵消它。

失败断言期望IdentityConflict。当前生产读取器先要求私有文件权限，测试却用受进程umask影响的fs::write创建无效内容；静态分析显示它可先触发PathBoundary，未进入预期内容冲突分支。独立修订候选只将fixture创建明确为0600，保留原断言与生产拒绝条件，尚待运行验证。

另两份原日志定位到Codespell既有NDU文档的证据绑定变化，以及五个工作流文件的Prettier格式问题。native汇总失败仍须追至具体消费者子作业。本轮没有修改required门、重放旧作业或将失败改记成功。

## 原件与整合

完整分支清点、286份完整比较响应、PR/check状态、四份原解码日志和来源清单已保存于私有归档。公开入口不包含私有仓库名或远端凭据。归档2,629,293字节，SHA256 `7958a7fdea5c81537449a2d20ae9bbd0acf84455b03b7feff2662a6e4dea0350`。

候选按既有fixture修正、Pair value接线、Pair clone接线三个阶段审阅与验证，保留当前Gaussian增量。对可能截断的分支继续使用Git树和完整内容差量核对；不能把300行当全量。保持HIA分支及并发源码，只合并来源和消费者已核对的活动内容。

本次分支变更、删除和新科学运行均为0。全可见分支元数据、指定名称head的ancestry与上述具体源码/原CI补审已完成；全部分支语义、证明和所有blocker没有提前记为完成。
