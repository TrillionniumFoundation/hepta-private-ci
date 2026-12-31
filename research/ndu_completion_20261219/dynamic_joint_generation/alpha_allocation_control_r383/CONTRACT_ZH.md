# 两模态 allocation 控制：精确 law 与连续覆盖

状态：SOURCE_ONLY，未AST/import/执行候选。接合20760bea条件定理；生产Torch准入、严格风险/H和完整DAG需要独立资格。

原PUBLIC包4b0b8e23593b0e251dbfad56daf0d99ca08a5ebd，503658B/b8101c170e251e834e8107ca787a178bda88776df7f7c67728e97d84a9d5de22。Root全文读取composite_training.py和composite_refinement.py。两latent、2×2 rates，MASKS原序00、10、01、11；状态满足原前缀/预算/tick守恒；预算0或tick0直接STOP。

mask_law接受显式精确归一Fraction权重。保存机器softmax提升后若和不为1，须单独声明归一目标与误差桥；此接口拒绝不归一输入，不替换生产模块。

令A=Σw a，B=Σw b，C=Σw ab。原乘积展开：
q00=(1−B)+(−A+B+C)x−Cx²；
q10=(A−C)x+Cx²；
q01=B−(B+C)x+Cx²；
q11=Cx−Cx²。
系数按常数、一次、二次输出。E[(1−a)(1−b)]≥0和ab≤a,b给max(0,A+B−1)≤C≤min(A,B)。

C保留共同latent关联，不能换成AB。weights=(1/2,1/2)、rates=((1/4,1/4),(3/4,3/4))给A=B=1/2、C=5/16；x=1/2时q=(37,11,11,5)/64，budget1条件law=(37,11,11)/59。用AB替C会把q11误成4/64。Z在budget1≥3/4，在budget2=1。固定合法mask并集保留端点零质量，仅属实数延拓，不证明Torch准入。三个矩不压缩latent posterior、下一encoder、未来观察或神经权重。

若同一实数Q有全域Lipschitz常数L、外部锚点带有效，则闭叶内rho=max(x−left,right−x)，upper=u+L*rho覆盖整叶。接口要求有序partition从0无洞覆盖到1，无重叠/零宽叶，锚点在叶内。DECLARED_REAL_EXTENSION全部锚点eligible；MACHINE_SUBSET只限制lower IDs，保留全部实数upper。ID一致性不证明准入；无eligible且无STOP返回NO_ELIGIBLE_LOWER_WITNESS，不制造gap/空域。STOP直接比较，不经continue H。最大lower选见证，tie先STOP；lower>upper拒绝。resolved叶仍完整保留，global gap也包含STOP带宽。

binding包含context/state、参数代、profile、clock、cost、continuation代与setup reference；mask state_id为冒号连接四整数。字符串一致性不证明外部来源。实际域一般为D_num(s,W,setup,profile)：不能用incumbent W下失败删另一upper child盒的候选。当前不删upper域；lower部署含义需外部完整合法策略。全DAG还需保序、逆域、child盒、可拼接与共享参数实现性。

两个独立浮点词、exact-zero flags、raw/normalizer/p/log/backup、signed-density、H/Trace/fence仍须桥接。旧原件缺字段标MISSING，不回算冒观察。目标oracle不等于无标签critic。

资源：stdlib Fraction；外部2048bits，工作16384bits；2latent/2模态/最多4mask；129anchors、128leaves。外层另固定文件字节/CPU/内存/输出。工作失败保留FAILED_OR_REFUSED，不解释为空域。源不含文件/网络/子进程/Torch/risk/H/model。下一步独立审阅和固定菜单资格，原上传身份、负结果和准入门不变。

独立审阅已修复失败前缀：每个anchor开始前保存index，完成后更新completed；已验证anchors从首项起就挂入caller journal。原版完整保留。WORK_BITS约束约分结果，Fraction内部临时整数可能更大，外层CPU/内存/产物上限另行固定。
