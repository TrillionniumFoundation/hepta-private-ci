# CoreWSP 三个公开 fixture 的补充配对训练：当前执行器合同

## 1. 唯一研究对象及范围

本合同接续已静审的 v2 算法，分别对 churn、credit-g、blood 三个固定公开 development fixture 执行一个 W/G 配对实验。W 复播官方成品 program；G 在同一折的 program 所定义预处理与 ReLU 结构上，从预先冻结的独立随机初始化作梯度训练。原始 Parquet、labels、folds、meta、program 及15个对应 fold model 全字不变。不是原论文 trainer 的 exact reproduction，不读 Fresh6，不增加 holdout，也不将三个 development fixture 的结果概括为普遍训练优劣。

三原 key 为 wsp601614-corewsp-adam-paired-{churn,credit,blood}-20261221-v1。它们迄今均未科学启动。每份协议只允许本 case 一次 body、一次独立子进程；失败和未知保留，不改 key 追加训练。元数据云请求被 NO_READY_ACCOUNT 拒绝、后继 inventory 无可授权绑定 endpoint 与 Kaggle readiness 原件保持原身份；本次使用已实测的新执行器，不操作那些云对象。

## 2. 不变算法

原 v2 三源保持完整 SHA：

- adam_dense_control.py：9430 B，9549ffef6a10df7679ef9456f28978998470136c9cbb5f3321c14dc99ce498b7。
- control_artifacts.py：13559 B，7904cd56b2dbb7742d45bb8980e67ead7daae88cc63a73a90e4af08e69864b3e。
- paired_case_driver.py：18662 B，84879a8413258950548bd96a6d968d952ffb9175ee4eb3927b57b18fdff3a16a。

每 case 原五折，seeds=(0,1,2)，SeedSequence([20261221,case_ordinal,fold,seed]) 加 PCG64，Glorot uniform 权重、零 bias。固定1000个 full-batch Adam 更新，未加权 BCE，lr=.001、beta1=.9、beta2=.999、epsilon=1e-8 位于平方根之外。无 early stop、调参、best iterate/seed 选择、warm-start 或失败后加步。最终 iterate 唯一导出。

标准化仅用该折训练 phi 的浮点均值和 population variance。computed_zero_variance 为浮点计算结果，不宣称数学常数列。held-out phi 只 apply。导出到原 phi 坐标的第一层 W'=W/scale、b'=b-W' mean，保存后重新读取原格式并调用官方 forward。报告内部与导出 logits 原字/最大绝对差，不要求真实浮点导出恒等。

W 的全部五 fold logits、六个 AUC（五 fold 加 pooled）和 OOF 在 G 开始前保存。G 如超预算，可保留 W 完整前缀和已有 G 原件，整体仍拒绝；不从已曝光 held-out 指标选择 G。

## 3. 成本和统计边界

共享 S 包含 task load、五次官方 program build、原对应 fold model 比较及保存；它同时提供两臂相同 phi/结构。W 阶段含官方推理、六 AUC 和 OOF 保全。G 包含标准化、初始化、全部训练、唯一导出、推理、十八 AUC及三 seed 汇总。逻辑冷启动账为 S+W 与 S+G，各预定20 CPU秒；实际执行只发生一次 S，物理科学账为 S+W+G，不把两个逻辑账相加。

20秒为阶段边界协作检查的同上限，并非两次独立硬 CPU 配额或实际耗时必相等。进程硬 CPU 限制与所有 in-process thread CPU 另记。导入、完整依赖哈希、producer 验证和收尾成本在 entry/process 单列；parent 自身及 child wait4 不相加到已覆盖的 child process CPU 中。

历史 Agent 研究、生成和成品选择成本未测，状态为 unknown/not zero。当前 W program replay 不能冒称从零生成的端到端费用；G 同 phi/结构也不是原论文未发布 trainer 的完全复现。

每 case 最大完成：5 builds、15 fits、15000 Adam updates/梯度/反传、15015 train forwards、15 internal held-out forwards、20 official held-out forwards、24 official AUC、15唯一导出、20模型保存后读回。三 case 合计分别15、45、45000、45045、45、60、72、45、60。显式 phi 每 case10次，官方 forward 隐式 phi20次，合计30；三case90。日志损失属于该次更新前 iterate，最后另计算15个最终训练损失；不是额外选择。

## 4. 已实际完成的13参数功能门

直接绑定原 RESULT、ENTRY_RESULT、PROCESS_RECEIPT、manifest、runtime_before 和原协议。13中心差分、非零 moments 第7步 Adam、训练标准化/导出检查已经由根节点唯一执行通过。新实验不重跑该门，不把有限功能例说成所有网络的梯度证明。

