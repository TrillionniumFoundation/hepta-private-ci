# 冻结 sampled service/NDU pilot：分组梯度与可解释性审阅

日期：2026-12-07（用户时区）。本文件审阅既有 `sampled_training_plan_v3.py` 与 `runtime/prior_closure/online_source/.../sampled_learning_v3.py`、`sampled_replay_v3.py`、`model_v3.py`。它不改32-update方案、不改风险/学习率/数据角色，worker实现由独立source审计代理负责。本轮是真实动态离散动作与多步采样生成训练，但其科学结论仍限定在已声明的有限合成任务和ideal service profile。

## 1. 实际优化对象

设actor参数为alpha，所有可训练generator参数为beta。theta=(alpha,beta)下的完整服务轨迹含随机控制动作、各层global-hit事件、条件存活电压，以及最终媒体发射。训练回报R是固定逻辑服务费用已扣除的真实交付观察；物理CPU/墙钟/审计关闭等成本另行报告，不属于该训练梯度的已认证目标。

    M(theta) = E_theta[(exp(-gamma R)-1)/gamma], gamma=2,
    A(theta) = E_theta[supervised_anchor(terminal_pre_emission_state,target)].

仅在没有可变regularizer（或者其值在全部候选参数上恒定）时，单独最小化M与最大化同一总体回报的entropic CE等价，因为

    CE(theta) = -log(1+gamma M(theta))/gamma.

但M+.05A不是`-CE+.05A`：后者风险梯度会多乘`1/(1+gamma M)`，从而改变相对于anchor的权重。冻结plan已经把目标精确写成service moment加pre-emission anchor，结果必须沿用这个表述。它也不是任意递归driver的通用NDU/FBSDE求解器。

因此当前共同权重arm应称为明确的regularized moment proxy。若另行预注册一个anchor约束`A(theta)<=a0`，`M+.05(A-a0)`也可以作为这个约束问题在固定乘子`.05`下的Lagrangian，但这并不证明当前训练满足某个anchor上限、乘子最优、强对偶或全局最优。对固定的同一可行集合，纯M与纯CE的primal最优解仍一致；将可变A直接加入目标后，这个单调变换不能跨过加法保持最优解。现有plan没有做约束乘子更新，不能事后把固定penalty解释成已经求解了约束NDU最优控制。

### 固定CE正则权重需要什么修正

写Z(theta)=E_theta[exp(-gamma R)]=1+gamma M(theta)>0。若未来另行预注册的目标确实是最大化`CE-lambda A`、lambda固定，则等价的最小化目标和梯度为

    J_CE(theta) = log Z(theta)/gamma + lambda A(theta),
    grad J_CE  = grad M(theta)/Z(theta) + lambda grad A(theta).

现有`grad M+.05 grad A`在某个固定参数点，可写成

    Z(theta) * [grad M(theta)/Z(theta) + (.05/Z(theta)) grad A(theta)].

因此其相对于CE的局部anchor权重是`.05/Z(theta)`，随模型、任务分布和风险尺度变化；不能将它解释成全过程固定`.05`的CE正则。这里是当前点的方向比较，不是在声称梯度会忽略一个真实theta依赖正则系数的导数。不同组学习率、clip及Adam也未必对共同缩放完全不变。

若Z已知或能单独求出，正确的一阶surrogate可写成

    risk_surrogate / stop_gradient(Z) + lambda * anchor_surrogate.

分母必须停止梯度：surrogate的数值不是总体M，继续对分母反传会制造不属于上式的额外项。另一个在当前点与目标梯度成正比例的构造是`risk_surrogate + lambda*stop_gradient(Z)*anchor_surrogate`，但它的共同尺度会影响具体optimizer行为。直接把`M+lambda*Z*A`作为普通可微标量求导会多出`lambda*A*grad Z`，不是所需CE目标。

