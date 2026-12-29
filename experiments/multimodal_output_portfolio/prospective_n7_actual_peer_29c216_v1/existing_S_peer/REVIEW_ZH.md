# New7 已有 G/R 与外部 S V1/V2 独立静审

## 结论与范围

本次刷新发现外部已经完成新的 G、独立 R 及完整重准入，并形成独立 S 实现。因此没有另写第二套 T/S，没有启动任何 H、模型、生成、评分、native、codec、目标或 Git 操作。独立包保留完整公开新 G/R 小原件、S V1/V2 源码/normal/资格结果及精确差分；科学大归档和私人目标正文没有读取或复制。

V1（MF `75a77d9788bf44bcad85282fdd13b289d38905299db9afc97bd568c514b04d23`）存在已由原作者确认的组合证明容量问题，不可启动。V2（MF `b5d505caa296524028fa8638a149f7960a04a0fc87645b6d59f892cad98d0395`）将恢复证明和 S 读回证明分别完整保存，总结果只存逐件 pin；原 helper、目标释放实现、费用和数学矩阵均未改。已完整读 V1 八个 Python、V2 四个变更的全部差分和两份协议。就该容量修订和其余所读 S 接线，未确认新的确定实现阻断。

但是，本包不是实际 T/S 成功准入。当前限定公开快照未提供 T 的实际 normal 四原件、输入及35件安装结果。源码中的“original successful T”是后续输入条件，不是已经取得该实际的证据。严格的“新 G/R 和 S 源冻结后才首次为本次试验取得/安装目标”仍需 root 的真实操作链闭合。`root_T_barrier_released=true` 本身不能证明历史时间顺序。本报告刻意不提供可直接用作 S `source_review.passed=true` 的无条件凭证。

## 实际新 G/R：不用再生成或再跑 R

|阶段|实际 job|正常终态/两流|原件说明|
|---|---|---|---|
|新 G|1a2b8e286e9-49c7-b3d|exit0，319/0|21 phases、5271 named、280 bundles、1120 payload|
|新 R|1a2b8ee0147-49c7-c0c|exit0，317/0|14 candidate-row，joint96/direct64，各行完整 typed/字节读回|
|最终 G/R 重准入|1a2b8f4d300-49c7-c64|exit0，665/0|实际 R input 精确指向同一个 G；完整两档门，无新科学|

本地执行的是 stdlib 元数据核对，237项通过；V2追加70项通过，共307项，不是307次实验。9个原 normal 共18条完整两流均逐字核对 hex/text、offset/EOF、status计数、durability、job/key/argv；包括一次 source-freeze 原失败（exit1、0/348），没有抹去。

`new_GR_actual/FULL_ADMISSION/G_R_FROZEN_BINDINGS_v1__RESULT.json` 52,756 B / `7671580fd6f8f5a735e878f1e90dff6fb52ec33cbe4bd770c934161d54f066bc` 是实际完整重准入输出。`operator_source/FINAL_G_R_ADMISSION.py` 3,598 B 与其实际 normal REQUEST 的 `-c` 参数逐字相同。该程序在成功输出前明确检查旧固定 `first_target_install_r3` 不存在。因此，这次正常成功证明那个指定旧 T 输出根在该检查点尚不存在；它不证明所有主机/路径的目标从未曝光，也不证明此后没有目标操作。

本次没有重新读 2.09GB G 科学档。完整档结论来自已绑定的实际成功重准入和其原始收据；这里独立核对完整公开 normal、输入、结果和归档 pins 的一致性，范围不扩大为本地重新全归档扫描。

## S V1 容量问题与 V2 实际修订

V1 `new7_s_run.py` 把14份完整恢复证明嵌入 `study.restore_reports`，又在 `SCORING_RETURN` 调用 `mm4_public.save → project`。该公共投影固定 300,000 visits / depth64。外部 `V1_CAPACITY_REVIEW_UPDATE_ZH.md` 明确将 V1 保留为不可执行稿。

V2只改4个 Python及协议：

