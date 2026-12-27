# 固定 ReLU597 容量消融：新执行准备 V1

## 状态

本目录是一个新的 source-only 执行合同。没有运行残差、1198 个 gate、597 精确误差界、新尺度选择或新候选。已做的工作只有来源原字读取、源代码书写/AST 检查和一次无目标 import、无 fenv 调用的标准库运行时元数据记录。历史 T4 LP、G597、a/b、48-body 和所有失败任务均保持原件。

科学 key 固定为 wsp601614-saved597-residual-relu-capacity-20261221-v1。根节点审阅完整源/协议/请求后独占一次执行；本目录不自动调用入口或更换失败身份。唯一父解释器为原固定 CPython3.12.16。无云重投。

## 1. 原数据和模型边界

输入是唯一 LP 返回的原 LP_X87 前 688 字节、原 e6 完整 checkpoint、两个已曝光世界共597行的 X85/XBAR、同次 forward50、合法掩码/身份和保存的目标策略。前319行是 old33_08_train_07，后278行是 exposed128_iid_00；四目标为330、333、336、339。action1的名字是WAIT，action2才是READ。

u86的第85号字为 bias；LP第86号字r不成为参数。使用原F64方向，不采用 normalized86 的重新舍入。每个 X85 是 public43+保存mass33+保存bank9。forward50前六字就是父Q；本次不重算父Q、H、represent、public_features 或任何旧Actor。

新残差模型函数只接参数、X85和父Q6，不接状态ID/目标标签。保存的模型工件是完整原e6的承诺及新增的696B参数payload和绑定执行源码。alpha0控制也是696B、方向相同、最后字为规范+0。二者均实际保存、完整原字回读再加载；原e6自身没有改写。新增87活跃F64参数、稠密对应90坐标、混合激活宽49，不能称原48宽/196维R4/46686旧门通过。

bind_residual_inputs.py交叉绑定T4原工具终态、原PROCESS实际保存文件列表、87原整数位字；G597原工具/manifest/独立字节审阅；同次e6/world/forward50/H48_IDENTITY；两law完成的causal结果和278B c6edf策略。绑定只做元数据、哈希、字节/索引核对，不重新求值。

原177外层writer的独立源副本本目录没有重新恢复。原H48_IDENTITY、实际G597 producer geometry.py及原joint_deploy源是本次布局的明确依据；不能说本次重读或重跑了原177 producer。绑定器读取已有world的六bool masks并升序转合法action index，不重调用legal生成掩码。

## 2. 固定流程与失败分支

1. 对四个已绑定目标各调用dot85一次，保存四个171字trace和实际门字。全局方向不变。
2. choose_scale仅调用一次，以四个实际正gate、原合法Q6、整数nextafter与精确有理阈值，选指定k>=0、k<=1023的最小2次幂alpha。不是任意实数尺度最优，不扫描多个候选。
3. 唯一candidate与alpha0 control参数实际序列化保存；二者加载前逐字读回。
4. 先跑control597。它仍完整计算gate，但直接返回父Q原字。每行保存171中间字、Q6、action，再做唯一一次精确理想dot/S/error-bound和实际误差比较。四点prepass门字必须等于control重现字。全部597实际control动作必须与原同次actor的action SHA相同。
5. control全行均满足“signed exact margin>E、实际误差<=E、实际gate严格正/负、父Q字保持、原动作一致”后，才进入candidate597。失败保留全部control结果，候选阶段不进入，不能改alpha或方向。这是固定候选的前置资格门，不是反复选择候选。
6. candidate597每个返回trace先保存，再与control逐字比较全部171字；每行核其余五Q及两个terminal原字，C593全部六Q原字，四T严格达到nextafter阈值并选action1。完整iid00动作必须等于保存的c6edf策略，old33的319动作不变。
7. 全部source/input/runtime身份、fenv和资源门在结尾重新核验。任一错误、拒绝、未知/超时或输出失败都不能报告通过，也不重试。

成功路径恰为4+597+597=1198 gates。控制先执行不改变根节点冻结的总调用量。预门失败可能只完成601 gates；异常可能更少，实际完成的计数和文件前缀必须保留，不能填充预期总量。

## 3. 新成本账

| 项 | 成功路径数量 |
| --- | ---: |
| 四点仅gate预读 | 4 |
| control完整残差forward | 597 |
| candidate完整残差forward | 597 |
| gate | 1198 |
| binary64 gate独立乘法 | 101830 |
| binary64 gate独立加法 | 103028 |
| active residual乘/加 | 4 / 4 |
| 精确理想dot与误差界行 | 597 |
| 精确dot乘法 | 50745 |
| 精确sum、S累加 | 51342 / 51342 |
| first-legal决策 | 1194 |
| 一次alpha选择 / 参数实际加载 | 1 / 2 |
| 旧Actor、DP、LP、训练、tanh/exp、RN32 | 0 |

另记精确F64字解码、比值/边界比较、源身份、原mask/row映射、序列化/保存计数。Fraction构造、约分和位复杂度不是这份命名运算表；父wait4和子self CPU另报，不把命名操作数当完整成本。

