# V99：对 V98 映像身份拒绝的单次来源诊断

当前仅准备源码，尚未 stage、plan 或 execute。此新普通 Colab 作业没有私有输入文件，没有模型、状态表、约束矩阵或候选；不重投 V98。它解决的具体缺口是：V98 原失败只记录 `actual mapped image inode and device`，没有保留具体 maps 行和对应 stat 身份。

## 保持原检查，读取真正失败现场

从 V98 冻结 CLOUD 的 AST 字面量提取原 22 件模块，逐件对原 source closure 的大小/SHA。只物化这些原字和一个新增观察模块。按原入口顺序导入 admitted_entry、cp437、NumPy、SciPy、scipy.optimize.linprog 和 job_a_worker 定义，读取同一 fenv。linprog 和 worker.run 均不调用；不构造父 Actor 或读取旧科学输入。

对原始 `runtime_inventory.inventory([source_root])` 只调用一次，不修改函数、need 谓词或 file_identity。临时 Python trace 仅观察该固定源码文件的 inventory/file_identity/need 栈；在原 inventory 真正读到 `/proc/self/maps` 后捕获其原 bytes，在原异常传播到 inventory/file_identity 时保存第一个异常及允许字段：行号、原 line/parts/path、原 stat、解析 major/minor。无 monkeypatch、无“通过后继续科学”的路径。成功或失败都立即恢复原 trace。

这是新作业的有标注诊断观测，trace 自身改变运行开销；不能还原旧 V98 进程的未保存 maps。若本次原检查通过，也不能将历史失败改写为成功。若原 inventory 未到 maps 读取就失败，明确记录其更早失败，不以另一个快照冒充原读取。

## 逐行事实与原因区分

保存原 inventory 的完整 maps bytes，并按它相同的 `split(None,5)` 与绝对路径判据遍历全部行。每行保留原区间、权限、offset、设备十六进制、inode 十进制及原路径；对文件行记录原路径 lstat、原解析规则下 resolved path、nofollow stat，以及正常打开该路径的只读 fd 的前后 fstat。各 regular/positive-size/inode/major/minor 谓词独立列出。

同时保存结束时 maps、uname、`/proc/version` 与 `/proc/self/mountinfo`。deleted 标记和 proc 八进制路径转义只标注，不擅自解码或修改原 gate。若 path stat 与 opened fd 不同，说明这些观测间身份有变化；若 original maps 与稳定 path/fd 不同，说明观察到了身份不一致，但单凭此不能决定是 overlay 展示、旧映射仍持有旧文件、替换或别的内核语义。mountinfo 出现 overlay 也不是原因证明。本轮不读特权 map_files 接口，不申请 capability、不修改挂载/凭据、不绕过拒绝。

## 边界与输出

普通 runner 必须是新 session 的独立 child。源码仅在 os/resource/signal/sys/time 等标准库导入后设置自身限制，清楚区别于正式私有 profile 的 pre-source 回执。限制只降低：CPU soft/hard 10/11 秒、AS 1 GiB、单 CPU affinity、nice≥15、FSIZE 4 MiB、NOFILE 64、CORE 0。目标库导入前 alarm 30 秒；诊断合作门为绝对进程 CPU 8 秒、从 /proc start_ticks 计的 child wall 25 秒，收尾为 9.5/28 秒。正式 cloud timeout 60 秒是普通外层终止界，不扩大自身诊断预算。

原 inventory 自带每文件 256 MiB、合计 768 MiB 的完整来源哈希上限不变；新逐行 probe 只读 metadata，不再读取映像正文。maps/mountinfo 各最多 1 MiB，最多 8,192 maps 行；每工件最多 4 MiB、12 件总和最多 16 MiB，正常 collect max_bytes 32 MiB。两份控制日志不计入这个自设工件合计，但受正常 runner 的日志界。

12 件工件包括 BOOT、资源、导入顺序、原 maps、模块来源、原 inventory 结果、逐行 journal、后 maps、kernel/mount 上下文、RESULT 和 FINALIZATION。缺失观测在失败时明确写 unavailable/空前缀，原已写 journal 不覆盖。每件完整写入并读回，成功仍要求 FINALIZATION 绑定 RESULT、原 controller exit 0 与最终 stdout 同时成立；不能只读 RESULT 布尔。最早建目录/设资源/BOOT 失败或硬终止可能没有完整终态，保留正常 runner 原日志，不自动重试。

原 scientific worker、LP、Actor、PMF、训练、候选、熵、世界生成次数均为 0。原模块定义的导入及库初始化不称“零计算”。所有原环境路径、maps、mountinfo 与原控制回执均保留为私有诊断材料；公开只提供源码和不泄漏路径的聚合原因分析。

## 正常控制路径

独立 key 为 `wsp601614-v98-image-identity-diagnostic-v99`；不带 private manifest 或 public-ML 工作文件扩容。正常 source stage/完整 SHA 验收及实际发布入口绑定后，使用 Colab CPU 60 秒普通 plan，12 个固定 artifact；实际 plan 仍须根节点审阅后才执行。当前包只生成源和请求，未执行任何诊断。后继若要修正映像身份逻辑，需依据真实原件另作明确源修订；本包不预授权任何 gate 变更或科学重试。