其已资格 Adam 与 sink 源在本合同逐字复用。新 metadata 中19个选定解释器/NumPy/threadpoolctl/libc/libm等镜像字节与原资格相同；这个关系只覆盖明确选定图像。新 OS、未列动态库和全部 NumPy 浮点域不由这19件证明。PCG64原代码/扩展由当前 NumPy 完整 RECORD 中所有非bytecode文件绑定；未增加随机功能试验或真实数据调参。

## 5. 当前环境及正常读取路径

当前 CPython3.12.16、NumPy2.3.5、pandas2.2.3、SciPy1.17.0、threadpoolctl3.6.0；私有 PyArrow23.0.1 安装在 /home/agent/neuron_corewsp_environment_v56/private_install_v1/site。原 wheel 47586063 B、SHA813d99f31275919c383aab17f0f455a04f5a429c261cc411b1e9a8f5e4aaaa05 已从原 Library 恢复，再以一次正常 no-index/no-deps/no-compile/require-hashes pip 安装到新任务私有目录。752个安装文件与旧保全 manifest 相同；全局包未修改。安装成本/前次安装成本单列，不算训练零费用，也不把安装成功当 Parquet 数值资格。

runtime metadata 共3004文件361877778 B，含四个已有分发完整 RECORD 非bytecode文件、752私有文件和选定解释器/系统镜像；不是完整 OS、stdlib或所有动态依赖闭包。单镜像上限128 MiB、总512 MiB，科学前后逐字核 SHA。每次实际载入的五包模块路径和 BLAS 路径都须在该 manifest 中；读回结果只存有界摘要及实际加载列表，避免复制1.17 MiB清单挤占科学输出。

普通 Arrow read_parquet 保持原实现。导入后将 Arrow CPU/IO pool 分别设1；原普通 threadpool_info 前后必须报告所有池为1。为免它内部另找 libc 的 subprocess 路径，沿13资格使用进程内显式 ThreadpoolController._system_libraries['libc'] 缓存整合，以已加载且全SHA绑定的 libc RTLD_NOLOAD 获得 dl_iterate_phdr。安装的 threadpoolctl 源不改，实际调用路径整合如实记录，不宣称未经改变。

当前只读 distribution metadata 已确认 numexpr 和 bottleneck 未安装；若实际载入这些未绑定可选数值引擎则拒绝，不屏蔽引擎以求成功。Python以 -I -B 启动，环境请求 PYTHONHASHSEED=0 在 -I 下被忽略，故不宣称实际 hash seed=0；固定 PCG SeedSequence 不依赖该请求。固定 CPU0、小端x86_64、FE_TONEAREST 前后核；不宣称全 MXCSR 或通用次正规/BLAS误差证明。

## 6. 封套与完整保全

每 case child45/46 CPU秒、60 wall、1GiB AS、4MiB FSIZE、64 descriptors、一核nice15。entry协作43CPU/58wall为正常closeout留余量。父先8soft/49hard，允许 child把hard降至46；唯一 Popen返回或抛错后父降为8/10。父AS1GiB、90秒总alarm，实际 child wait4/rusage和parent开始/结束rusage原样保存。这不是父子合并硬 CPU 配额，也不是root外部工具wall的相同计时边界。

新 profile 使用 process资源上限、源码/输入SHA及 Python audit。audit拒绝Python级subprocess/socket、禁止准备/数据目录写入，只允许本work输出；不新增seccomp，允许Arrow普通 in-process线程。观察线程的 affinity 必须同一核；线程快照不是硬线程数证明，也不宣称audit能拦全部native syscall。没有故障注入、kill测试或新兼容训练；超时正常封套只对自己的唯一child处理。

每次科学输出沿原sink：单对象1MiB、全原始3MiB、最多256对象，包含short-write实际前缀、poison、终态预留及全部失败。entry只在无错误/无denial、输入不变、profile_after完整、sink全关闭读回时完成；parent另要求真实child exit0、无timeout、全部源不变和ZIP逐件回读。parent原始回收3,538,944 B、STORE ZIP4MiB，最多280成员，最终parent receipt在ZIP之外避免递归。W单臂完成与整体完成分字段，单个RESULT不能独立通过全门。

## 7. 本次准备状态

仅 source/AST、既有原件字节复制、元数据读取及正常隔离依赖安装已发生。没有新真实fixture数组解码、模型build、RNG初始化、fit、Adam更新或AUC。最终三份协议、输入/源码 pins、独立parent envelope和唯一请求将一并交根节点审阅。任何实际后继必须保留原失败和预算，不能为凑齐结果擅自重跑。

