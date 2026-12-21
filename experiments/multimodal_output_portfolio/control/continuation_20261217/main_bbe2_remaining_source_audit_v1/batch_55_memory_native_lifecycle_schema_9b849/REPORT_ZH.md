# Batch55：MEM1 native、线程恢复与持久执行合同全文审计

## 完成范围

固定source commit `9b849ab60cb26677831b3fcac409317093e9585e`，tree `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。50个预先固定路径、510585字节、13141行全部完成语义阅读；127个完整显示区间无缺口且不重复。6个实际截断区间保留零信用，由13个新完整区间精确补回。未用下载成功或元数据摘要代替源码阅读。

本批涵盖3个MEM1研究消费者、7个module-execution资格参考/测试、17项automation迁移、14项matrix迁移，以及9个thread/protocol/rollout/API实现与测试。语义角色41实现/9测试不冒充最初inventory类别；已知8实现+4测试，新增38原类别未定，累计124未定。SQL31项属于本批Hepta路径，但不从没有原分类器证明的实现类别中扣减。

ROOT刚完成旧900项团队接收：receipt `4a08c4dfe5c15b23b0ec1d56351caf63de8eb7e0`，正式fixed2693/12636，余9943。作者未重做旧900源码/range检查。本文50项加入后为候选2743，余9893；ROOT尚未接受该增量。Hepta剩余路径137，逐类别剩余不能视为精确。DD25旧正式1795保持，候选映射2743另附；当前main6007681c4e37a4d99ea03890a670628737e0cb5f不自动迁移。

CURRENT_COVERAGE.json、FORMAL_PREDECESSOR.json保留本次准备时1793/1795旧状态；正式交付应使用CURRENT_COVERAGE.accepted_predecessor_v2.json及FORMAL_PREDECESSOR.accepted_v2.json。后者仅衔接真实新ROOT回执，不重写历史范围、类别或源字节。

## 主要发现

### F55-01：新native worker的交付前异常责任缺口

native.py clone96–102、restart104–126先创建新NativeMemory，再restore/校验，最后return；中间失败没有局部cleanup owner。run.py300/322/354的字段赋值只在方法成功返回时发生，其最终finally只能清理旧字段，不能看见未返回的新实例。最小修复是局部责任直至成功交付，保留原失败和有限清理观察，不能改checkpoint资格或科学预算。完整原针、边界及正常回归见FUNCTIONAL_FOLLOWUPS_ZH.md。

### F55-02：初始化前缀与独立资源清理

run.py72打开events.jsonl、75构造native；构造失败发生在run的try/finally之前。457–461顺序close时前项报错使后项不再尝试。应对已取得资源分阶段负责、独立尝试清理，保留正文主因与cleanup错误。修复不改变NoUpdate/HOLD、七臂或训练菜单。本批只给最小方向和8项正常生命周期验收设计，没有postimage、fixture执行或确认现实进程泄漏。

这两项与旧F44/F46/F49产品线程、F54研究driver的资源责任原则相关，但目标路径不同；不重复标记旧问题已闭合，也不借此宣称全模态训练能力增加。

## 与主目标直接相关的结论

MEM1是真正的Python→Rust数值消费者：有predict/update/checkpoint/restore。输入为16维合成特征，online/replay更新fast state；源码明确frozen_model_changed=false、HOLD/NoUpdate，native worker重启时Python owner仍存活。相同资源caps不是相同实际工作，序列化payload不是RSS。

ThreadManager的3020行实现与3315行测试建立会话创建、交付ack、未领取cleanup、冷恢复、fork、真实shutdown后移除同身份owner的调用链。其load_latest_model_context/Session::spawn消费会话历史与provider配置，不是当前827123参数模型θ的数值loader。原代码的有界shutdown请求、失败保留责任不能改写为全部退出必定已清理；已有F49-01具体候选及ROOT原门另外保留。

当前研究树已经有每叶完整四输出、最多两次refine及joint mean/min，不应错写为只有四类概率。仍需明确实现的是raw-media encoder/初值类型、递归forward/utility同一数值合同、实际联合梯度、θcheckpoint冷加载与cell/HIA后端支持映射。详细代码接点和原针见GOAL_INTEGRATION_ZH.md，不以接口名替代consumer。

## 本批正常行为合同

- automation17项：保存dispatch attempt、schedule revision和terminal reconciliation；observer cursor、版本迁移不制造终态或资格。旧metadata版本号须按后续converged lineage一起读，不能孤立报成故障。
- matrix14项：区分intent、outbox传输、claim、entered-use与远端终态；0011保守处理旧hold，0012对同稳定transaction任一实际entered历史attempt结案。读源码不执行DDL、I/O或权限变更。
- thread_delete全实现与621行测试：持久闭包、活动writer/queue claim、外部fork引用、durable completed operation重试、ephemeral拒绝。真实fixture存在，但本批0测试。
- rollout与section：真实turn/rollback截断、UI分组和同步游标不是数值权重。section restart测试不能充当模型checkpoint恢复。
- module-execution资格：小型数值参考与当前源码binding明确其证明范围；source assertIn/文档identity/临时SQLite不自动证明产品调用或运行。

本批没有从未核完整消费者的可能路径推断新缺陷；关于thread_delete闭包追加检查的疑问未取得足够独立上下文，不列发现，也不构造竞态复现。

## 证据、执行与后继

SOURCE_IDENTITY_MANIFEST、SOURCE_READ_NOTES、COMPLETE_READ_LEDGER、RANGE_PLAN.final、REJECTED_READ_HISTORY包含原字节身份、每文件语义与全部实际阅读区间。5份不可变恢复snapshot按完成时点保留，metadata显示截断不产生源码credit。最终metadata只处理UTF-8字符串、常规完整性和路径/范围集合；实际结果另存METADATA_RESULT.actual.json，不能等同项目测试或数学实验。

本批0H、0项目/测试/native/科学运行、0AST/import、0tree/commit/ref修改。Git仅正常创建不可变文本blob并全文回读；local_exact=false，没有虚构本地落盘。ROOT负责正式接收、原门和发布。

NEXT_SCOPE_PLAN.final.json固定下一批50条尚未阅读路径275873字节：剩余20项Hepta持久schema、数值belief/endpoint reference、ATen telemetry、lane-F shadow、calibrated-router/CNS消费者及session/memory接口。计划本身0阅读信用；全仓尚未完成。
