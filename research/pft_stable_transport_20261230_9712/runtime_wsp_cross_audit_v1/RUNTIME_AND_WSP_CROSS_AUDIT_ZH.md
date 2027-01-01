# PFT—Hepta—HIA：运行接口与跨研究线增量审计

本增量以本线程实际结果和固定Git源码为依据，另一路WSP研究的已报告结果单独归属。当前原生模型验证仍缺固定checkpoint、new32父基线NPZ及合格执行环境；本地最近一次只读pwd仍返回exec-server HTTP502，未启动模型任务。

## 一、HIA已有用途，应按路径评价

本线程raw-F64 bank4完整路径曾比Python rowwise慢。另一条WSP研究在固定提交d48115f7d1198c6ad87ee2362251927b2ec75c36已有R4原生规划，不能把前者扩大成HIA没有实际数值价值。

Root本次全文读取R4方法、报告和公开结果JSON，blob分别为a4d1ed360a3a41a46ee9bd7e95477cb9cf42ca60、699981c17c248a9a88c8415462b164999c85b128、cbc69c3ac695ba5b47076a1581283c9605d0b3cf。它们记录一次真实161×10 Q28 HIA求解、十次F64复制、完整13tensor重载及两个工件的4993行预测零分歧。求解wall0.396493039秒、CPU0.33920931秒；含物化和回放阶段wall5.220803953秒，独立Python参考另用35.759165796秒。这是引用既有归档研究，未计成本线程新运行；本轮没有重新核47份私有raw。

[固定R4报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d48115f7d1198c6ad87ee2362251927b2ec75c36/research/wsp_weight_edit_20261230_a9c0/hcsn_native_planning/r4/REPORT_R4.public.zh.md)

R4保留原ridge的lambda D²、输入/pivot/残差门和真实矩阵。细网格缩放不使用已知解喂identity问题。它闭合一个真实冻结目标的原生求解到离线工件链；全部目标、128轮原生循环、活跃接管和总流程效率仍须各自验证。额外精确审计旧JSON丢失的限制在原报告保留，工具输出转录不能当作原始收据。

已全文读取的最新WSP总报告还记录：HCSN间隔目标投影R1在已曝光3498行达到3227正确，交替优化R2达到3371，旧CE工件3353。R2有57修复和39回归，VAL少2个正确，128步仍使用Python/SciPy。P2当前文件只是单轮方法独立审阅，明确新增native/拟合/forward均为零。Pocket4既定小预算候选全部保持argmax，置乱标签几乎复现损失下降。任务目标、表示和预算问题仍需实际解决。

## 二、本线程新增的数值路线

本线程joint76精确解、384词严格RNE与192保护门已有完整原件。新增V8 Householder只调用一次，独立产生的384词与精确RNE逐字相同。未存储Delta最大浮点约束残差1.9539925233402755e-14，显式浮点算术1941320次。

这是固定候选的普通QR构造路线，可复用同输入/同1536字节的原存储门。内部Date.now观察590毫秒，工具wall约0.7秒，进程CPU/RSS不可得；不能与精确Schur whole-child计算速度比。取得特征、最初严格验证和后续任务评价费用仍须保留。新输入、新目标和新父模型需要相应新验证。

## 三、Runtime实际提供了哪些接口

固定Runtime提交为e8ae5b5fd2dbf8ced7c7a443581cf4556198efed。Root全文读以下三个相关实现，未把目录清单当全仓全文审计。

| 源文件与blob | 已有机制 | 本任务接线 |
| --- | --- | --- |
| src/mcp/weight_artifact_cohort.rs；50892ade24a1dc2674440fccfa96ba6c27056871 | 源/目标完整SHA、durable intent、owner锁、原子目录发布、恢复；最多32唯一tensor、全体1024元素及独立/整体准确L2门 | 相同tensor重复分片被拒绝；四个物理head块应先merge，再作为同一head的384元素成员提交 |
| experiments/weight/hia_wsp_owner_integrity_20261222_a467_v2/wsp_parameter_owner.py；93da3862a34e63e7492cef18dc136f7513df3cda | SQLite WAL/FULL，generation/epoch/artifact/state/reservation；外部质量回调；失败反向patch并核完整父恢复 | 当前是F64研究对象；quality_validator须绑定真实父/候选评估，不能据类名宣称F32模型已活跃切换 |
| research/wsp_native_chunks_20261230_a9c0/weight_artifact.py；f628d5cf41957fa34f84411537cab71f9bae0252 | 完整小工件F32检查与inactive发布 | 整工件16MiB；50304×128×4的完整head为25755648 B，超出该特定发布器；64KiB loan分块不改变总门 |

[Runtime固定源](https://github.com/TrillionniumFoundation/hepta-runtime/tree/e8ae5b5fd2dbf8ced7c7a443581cf4556198efed)

Rust cohort的2GiB源文件上限与研究发布器16MiB是不同接口。Rust receipt明确incumbent_pointer_modified=false、production_eligible=false、behavior_evaluated=false。artifact持久恢复不等于消费侧切换。训练合同只允许inference_only或显式协议的新无状态SGD/PGD，已有AdamW状态不能隐式继续。

本轮发现了单工件patch/restore及HIA工具入口，没有实测cohort服务部署或live质量owner。源码存在不能自动证明当前MCP已暴露该方法。

## 四、物理分块到去中心化训练

四物理块源码已终审：共同Lambda生成U_s=Lambda X_sᵀ；merge从收到的绝对候选减父行重算响应/能量，强制同context的4/4完整集合并核228等式。共同Lambda和父版本须一致；独立Cell各自拟合同一总目标后相加通常改变了原优化问题。

当前是已审纯函数，没有四个远程运营商实际运行。分布式费用还包括取得共同特征、统计聚合、dual分发、每个reply、失败重试和活跃版本提交。50MiB保守留存方案超过旧art32MiB云profile，须正常取得适用资源或另冻结更小真实上界；不可省略完整回复后宣称预算通过。

非线性编辑已有冻结右逆的条件式收缩证明，需要已验证的Jacobian/Lipschitz界、共同版本和完整oracle误差。完整旧向量覆盖式更新、当前点加旧残差、拼混不同历史分量是不同算法，后两类有失效反例。证明提供实现条件，不充当分布式服务运行记录。

## 五、下一段实际接线

新Pythia原生入口最多88次forward/680 positions，直接读取1536 B，不重新求解、取整或分词。缺checkpoint和精确new32 NPZ时在输入准入停止，不能用近似summary重建原基线。真实执行须保留teacher12、old32、exposed32及四条recursive/EOS输出；已用于设计的两组保护点不能当独立留出。

HIA可承担规定数值域的求解、批量算子、检查和权重写入。PFT/FBSDE的可辨识性由观测、模型族与边界条件决定；语言实现本身不会补足有限token输出中缺失的参数信息。一般模型的跨任务稳定收益仍需真实任务和费用比较。
