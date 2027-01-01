# 条件 selector 的一次 ROG 运输候选

当前只准备运输源码与待授权 RUN，不导入科学包，不执行模型、原生核或参考求根。94 个科学文件采用 qualification V2 的原始字节，冻结SHA为0e74cbe13d65658fe2ba3c76950001d0a9fedf780759218fdfa6327f56303077。35 个真实输入总计25,458,304 B；23,738,064 B原ELF不剥离、不切割、不重编译。

## 授权与唯一性

原ACTUAL_INPUTS_PENDING_V1.json的science_execution_authorized=false保留。BUILD_RUN初次只复制待授权版本，生成RUN_CANDIDATE_PENDING_V1.json，driver对它硬拒绝。root审完具体源码、输入与资源/容量合同后，才在新路径形成仅false到true的输入清单，再用相同builder新建最终bundle。builder不制造授权，仅接收已独立提供且外部SHA固定的授权清单，并确认只有这个字段改变。

最终实际只有一个stable H key。driver要求actual根不存在并create-only创建。未知或失败按原job/key reconciliation，不覆盖或重复科学。唯一科学入口是原qualify_selector.py --mode full；crash/resume/score仅由其原逻辑调用，运输不额外调用。

## 资源与真实范围

固定ROG Python3.12.3/Torch2.9.1+cpu/CUDA None，单affinity、Torch与interop各一线程。H外层CPU100%、MemoryMax2GiB、nice10、900s；driver及后代AS soft/hard16GiB、FSIZE soft/hard256MiB。driver实际读取cgroup memory.max/cpu.max/cgroup.procs，memory.max必须2147483648且包含自身PID；科学入口独立再读资源与版本。H请求不能替代实际观察。

原full内部540s、整科学树600s；crash100s/host105s、resume85s/host90s、score115s/host120s都在同树内。最多162 neural calls、11 native attempts、20 owner拒绝、37接口拒绝、0训练不变。科学成功、执行完整、运输/容量分别记录；coverage不足、经济负结果和异常不得由运输改为通过。

这不是Colab CPU600交付合同。35输入、原ELF超4MiB、600s科学加清理/归档、强制实际聚合2GiB均不符合该16输入/8MiB、600s外任务和AS-only合同。2.14 image/speech FP64迁移不代表本2.9.1 video FP32与owner/native组合兼容。PROFILE_COMPATIBILITY绑定已有正式证据与本轮固定需求，不新开observer，不使用未知metric lease，不改变provider限制。

## 整树停止顺序

逐字复用实际通过的baseline_setup_supervisor_v1.py，7348 B，SHA8ab67a16fe91aa72a7daf8d3fb18d79d593b729424dd67961f3f016d89e43bde。它是ff8d专属OS subreaper的600s版本，仅两处上限字面量修订，清理算法不改。独立supervisor进程创建科学session；leader提前退出或timeout仍清除、收养并waitpid至ECHILD。无完整停止证明则不读结果、不hash、不复制public。

driver在调用前xb打开supervisor日志；科学stdout/stderr由原supervisor在fork前O_EXCL打开。625s host wait超时向自己的supervisor发送SIGTERM并有限等待清理。launch尝试后scientific_started=null，只据原receipt的leader/退出证据更新，不能将缺receipt报告为未开始。无ECHILD只落driver失败元数据，不读取尚在工作的产物。

## 原件、公开清单与容量

保留全部source/input copies、DB/WAL/SHM/PT/F32、成功/失败/partial、native输入输出/receipts、guard fixtures、fresh副本与日志；未知路径默认私有。public_paths.py按原科学写出的数值/费用/身份/拒绝路径展开有限清单，不按后缀递归公开。*.input、media、model_assets、fresh_inputs、DB、真实emissions均不公开；有限数值native输入输出可以公开，ELF不公开。

交付是同一次ROG作业的保留regular files与public_review副本，不制造ZIP或分卷，不删除大原件或截断日志强过。原科学正常JSON4MiB、失败context1MiB、native stdout8MiB/input2MiB/stderr64KiB、child正常日志256KiB仍由原源码验证；超过正常帽的已写字节保留为失败证据。

运输另固定8192件、单件256MiB、总1GiB。FSIZE实际继承；总量/件数是停止后的完整验收，不冒称文件系统总配额。计数根包括当前bundle（源码、原输入staging、RUN、build receipt）与完整actual（第二份输入、DB、public副本、manifest、receipt），物理重复副本重复计入。RETENTION_MANIFEST列扫描时原件的SHA/大小/分类。最终INCLUSIVE_CAPACITY用自身序列化长度固定点将自身计入，重读两根完整件数/字节，不漏manifest、空文件或public副本。

容量失败保留原件及失败清单并退出，不重跑科学。未来外部H权威回执由执行者另保存大小/SHA并追加最终交付台账，不伪装已在本次结束快照。H全程wall单列；stdout的driver总计时包含容量核验，RUN_RECEIPT计时仅到该receipt写入前。

## 身份与内容读取

builder对94源、35输入、运输源、冻结原件与root source/collection/scorer审阅逐字核SHA；Python只AST。复制前后完全相同，0科学。driver启动前再核bundle，复制到新actual后再核；ECHILD后重复核bundle和实际source/input。未来targets/原scoring内容读取时序由原科学entry和selection seal控制；运输仅做不解码的bytes/hash，不向策略返回未来值。

准备阶段只输出待授权候选、BUILD_RECEIPT、精确public whitelist。最终授权后生成独立manifest/RUN和唯一invocation，源/输入不符止于原错误。
