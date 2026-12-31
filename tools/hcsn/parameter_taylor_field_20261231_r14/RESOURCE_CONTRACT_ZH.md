# R14 独立执行与普通数据合同

## 固定包与尚未执行状态

科学源固定 28e6a28054dbdcdb446c5d527f0d41247f6f9549；jet_core/editor 继承 89cebbd，error_kernels 继承 25dd00d。SCIENCE_SOURCE_MANIFEST.json 原字节不变，SHA c4d10f4cc6e05eb609cb0d80ffdd3ba49b636cf58f1885f275f33edc632415ef。本次只加入独立 wrapper、构建器与执行清单；当前仅 AST 检查，零新 ODE、零新系数场、零新实际字段。

EXECUTION_SOURCE_MANIFEST.json 绑定五科学源、wrapper 和原科学清单，不含普通数据的副本。其自身由 payload 的完整 SHA 与显式 execution-manifest-sha 参数绑定，不使用自包含循环 hash。

## 四层实际时间边界

- 科学入口 CORE.Budget：300 秒，包括新代数控制、准备、四次积分、全部读出、五根、三十字段和总检查；不提高。
- 自有 worker：从创建尝试时点计 360 秒，包含最多 30 秒 readiness。父监督取 spawn+360 与入口+390 的较早者；worker 自身默认 SIGALRM 也不超过 360 秒和入口剩余期限。
- 自有 payload 从最早入口起 420 秒默认未屏蔽 SIGALRM，包含源物化、输入核验、监督、清理、归档和读回。wrapper 读取原入口单调时点，只缩短剩余时间，不把入口重置。入口+390 后至少预留到 +420 的清理/归档窗口；若硬限直接终止，只能承诺保存过的前缀，不能伪造最终归档或回收。
- 正式 Colab private CPU600 的外部 600 秒保持原协议。认证 Contents 准备、正式 plan/execute/collect 和外部传输的实际时间另记，不冒称受内部 420 秒覆盖。ROG 若获准回退，正常外部调度同样必须实际配置 420 秒完整监督。

## 内存、CPU 与实际一字节门

payload 入口即把自身 AS soft 降到 256 MiB，保留足够 hard 以创建 768 MiB 子进程。父子和其全部线程同一个实际允许 CPU。父 CPU soft/hard 最终 60/65 秒，worker 330/335 秒；worker AS soft/hard 均 768 MiB。两者 FSIZE 均 3 MiB、CORE=0。默认平台 kernel 及认证代理不计入这两个自有进程的合计，也不声称平台 aggregate cgroup。

创建后先以 PID、PGID、/proc start_ticks 和 direct-child 关系核对身份；parent 再将 AS hard 也降至 256 MiB。只有父实际 256 MiB、worker 实际 768 MiB、源/四输入匹配，才发送一次 G。科学门打开时自有 AS 上限合计 1 GiB。不能在 inherited hard 不足时自动扩大，也不能假称 profiler 的 16 GiB 就是本模型实际资源。

worker 实际设置并 PR_GET_PDEATHSIG 读回 SIGTERM，随后再核父身份；写 WORKER_READY 后等待 G。科学模块不能在门前导入。清理仅对本请求的身份相符 session-leader 进程组，TERM 后 2 秒、KILL 后 8 秒；ProcessLookupError 按已退出竞态处理并 wait。Popen 尝试/返回/未知与实际调用进入分开，未知返回不能记作已回收。清理异常独立记录，后续源核验和归档仍尝试。

## 四份普通输入与正式接入

COMPACT_FIELD.json 1,003,249 B、VERIFICATION_RESULT.json 11,081 B、R11_RESULTS.json 179,016 B、DOMAIN_RESULTS.json 597,456 B，合计 1,790,802 B。构建器从各自固定原件复制到新自有 0600 普通文件，逐字读回，再产生协议已有的 hepta-private-input-manifest-v1；owning_task 固定本 request。没有 URL 下载、源压缩或在科学进程解出 6.8 MB 原 FIELD。