用有限样本Z_hat代替Z时，一般有比率偏差：`E[g_M_hat/Z_hat]`不等于`grad M/Z`。同batch估计的分母与score/控制变量系数相关；原来均值为零的baseline校正，在除以随机分母后也不一定仍均值为零。独立分母估计虽然去掉这种相关性，仍得到`E[g_M_hat] E[1/Z_hat]`，通常因倒数的Jensen偏差而不等于目标。`stop_gradient`只排除错误链式项，不消除统计比率偏差。足够大且一致的分母估计可给渐近近似；专用无偏倒数估计需要额外条件与计算量，不能默认现有实现已经具备。

一个简单的数值误差审计条件是：Z和Z_hat均至少为预声明z_min>0，且`||g_M_hat-grad M||<=epsilon_g`、`|Z_hat-Z|<=epsilon_Z`，则

    ||g_M_hat/Z_hat - grad M/Z||
      <= epsilon_g/z_min + ||grad M|| epsilon_Z/z_min^2.

若未来改用分母学习器、两时间尺度平均或独立rollout，应报告其校准/陈旧误差，并重新冻结训练协议。当前32-update研究仍严格执行原moment+.05anchor方案，不根据结果改归一化。

## 2. 两种风险估计器与anchor的完整路径

记L_action、L_kernel、L_media、L_text为实际已记录轨迹的条件log概率总和。L_kernel是global-H概率项；条件survivor电压通过原implicit transport回传。既有score估计器的surrogate为

    stop(M_sample-b) * (L_action+L_kernel+L_media+L_text).

这里b是所有当前请求开始前冻结的历史batch均值，条件于当前优化历史为常量；不使用当前batch或未来请求。该表达式不会把交付的离散codec值当作可微连续样本。

text-RB准确积分两个文字头的四种正确/错误组合，保持观测媒体不变、保留注册observer的有限精度计算。其surrogate为

    M_RB + stop(M_RB-b) * (L_action+L_kernel+L_media).

第一项对live文字概率及其生成状态求导；integrated text不再额外叠加文字采样score。既有实现的这一区别是必要的，不能把RB当成把L_text删掉就结束。

anchor是在发射前的均值/文字logit上定义的可微监督损失，正确surrogate为

    A_sample + stop(A_sample) * (L_action+L_kernel).

它同时保留直接encoder/core/decoder导数，以及随机动作/核心事件改变最终状态分布的score。不加最终emission score，因为该anchor不依赖实际终局发射随机量。

## 3. generator仍需获得经过actor概率的信用

actor和generator的参数组可分开，计算图不能按模块名称切断。对条件状态s_beta，

    grad_beta log pi_alpha(a|s_beta)
      = grad_s log pi_alpha(a|s_beta) * grad_beta s_beta

通常非零。`sampled_replay_v3.py`在约189行调用`model.actor(model.features(state,control))`，`model_v3.py`的full_public features包含live context/shared/slots及完整core状态。它没有把这些特征detach，worker必须保持这一点。它也包括显式verify之后live反馈改变后续动作概率的路径。

将generator风险梯度仅写成kernel+emission score，或为给actor更新而detach state，都会丢掉generator改变后续选择分布的真实信用。冻结critic参数并不要求截断actor输入；当前动态采样运行直接调用actor，历史baseline也不依赖critic预测。没有必要为本计划新增一个value calibration承诺。

动态controller还能直接读取A/V状态，所以shared-only固定长度assay的最早输出作用步数不能机械搬到这里。比如第一步产生的A1已经可以影响下一次行动选择；A2中的decay在后续控制选择中也可能发挥作用。horizon=3是最多三个控制动作，verify/STOP会占用动作数，不保证每条轨迹具有三个内容步。必须如实记录实际core transition分布，不能据上限宣布全部机制每个样本都被激活。

## 4. 正确的参数组更新及其数学边界

冻结arm规则对应未裁剪的两组梯度

    g_actor = grad_alpha [w_actor M + .05 A],
    g_gen   = grad_beta  [w_gen   M + .05 A].

