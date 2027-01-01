# Quantized-anchor18 最小本地 owner v1

## 固定范围

新 execution_id 为 wsp-bd719729-quantized-anchor-fixed18-local-v1；源码和所有输出根固定为 /dev/shm/bd719729_wsp/quantized_anchor_fixed18_local_v1，使用 /dev/shm 避免共享 /workspace 的已观测 ENOSPC 风险。该目录仍需实际容量/可写性核验，不承诺永不耗尽。原 upstream/14 件逐字保留，包含原四文件源、18 个手写规格、fixture builder 与既有独审；原 f1d34b1412615345286ad98b6197e0c2013ba8c495b68d112d7587394b1ff190 冻结不改。

本包只是新 owner 与 metadata 源。当前没有运行原 builder、RN32、decoder 或 path，没有调用模型/数据/SDK/VM/HIA native，没有派 H/CLI 科学。Root 唯一派发与 ref 更新。

## 结构与入口

直接派生已审 finite24 的独立单进程 owner：在新 CPython 进程中先安装 8 秒直接退出 trigger、CPU soft5/hard6、AS256MiB、FSIZE1MiB、core0，再做准入/源码/环境读验，最后调用一次原 execute_fixed_cases。工作进程不创建子进程，也不持有外部 lease/数据库/adapter。独立外层从目标进程创建至退出必须不超过10秒；该实际控制器及 stdout/stderr/退出收集另由 Root 绑定，不能把本源码里的数字当作实测。

metadata 入口：<已绑定名义Python> -I -B source/prepare_environment.py <SOURCE_FREEZE SHA256>。
科学入口：<同一名义Python> -I -B source/run_once.py <ROOT_ADMISSION SHA256>。
两阶段均是新进程，分别有10秒独立外层、5/6CPU和256MiB AS。metadata 只哈希源码/解释器/19个stdlib模块和记录CPU，不导入三个目标定义模块、不构建18例。实际 metadata 成功、真实外层身份、源码独审与Root许可都齐备后，才能执行唯一科学入口。

只接受固定一个SHA参数，CLI不接受输入数组、case选择、预算替换或新算法参数。现模板不具执行资格。外层可复用 Root 已审的本地十秒监督；若选择 GNU timeout，须先真实核其实现/路径/字节及期限语义，不能把同名 Rust/uutils 或无超时的 exec yield 当作该绑定。任何未来外层都必须无条件保全原 raw 输出和日志。

## 冻结消费与精确导入

所有新旧源先完整核 SOURCE_FREEZE，原 fixture freeze 的11项再与新闭包逐条核对。实际读入准备 compile 的每一份字节，在 compile/exec之前再次与其冻结长度和SHA比较。

先以原名 exact_affine_planner 创建且注册原字模块，再加载原 quantized_anchor_path，最后 fixed_anchor_cases。三个 ModuleType 的 __file__ 都是对应冻结绝对路径；同名已存在立即拒绝。加载后及运行后核 sys.modules 对象身份、__file__，以及 anchor 的两个导入函数确实为已钉住 affine 的同一函数对象。不向 sys.path 填目录，不调用替身/代理函数，不修改原函数/阈值/计数。

上游4源与 fixture 完全不变。fixed_cases() 由原 execute_fixed_cases 内部构造一次；不是额外运行一次预生成。FIXED_CASES.json 是同时绑定的手写规格，不用执行后的输出反写预期。

源字节与所列运行库在前后复核；有限审计钩子阻止网络/进程/模型/RNG imports和输出目录外写入。这不是OS级sandbox，也不声称抵御任意并发路径替换。Root应保持新源码目录独占无并发写者。

## 调用与计数

直接API18次：nearest8、decoder2、path8；预定13返回、5拒绝。外层只调用原 execute_fixed_cases 一次，其entry attempt/completed单列。每个emit保存完整参数、手写expected、原actual_result/error和原计数，逐条fsync；不删失败候选。emit中的原 case_records_persisted 尚未包含当次callback，外层 JOURNAL_ROWS 是已fsync记录数，两者不混用。

成功须18原case记录、13 CHECKED_RETURN、5 EXPECTED_REJECTION；7个直接RN32返回、6个path返回。返回对象可直接相加的记录数10、path RN32上报96、decoded_checks上报22分别核对。二分比较采用原返回计数之和并核不超过3193。104 RN32尝试、103返回与包括入口拒绝路径的25 decoded_checks列为静态源推导，不冒额外动态插桩；所有decoder内部调用数、Fraction内部操作/位宽峰值未观测。

显式compile/exec各3次，仅载入上述三个原字定义模块。入口和stdlib正常装载另算；普通CPython机器码存在。真实F64消费者、完整容器写集/rollback、候选物化、模型/梯度/RNG/SDK/VM/HIA native均未参与。

## 资源与保全

成功时间须在模块首个monotonic之后8秒内完成最终目录fsync与CPU检查；Python SIGALRM直接os._exit(124)，SIGXCPU直接152，非可捕获后继续。外层10秒还覆盖Python启动和失败收尾。CPU成功<5秒，硬6秒从新进程创建累计；单CPU亲和。AS256MiB不是OS物理内存/cgroup观测。

输出树至多2MiB；单文件RLIMIT1MiB，RECORDS至多1MiB、单case行64KiB，其余文件各64KiB。成功恰5件：INTENT、RECORDS、RESULT、ARTIFACT_MANIFEST、TERMINAL。普通失败可再加FAILURE；固定命名最多6个，因而1MiB记录+5*64KiB低于2MiB。普通输出路径均create-only；既存actual_once拒绝。显式读取helper总量144MiB，来源单件256KiB、合计1MiB；所列runtime≤64件、每件32MiB、合计64MiB，前后哈希另明账。这个key集合不是全OS/libc/loader闭包。

stdout成功摘要≤4KiB；实际外层须各保全最多16KiB stdout/stderr，超过限制按外层失败处理并保留已有前缀。原raw actual_once包括可能未完整的最后JSONL必须原字收集，不能以RESULT或ZIP存在作条件。若handler/OS直接终止，FAILURE可能缺失；不能推定零API调用。

TERMINAL明确pending external exit。任何后续fsync/time/stdout或外层失败均覆盖此前成功-looking文件；整体成功须真实外层exit0及完整收集。没有自动retry、旧目录续跑或补病例。

## 通过的含义

仅证明这18个手写例在绑定的原源码/解释器上与固定预期相符，不是全部4096bit域的穷尽检验或通用机器refinement。无真实消费者或金融质量/生产采用结论，也无新权重写入可回滚。所有adoption权限继续false。