正式 plan 参数为 --private-input-manifest、--colab-private-inputs-cpu600-v1、--colab-resource-profile private-ml-cpu600-as16g-art96m-v1、--timeout 600。其单件 4 MiB、总量 8 MiB、ZIP_STORED 普通输入包 9 MiB 和 source 262144 B 门都保持。payload 通过 HEPTA_PRIVATE_INPUT_ROOT 读取认证输入；核对平台输入/进程 attestation、request、真实 payload code SHA、完整四输入清单。四输入只读，正式协议的运行后核验继续有效。

构建器只产生 plain Python 源、普通数据和清单，不执行 wrapper；实际完整 payload 字节必须再次 AST、hash 和大小核验后才能正式 plan。当前模板 AST 用空占位 FILES，只确认语法，不能冒称实际 payload 已构建。provider 切换只允许冻结元数据/路径改变，科学源码/输入不变并留下独立构建收据。ROG 路径必须落在自有 /home/qian-qi/work/hcsn-audit-3c210f35677b/ 下；不把 tmp 唯一副本作为持久交付。

## 全部原件与产物数

正常科学原件有 30 个 bin、最多 9 个 journal、4 个系数文件、ALGEBRA_CONTROLS、LAST_SCIENTIFIC_PREFIX、RESULTS 和 ARTIFACT_INDEX：最多 47 件。另有最多 9 件正常 wrapper 原件、8 份原始源/清单、2 份 bootstrap 原件，正常合计最多 66 件。失败时 pending/OUTER_FAILURE 等也保留，原始扫描上限 160 件。不得沿用旧的“总共 32 件”估计丢文件。

每个科学文件上限 3 MiB-8192 B、总量 30 MiB；wrapper 原始扫描上限 31 MiB。所有原件按完整 ZIP_STORED 项归入固定 12 个输出 ZIP；每卷不超过 3 MiB，12 卷合计不超过 31 MiB。文件本身不切断、不截断已保存 residual 阶或错误记录。未使用卷是明确空 ZIP。每个成员全量读回验证 SHA/长度，manifest 列明成员和卷号。

平台登记的是 12 ZIP + R14_RECEIPT + R14_BOOTSTRAP_RECEIPT + 两个正式 attestation，共 16 个收集产物，不是原始文件只有 16 件。最终收据最多 256 KiB、bootstrap 收据最多 128 KiB、两个 attestation 各最多 64 KiB，合计上限低于 32 MiB。正式平台 96 MiB artifact 门不被拿来扩大本请求门。启动科学前实际要求工作文件系统至少 96 MiB 可写，以容纳原件、原子 pending 和归档临时副本。

完整归档只有实际读回成功才声明；归档失败保留已有卷、原始目录和错误，不将 exit0 当验收。最终 field 准入还须 R14_RECEIPT.science_accepted=true。bootstrap 门前失败也保存独立原件；任何 UNKNOWN 都恢复原 request/路径，不派科学副本。

## 构建与资格费用

独立构建器：单实际 CPU、AS 256 MiB、默认 25 秒 alarm；科学零、只源/普通数据复制与 AST。复制、前后读取、归档、provider routing 和 collect 都记录各自真实身份与时间。已完成 compact 提取/独验、核库 126 项、R11 和有限域属于继承离线成本，不在这次科学计数重跑，也不省略其存在。

本包的成功范围仍是固定理想金融场和预定长期 rate/Fano 观察的参数字段；不是基础模型训练、全局参数可辨识或语义权重直接编写。

## SIGTERM 屏蔽增补

在 PR_SET_PDEATHSIG 前显式设置 SIGTERM=SIG_DFL 并 SIG_UNBLOCK；核对当前 mask 不含 SIGTERM。READY 再读实际 mask 与处理器，父 G 门也检查它们。该三处防护只修父亡终止通道，原科学源、预算和目标不变；差量与 AST-only 原件独立保留。