同一个完整replay graph可以用两次一阶`autograd.grad`得到：第一次保留graph；两次都完成且所有参数组finite以后，再赋`.grad`、分别clip L2=5、执行同一次Adam step。不要在两组求导之间更新任何参数、改变requires_grad配置或重新抽样。两组必须按参数对象去重、互不相交并精确覆盖所有声明的可训练参数，critic和delivery_critic均冻结。

| arm | actor风险权重 | generator风险权重 | 未裁剪期望梯度含义 |
|---|---:|---:|---|
| joint_score_anchor | 1 | 1 | 共同M+.05A目标，score估计器 |
| joint_text_rb_anchor | 1 | 1 | 同一个共同目标，text-RB估计器 |
| anchor_only | 0 | 0 | 共同.05A目标；actor仍可通过anchor选择较好动作 |
| actor_risk_text_rb_anchor | 1 | 0 | actor优化M+.05A；generator优化.05A，是分组更新规则 |

最后一项一般不是某个统一标量目标的完整梯度。若存在二阶连续势函数，则需要混合偏导相等；这里

    partial_beta g_actor - partial_alpha g_gen
      = (w_actor-w_gen) partial_alpha_beta M,

通常不为零。最小反例M(alpha,beta)=alpha*beta、A=0、权重(1,0)给向量场(beta,0)，交叉偏导为1和0。因此该arm适合作为“不给generator直接风险信用”的对照，但不能称joint NDU梯度。generator仍会因anchor更新，故它也不是冻结generator对照。

不同组学习率属于预先固定的优化器规则，不改变共同目标的未裁剪梯度定义；Adam及样本梯度裁剪则不自动保证单调下降，也不保留无偏梯度。两种估计器在裁剪和Adam之后可能产生不同优化轨迹，效果比较应评价冻结终点，不能只凭RB理论宣布更优。

## 5. worker审阅与资格重点

现有source-bound replay与loss对完整batch、所有action/kernel score、来源/观察者、预算、模型快照和预冻结baseline有独立检查，应直接复用。worker可调用`sampled_service_loss(..., anchor_weight=0)`得到risk及history值，再直接用现有`_anchor_surrogate`独立构造anchor，避免通过两次full loss相减生成不稳定或含糊的分组目标。anchor_only仍计算已声明score风险值供历史/诊断，但其风险权重必须为零。

必须完成五个预算请求再判断已返回failure是否使整次更新失效，不可去掉失败行、补抽seed或发布少于32步的完整endpoint。baseline只在optimizer完整成功后commit本批所有风险值，不能让本批早先完成的请求改变后续请求baseline。预先列出的四祖先、四arm、两seed须完整覆盖或明确标注未完成。

对共同risk=1的arm，分组raw gradient应与同一scalar surrogate对全参数组的一阶求导分块一致；这可作为小型实际资格检查。另应在固定资格轨迹上记录generator对action-log-probability的非零梯度证据，确保worker没有意外detach。若固定轨迹没有对应路径支持，应如实报告，不能寻找更好seed代替原case。

## 6. 这轮能回答什么

完整实现和合格真实运行可以闭合：多步动态行动/STOP、采样核心、真实媒体交付、外部效用、完整风险score、参数更新、独立来源评估之间是否接通；两个估计器及generator风险信用对这份冻结有限训练协议产生什么实际结果。

SELECTION采用独立namespace选择有限static library，再在DEV实际预算上执行相同选定schedule。它是可复现的强比较对象，但不是所有策略的oracle。服务CE为主、包含物理与审计关闭成本的净CE为次，二者不得相互替换。16个DEV源、两组训练seed及nominal source bootstrap不能提供大模型泛化、全局最优、所有模态自然语义、完整物理梯度或普适NDU优势证明。

## 7. 对已写出worker的实际代码复核