- `new7_s_common.py`：新 root/key；新增 `keep_complete_proof`，仍调用原 create-only、fsync、全字读回写入，不提高投影门。
- `new7_s_run.py`：完整恢复证明各自保存为 `RESTORE_ii_name.json`；总表保存完整 pin、row identity、phase identity。
- `new7_s_readback.py`：逐份读回新文件，与对应实际 typed admission 完整投影相等，再核 row score/原target law；16个 S phase完整读回证明逐份保存，总报告只存 pin。
- `qualify_source_only.py`：读取已经完成的 R 元数据证明，逐份原字保存/读回，并实际验证旧14份合并投影被拒绝、紧凑索引被接受。不调用模型、native、codec、评分或目标。

V2冻结 normal `1a2b9011ad6-49c7-d50` exit0，2507/0；纯接口/保存证明资格 `1a2b90201c2-49c7-d5b` exit0，54/0。结果5个检查组，14份 proof 的输入、输出 bytes/SHA分别与原 R RESULT完全相同。完整 proof 正文仍在远端；本审未再次下载11MB证明集合。资格不等于未来全部 S 总结果已跑通，各最终投影/阶段/归档门继续保留。

早前即时消息把319,173 visits称为“单份”，这一限定不准确，现明确撤回：实际V2资格验证的是旧14份**合并对象**超限，以及每份原件可分别保存。没有把该更正归因于科学数据变化。

## 已闭合的评分源码链

`run_new7_score.py` 的顺序是：完整 source state / publication / input / 独立源码review / 已发生的源资格 → 环境和资源准入 → `admit_generation_and_readback` → 两份 gate JSON原字保存并完整读回 → 旧 T 全 normal/两档准入 → native旧ELF完整校验、create-only复制 → 16phase评分 → 全部typed评分读回 → 科学及控制两档完整保全。

保存 gate 的 `mm4_public.save` 实际落到 `actor72_io.write`，后者 O_EXCL 写入、file fsync、全字 readback、parent-directory fsync；不能将这里误记成只写标志。目标 phase 的 `Recorder.snapshot` 还经过 `PhaseRetention` 实际 flush/ACK；请求/返回原件、失败前沿、open-call拒绝及close不成功时不得成功的门均保留。

新的 `new7_s_admission` 实际重新核 new G/R normal及两档，核 R保存输入精确等于G绑定，registration、source、closure、7×2行、1120payload、policy/event词、0新调用；同时用旧 G/R仅证明同一7个原公共窗口及目标commitments。旧四臂112payload没有替代新1120payload。

精确 α 仍是四个P17各1/8，三个P37各1/6，两个participant各总质量1/2。原 registration 的分子/分母为字符串；新适配只接受预定规范拼写，保留原身份并另记int投影身份，之后才允许helper聚合。不把7视频当7独立participant。

helper `new7_score.py`（22,374 B / `d3f3a0daddc269ee220b0c042ab568eaec7c2f65a91f4e84ea9afffb438b859b`）与此前全文审的原件完全相同：Direct主比较固定static15；其余16mask是诊断，禁止目标后选mask；joint使用原输入可见policy，风险posterior仅诊断；主比较是相同η=4下的保存F64 raw-log external CE，recursive NDU单列。每行费用与原registration/G实际值完全相等，跨行只要求相同tariff来源，不要求不同visible-count的copy费相同。joint的4个whole-box checks失败时保存返回后拒绝，不偷偷更换门。

## T关系：可以复用什么，尚不能说什么

S只读准入函数 `new7_s_admission.py:72` 调用旧 `n7_admission.target_install`，传入的是 **旧** generation/readback绑定。旧 T 完整消费者确实核：旧G/R输入、exact fixed root/key、实际normal、science/control两档、7 descriptors +28payload、35 destination readbacks，以及 descriptor对原public commitment、source/window/episode/participant和原`private/targets/m.raw`到新`rowNN/targets/m.raw`的显式映射。

