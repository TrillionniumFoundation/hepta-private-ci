# Credit-g：每折共享 current pre 的固定 W/G 补充对照

## 1. 新问题及不能改写的历史

原Credit-g配对请求完成2次build后在fold1历史pre逐字门失败，训练/预测/AUC为0；旧raw卷丢失，完整字节核对报告留存。独立capture-first请求随后只做1次fold1 build，先保存模型再比较，实测238个pre节点中1项F64编码距离4、46权重词全同。这是新观察，不能复原旧缺失pre、确定旧失败原因或撤销旧拒绝。

本请求提出另一个明确问题：同一原数据、原五折、原program和原每折架构，在当前固定运行时构造出的每fold同一个pre上，比较written构造权重与固定Adam训练。它不以历史pre相等为新的质量门，也不声称历史资格通过。历史pre/weights仍逐字段、逐字完整报告，不消失于成功摘要。

只跑Credit-g，不再次重跑Churn/Blood/13参数资格或capture诊断。所有数据已曝光，不是新holdout或新的独立样本。尚无科学执行。

## 2. 两臂共享的数据边界

原fixture为credit-g_split4的667行、同一X.parquet/y.npy/folds.npy/meta.json及5个原fold标签；相同完整SHA。每fold仅使用fold != held的训练行和训练标签调用原program.build，原行序/reset_index不变。共享pre本身可以是训练标签依赖的统计变换，因此必须随fold训练子集重建，绝不使用full_development模型。

每fold run_build最多1次，五fold合计5次。返回后立即完整保存written_model.npz并读回，之后才读取对应历史reference。保存current/reference的canonical pre、全部F64权重词、全部字段和数组差异。即使历史pre/weights不同也继续作为观察；若与历史对应fold架构不同，仍拒绝，因为本问题明确固定原架构。模型捕获在该拒绝之前，不再丢失关键差异对象。

W和G都消费同一个保存读回的current模型pre。W预测前及G预处理前分别验证其canonical字仍等于构造后冻结字。G的训练矩阵由该pre变换训练行，标准化只拟合训练矩阵；heldout只应用同pre和同训练标准化。导出模型仍包含相同current pre，并保留原导出前后logit差报告。历史参考权重不作为G初始化、预处理替代或选择阈值。

## 3. 不变的训练与评价算法

adam_dense_control.py保持已实际13参数功能资格和此前配对执行的全部原字：三个seed0/1/2、Credit原case ordinal1、固定1000步full-batch BCE、lr=1e-3、betas=.9/.999、epsilon=1e-8、原PCG64 Glorot初始化、原链式ReLU梯度、原最终iterate和标准化导回。没有early stop、best iterate/seed、学习率选择、架构选择或再资格。所有3seed必须报告，不用测试AUC选最优。

W先完成五fold预测、五个fold AUC和pooled AUC并保全完整OOF，然后才开始G。G每fold3fit，保存初始化/末点/moments/variances、训练日志、导出模型、全部heldout预测及导出差。原官方forward/auc不变。CV AUC为fold平均；pooled AUC用全OOF；seed平均不是平均预测AUC。

本合同仍为补充对照，不是论文缺失官方trainer配置的exact reproduction；相同20 CPU秒上限也不等于实际等耗时。

## 4. 来源与不可偷换的绑定

完整原13功能门RESULT/ENTRY/PROCESS/关闭manifest与所用algorithm/sink字节仍绑定；不重跑功能门。原三个公开fixture官方实际完整终态、collection/index和五个对应fold模型来源保留。原失败Credit BYTE_REVIEW与capture实际RESULT/ENTRY/PROCESS/协议额外绑定，严格区分历史失败与诊断完成。

新输入不会取capture的模型权重作训练初点；其RESULT只解释新问题的来源。新运行时3004文件与原完整清单经显式私有site映射逐字一致，实际导入前后仍完整校验；不声称完整OS/历史进程状态相同。

原paired_runtime、control_artifacts、Adam核心、官方4模块与已实际执行的exact_fields保持完整字节。只新增current-pre数据流/完整历史差异、绑定新身份及相应计数。所有diff与旧源保留。

## 5. 科学调用与观察账

最大新增5次run_build、5次历史参考读取、5份current模型捕获，15个固定fit、15000次Adam更新/反向、15015次训练forward，15次内部heldout forward、5次官方written和15次官方梯度模型forward、24次官方AUC、15次唯一导出。原source详细矩阵/行访问/exp/BCE计数不删。总20个模型存储读回，其中5个构造模型和15个导出模型，均为真实模型工件，不能写成0新checkpoint。

额外观察计数：5组pre/权重完整比较，最多5120个成对pre节点、1280个配对权重槽位，W/G各5次current-pre字节身份检查；没有新增forward、loss或优化查询。每份pre与每模型的原有界比较器限制保持；超界停止保留前缀，不截断或调大封套。

相应原三项+两恢复+capture累计23build/60fit/60000Adam/96AUC保持。只有本新请求完整执行后，才可另外增加5/15/15000/24；不在准备阶段提前记完成。

## 6. 成本口径

S含数据读取、全部构造、capture-first保存、历史比较、共享预处理准备；W为written评价；G为原固定训练与评价。完整历史差异的观测成本纳入S，两逻辑冷臂各S+W和S+G，因此S不漏计也不把逻辑总和相加。阶段进入与退出、失败部分均沿原Costs记录。

每逻辑冷臂合作CPU上限仍20秒，不为已知结果扩大训练预算。entry/import/全依赖SHA/输出关闭、parent自身及独立wait4分开记，互相包含的时间不能相加。上游Agent生成/选择program历史成本unknown，不用成品program replay冒充端到端生成费用。独立安装准备成本已另保全，不在每fit重复归账。

## 7. 固定执行与输出

新key为wsp601614-corewsp-currentpre-credit-20261221-v1。当前同一隔离site与CPython3.12.16/NumPy2.3.5/pandas2.2.3/SciPy1.17.0/PyArrow23.0.1/threadpoolctl3.6.0全身份冻结。普通threadpool_info、真实线程数、fenv与动态模块全字校验保留，libc缓存整合作用域明确。-I忽略PYTHONHASHSEED，不把环境值当真实hash seed。允许正常Arrow线程，不装新seccomp、不安装/更改任何全局包。

child45/46CPU、60wall、AS1GiB、FSIZE4MiB、NOFILE64、CPU0、nice15；entry合作43CPU/58wall。parent8/49到Popen后8/10、90wall，继承硬上限相容；它不是父子aggregate硬限额。唯一Popen、create-only workspace执行根，未知/失败不自动重试，不操作任何旧云对象/Pocket4。

sink仍单件1MiB、实际完整/部分写前缀总3MiB、256对象；parent最多280原件、3538944B原前缀、ZIP≤4MiB。这是实际写入硬拒绝界，不承诺任意异常元数据都可完成；超界保存已有前缀和失败，不丢失败行换成功。原147件量级之外新增每fold7个历史JSON，即35件，正常对象数仍小于256。全历史差异保存后才可能开始训练。

RESULT里的body完成不能独立构成实验成功，须entry/parent、零错误与denial、完整close/readback、独立wait4和完整归档共同通过。实际输出立即Library保全再作报告。

## 8. 当前状态

本交付是source/protocol准备，AST和byte核验不构造任何模型，不读取fixture数组做新选择。只有根节点完整review后唯一执行本冻结请求。之后无论W/G强弱都完整报告；原历史逐字资格失败不改写为成功，不外推HeptaTrader root/NDU或未见世界结论。