已逐行审阅`experiments/sampled_ndu_training/source/experiments/multimodal_output_portfolio/joint_hepta_20261029/`中的`sampled_training_update_v3.py`、`sampled_training_checkpoint_v3.py`、`sampled_training_worker_v3.py`，并在修复后第二次复核。下列结论来自实际代码，不只是实现意图；真实qualification尚需单独回执。

- update从同一replay创建risk和完整anchor，先取得两个参数组梯度，再分别clip、一次Adam.step；generator经过actor状态输入的路径保留。共同权重的arm在资格中额外比较完整scalar的分块梯度。None保留为None，明确采用Adam跳过缺失梯度的规则，没有补成零掩盖unused状态；所有arm使用同一规则。
- 修复了`returned_requests`原先只统计已commit批次的错误。现有代码独立累积returned IDs；not-attempted、started-but-not-returned、returned-but-no-row-receipt分开记录，不把失败请求从分母删除。
- setup和qualification restore的外层异常现已保存WORKER_EXCEPTION及failed结果，并继续其他预注册run。完整批次的已返回failure使整次update被拒绝；未返回的I/O/preflight异常保留缺失计划，不补抽。
- core原始梯度在nonfinite拒绝前保存；norm采用缩放计算并在超出有限数值域时失败。所有参数finite与frozen critic不变均在step后核对。
- checkpoint包含model、optimizer、历史baseline、已完成步数、源/计划/运行绑定、requires_grad和RNG；restore核对字节和tensor身份，并恢复历史状态。当前CLI按完整run分片，保留恢复文件并做资格roundtrip；它还没有自动续跑入口，不能声称已完成自动resume。
- 资格必须包含16个祖先×arm组合的roundtrip、24次共同scalar分组一致、至少一个实际generator←action log概率非零路径、全部冻结critic不变及完整160请求，随后才允许相同源码/运行时正式训练。真实资格通过后，仍不能把这组结构检查称为训练收益。

root随后用真实Torch2.10的独立BytesIO witness发现额外checkpoint运行时问题：`torch.__version__`是`TorchVersion`字符串子类，直接放进binding后会被torch.save保留其类信息，`torch.load(weights_only=True)`拒绝该global。修复必须把运行时版本stamp显式转为plain `str`，并重新封存与执行实际roundtrip/完整资格。此前`6f3370...`仅是已审源码的旧seal，不能作为修复后新seal的运行资格。本审阅等待新的真实回执，而不把py_compile或JSON显示为字符串当作pickle恢复证据。

## 8. 新seal实际CPU资格与独立更新级复核

上述待资格状态现已由新证据推进：`c1f5efcc2d10876a9280472e9c6d32833d32d76be9e015889f8828a6399fbf55`在明确的ROG CPU fallback运行时完成真实资格（Python3.12.3、Torch2.10.0+cpu、NumPy2.2.6、float64、单线程）。这不是Colab资格，也不借用旧seal结果。原资格RESULTS字节SHA为`2c53e5e96e56905406ffa3a57b8fa2423e1f869672f1a88021ebc4dcba125ddd`。

`review_sampled_ndu_qualification.py`直接读取16份原逐run RESULTS，逐文件对传输manifest核SHA，再独立重算32份更新回执中的人口、baseline历史数值/哈希、service CE与实际sample moment、before/after模型链及checkpoint绑定。全部通过。实际计数为160计划/attempt/return/commit请求；16个model/optimizer/history恢复一致；24个共同标量分组梯度比较通过；32个generator经action log-probability的有限非零路径见证；所有critic恒等。对应完整审阅在`SAMPLED_NDU_QUALIFICATION_V2_REVIEW.json`。这次JSON审阅没有重新执行autograd，也没有冒称重新检查过原媒体字节或raw-core张量；这些有runtime独立完整archive/媒体校验回执。

