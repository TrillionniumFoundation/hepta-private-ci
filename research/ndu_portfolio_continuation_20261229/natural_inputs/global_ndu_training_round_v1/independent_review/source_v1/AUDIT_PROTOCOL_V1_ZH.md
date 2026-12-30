# 四臂真实全局 NDU 训练：独立公开原件审阅 V1

SOURCE_ONLY。五个标准库reader、本文和复用记录；没有导入科学候选、Torch、NumPy或Tensor serializer，没有训练、模型/反向/求根调用，也没有私有Tensor反序列化。actual已由runtime唯一执行，但本reader尚未执行。后续审阅执行也由runtime_compute唯一负责。

## 1. 唯一对象、身份和入口

对象固定为 continuation-20261229/execution/global_ndu_training_actual_rog_v1/global_ndu_training_work。33科学件锁定SOURCE_FREEZE_V2 d2a7ff63d64b1184e15fad59d71b2a96d658e7f37b09f172960c6584fad18cee；ROG RUN22450B锁定a6ec7d2bfb0a2255b49dbb745e95adbaa614b9d228e0f4a0906b72f9ba45a82b；14输入锁定transport INPUT_IDENTITIES_V1 807ec0b6e0894909addd894c1636e223217a3246a123e02a6d8db4695200f279。

runtime在收取后另写audit bindings，严格只有schema、actual_directory、run_receipt、result、artifact_manifest。schema为hepta.global-ndu-training-readonly-audit-bindings.v1；后三件是{bytes,sha256}，绑定原工作根RUN_RECEIPT.json、results/RESULT.json、artifacts/training_artifact_manifest.json。未知actual身份不由source预填。

先核本reader七件外部freeze，再导入五个reader。必须原RUN已记录完整子树ECHILD静止，才允许随后artifact/hash I/O。没有重启科学、补算分臂、回退模型或加载私有权重接口。身份改变另出候选，不能接受任意实验。

## 2. 复用、模块和具体核对

严格JSON、流式SHA、输入前后不变和有限失败记录改编自已实跑shared_capture_actual_review_source_v2/audit_support.py；去除旧capture/owner常量，并把重复键/非有限数拒绝扩到JSONL。不是原reader逐字复用或既有执行资格，具体身份见REUSE_PROVENANCE_V1.json。ZIP检查独立重写读取实际V2格式，不调用科学archive builder/recover。

- audit_support.py：固定源/输入/RUN、有限只读、严格JSON、检查滚动摘要、分类数量和有限失败。
- audit_records.py：完整四臂、128公开Y/MSE算术、首个接受/全拒绝轨迹、参数版本语义、全部固定质量对照。
- audit_events.py：全部事件、模块hook、实际backward完成、预算、完整law与16块重放、原scalar trace。
- audit_files.py：33科学/52包件/14输入、opaque私有字节、原ZIP和28运输卷、88/8/96MiB容量。
- audit_training.py：唯一入口，阶段普通异常分别保存，继续独立可读阶段，报告写全新目录。

源码按support+entry、records、events、files四组，每组不足500行。

必须核：

