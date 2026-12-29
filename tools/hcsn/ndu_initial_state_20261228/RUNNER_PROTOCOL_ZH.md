# 六次 fresh forward 资格入口合同

状态：SOURCE_ONLY。429e 原四模块逐字保留。新增 validation_support.py 和 validate.py，另提供完整 INPUT.json；没有 H 请求、导入、AST/编译、模型或参考执行。

## 唯一入口与外层边界

科学入口：
tools.hcsn.ndu_initial_state_20261228.validate.run_once(input_bytes, source_freeze_sha256)

input_bytes 必须为本包 INPUT.json 的完整原字节，SHA256由validate.py内常量固定。
source_freeze_sha256必须绑定外层实际逐件验证的本包SOURCE_FREEZE.json，不是由一个任意字符串自证源码。
模块导入本身不调用run_once，也不构造模型。首次run_once立即消费进程内入口；包括输入失败也不得再次调用。
snapshot()只返回深度JSON分离的当前结果，不调用模型/参考、不重建图；失败后外层只能取snapshot，不重入run_once。

Root已经负责复用已资格CPU环境和新独占目录。本包不另写安装器/文件系统materializer或H调度器。
外层仍须在import前核全部11个固定Python来源、INPUT、runtime，以及新运行目录身份；导入后核实际模块__file__都位于新私有树并对应冻结原字，不能只检查一个未被实际导入的同名文件。运行后再核源/环境。
外层必须保存原stdout/stderr和原异常，并在入口失败时调用snapshot一次保存完整失败结果。
如果保存本身失败，记录独立cleanup错误，不能把原模型/断言异常改写成保存异常或成功。
进程内_USED不防进程重启；跨进程一次性由Root的原独占目录/原H身份/禁止重派规则保证。不得借旧HCSNV2目录、tape或初始化。

## 精确工作计划

六个模型均调用原InitialStatePortfolio(4,width=12,seed=2801).double().eval。
每次构造尝试先记录；成功构造后才记completed。后五个模型strict加载第一个模型的参数clone；这是fresh初始化后明确的参数copy，不是重用原module。
每个模型只做一次原costs调用，其内部保留原encode1/log_policy5/refine20/decode21。

1. policy_target：原owner捕获、Jπ value、原root.backward一次。
2. policy_oracle：另一个fresh模型，原costs一次、独立解析种子的一次autograd.backward。
3. soft_target：另一个fresh owner，S value、原root.backward一次。
4. soft_oracle：另一个fresh模型，costs一次、只对costs施加解析种子的backward一次。
5. policy_candidate：另一个fresh模型，使用policy_target保存的原梯度clone按1/1024一步更新，然后一次costs与Jπ value；不backward。
6. parameter_mutation_refusal：另一个fresh模型，一次capture后明确actor.bias[0]+=1/16，value必须按原parameter binding拒绝；不backward。

完整成功路径：6初始化、6costs forward、4backward尝试且完成。
源级Linear调用总数684：encoder24、initializer6、actor30、rates120、readouts504。
全部168个安装hook均实际移除；每模型各28。两份oracle也逐Linear记录attempt/completed，不只复述计划数。
四个target-style owner与两个raw oracle的计数分别记录，汇总不双计。
每个具名模型的[F,B]向量与INPUT逐项核对，不能由一个模型多跑去补另一个模型缺失。

## oracle与比较范围

oracle_math.py的原代码不改。它用各fresh oracle的原costs和实际五个actor logits数值副本独立构造标量root和cotangents。
policy oracle一次backward同时接costs的负终值种子及五个actor logits种子；soft oracle只接costs，不人为传零actor种子。
两模型均新构造/new parameter objects；正向图与target完全独立。神经body实现仍相同，因此只资格全局NDU信用接线，不独立证明body解析导数。
固定56个非None参数梯度比较与2个None比较，rtol=3e-7/atol=3e-11；报告每项实际最大绝对差的hex，绝不预填通过。
policy actor梯度必须在冻结fixture中非零；若实际为零则保留真实失败，不调输入/seed/目标。
S的actor.weight/bias必须None；其余已用参数有真实梯度，允许数值零。

## alias、更新与候选结果

report别名测试只改另取的JSON副本。gradient别名测试只改额外gradient_copy中的actor.bias[0]，不改policy_gradient。
候选更新前再次核全部policy_gradient的原pin；候选只用这一份真实target梯度。
逐参数预期更新使用同一已声明add_(grad,alpha=1/1024)算子，不以分离乘加的不同舍入去冒充bitwise真值。这项检查核参数来源/更新接合，不是独立浮点舍入证明。
候选旧参数与旧owner不修改。记录旧Jπ、新Jπ、实际差与positive_observed；positive_gain_required=false。
该小型合成feature结果不是自然媒体、heldout总体收益或全局θ最优证明。

## 预声明断言与资源

INPUT完整列出134个唯一断言ID；完整路径要求集合精确一致，检查上限仍256。
输入7250B，读取上限16384B；参数29 Tensor/13046 words；6model row。
结果JSON上限1048576B，不以截断后成功代替完整结果。
90秒是本新runner提出的cooperative检查上限：包含run_once内的计算/观察，但不抢占正在执行的Torch算子，也不包含模块import之前的时间。
外层硬wall/memory/CPU/物化读取帽仍由Root另行精确冻结，不因这里90秒而自动获准执行或继承旧H。
没有新模型下载、optimizer迭代、学习率搜索、数据重分或旧参考重跑。

## 首错和失败前缀

每次初始化/F/B尝试先计数，实际返回才计completed。目标owner保其原first_error/gradient_prefix。
raw oracle收到原costs返回即计forward_completed，返回pin逐件写入；backward finally逐参数保存梯度clone与pin。一项观察失败不跳过后续项，cleanup与原异常分离；gradient comparison数组先挂入结果，再逐项记录，失败保全部已完成比较前缀。
Work.models保留真实模型及其partial .grad，JSON保存完整已观察gradient_prefix/形状/hash，不声称JSON含全部原始梯度坐标。
case finally复用已资格observe_case_model_work：已有primary继续传播；仅没有primary时观察失败才成为首错。
run_once失败立即保first_error、检查前缀、模型工作、病例状态和elapsed；不运行后继模型、不重试。
不可捕获的硬终止不能被这份Python源码伪装成已保存完整梯度；外层必须保原H/输出前缀并标记不完整。
