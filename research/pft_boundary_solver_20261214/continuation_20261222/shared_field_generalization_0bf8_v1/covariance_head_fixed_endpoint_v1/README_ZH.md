# 固定端点协方差头：构造提交后再作新8验证

本包只构造一个AQ候选。H、P、D和原Euclidean参考AE全部按完整SHA固定；不重新选择margin端点，不调用梯度或优化器，不扫描epsilon。父模型是固定版本Pythia-14m，只有未绑定的输出头可写。

C取原32训练文章的64个缓存hidden的未中心化二阶矩，epsilon=trace(C)/128。trace/epsilon非正、非有限或数值rank不足即拒绝，没有替代ridge或重抽。新增C观察为0，原观察与原直接头运行成本保留在ORIGINAL_COSTS.json。

## 两个阶段

1. construct：核对全部原输入，保存CONSTRUCTION_INPUTS；构造AQ并在独立检查前保存完整AQ_HEAD和低秩FACTORS。随后做原坐标KKT核对、两族各6,438,912坐标比较、式13–15诊断、实际F32存储权重风险、真正的8步greedy与有限保护。此进程不访问validation文件。
2. root先把实际AQ参数和结果提交Git，再发布只含身份和提交确认的binding。evaluate验证绑定的9个原文件、source/protocol、AQ实际数组hash及已发布commit，然后才打开/获取validation文件。固定seed2026122214选新8文章，排除旧dev16和B16；文章SHA或64token前缀重复、数量不足均失败，不重抽。构造失败不重新拟合，验证失败不改变参数或阈值。

绑定schema为pft.fixed_endpoint_covariance_head.evaluation_binding.v1。必需字段为source_commit、protocol_sha256、construction_result_commit、publisher_verified_commit_contains_actual_AQ_and_results=true、AQ_array_sha256及construction_files。construction_files必须恰含AQ_HEAD.npz、FACTORS.npz、CANDIDATE_IDENTITY.json、CONSTRUCTION_INPUTS.npz、RESULTS.json、COMPLETION.json、SOURCE_MANIFEST.json、LAUNCH_RECEIPT.json、FINAL_MANIFEST.json，每项含bytes和sha256。root的发布/readback收据是Git提交确认依据，普通本地SHA并不充当签名。

## 核对与解释

主路径为P的完整SVD取N、G=LL.T、V=solve(L,N.T@H)、right_Q=Vplus@solve(L,N.T)、AQ=D@right_Q。独立路径从64个outer products重建C，解原坐标168×168 KKT；P必须满列rank32、投影与白化目标必须rank8，不能用无说明的伪逆掩盖KKT奇异。

理想F64风险恒等式与实际存储F32头分开。empirical_logit_mse是64个context的平均，内部对50304个词表坐标求和，不再除词表大小。实际存储系数的风险用(stored_weight-parent_weight)和固定缓存X在F64下计算；它不等于新hidden或native F32矩阵乘下的实测风险。两组rounded heads不直接套用式13–15。native F32目标、保护、实际greedy及新8预测另行报告。

主成功要求全部构造/实际保护条件、理想F64与实际存储头在缓存C上的风险严格下降，以及AQ在新8上相对parent的平均NLL变化≤0、最差2平均≤0、parent-to-AQ KL≤.01。风险严格下降留固定1e-10*max(1,reference)数值裕量。所有普通F64/F32核对均为浮点诊断，不是区间证明、未来分布保证或原全模型权重识别。AE只有冻结参考身份，不能按新验证结果择优替代AQ。

## 成本和失败

10个Python模块只做过AST/compile与固定合同静态核对，冻结前没有执行数学构造、模型forward或新验证读取。执行时整个任务cgroup为2 CPU、4GiB；每阶段native timeout300秒、child timeout270秒，两阶段预留合计600秒。每阶段只启动一次，超时或失败保留原始输出，没有自动重试。

账本计入三套主energy dense乘积、两套stored energy、4次完整词表H/P约束GEMM、2次eigvalsh、100次独立KKT block GEMM、全部row softmax/normalizer、独立F64逐行score重建、native forward、实际参数写入、缓存hash、I/O和产物保存。软件操作计数不是所有BLAS内部kernel的穷尽枚举；异常时partial kernel count明确unknown。实际OpenBLAS getter缺失时报告unavailable，不能称线程实测通过；整个cgroup的CPU上限独立核对。

MODEL/CPU/线程快照、所有部分阶段、异常traceback、stdout/stderr、child启动至回收的wall/CPU、最终文件清单都保留。完整生命周期包含源码内部各阶段，不能重复相加。H派发、源码传输、Git提交屏障与归档费用在外部执行收据单列，不冒充纯计算时间。

构造入口：launch_stage.py --stage construct --out <新目录> --protocol-sha256 <冻结SHA> --source-commit <冻结commit>。
验证入口另需--stage evaluate、--construction-dir、--binding与--binding-sha256。使用协议paths.python及既有pyarrow_deps，OPENBLAS_NUM_THREADS=OMP_NUM_THREADS=MKL_NUM_THREADS=2。原AE完整头不再次作为新产物复制。

理论来源blob：26af53345c2e93369cc283bf22c117b1ee2a64a0。两个阶段无新训练fit；本方案不能由平方logit风险下降推出未见任务CE必不恶化。