因此同一真实原T可以复用为目标**字节来源**和同cohort安装证明。它不会自动证明新candidate注册、newG/R closure、S MF及其review/qualification在T前已经冻结。原T的publication/input schema没有这些新字段的强制相等检查；S从较晚时点核新G/R，然后只读取旧T的成功，不能倒推历史次序。

最低闭合应由root保全实际T请求/开始/终态/全流、T control原input/pub、源及两档收据、安装结果metadata、operator-history的35件元数据，并比较如下真实链：

1. 新候选registration/新G封口/新R完整读回已完成。
2. 最终将执行的S源MF、评分helper、α、费用和实际源码review/资格已冻结。
3. 将上述exact pins写入并全字读回的root前T准入原件，其完成早于本轮operator获取/读取35目标正文。已有原T若不满足此序，只能作为已曝光历史来源，不能改其请求或追认“首次目标前冻结”。
4. 原T input/history/安装的35pins确为同一7个public commitments；具体job/key/路径/源/返回按实际读回，不能填模板。
5. S输入绑定该真实T；S发布/实际结果还要显式引用本次前T准入原件。现S V2入口仅要求`root_T_barrier_released`等bool，原T与newS之间的历史桥尚需独立实际控制链，而非把bool当证据。

如果T尚未执行，优先复用已经存在的T安装器，增加独立、完整实准入及原控制绑定，不重写另一套映射，不重新选择窗口，不再生成1120payload。若T已更早完成，先保留并披露真实暴露时序，由root决定有限结论/新profile，不删除历史。

`T_REQUIRED_METADATA.json` 给出从冻结代码直接推得的唯一旧T输出根/oncekey和最小metadata路径。没有T actual job_id；null明确表示尚未取得，不猜测。私有packet/target/descriptor正文不在该清单。

## 新S实际工作量和资源边界

|部分|named calls|codec decode|说明|
|---|---:|---:|---|
|目标释放|77|28|7×3 descriptor链 +28×2 payload/decode链|
|joint 七行|1554|672|7×222，24bundles/行；每行4个C0和2个CE|
|Direct 七行|1008|448|7×144，固定16诊断bundles/行，无native|
|context聚合|34|0|7行加权，同η；不是2行聚合|
|总计|2673|1148|16 phases，1120输出payload评分；原target28另列|

7个fresh native session，每个HELLO+4 LINEARIZE+QUIT，共28 LINEARIZE、0VJP、42 wire request/return pairs、161个实际原回调。新generator/encoder/optimizer/FD/DP为0；完整旧journal读取和校验不是0费用或0时间。

仅newG/R四档的固定身份及`verify_archive`流程，按已保存原档/展开字节数就需至少8,423,717,872B顺序读取（约7.845 GiB），尚未计旧G/R/checkpoint再次准入和14个完整typed restore。该算式只数文件读取，不给吞吐或完成时间保证。原G实际body604.93s、R389.23s也不能直接当作S实测。

S限额为work3600s、normal4200s、CPU3900/4000、address space3GiB/normal4GiB、每phase300s/1.5GiB、science ZIP4GiB、control64MiB、初始可用盘至少10GiB。16个phase的各自raw上限合计24GiB，大于总archive4GiB；故“4GiB一定足够”并没有由这些局部门推出。实际评分保全图远小于生成图是否足以满足总门，仍由真实门检测。当前只有可能超时/总容量风险，没有已证实的V2必然超限；不擅自改预算、不复制旧四臂S的30phase/旧计数、不宣称已有S完成能力实测。

## 交付与剩余真实门

完整metadata检查见 `PUBLIC_METADATA_REVIEW.json`（237）与 `V2_DELTA_METADATA_REVIEW.json`（70）；精确源码diff见 `SOURCE_V1_TO_V2.patch`；原normal全流在 `normal_streams/`；完整来源路径/身份分别在两份ORIGIN_INDEX；容量原HOLD独立保留。所有结论以本次限定目录读取快照为界，非全host全任务不存在证明。

下一步是root只读取实际T metadata和正常控制，或确认它尚未执行，再按最终S V2源的真实准入原件连接唯一T/S。我们没有代root运行任何科学或H调用，也没有与外部作者并行重造评分器。