资格还揭示一个需要保留的优化事实：joint-score与joint-text-RB两个arm的全部16个generator更新均触发注册的L2=5截断。首批raw L2约2756—2889，第二批约29.5—152.6；anchor-only/actor-risk的generator范数约.071—.178，没有触发截断。这个现象不改变冻结协议，但说明实际Adam更新不能按未截断的无偏梯度或CE单调改进解释；surrogate的数值也不能作为总体目标值来报告。后续不clip的独立gradient诊断将保留原始score/RB梯度及共同anchor补充，才能对各自样本离散度作有限范围的比较。

该资格闭合的是这份源与这个CPU运行时的真实执行、梯度接线、历史/恢复和完整人口检查；它仍没有证明总体L1/L2、失败全law无偏性、正则代理的全局最优或独立DEV的收益。

## 9. 全32正式训练endpoint的独立验收

随后获得原始32份逐run RESULTS、8份shard RESULTS和8份PLAN共48文件。`review_sampled_ndu_formal_training.py`逐文件核对传输manifest SHA，独立按冻结hash顺序重建4祖先×2replicate×4arm全集，并核对每shard的source、protocol、真实资格回执和运行时绑定。完整原件审阅结果在`SAMPLED_NDU_FORMAL_TRAINING_REVIEW.json`。

全部32run完成32次更新，总1,024次更新、5,120个计划/attempt/return/commit请求，未出现失败run或失败更新。独立逐项重算了全部1,024个prior history数值/哈希、完整commit历史、实际service CE/sample moment和保留的full-net CE，并验证每run从同祖先初值到各次before/after、最终CHECKPOINT-0032的完整链及critic恒等。正式run没有执行资格专用的scalar/live-path诊断，相关字段正确为None；不能把资格16次恢复或24次比较说成正式32run又做了一遍。

实际generator截断比资格所见更持续：joint-score与joint-text-RB各256/256次正式更新均触发clip5；anchor-only和actor-risk的generator均为0/256。actor截断次数分别为joint-score 6/256、joint-text-RB 4/256、actor-risk 4/256、anchor-only 0/256。这是实际优化器行为的描述，不能直接推断估计器总体方差或谁更有效。尤其不能把训练途中变化的请求集上的CE作为独立DEV收益，或用surrogate原始数值替代注册总体目标。

`5/raw_norm`描述的是这次输入Adam的梯度共同缩放，不能直接解释为参数更新也只剩同一比例，更不能据此说模型“学不动”。Adam的坐标二阶归一化会部分抵消共同缩放，尤其在第一步且epsilon相对较小时；逐批变化的截断仍会改变一阶/二阶动量历史及后续预条件。真实checkpoint已显示参数有非零位移。是否改善效用应由固定DEV比较判断；新控制变量的动机是冻结参数下实际观察到的样本离散度及仍保留的raw-media score，不能单凭全程clip就断言它造成性能失败。

这次验收同样没有重跑optimizer/autograd，也没有声称此处重新读取了所有媒体和tensor字节；runtime另有53,031文件、5,120轨迹、20,480四模态文件的完整归档校验。完整训练链现已获得实际证据，独立SELECTION、DEV和36个冻结snapshot的无clip梯度诊断仍应分别验收后再作科学比较。

## 10. 全36冻结snapshot的实际无clip梯度诊断

原始`GRADIENT_ANALYSIS.json`现已完整取回，字节SHA为`41dffc6c8e65403b5eb879f333f94c876a0e5fd2c816a4a996b5bf6db1f8680a`。它来自既定4个initial与32个trained模型，每个模型16批、每批5个预算请求，共2,880个实际请求。没有optimizer更新，没有根据结果补抽批次；每个snapshot固定使用自身完成训练的历史baseline，同一实际batch对score、text-RB、anchor分别取完整梯度。原collector还从16批raw-core tensor重建了全部36份core Gram。

