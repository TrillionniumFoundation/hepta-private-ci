# CoreWSP 补充训练实现的 13 参数独立功能门

## 状态与任务边界

这是有限合成功能资格，不是论文训练复现、真实数据集调参或模型质量实验。全部源码只准备，尚未导入目标模块、运行梯度、生成随机数或训练。PCG64 元数据的正常计划被 NO_READY_ACCOUNT 拒绝；后续正常 inventory 同时返回 assignment 计数1与空 runtime 列表，没有 endpoint/owner 可安全绑定。旧未知任务不绑定、不释放、不重放。

当前 entry 的协议摘要为 UNBOUND_METADATA_PRODUCER，cloud source 的 CONFIG 为 UNBOUND_COMPLETED_METADATA_REQUIRED，均明确拒绝执行。完整实际元数据、正常终态/collect、官方输入与资源回执和根审 handoff 缺一不可。不会造出元数据或用旧 profile 推断新的随机模块身份。科学 key 为 wsp601614-corewsp-adam-qual13-colab-20261221-v1；没有执行请求、计划或科学分派。合成门通过也不授权真实训练。

## 固定合成问题与独立参考

结构2→3→1，隐藏 ReLU，输出无激活。四个输入为(-1,-.5),(-.5,1),(.5,-1),(1,.5)，标签0,1,0,1。13参数顺序为第一层W的6个行主序元素、3个bias、末层W的3个元素、末层bias。独立 scalar_reference13.py 保存全部固定初值；没有 RNG 初始化或样本搜索。

目标 adam_dense_control.py 与拟用于真实训练的 v2 源逐字相同。参考使用 math、标量循环与 math.fsum，不调用目标 loss、gradient、forward 或 Adam。有限 fixture 不能证明所有网络和浮点环境下的正确性。

梯度门：目标一次 loss-and-gradient；独立参考一次基点与13×2扰动，共27次 forward/loss、108行。中心差分步长2^-20；逐坐标 |a-r|/(1+|r|)≤1e-7。所有参考前向的隐藏 preactivation 与零的距离须≥2^-5，排除ReLU折点。基点loss另用2^-40缩放容限。保存全部实际F64字；不换步长、样本或容限重跑。

Adam门：目标一次 step=7 更新，13个既有m非零且交替正负，v严格正。参考用lr=.001、beta1=.9、beta2=.999、epsilon=1e-8且在sqrt外，逐坐标核参数/m/v共39项，容限2^-40。不会调用 train_fixed 或运行1000步。

标准化门：固定train phi=(1,2),(1,4),(1,6),(1,8)，held phi=(1,1),(2,9)。只在train拟合两遍population variance，参考mean=(1,5)、scale=(1,sqrt5)。第一列称computed_zero_variance，仅表示实际浮点variance为0，不泛称数学常数列。held未参与拟合。

导出门：标准化首层A,c变换为原phi下 W=A/scale、b=c-W@mean。独立标量核13参数，末层4字必须不变、pre对象同一。只执行两个两行目标forward比较标准化空间与导出空间，报告有限容限而非全域逐字相等。真实对照依然须使用官方forward实际输出。

## 独立调用与预算

合成目标上限：1 gradient forward、1 backward、1 BCE、4 sigmoid-exp元素；1 Adam kernel/13坐标；1标准化fit、1held application；1导出/1首层matvec；2次两行forward。独立参考27次loss/108行及13次Adam坐标式。固定比较/编码的实际CPU照计。0真实fixture、0official build、0AUC、0explicit RNG、0完整训练、0Fresh6。

真实三case另拟15官方build、45初始化/fit、45000更新、45045训练forward、45内部held forward、60官方held forward、72AUC。合成门与真实训练不合并为“测试一次”。

本草案普通Colab合同CPU45/46秒、wall60秒、AS1GiB、FSIZE4MiB、NOFILE64、CORE0、单affinity/nice15。entry另有cooperative CPU5秒/wall15秒检查；不是5/6秒硬CPU或独立15秒watchdog。正常provider父层提供硬封套；source与entry同一进程，无额外child。entry采样包含哈希/导入/计算/关闭，final receipt与cloud归档仍由实际provider资源回执计入，不能把采样当完整wait4。

## 原字、运行边界与失败保全

唯一private file拟为SOURCE_PREPARATION.zip：五个源、entry、冻结协议及完整实际metadata来源，不包含三个真实数据集/fold模型。官方provider先验private全SHA，source再核ZIP及完整成员；解到本任务work/preparation，保证guard后源码回读在允许根内。ModuleType以真实、已核源路径加载，避免pycache探测和虚拟origin。

科学依赖导入前核Python镜像、NumPy RECORD/METADATA/WHEEL、基础数值镜像与新增numpy.random源/扩展的全字节；只保证这组选择依赖，不称完整OS闭包。PCG64身份用于后继训练来源，本门不调用generator。BLAS线程变量先设1，实际threadpoolctl前后核全部池一线程和实际NumPy BLAS路径。FE_TONEAREST前后检查但不修改模式；不推断完整MXCSR/FTZ/DAZ或普遍BLAS误差界。

已全文核threadpoolctl3.8.0的官方82267B源与旧实际SHA相同。在Python3.13 POSIX路径使用CDLL(None,RTLD_NOLOAD)，无需find_library、暖缓存或修改安装库。早期自定义cache集成草案保留并静态删除；未执行过它。

导入NumPy前安装audit和固定libseccomp，禁止额外进程/线程创建及网络，写路径仅work。零denied是必要通过门。结束再核源/来源及所有选定镜像全字。库导入的内部状态构造不被夸称为“库没有任何内部RNG对象”；本门明确的是没有目标initializer/RNG调用。

Artifacts复用v2实际write-prefix计账、正写入循环、poison和终态预留，保存F64词、错误、计数、runtime、journal、close/manifest。entry通过同时要求所有合成门、无body/entry错误、profile after、原源不变、denied0、关闭和逐字回读完成。source还要求entry实际零返回与完整归档；最终必须有同请求官方成功终态、input/resource attestation、正常collect和根完整复核。

固定声明KEY/OUTPUTS.zip≤4MiB与KEY/CLOUD_SOURCE_RESULT.json≤128KiB。ZIP保存实际prefix与完整SHA清单，不包含自身，不制造假RESULT。raw prefix上限3407872B/272件，包括可能的部分失败文件。失败也尽量保全；硬kill或磁盘故障可能阻止终态归档，届时仅原identity对账，无自动重投。

## 最终冻结剩余项

必须拿到真实PCG64 metadata及其正常入口/终态、输入/资源回执；根审handoff引用的每件原件都进入最终协议全SHA。然后只替entry协议摘要、cloud CONFIG的实际输入/来源/镜像pins，给根差异审。当前协议模板null与UNBOUND不可执行。

若优先平台无法使用而另拟本地环境，必须另保存新venue/profile/source差异和实际依赖观察，绝不称与旧Colab镜像相同，也不自动解除本草案的UNBOUND。W/G双方在同一个真实新环境下配对是另一明确合同；旧官方三fixture复现身份不变。真实训练仍需独立准入，论文缺失配置不由补充基线冒充。
