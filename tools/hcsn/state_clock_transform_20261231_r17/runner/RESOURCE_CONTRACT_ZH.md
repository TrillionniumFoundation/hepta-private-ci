# R17 无普通输入、单进程执行与完整归档合同

## 版本与范围

科学六文件固定 a38fbc612f75d3eee608ac9e146e5cc0f2682879；SOURCE_MANIFEST.json 为1321字节，SHA256 bbd1760b343668fc36628feac1d8b3c0923efc941708661bedb8fa83a05c3b37。唯一逻辑请求 hcsn-state-clock-transform-r17-20261231-v1。科学面板、36变换、9更新、45向量和所有门不变。本目录只提供源包装，当前没有科学启动、云计划或运行时采用。

继承已审 R16 单进程生命周期和逐成员 ZIP 结构，但不复用它的普通输入、private profile、数值面板或运行身份。R17 没有普通输入、模型权重、网络取数、输入压缩或拆分。六件科学/证明源连同科学manifest、wrapper、本文和runner manifest共十件明文源码/文档；源码本身按正式源文件接口登记。

RUNNER_MANIFEST绑定wrapper、本文、科学commit与科学manifest。runner manifest自身由实际明文payload硬编码SHA及计划payload SHA绑定，避免循环自哈希。bootstrap/build代码分别冻结并审查；实际payload仍须读回其完整字节。源登记和执行UNKNOWN只恢复原请求，不能改key重放。

## 原时钟、进程和资源

bootstrap最早记录单调起点，解阻塞SIGALRM/SIGTERM并设默认终止，120秒单次alarm。普通源物化后正常os.execv至同一Python的-I -B模式，不fork子进程；继承原起点、CPU、AS/CPU/FSIZE/CORE和剩余alarm。wrapper只能以120减原已用时间设置剩余量，不能重置起点。bootstrap记录PID与/proc/self/stat的start_ticks，wrapper必须实际读回一致；exec意图收据不能替代wrapper成功或外部终态。

单一自有CPython进程：AS=256MiB，CPU软/硬75/80秒，FSIZE=4MiB，CORE=0，实际一个CPU核。bootstrap和wrapper均set/readback，wrapper前后再次核验；科学driver按既有接口验证AS/CPU/FSIZE/IEEE ABI，外包补CORE=0。无platform.platform/processor、NumPy或隐式科学包导入。环境只读sys.platform、sys.version与os.uname五字段。

科学完整runpy段从调用前到返回后（包括driver最后RESULTS、EXECUTION_RECEIPT、stdout/stderr flush与fsync）必须≤60秒；同时保留driver原入口计时及十二门。driver accepted而完整段超60秒，外包拒绝。该60秒是原driver预算/逐项时钟检查及完整返回门；整个进程由原120秒默认alarm硬终止。没有第二个独立监督进程，不虚称独立60秒抢占定时器。总120秒包括bootstrap物化、exec、源复制、科学、后验、ZIP全读回、最终receipt及stdout；达到硬终止只能保留已fsync前缀，未写出的RAM后缀不作承诺。

本方owned-process数始终1，子进程创建0；生命周期最终仍需HeptaRuntime/外部H权威退出状态。AS是单一自有进程限制，不是Colab整个kernel、路由或平台守护进程的aggregate内存。ROG候选使用CPU0，H MemoryMax=384MiB与一CPU quota须实际读回；额外cgroup上界与进程AS分别记录。正式监督超时可设130秒，任务内部仍120秒；这不是额外科学预算。

## 正式无输入接口

Colab固定public-ml-600s-work1g-art32m-v1、普通CPU、显式timeout120。该profile上限600秒，不要求本任务运行600秒。明文源≤262144B；不声明private-input-manifest和private protocol标志。用户产物为12个ZIP、R17_RECEIPT.json和R17_BOOTSTRAP_RECEIPT.json，共14件；此无private输入路径不追加两个private attestation。不把私有协议保留名登记为用户产物。

云目录须为正式/content工作区；实际payload字节身份、bootstrap原请求/原PID/原clock必须匹配，外部计划与provider记录负责正式路由身份。包装自身不伪造public attestation。输入相关环境变量出现时拒绝。

优先fresh正式Colab，随后Kaggle准入；任何科学提交UNKNOWN只恢复原身份。代码当前支持已核的Colab纯源接口和ROG后备；若Kaggle可以正式接受，须先按其真实接口冻结相应材料，不能把未知接口当作已适配或自动拒绝。只有两云明确pre-submit不能接受后才可使用一次ROG。保留历史UNKNOWN及他人runtime，不接管资源。

ROG只在当前账户home/work/hcsn-audit-3c210f35677b建立排他目录，实查最长匹配非RAM/non-overlay持久挂载和128MiB可写容量；不触碰其它请求目录。不把临时云目录声称为持久存储，必须collect。

## 全部原件和失败

wrapper源门前无r17_qualified_*模块/NumPy。科学只加载固定R17 core与R5 arithmetic两个显式文件；结束时实际sys.modules路径必须指向本次复制目录。原六件/manifest和原runner三件、执行副本以及实际payload均前后全读比较。bootstrap路径必须就是14件返回产物中的R17_BOOTSTRAP_RECEIPT.json；postflight将其与preflight身份及归档BOOTSTRAP_BEFORE_EXEC逐字比较，拒绝收据变化。

科学原件每文件≤3MiB−8192，总≤30MiB，最多157件；完整数字JSON和实际向量不能切断。外包连源码、原payload、bootstrap、日志和前置收据最多192个原成员，总≤31MiB。这是科学157件之外包装成员的显式上限，不改科学157门。固定12卷ZIP_STORED，每卷≤3MiB，合计≤31MiB。逐卷和逐成员全读校验名称、长度和SHA；禁止只看总ZIP hash。

14件实际返回产物总量严格<32MiB；另外预留最终wrapper收据≤256KiB及bootstrap≤128KiB。ZIP含WRAPPER_PRE_ARCHIVE及之前已持久化原件；WRAPPER_STATUS、最终R17_RECEIPT和post-ZIP stdout位于归档之后，身份分别保存。不能用旧快照冒充归档后终态。正式collect必须额外保存原post-ZIP stdout并逐一解ZIP核成员。

15项wrapper门与12项science门分别记录。部分失败、真实返回码、源变化、归档容量不足均拒绝，保留当时前缀，不调目标/时间/精度救援。普通异常尝试保全；硬终止只能承诺已有原件。已有请求目录/产物不得覆写重跑。失败后重新运行需要新版本与明确新增成本，旧失败不可抹去。

## 费用与解释

分别保存源物化/AST/build、bootstrap、同PID exec、wrapper复制、完整科学runpy、保存结果核对、来源后验、ZIP/全成员读回、最终receipt及外部collect耗时。科学核心计数不混入字节读取；包装读取结果只核已保存身份和完成标记，不再计算0F1、ODE、区间原语或参数导数。

本任务输出固定实轴数学算子的六维向量，不是直接训练权重，也不是金融内域新BVP、HIA部署、复频域反演或多模态泛化证据。唯一实际资格须等完整科学与外包静审、正式资源准入后授权。
