# 固定共同前缀 TI 续行候选

## 新 profile 与完整策略

本包只用 P1078 中已观察训练输入 index0/ID1059、index1/ID205；三模型权重与标签/目标来源固定。prefix 始终是原 mean600 的实际单路径。仅当原 actor 已选择 TI 的最后 I refinement 时，按实际已生成 token j<5 / j>=5 选择原 baseline、mean 或 full 的 image_refiner。全部 3×3=9 张表事先固定；ID、目标、label、reward 均不进入 selector。没有新增 root coin，没有参数更新，也不从结果自动选 winner。

新 profile 是 hepta.shared-mean-TI-cache.visible-token-halves.v1。它明确组合原神经模块，不冒充另一完整模型的 on-policy 策略：输入是同一实际 mean h16、one-hot(j)10、mean image0 64 及 mean base image logits64。不会把另一模型假想生成的图像/隐藏态拼入 prefix，也不要求不同 encoder 的 latent 坐标具有同一语义。该新模块组合的数值表现只能实际检验。

严格切换整模型需要另付 encoder/head：TI 为9568+4608+1024+4928=20128，IT为11296+4608+160+3200=19264，均超过原18000 linear MAC。因此未提供假装免费重编码的分支。共享 refiner 的 prefix9568 加4928，完成TI为14496；原单路径Ledger不得归零。

## 源码接点和共同状态

single_path_generate.py 只加 typed TIContinuation 可选接口，默认 None 保留原TI表达式。Registry 复用原固定18参数/3buffer、CPU F64、无hook、无gradient和固定cost张量检查。prepare 绑定同一模型registry、同一public对象、mean root；refine保存154个cache值及其F64 words；seal只接受同一次work对象和完整TI输出。

每个已经封闭的真实cache最多调用另外两个不同suffix。每个branch携带已发生prefix账，同时记录本次新增delta；全构造费用只加实际delta，既不重置路径预算，也不重复收费prefix。cache改变、重复调用、错误root或归零prefix均拒绝并保留实际partial账。

每个输入固定j=0…9共10个真实mean TI probe，i固定0，四票取原Q52合法cell。它们先核原概率words/counts、actor context和mean输出；再检查原完整law全部100个TI history中相同j的实际context与image相等。只有此逐字门成立，才把同一确定性suffix结果复用于其余i；不采用allclose。

每个输入10×14496+20×4928=243520 MAC，两输入487040。构造任务同时求多个固定候选的counterfactual费用，与日后一次policy dispatch的实际单路径费用分列。新增九例另付115360，总602400；40次新认证exp。旧fulltree、16/18资格、旧LP和旧1920exp不重放。

## 完整law与同μ门

原mean law为320叶、整数质量n_l/D，D=2^208，全部正且和恰1。所有原概率/actor选择保持；非TI叶保持原输出，TI叶只替换确定性的最后图像。因后面无新的随机动作，每个新表定义完整闭合策略law。原mean完整LAW SHA与新SHARED_CATALOG SHA共同确定该列；组合profile/表编号另存，不能冒称原模型policy。

原exact reward为 Q_l=correct(token)(1-pixel_l)，r_l=Q_l-exact_binary64(5e-6)·linearMAC_l。M_x=Σn_l exp(-5r_l)/D。仅每j两个新图像需新exp，两个输入共40；其余全用已认证mean叶score。原160bit向外exp不变。九列分别完整整数fold；mean/mean必须逐字复现原完整mean期待值和moment。

对baseline和mean分别比较，Wε=(511/512)uniform+(1/512)ν，ε=1/512，当前uniform仅覆盖这两个固定输入。moment、−quality、pixel、normalized linearMAC对同一μ作前后差，rawMAC另列。两个顶点全部检查；上端≤0才证明非增。ratio亦保持同μ，沿原零新log CE界。mean/mean对自身使用相关的精确差0/ratio1，避免把同一interval当独立误差。其余17次比较产生34个顶点，18条比较全部保存。

## 成本与可执行范围

原读/写/当前Epoch机制不变，只有35 payload+2meta新路径；15实际输入都按原全SHA读入，9新例在actual之前。全部imports先于before数值快照。正常106次named读；最坏AUTH64KiB时30664888B<32MiB。工作240s/收尾280s/外H300s、2GiB、CPU200。结果5件及完整partial/final错误保存；Root唯一实际执行。passed只表示本次任务完整，不表示候选获益或可部署。

原完整物理价目尚缺模型加载/驻留、selector/观察、cache复制、非线性操作、随机票供应、decoder/delivery。本包计数而不填假总价；physical_budget_pass、完整P1078/C512、holdout与全局NN最优均null。此两ctx不能推广到全域。旧8/30字级失败及旧三列唯一最优mean600保持原事实。
