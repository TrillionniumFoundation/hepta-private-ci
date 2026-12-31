# R16 单进程执行与完整归档合同

## 固定源与唯一执行

科学源固定 e793d03d54cda792fd7f1e3da968bb2ba7a1db3f；七件 SOURCE_MANIFEST.json 为1711 B、SHA256 d393776a3b3eb8752e92d2d41a5227745992ba3cbc03893a772c85ae99179ee4。wrapper不改七件源，不执行数值来选参数。唯一逻辑request为hcsn-ctmc-uniform-arithmetic-r16-20261231-v1；已有目录或产物拒绝重放。当前仅source/AST准备，零R16数值执行。

RUNNER_MANIFEST独立绑定wrapper、本文及科学manifest；自身由实际不可变payload/计划中的 --runner-manifest-sha 参数绑定，避免循环自哈希。派发前仍须根审完整包与正式计划。

## 原时钟及真实资源

只用一个Python进程通过runpy调用qualifier，不创建worker/子进程。最早入口记录monotonic origin，SIGALRM/SIGTERM设置默认且解除阻塞；wrapper按原origin只设置剩余60秒，不延期。后续plain-source bootstrap若先物化源，须从其最早入口设同一60秒alarm并传递origin；可在同一PID正常exec为-I -B，但必须保留原origin及资源，不新建科学身份。该bootstrap与payload另冻，当前不冒称已存在。

科学30秒仍从qualify入口计；wrapper另计完整runpy段，包括最终RESULTS、EXECUTION_RECEIPT及stdout/stderr flush/fsync，亦不得超过30秒。完整60秒包括源/输入拷贝、后验、保存读回、ZIP成员读回和最终收据。默认alarm硬终止不运行finally，只能承诺已fsync前缀。外部ROG计划应有70秒H监督；Colab正式private协议固定600秒，内部本请求仍严格60秒。

实际单CPU；AS soft/hard均192MiB，CPU45/50秒，FSIZE soft/hard均4MiB，CORE=0。进出读回，要求isolated、未优化、禁bytecode。源/资源门前实查科学模块和NumPy均未导入；结束实查copied arithmetic/bounds/poisson三模块路径，不导入R5 model/NumPy、不重算幂。

正式private CPU600原有4MiB FSIZE hard保持，仅降低其余资源，不提高平台hard。ROG固定CPU0及H MemoryMax256MiB、一CPU quota并实读。192MiB是同一自有进程AS，256MiB是该H请求cgroup；平台agent、外部监督不算入这份进程界。Colab仅声明实测自有进程限制，cgroup信息只观察，不虚称aggregate限制。

## 完整普通输入及准入

完整R10_RESULTS.json为3,738,658 B，SHA256 961301cf881eb132a0588cf6a1481eac84b77ac68d96ffa0db95facf498e4221，UUID40b82263-4eaa-448c-95f6-bc57149694c1。完整Git原件在44bd56b4254a079c9e5274866e53c2ae9612b92d下 tools/hcsn/ctmc_local_time_bound_20261231_r10/results_v1/raw/science/RESULTS.json，blob a1eee87564e51c84a878401ab5d101f66e78d193。

单件低于4MiB门，须按完整普通文件准入。wrapper逐字拷贝供执行，运行前后分别核原件和副本。收集ZIP不重复输入；INPUT_REFERENCE及最终收据引用上述完整Git身份和前后读取身份。这是归档去重，不是拆分/压缩输入或外部URL绕过准入。输入变化会拒绝，诊断保留实际hash，不将原Git内容冒称变化文件。

Colab只接受正式private CPU600目录、单件认证清单、两份正式attestation、实际payload SHA和request绑定。自有云目录不声称持久，须正式collect保全。ROG在现有 /home/qian-qi/work/hcsn-audit-3c210f35677b 下建唯一自有目录，核最长匹配的非RAM非overlay挂载及128MiB可写空间。fresh Colab/Kaggle准入在外包独审后进行，既有UNKNOWN和他人runtime不接管。当前只实现已知Colab/ROG入口；若Kaggle可用，须先按其正式合同另冻材料接入，不冒称已有适配。

## 门、失败与归档

七件科学/证明源及manifest、三件runner文件先按不可变清单核验并完整拷贝，后核原件/副本不变。科学十二总门之外，wrapper十三门要求：实际资源、整件来源、结果/收据身份、全部科学门、12表4236系数及768格原件、完整30秒、零新模型调用、返回码、实际加载源路径、后验、全归档及60秒。科学acceptance、wrapper acceptance、外部权威终态和collect必须同时成立；exit0不代替验收。

科学每件3MiB−8192 B、总量30MiB不变。收集原件最多160件、总量31MiB，不含明确引用的完整输入副本。固定12个ZIP_STORED分卷，每卷≤3MiB、合计≤31MiB；单个科学文件不切断、不截系数，每个成员和整卷全量校验SHA/长度。未使用卷是空ZIP。分卷复用已审R14结构；若固定容量不足，保存真实失败，不增卷/删数据补考。

最终WRAPPER_STATUS与R16_RECEIPT在ZIP之后生成以避免循环身份；ZIP含WRAPPER_PRE_ARCHIVE及此前所有原始阶段。最终receipt另收集。Colab登记12 ZIP、R16_RECEIPT、bootstrap receipt和两正式attestation共16件；ROG另持完整自有目录。普通异常尝试保留原件、后验与归档，写失败亦拒绝；OS强杀的未落盘RAM后缀不作保存承诺。当前没有science、provider计划或维护执行。

## 成本与范围

继承R5已运行矩阵/幂、R10完整原件、旧AST成本，不重复。新增数值仍限定两组统一界、12表、4236系数、8拒绝、6集合与768格拼接；wrapper只重读身份/标志，不重算bound、Poisson或模型。源码物化/AST、正式准入、传输、执行、归档、collect分别计实际身份和耗时。实际任意时间矩阵查询、HIA部署、通量梯度或全网训练不由这个包装自动取得资格。
