# 固定 coarse v2：完整实际计算与原始结果

源提交89ec6052d931145df1627cd0b88cabcbacb2cc06；回收记录时点 2026-12-17 22:34:50 UTC（纽约 2026-12-17 17:34）。

stage job1a286127a49-774e-32c4 exit0。唯一数学job1a286132b8e-774e-32d0 exit0、输出完整，parent全阶段4.34235825秒；child CPU4.060987秒、peak RSS27951104B，parent peak25018368B。原group已清空，来源与快照前后相同，保持原180/181CPU、240秒whole、512MiB观察RSS与2秒cleanup合同。

## 真实数学结果

原heldout16、lambda500及原固定mesh全部执行：160 physical rows、2064 grouped terms、12208 CDF区间调用，实际1033104 Taylor求和项。无模型、actor、RNG或原训练重跑。

finite-lambda normalized partition mixture约[0.8515552139486043,1.1485363661675880]；理想模型CE增益约[-0.1978405810015520,0.2295584826058984]。上述小数仅显示摘要，严格80位端点见原run_01/calculation/result.json。

**verdict=inconclusive**。passed表示完整算术、来源与资源门通过，尚未证明正收益。statistical_acceptance=false、F64_sampler_error_verified=false；原一次SGD负结果与accepted=false保持。

## 回收范围

16个prompt原JSON共5194264B，按每文件固定版本分80个binary块读取，逐块及全文件SHA核对，全部重建Git blob等于原artifact_manifest。另完整回取result、child/start receipts、stdout/stderr、五source snapshot、transport manifest、parent receipt/inventory及stage receipt。

本目录保存全部27个非gzip payload成员与parent inventory/receipt，共29个run文件；另存stage receipt。53份冗余gzip分片保留在原远端task，未重复拷入Git；没有声称独立下载它们。原producer manifest的80成员清单完整保留，因此其中transport分片路径不表示本Git目录也重复保存这些分片。全部原数学JSON已经完整恢复，无需解压或再次积分。

原task包括gzip、staging、两最终JSON共7285334B，低于16MiB。远端原目录 /Users/qianqi/HeptaRuntimeTasks/ndu-teacher-coarse-partition-20261217-v2 保持。v1时钟失败保留在coarse_run_01。runtime原响应直接存文本，避免u64 request_fingerprint经过JavaScript Number舍入后被重写。

后续包络收紧使用新源和独立任务，不能覆盖本次inconclusive。固定候选129项不构成全85维类最优性；理想模型界不替代原浮点采样器误差界。
