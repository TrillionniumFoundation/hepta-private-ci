# FINISH 原始输出的独立重算

这是完整数据收回后的读者核验。生成源码已在5a5f5233冻结，真实执行完成后才编写本读者；不能称为盲审、预注册质量假设检验或新的模型实验。INPUTS.json固定14个原始结果/执行成员、旧11输入文件、原共享prefix包、两个读者源hash以及2e-10绝对数值容差。成功条件不要求任何质量改善。

## 核对内容

audit_metrics.py用逐标量math.fsum计算平方误差、范数和每个gallery点积，用Python稳定排序明确处理平局；不导入producer、Torch或其metrics函数。audit_finish.py读取全部48个完成输出，核对672个重算指标数组、48个生成数组身份及528个摘要字段，共1248项数组/摘要比较；此外独立核对24个历史终点逐字节相同、72条真实调用的六字段、37个Linear层的次数/形状/MAC，以及保存的75个权重hash记录一致。

条件分支执行37层，unconditional分支跳过两层context_proj，不能将37简单乘以72。每层费用按实际条件调用次数与加载记录中的矩阵维度重算。保存的权重hash一致仍是记录核对，本读者没有再次读取真实模型buffer。

全部完整1/7/25均匀网格从同一旧原始输出重算，必须与新FINISH候选一起报告。complete_7花14个batch NFE，prefix7后FINISH花16；二者时钟网格不同。零标准化向量和输入identity基线同时保留。任务是同一图像的特征重建，identity是有意义的诊断，不能靠这个任务宣称新模型胜过已有生成器。

## 成本与数据单位

当前模型接口固定batch=8，同一cohort的八图共同选动作。每图指标只是诊断；本读者不会按图挑最优步数后把均值成本当作可执行策略。12个cohort复用同八图，mean/sampled、三噪声和cyclic条件不是独立内容样本，不据此构造独立内容测试集或泛化置信区间。

48个输出的实验新增调用为72 batch NFE/576 sample NFE。共享prefix原实验已付600 batch NFE；单路径候选2/4/16/50是部署时某一条路径的成本，和同时采集全部候选的672不能混用。旧Natural36完整基线已付792 batch NFE，不算成此次新增；读者本身的新增模型调用为0。所有费用都尚未包含encoder、CLIP或端到端服务开销。

## 执行与结果

使用INPUTS.json中的NumPy版本。参数run-bundle为本目录上级ORIGINAL_RESULTS.zip；prefix-bundle为冻结共享prefix的ORIGINAL_RESULTS.zip；original-root为旧11个原始文件的目录。output须不存在；source-commit为已发布的完整40位读者commit。脚本自身限制body墙时120秒，执行wrapper还需保留完整stdout/stderr、外层起止、源hash及退出状态。

输出CASES.jsonl保留所有比较，RESULT.json保留全部cohort、每图质量、paired比较和分层汇总。读者失败也必须保存原结果，不通过修改源码/容差覆盖；更正读者后需使用新版本和新结果目录。墙时只度量读者body，不用于声称模型延迟或加速。
