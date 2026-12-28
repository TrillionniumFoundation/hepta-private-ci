# Churn / Blood 显式恢复性复现：完整原件与费用

## 实际结论与两段历史

两个新请求都完成原五折、三个固定 seed、每 fit 1000 步，并在终态后立即将完整原始 ZIP 和独立 PROCESS 保存到 Library。独立逐字核对每 case 的147个原件通过；全部指标、每折 AUC、种子汇总及完整计数与旧留存报告的 F64 词相同。

每 case 的147个角色中136个SHA与旧报告相同，包括全部模型、初始化/末点/优化器状态、标准化和预测NPZ。11个不同角色是 ENTRY_RESULT、过程意图/claim/preflight/stdout、CLOSE_STATUS/EVENTS/MANIFEST/RESULT和RUNTIME前后。比较依据的是旧完整hash报告；它没有恢复已经丢失的旧raw。

原三次请求仍是 OBSERVED_TERMINAL_RAW_ARCHIVE_LOST。新两次有独立key和全原件，是已曝光数据的重复观察，不是新增独立样本。Credit-g旧两build失败没有整批重跑，单fold1诊断另记。

## 固定指标

CV AUC为五折平均；pooled AUC使用原OOF预测统一求值。以下复制已经保存的值，没有新forward/AUC调用。三个seed的平均是三个AUC的平均，不是平均预测的AUC，也没有best-seed选择。

| 数据 | 方法 | CV AUC | pooled AUC |
|---|---|---:|---:|
| Churn | 原written程序 | 0.9267693756411562 | 0.9097471665472306 |
| Churn | Adam seed 0 | 0.8692009815853645 | 0.8696893624786907 |
| Churn | Adam seed 1 | 0.868042872024524 | 0.8580680889197494 |
| Churn | Adam seed 2 | 0.8792755047328724 | 0.8421953379891127 |
| Churn | 三seed均值 | 0.872173119447587 | 0.8566509297958508 |
| Blood | 原written程序 | 0.7503098779557590 | 0.7466497125165856 |
| Blood | Adam seed 0 | 0.7440956331045003 | 0.7380141530296329 |
| Blood | Adam seed 1 | 0.7575967772692602 | 0.7537593984962406 |
| Blood | Adam seed 2 | 0.7488105453852021 | 0.7417072091994693 |
| Blood | 三seed均值 | 0.7501676519196542 | 0.7444935869084476 |

Churn固定程序在三个seed的两个指标上都较高。Blood的seed 1在两个指标上都超过written，written CV接近三seed均值。不能写成训练在所有任务/seed都更差，也没有统计显著性或一般训练方法优劣结论。

## 新增费用

S是共享数据/统计构造和预处理，W是written评价，G是固定Adam与评价。冷启动S+W和S+G共享S，不能相加冒充实际费用。秒值来自原纳秒账本展示换算。

| 数据 | S CPU秒 | W CPU秒 | G CPU秒 | 逻辑S+W | 逻辑S+G | wait4 user / sys秒 |
|---|---:|---:|---:|---:|---:|---|
| Churn | 0.137672768 | 0.020176243 | 6.879831800 | 0.157849011 | 7.017504568 | 10.610315 / 1.843514 |
| Blood | 0.104887329 | 0.012721474 | 3.860381427 | 0.117608803 | 3.965268756 | 7.386667 / 2.510027 |

Churn entry CPU12.215375526秒、parent自身0.209160314秒；Blood entry CPU9.682730779秒、parent自身0.218377656秒。entry、worker、阶段账与wait4互相包含，不能叠加。依赖恢复安装和全字检查另外保全，不当零成本，也不在每个逻辑臂重复收费。

| 范围 | 官方build | 固定fit | Adam更新 | AUC |
|---|---:|---:|---:|---:|
| 原三请求（含Credit-g失败） | 12 | 30 | 30000 | 48 |
| 新Churn/Blood恢复请求 | 10 | 30 | 30000 | 48 |
| 这两阶段合计 | 22 | 60 | 60000 | 96 |

Credit-g单fold1另增加1 build、0训练/预测/AUC。故截至本轮三项新请求结束，相关原三项与新三项累计23build、60fit、60000Adam更新、96AUC；不包含未来尚未准入的current-pre对照。

两臂同20 CPU秒上限不等于相同实际耗时。保持原1000步/3seed，没有多做训练追赶结果。written费用是给定成品program的统计构造/推理费用，上游Agent生成与选择program成本unknown而不是0。这是冻结的补充对照，不是缺少官方trainer配置的论文exact reproduction。

## 原始保全

| case | ZIP字节 | SHA256 |
|---|---:|---|
| Churn | 877341 | a0b7b2010a0ed71d11ce980f67cf42d75403cdab39a16a554a1b4c44e81de2ae |
| Blood | 795614 | f18b3683cebd38f6cf926515b62fddbce78aae261967665a0cfad54fef4ca606 |

完整Library ID分别见各case LIBRARY_RETENTION_VERIFIED.json。各归档148成员=147原件+ARCHIVE_MANIFEST；父PROCESS单独保存避免递归。完成必须由独立wait4、entry、body、零errors/denied、关闭读回、完整归档共同成立。

各case BYTE_REVIEW保存全部F64字、计数和费用；NEW_VS_OLD_RETAINED_REPORT保存全角色关系。新完整raw支持后续复核，旧raw缺口仍明确保留。公开白名单不含模型或fixture数组。没有因本报告调用新的构造、梯度、forward或AUC，也没有HeptaTrader部署/root/NDU或未见世界资格。

