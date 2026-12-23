# 单次完整 checkpoint 真实文本闭环：执行与封存

SOURCE ONLY。没有安装、权重 GET、Torch import 或模型执行。根完成静态审阅、identity freeze、真实 Git 内容/blob 回读和正式 Colab plan/bind 后，另行授权唯一执行；没有自动启动。

## 1. 来源、发布、入口

full_common.SOURCES 恰含12件（6 Python、3协议、3 JSON），正式目录只多一份 SOURCE_FREEZE。输入是旧26项原字节加4个旧bootstrap辅助源，共30件/11,267,663B，0checkpoint张量。原loader、模型代码、小资产与Owner不修改；普通create-only复制避免工具sidecar进入封闭目录。
freeze schema=hepta.omni.fulltext.freeze.v1，sources/inputs均为完整{name:{bytes,sha256}}。source/helper首次import前核完整目录和字节，首次科学包import前再核30输入、Python和实际publication receipt；结束复核。
receipt schema=hepta.omni.fulltext.publication.v1，repository=TrillionniumFoundation/hepta-private-ci，source_publication=实际commit，actual_ls_remote={exit_code:0,observed_commit:同commit}。files恰为12source+freeze，每项含bytes/sha256/git_blob_sha/content_equal=true/git_blob_equal=true；只能由真实Git回读产生。运行参数固定receipt SHA并保留原件。
正式argv为 `/usr/bin/python3 -I -B -X pycache_prefix=<新空parent_cache> <source>/launch.py --inputs <inputs> --work <absent_work> --archive <absent_archive.tar.xz> --summary <absent_summary.json> --parent-cache <同cache> --freeze-sha256 <SHA> --publication <commit> --publication-receipt <实际receipt> --receipt-sha256 <receiptSHA> --provider-started-monotonic <bootstrap真实起点>`；占位字段在正式request一次填实。全部deadline继承同host的bootstrap实际起点，前置8小资产获取也占用原3600s，不能重置计时。父/安装/科学子各有新空pycache，-B禁写且首末为空。父仅标准库，只有一个实际模型进程。

## 2. 资源、阶段和真实模型

正式档必须为research-3600s-128m-v1；FSIZE soft/hard原样128MiB，不提高、不落权重文件或拆分规避。一固定ready账号/稳定key；readiness不是分配保证，不触碰旧UNKNOWN、不轮换/重交。
先保存小source/input快照，再获取7个固定wheel，核完整SHA/ZIP/解压成员边界；单独受管pip安装到新target，无全局升级。wheel截止provider bootstrap起点+180s；pip至多180s且在同起点+360s收束。磁盘初始至少512MiB，安装前另按真实wheel解压量+64MiB核剩余空间。
同一科学进程完成真实required imports、全部模型/helper初始化、真实TorchAudio/CMVN/frontend/meta、4整shard SHA与1260参数、READY及4次原generate。所有模型/loader模块均在dependencies阶段import，再转meta。全局nn.Module门在meta仅放行1真实非神经frontend，READY前禁止neural forward；direct方法由唯一worker控制并显式核READY，不把root hook声称为任意Python方法屏障。
meta与materialized参数各显式requires_grad_(False)，eval，READY再验证；无权重更新。每tensor前后核CPU RSS/HWM、CUDA峰值；同一模型进程保持到生成结束。原API函数体/签名已在STAGE_A_API_BINDINGS逐源AST绑定，没有替换sampler。
子阶段绝对截止为+480s(meta/依赖)、+2880s(完整装载)、+3480s(生成)，采用显式前后检查和SIGALRM。C调用可能推迟Python信号处理，故不声称阶段alarm硬抢占native kernel；父Owner独立在+3490s收束科学子。封存前+3540s、归档回读完成+3580s，官方3600s仍是外部上限；任何未闭合超时都是失败。
费用分别记录父总wall、pip、科学子、冷加载、仪器化请求和原forward CUDA事件；嵌套时钟不相加。body交付字节与未知完整线速流量分列。MAC只计实际Linear，attention/norm/softmax/quantization/CPU控制仍进入完整wall。

## 3. 有界记录与失败闭合

worker journal上限8MiB，每次写前核compact编码长度并fsync，留64KiB收尾余量。首个forward前为4请求预留6,091,776B，逐请求核实际记录/释放计划额度；最多15,760个Linear行。超长/超界永久失败并记录未写字节量/SHA，不静默删行后通过。详细journal是产物；provider stdout仅短摘要；owned stdout/stderr最终合计≤8MiB，运行时旧helper分别观察每stream 8MiB界。
父emit锁存日志异常而不向Owner传播，最终passed包含结束事件/close成功。worker依次尝试hook清除、HTTP关闭、运行库/源核验；任何失败保留。最早source/mkdir失败若无法写RESULT，由真实外部工具终态与streams证明，不能补造内部成功。
冻结Owner a242…核Linux/glibc、默认SIGCHLD、同PID命名空间、单线程和初始ECHILD；创建独立session/group。先WNOWAIT终态再真实Popen.wait核码，持有未reap leader时只对自己组发一次SIGKILL，最后ECHILD。本合同要求adopted observed=[]；未知后代/清理错误不通过。安装和科学分别完整关闭后才进入后继。
普通bootstrap获取小资产后exec同PID为隔离launcher，官方runner仍等待其原PID；没有额外wrapper进程组。launcher收到官方SIGTERM立即永久锁存失败并进入既有Owner清理，重复TERM仅在清理阶段忽略；不修改provider随后SIGKILL或时限。若外部强杀先于本任务Owner收尾，不能仅凭provider主组停止就推断全部独立子组已闭合，必须保留未知责任/缺失的实际wait，绝不报告成功或自动重交。
父核worker完整manifest、4原SHA、4请求/实际4..80forward、源/target首末与空cache。evidence直接tar.xz且逐成员回读SHA/长度与源未变，单件≤128MiB。原source、30小输入、receipt、streams、全部科学日志/结果入包；wheel/target仅存完整清单，checkpoint磁盘副本始终0。
内部RESULT或planned_outer_exit不是实际外层退出。归档失败/截止超限即使此前模型成功也使外层非零，原件保留，禁止用之前passed字段覆盖外部失败。

## 4. 外部验收与后续边界

正式request固定账号、provision/submit key、完整源/输入/资源与输出路径。首次失败保留，不改版本/阈值后静默续跑。整体通过须worker成功、两次Owner实际0/ECHILD、父OS0、provider权威终态、完整双stream EOF及归档逐字回收均成立。
进程退出释放其GPU句柄，不等于云assignment已释放；根在归档回收后用官方同key/job release与status取得独立回执。UNKNOWN不能换key重交或结算为零成本。
本轮无audio/image/video真实推理，无训练或NDU收益证明；首个完整checkpoint文本输出只是可继续真实模态/codec的增量，不冒充四模态完成。
