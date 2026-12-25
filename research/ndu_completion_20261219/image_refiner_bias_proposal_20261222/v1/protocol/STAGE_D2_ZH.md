# Stage D2：单次共享生成器权重实验与完整失败账
严格顺序为10输入身份→public/target→三seed真实拟合→30真实定向路径→label解码→两端完整律→恢复原模型。
每seed提案一次，只有64输出bias；无第二步长、重采样、优化器更新或根据结果挑选输入。零步仍执行原定两端，并可能被严格NDU门拒绝。
每个拟合row从调用前开始记录，真实24层与目标logit/解析费用保留；目标只属于离线训练，label只属于后验验收。
baseline/candidate各1536完整端点，均重新调用全部physical/actor；actual返回前不使用目标和标签，完整评分不冒充live单路径费用。
3072端点、983040叶评分、30见证、3解析提案的全部MAC/CPU/IO在同一工作账内；人工选择的定向cell不是自然随机采样。
两角色共48个32行卷，逐卷保存所有概率/counts/features/logits/images/叶语义/quality/reward/正确性/pixel/q+分子，不删除负行。
TRACE中保存两端全部Dense/节点、P*历史律和精确指标；独立q+历史律与实际数组逐项核，完整新旧CE区间直接相减。
逐seed512行固定质量>=0、像素误差<=0、条件净CE增益严格下界>0三门，任一未通过都保留为提案拒绝；科学passed只表示流程/身份/记录完整。
全部30见证与各seed第0输入的对应端点逐字比较；30组合和输入ID核完后才允许label解码，最终再次核全部比较存在。
所有模型含buffer的原身份及linear绑定在finally复核；完整成功时每seed2069次角色复制、共6207次，不等于训练候选数。
任何科学/记录错误保持首错，后续清理错误另外记录；IO错误永久失败。未封卷或当前partial arrays只在原配额内另存，不重试已经失败的文件写入。
主成功计划为117个阶段数据文件，加最终RESULT/MANIFEST后119件；失败目录可多出PARTIAL_VOLUME/PARTIAL_ENDPOINT且不得标完整。
原Output逐字复用：总压缩配额1GiB减8MiB、单件128MiB、单trace原始128MiB、单NPZ数组64MiB；超限保留真实partial而停，不筛记录。
execute返回的io_before_final_result/elapsed_before_result是最终RESULT写入前窗口；最终manifest及Owner收尾总字节/总时间由外层另记，不能相加重算。
12次NPZ打开/10唯一输入、解码后的public/id/target/label及原模型/输入文件前后身份分别核；解释器/科学source/运行库身份由外层独立闭合。
旧512训练集反复曝光，MNIST已评价；本轮不称新holdout、泛化提高、原始四模态或生产接通。没有继承旧V3的收益下界。
本组仍SOURCE ONLY。只执行AST和字节检查，不执行拟合、模型、枚举、评分或新资格；root固定发布全部源与请求后才实际运行。