candidate_payloads_serialized与candidate_payloads_saved分开，因此若参数已构造而后续失败，不会误报“0候选”。原gate core发生异常时，尚未返回的局部trace不能由caller取得；完整返回的每个171字trace均保留，异常内未返回的局部工作明确标为未完整留存，不按0计算或伪造171字。

## 4. binary64与fenv接口

原core9466B/7ca98afac33fc20e39a53af476539de1221eb50927dc3a6af79976b0067da95f逐字复用。每项乘法和加法都是两个单独Python float语句，并以实际F64字逐步保存；不使用BLAS、NumPy、SciPy或FMA重排。

RUNTIME_METADATA由普通同解释器metadata-only进程保存：141个已观察stdlib/cache/ELF原字共16939175B，另解释器13363368B及x86_64 glibc fenv.h。元数据本身不调用fegetenv/fegetround，不导入本次数学源，不声称已经合格实际FP环境。

未来worker使用已经映射且完整pinned的libm.so.6，只解析fegetenv与fegetround；不解析setter。pinned fenv.h规定glibc Linux x86_64 fenv_t为32B，control word在offset0，MXCSR在offset28。使用32B、至少4字节对齐缓冲区。不给此布局泛化到别的libc/ABI。

每个sample同时要求：fegetround=0、x87/SSE RNE、FTZ=DAZ=0、所有六个x87/SSE exception mask启用。控制字前后不变；允许inexact等累计status flags变化，不把flag变化误判为rounding变更。成功路径7个sample、fegetenv7次+fegetround7次计账；它们是运行时观察，不能说所有foreign调用都是0。没有自造可执行内存或新编译getter。

全部输入数和每个实际中间结果必须有限。eta严格是有理2^-1075；E=171*S/(2^53-171)+171/((2^53-171)*2^1022)。每行完整保存signed margin、S、E、actual absolute error，均为完整有理分子/分母hex，无近似值。每个分子/分母4096位上限仅是冻结实现边界，超限拒绝，不截断。

新Python audit是明确读集合/写集合和pinned source origin加载，不是新OS/seccomp隔离保证。可读源、数据、平台文件均完整pin，目标模块不读取未绑定pyc；源异常取源时也只能读该真实已绑定origin。拒绝记录任何一项即失败。runtime metadata里缓存文件属于明确已绑定的标准库依赖，不授予任意cache路径权限。

## 5. 输出及失败前缀

171字trace：两个597流各816696B，四点5472B，合计1638864B。另两臂Q6共57312B、actions1194B、prepass门32B、两个参数1392B。固定二进制小计1698794B，不依赖压缩率。

597个完整误差记录每行最多12KiB，paired record每行最多1KiB；每24行一个页。换行、JSON引号、所有分子分母原字均纳入实际byte门。每页最多288KiB或24KiB，25页/类。每个普通文件1MiB上限，整个worker原始输出10MiB，其中64KiB预留唯一失败回执。实际总量门仍检查所有元数据和流文件，不能因整数限制而省略整页。

流每行立刻os.write，完整行/块写入失败后poison，不能继续写或重试；每24行同步相关流、页完成fsync，stage event及最终文件fsync。未完成流在异常收尾同步并保存partial身份。该策略不声称掉电事务性；kill/磁盘错误可能使最后一个返回前中间结果无完整记录，必须保留该边界。父随后完整扫描实际文件，不用预期计数推断完成。

控制STREAM、candidateSTREAM及paired/error页全部保留，包括负例。源码、原输入、完整stdout/stderr、claim、LAUNCH_INTENT、CHILD_STARTED和wait4、所有partial及archive成员均由父保全。子raw最多10MiB，父无压缩ZIP最多16MiB，至少40MiB启动磁盘reserve；不为输出不足重跑。

## 6. 资源与唯一入口

父正常本地封套从已完成body48父源显式最小修订：CPU软8/硬10、AS512MiB、wall60；子继承后收紧为CPU7/8、AS256MiB、FSIZE1MiB、NOFILE64、单CPU0/nice15，外部wait最多15s，内部CPU6/10s alarm。父FSIZE16MiB仅用于新完整归档；raw/archive/file-count变化在diff中列明，未增加科学调用或CPU。

平台解释器单独验证已观察uid/gid65534、0755、完整SHA和不可group/world写。所有任务源/输入继续euid1000与独立原文件规则，不把平台owner例外泛化给任务数据。

唯一请求指向新execution目录和新claim，父用单Popen、真实wait4保存子rusage；没有自动第二进程或retry。旧geometry和旧LP的key/claim不复用。root最终准入后独占启动。即使整体失败，原identity与失败前缀保留。

## 7. 结论范围

通过仅表明这个已保存597输入上的新残差模块、alpha0控制、精确误差与机器行为一致。它不重新执行完整父Actor；不自动证明177世界、Fresh6、NDU全部轴、生产激活、F32权重或48宽/原196预算。

若278动作完整等于c6edf计划，可按原已保存a/b和共同law前提继承该两law的状态价值比较；本请求不再算DP。NDU容量/计算/存储费用和同容量训练对照仍是独立事项。所有private路径和原向量只在完整准备包中；公开清单仅方法/通用源码和非私有scope，不包含输入、运行时路径或准备协议。

