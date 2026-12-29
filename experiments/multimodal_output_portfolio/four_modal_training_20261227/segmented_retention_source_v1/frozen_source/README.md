# 四模态完整 typed 返回与两阶段恢复接口

本包是独立源码候选。11 个数值核心不变；尚未运行新的八项纯资格或任何四模态科学。

## 记录语义

`PhaseRetention.retain({'label': label, 'value': value})` 保留全部允许的类型图。完整逻辑图超过旧单帧250000节点时，按内容分片保存；旧 HN4GC04 每帧限制不变。每个逻辑返回的全部分片和最终清单实际 flush、fsync、全帧读回成功后，才返回原 Recorder 所需的 durable/sequence/sha256。记录成功、数据持久成功、调用者收到 ACK 分开记账。部分分片已持久但最终清单缺失，仍是未完成逻辑返回。

27类字段、模块和来源 SHA 在 CLASS_REGISTRY.json。普通 readback 不导入这些数值类。单独的 `GraphView.restore_live(classes)` 在外部完成源/正常终态/归档准入后，使用 object.__new__ 和原保存字段恢复真实类，再逐字比较全部节点、别名、F64/NumPy 字、C/F顺序和整数；不调用构造器、seal、forward或随机抽样。immutable NPY缓存来自已通过的T内存修订，每一独立数组快照仍读全字节并核SHA。普通小投影上限32768节点；独立live restore明确上限1000000节点。2GiB AS不增加，未声称实际大图必定在预算内完成。

## Wrapper接口

`PhaseRetention(root, phase_id, kind, seconds, raw_cap, source_manifest_sha256, admission, classes=None, split_role=None)` 的具名参数见函数本身。kind为full/direct/training。两个拆分角色只适用于full：generation_only、score_saved。auxiliary admission必须包含源SHA和完整prior declared_work；full/direct必须额外含实际cohort、两个observation、base、actuator与actuator source SHA，full再含kernel/critic。score_saved还含独立得到的saved_generation。

before_compute仅在原请求持久后允许下一数值入口；native_retain保全完整native回调；note_failure保留外层原异常；close(recorder, expected_named=...)只封一次，全部请求、返回、实际work、顺序ACK与完整typed图读回通过后产生PHASE_REFERENCE。物理capture/frame数是实际分片结果，不等于named call或logical return数。

## 两个独立normal作业

A：inputs74 + baseline_generation1028；48bundles/192payloads，256ticks，0targets、0native。generation seal中所有192份原bytes必须真实读回；新增payload_readback字段绑定实际报告SHA。A完整快照名固定为mm4.stage_a.complete_generation_return。

`admit_generation(actual_result, stage_arguments, audit_root=...)` 要求实际normal完整两流、PROCESS、source-after、两个完整归档、两个phase，随后再次只读A全部typed返回。stage_arguments是complete_stage('A',...)的具名原控制与精确路径参数；wrapper必须先保留并验证这些原控制。返回proof不是输入者自填的成功位。

只有根代理独立接受A后，才允许按固定承诺把desktop两个私有descriptor和八个payload受控传到ROG。`restore_generation(proof)` 返回(live_handoff, report)；恢复I/O独立记账，不冒充科学named calls。原generation_receipt的phase_id保持baseline_generation，不与B的sequence跨journal比大小。

B：targets22、baseline_score463、training59、shared1491、direct749、summary1。baseline_score只复用真实A的生成图，不重新生成192；shared192与Direct128是监督后的development输出。A+B合计3887named、128bundles/512payloads、16fresh LINEARIZE、512ticks。逻辑保全A2368+B5985=8353，包括八相位的admission/final-ledger共16；物理帧只按实际分片计数。

complete_stage必须联合实际normal、PROCESS、source-after、phase和全SHA/CRC/EOF的science/control archives；GROUP_CLOSE或reader标签不能单独证明整个作业成功。complete_run拒绝单进程成功捷径。mm4_archive为新的大文件数上限配置，旧actor72_io和recorder均原字保留；哈希及CRC验证按1MiB流读。

## 固定纯8资格

qualify_fragmentation.py仅使用合成类型/数组/字节，复用真实Recorder、writer和fragmented reader。八组共40断言覆盖27类、250003节点、完整live restore、别名/符号零/F顺序、缺片/重排/篡改、EOF/marker、物理部分ACK与逻辑未完成区分、191拒绝及192完整封口后dummy callback。合成192测试不是一次1491科学endpoint，也不证明所有生产图能在时限内完成。

execute_fragmentation.py是唯一有界normal外层入口。出版与授权实际SHA未取得前拒绝；child work180s、wait240s、normal300s、CPU180/200、AS2GiB、1CPU、nice15固定。所有原返回、异常、stdout/stderr、源前后身份、两层streaming ZIP均保留；失败无自动重跑。源码/AST通过不能写成八组实际通过。

图缓存和分片代价单列：最多两个20MiB片段，offset索引12字节/节点；live恢复另有至多1M真实对象及别名索引。实际整体RSS/时间仍由原硬限和首次正常作业给出，不根据先前T速度作保证。范围仅研究纯计算，不提供外部不可逆动作的缓冲语义；本包不授权启动科学或自动采用结果。
