# 三成员固定资格运输 V1（执行前冻结）

## 科学对象与唯一入口

该运输只组装 SOURCE_FREEZE_V1.json 的 223 个原文件，195 个继承文件和本轮 24 个 Python / 四文档保持逐字不变。科学入口为 qualify_three.py --mode full；原35个输入和6,023字节 ACTUAL_INPUTS.json 逐字复用。旧 manifest 的 true 是 selector 历史，不能代替本轮 ROOT 最终执行门。组装、AST、源比对都不执行 Torch、模型、native 或数值求根。

固定 bear 窗口、两普通政策 fixed_direct_copy4 / prefix_bounds_then_one_native、真实 exit79 后 fresh 恢复保持原预算。最大25次神经前向、4次 native 尝试、3次模型加载、7,309,312 MAC、1,600事件、156,864逻辑字节、66 owner 操作；68结构记录(20正/48拒)、25 value 拒绝、9封存后native结果拒绝、4实际故障和243封存后 Decimal 根均由原full控制。原分支可能缺失，不强行替换样本、计价或阈值；0训练。原223源不因当前仓库依赖更新而改变。

## 路由与隔离

当前安装的普通 Colab CPU600 原合同逐字核验为16输入、逐件4MiB、总8MiB、AS16GiB/1CPU且不提供 aggregate cgroup 保证。本任务35输入25,458,304字节，单个原ELF23,738,064字节，且需要自身进程实际cgroup2GiB。三个独立静态不匹配已充分阻断这一路由；不是 NO_READY 或安全审批拒绝，不需新 observer。采用已审 ROG 原 Python3.12.3 / Torch2.9.1+cpu / CUDA None；原科学入口实际断言版本，外层不安装、修改运行环境或追随云升级。

实际H请求单CPU100%、2GiB、nice10、360秒。driver 在启动前与结束后读取本PID cgroup-v2、memory.max=2147483648、cpu.max配额=周期、PID membership、单affinity和AS soft/hard16GiB，任意不符先失败。H请求本身不是实测证明。全部 owned 进程留在同cgroup。

原23MiB ELF必须完整复制，因此driver/supervisor父层 FSIZE 为32MiB。新独立 SCIENTIFIC_ENTRY.py 仅在专用OS子进程将继承的32MiB FSIZE降至4MiB，实读后以相同PID exec原始科学 argv；AS/单CPU已继承。原科学入口再核AS16GiB、FSIZE4MiB、cgroup2GiB/PID。这个限制 helper 不导入模型或改科学模块，不能在notebook宿主上使用。

## 截止、异常与进程树

原600秒能力上限的 baseline_setup_supervisor_v1.py (8ab67a16...) 保持逐字，只配置 deadline_seconds=300。科学full内部240秒、子crash85/parent90、resume55/parent60、native30/host45和原work1e7不变；H360秒总门包括准备/监督/保留。driver等待supervisor最多325秒，超时向supervisor发TERM并等10秒；异常仍保留原流，不将失联认定未运行。

stdout/stderr在Popen之前用xb打开并直接写文件；不使用超时后才写capture_output的方式。launch attempt后科学状态为null，只有原监督回执确定leader才报告已开始。必须先收到完整清静/ECHILD，之后才能读取结果、hash输入、复制公开件。缺失清静证明只写 TRANSPORT_FAILED_UNQUIESCENT.json，不读取科学树。保留exit79预声明无正常ENTRY/SOURCE_AFTER的事实，不补造终态。

## 原件与公开范围

copy_exact使用原件/副本前后SHA、regular single-link、拒绝符号链接，create-only，不覆盖原目录。新bundle与actual必须独占。ELF0500，其余私有0600。全部实际原件保留，不解码媒体或反序列化Tensor作归档。

公开白名单完全来自本轮 PUBLIC_OUTPUT_POLICY_V1.json：固定顶层名、固定目录名、固定numeric native文件和按路径分量匹配的有限模式。wildcard不能跨目录；private_inputs、fresh_inputs、model_assets、BAD_BANK、*.pt、*.f32、SQLite及所有未列路径保持私有。不能用全树JSON放宽白名单。source/transport公开副本逐字，不发布原始input/weight/ELF/发射值或DB。

原科学上限1024文件、128MiB、单件4MiB、包含最终科学manifest不变。运输另设4096文件、512MiB、单件32MiB，覆盖bundle+actual+公开副本+日志+receipt+容量记录自身；该总量是运行后实测验收，不冒称filesystem quota。所有常规文件逐项计量，未知私有件同样计入。外层H stdout/stderr在完成后独立测量并与该总量相加才闭合交付容量，不遗漏平台流。没有压缩、删原件、分多job或拆ELF以规避正式cloud cap。

driver原 RUN_RECEIPT 和容量manifest为sidecar，归档阶段只对实际存在原件分类。成功要求supervisor0、science0、supervision.passed、Q.passed、前后源/输入一致、清静及容量通过；失败原件仍全留且scientific_passed=false。所有未知或失败仅对原key观察，禁止自动科学重跑。

## 组装与审批

BUILD_RUN.py只AST与字节复制；原locations使用absolute_path，builder在内存建立source_path别名，原JSON不改。ROOT大机械日志只按身份引用，不填进科学输入。最终RUN列每一个包件、原manifest、版本、closed policy、费用上界、期限、资源及新actual路径。源门和最终RUN门分开；source-only build不构成科学许可。全部派生源码/精确diff与父身份保留，最终invocation固定新stable key，一次full入口负责全部科学。