独立脚本`review_sampled_ndu_frozen_gradients.py`没有导入原统计实现，而是从144个完整48×48 Gram矩阵重算288组两目标摘要，核对36个端点与完整注册表、固定baseline历史、参数数目及Gram轴顺序。全部一致，最大以`max(1,|原值|,|重算值|)`缩放的数值差为`3.4106e-13`。结果及逐模型CSV保存在`SAMPLED_NDU_FROZEN_GRADIENT_REVIEW.json/.csv`。本次独审核的是完整原Gram与回执；没有重新读取所有远端raw tensor，也不声称从未保留的actor/emission全向量重建过Gram。

对n=16个向量，样本离散度trace定义为

    D = [sum_i ||g_i||^2 - ||sum_i g_i||^2/n] / (n-1).

其经验均值平方范数为`sum_ij Gram_ij/n^2`；两估计器的交叉Gram给出经验均值的夹角、配对差的范数和配对cross-dispersion。这里用“样本离散度”，不把这16个固定source/noise批次假设为iid总体样本，也不称它是无偏总体方差估计。没有额外置信区间或多重比较显著性声明。

以下是32个trained snapshot内逐个配对计算的risk-only `text-RB D / score D`，再对32个比值给出描述性中位数与范围；它不是把不同模型的梯度混成一个总体。

| 参数组 | scalar参数数目 | 比值中位数 | 最小—最大 | 比值<1的snapshot数 |
|---|---:|---:|---:|---:|
| actor | 388,103 | 0.230472 | 0.121819—0.475983 | 32/32 |
| core | 8,608 | 0.379587 | 0.132024—1.102561 | 30/32 |
| emissions | 434,224 | 0.128775 | 0.101690—0.194235 | 32/32 |
| generator其他参数 | 147,136 | 0.134001 | 0.108258—0.208313 | 32/32 |
| generator完整参数组 | 589,968 | 0.128404 | 0.104895—0.195315 | 32/32 |

完整generator Gram通过三个不交坐标块的Gram相加得到，因其内积就是各块内积之和，不需要新backward。两个core例外都是hepta-29、replicate2026120701：actor-risk的比值为1.102561，joint-text-RB为1.087817，必须保留，不能只报告改善的参数组。

4个initial模型的完整generator比值范围为0.996984—1.031801，中位1.006301，并没有显示同样大的下降。initial与trained使用的权重、轨迹和历史baseline也不同，因此不能从这两类描述性差异单独归因某个训练机制。它只说明在已实际取得的对应冻结snapshot上，两估计器的样本分布表现不同。

均值方向还明显受有限样本影响：32个trained完整generator的score与text-RB经验均值cosine中位0.429693，范围0.251139—0.510079。actor、core、generator-other分别有2、3、6个snapshot出现负cosine。不能据此断言两个估计器的总体期望方向相反，也不能把其中一个16批经验均值称为已知真梯度；没有保留跨模型全向量，所以不能给出跨arm模型间的梯度夹角。

把共同`.05*anchor`加入两侧后，完整generator比值中位0.128406，与risk-only接近；actor的比值中位变为0.636774，其经验均值cosine中位从0.728631升到0.923758。共同anchor可以增加两个经验方向相似度，这不能替代risk-only比较。独立核验也验证：两侧加入同一anchor后，配对梯度差及经验均值差的平方范数在舍入容差内不变。

全部576个模型×batch中，core有14批在三种估计器中范数都精确为零；原unused清单同时将全部17个core参数tensor标为None。其他完整参数组的批次范数没有这种零值。这里统计向量把None作为零坐标；训练worker仍保持真实None并让Adam跳过，而不是将其改成实际零梯度。这个区别与“参数只是某条路径不受支持”和“所有样本上一阶恒零”的理论区分一致。

这些结果闭合了**真实冻结参数上、无clip、同批同baseline的估计器诊断链**。它们没有消除训练中512/512联合generator更新均被clip5的事实，也没有证明总体L2、无偏性条件、训练后真梯度收敛或独立DEV效用提升。连续raw-media score仍存在，其单独噪声贡献不能从这四个参数组Gram中分离；后续新的控制变量比较必须保持同一真实媒体目标、固定原轨迹和独立声明，不能事后改原c1/b950协议。