1. source科学和transport before/after逐字一致，14原准备件与copied input逐项hash。原90792Bmanifest不变；不重新归一化像素/PCM，不补造目标。
2. original_mean、original_ndu、context_mean、context_ndu顺序固定。相同架构初始参数身份及初态留出内容/共同目标相同。原每模态18活动Tensor、Context20；每模态4无效gate/out不变。公开移动范数/身份不冒充私有逐值复算。
3. 每次完整128-law首遍、16个B8同generation重放、真实backward begin/finish、实际覆盖和逐块Y字节一致。原coverage.model_backwards_verified=false保留，实际反传由独立事件链确认。
4. 固定六eta=2^(-6-j)，每个已发生拒绝都保留。用公开F/slope核gain、required=1e-4*eta*slope+8e-12、首个接受和停止；不另求根，不用留出结果选步长。每步从原参数提案，原恢复声明及最终身份相连。
5. 逐Linear/block/decoder完成hook累加到prediction，再到分臂/总预算。每样本原始/Context MAC：I312832/341504、S925696/991232；events I56/S128，输出逻辑B I6272/S32768。实际数与3328预测/384模型反传/17114333184MAC/2449408events/519700480B上限比较，上限不当实际。
6. 每个成功scalar forward80步、backward0步，原residual门2e-12；4前置root/backward及value/cotangent事件顺序与Trace一致。207/28/16560是上限。
7. 公开64逐例MSE/分位数、128Y、mean/variance/rhs/D全量重算。Python binary64与math.fsum仅作一致性诊断，atol2e-12/rtol2e-10；root residual另核原门与独立h(U)-F诊断。不是向外舍入证明，不能改变科学接受/残差阈值。
8. 所有初/终validation/test、全部trial、train-only均值/静音、target-copy无瓶颈参照都保留。输出预声明mean/NDU及Context/original全差值，不挑正项。原数据为development heldout，非pristine确认。
9. 28正常PT只字节hash/CRC。CURRENT是最后接受版本；GRADIENT_POINT/GRADIENT是最后一次尝试的提案前点，可能不同于最终权重。被覆盖中间版本只剩公开身份，不能声称其Tensor仍留存。FINAL绑定原评估generation；不加载值。失败发生在结果记录前的额外工作/更新保持unknown。
10. EVENTS连续000起，最多16段/每段2MiB/每行16384B/总10000行，索引与时钟核验。evidence.public_bytes是RESULT写入前总量；physical_written_bytes另含全部覆盖写，不等于最终保留字节。
11. 原ZIP所有成员CRC/SHA与原文件、已有public_review副本相符。公共白名单只冻结源/指定JSON/日志；private/pending/unlisted原件保持分类，不公开PT/DB/像素/PCM。
12. 4公开+24私有regular运输ZIP，used的fragment.bin连续重组原ZIP；unused22B有效空ZIP明确不是科学证据。29用户件含manifest≤88MiB，加2平台reserved最大8MiB，总上界≤96MiB。actual reserved未知，不冒称云实际用量。archive_complete=false只验证原字节，不称有效完整ZIP。

## 3. 成功、失败和局限

审阅passed表示覆盖范围内原件/公开运算一致，不要求质量提升。原科学passed由完整执行、四臂各至少一次接受更新、无取证错误决定；不保证留出MSE、共同U或语音胜过静音。负差全部保留；相同最多更新数不是相同实际算力，Context新增结构/参数差异不全归因于单一机制。

固定beta下，本冻结算法D*g_U=g_F并在F上搜索，精确实数轨迹对rho/lambda消去。不能声称本轮证明递归lambda独立训练优势。128原子是两类独立任务的混合，非同context同时组合，也非逐stage动态NDU。原.5初态、Initial54弱信号和旧成本负结果不被覆盖。

审阅不加载PT，故不会独立证明完整梯度、参数更新量或重建Tensor逐值等价；相关结论只来自原source/身份/公开计量链。另做私有Tensor审计需独立授权和范围。

每个审阅阶段普通异常保留原错误、已完成检查、缺失覆盖；独立可读阶段继续。不能补造科学结果。所有检查按固定顺序进入SHA摘要/分类数量，前128失败有限全文保存，其余仍计数/入摘要。原科学false保持false，审阅错误不重写科学或调阈。

## 4. 唯一后续只读执行

root接受源、runtime收取actual并写绑定后：

python3 -I -S -B AUDIT_SOURCE/audit_training.py --source-freeze AUDIT_SOURCE/SOURCE_FREEZE_V1.json --source-freeze-sha256 FROZEN_SHA --bindings AFTER_RUN_AUDIT_BINDINGS --bindings-sha256 BINDING_SHA --output NEW_REVIEW_DIRECTORY

1CPU、逐进程AS512MiB、外层120s；0Torch/模型/native/科学重跑。输出不在原actual目录、不覆写旧报告。科学原件、云失败和Git均不修改。authoritative/H生命周期由runtime原安全回执与root另核；此reader直接核原scientific RUN、环境和子树静止。
