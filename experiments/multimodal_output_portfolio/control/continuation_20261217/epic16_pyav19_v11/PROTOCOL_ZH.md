# EPIC16 P：PyAV 19.1 side_data 最小修复与独立 v11 请求

## 实际问题与边界

原 P 作业 `1a28cab7734-774e-765c` 正常终态 failed / exit 1 / timed_out=false；stdout 1,555 B、stderr 0 B 完整且持久化。正常状态原件 `4a3867790ccd105a8b96da52d9061f97d3cd7caf` 与 6,328 B result 原件 `a855bb7bd0f3ea9e2800eecd518772f35d42c9af` 保留，不改写为成功。
原 result 已验证 445 个元数据路径、5,728,332 B，以及全部 16 个原视频的前置 SHA/MD5；在 P03_26 第一上下文记录视频 side_data 时抛 AttributeError。decoded_contexts=0 表示没有完整上下文，不能解释为未做过 FFmpeg 解码或哈希工作。encoder_forwards=0。
原 av=19.1.0、numpy=2.4.6、Pillow=13.0.0 已实际导入；这次失败不是依赖版本缺失、资源超时或输入元数据超限的证据。

## 唯一媒体源逻辑变化

`[str(s.type) for s in chosen.side_data]` 改为 `[str(s.type) for s in chosen.side_data.values()]`。
媒体源 4cb5612adcb230f6de51143502be0525395e6af1，14653 B，SHA256 2af49e70d84bd9806bd1a181c76af956bc2f6fbd7ce275edf5686c2b04eb5adc，264 行。它比旧 474b546b1be1fb1d3b3b21bed0b961f948c4d9bc 增加 9 B，唯一替换正逆可逐字恢复。
官方 PyAV v19.1.0 tag 指向 commit `91ae9870e771b8c37e5bd101d3b6852cf4dc8283`。完整 sidedata.nim `c08a843755052d438c1636b81d3bdb02add0e6d8` 定义按 Type 键迭代并继承 Mapping；完整 sidedata.pyi `f35f6444ee68ceab39ead26357e1abd305b7b32c` 明示 Mapping[Type, SideData] 与 Iterator[Type]。SideData 本身具有 type 属性，values() 因而提供所需对象。
该修复不加版本分支、隐式 catch、getattr 回退或忽略元数据。仍枚举实际映射值并记录每个对象的 type；不声称返回可能重复的全部底层位置条目。
完整旧媒体源中只有上述一个 side_data 访问；audio_samples 没有同模式访问，音频没有额外修补。
PTS、duration、五个固定视频查询、像素缩采样、音频解码/插值/量化、叙述文本、固定损坏规则与通用 codec 全部保持逐字不变。

## 来源闭包与独立目录

新 SOURCE_MANIFEST.json 为 eb64b5551820aa2f75b2cd2e0e02f98cc16d02e2 / 7102 B / 5801486f0a43fc245ce9667ff7bb04eba383a4e953e2df38dea0f0ef1cd887b5。五科学源仅 media 身份更新；P d803671691b91416f0c6ee7f7b22a0aa0fc53502、E 07ba1c6ca18c173835879fe355edb44ce5f7bd21、support596b、codec7f2 均原字不变。
七份 transport 定义及已完成 ASM10 的完整原视频不变。P 中 assembly_epic16_10、assembly.v10 与 preparation-v10 字串保留，因为实际输入仍是该已验收 ASM10；本次新执行由 fresh root、v11 closure、binding SHA 与新正常 job 身份区分。
新任务根为 /home/qian-qi/HeptaRuntimeTasks/ndu-epic16-natural-bank-assembly-20261218-v11；P 输出 media_01，E 候选输出 bank_01。旧 v10 根、源与失败产物保留。新 shim 路径为 /home/qian-qi/HeptaRuntimeTasks/ndu-epic16-bank-affinity-exec-20261218-v11.py。
新 shim f6d21fb5fef8b0213dd7828c26c5f120c57f41dd / 8570 B / SHA256 a27fd01ad417d844351a3d1176031eaa8d48760a1a8babed9662dc62901a4663。只改 BASE、SELF、CLOSURE 三个常量；P/E worker hash、固定 ASM10 输入、环境检查、同 PID affinity 与 exec 逻辑不变。
新 manifest 明确记录已成功 ASM10 与已成功 v3 科学环境安装的历史正常状态/receipt，以及失败 P10 的正常状态/result。过去观察不构成不可变租约，后续 worker 仍执行现有当前版本、源、完整输入和前后身份检查。
v3 安装作业 1a28ca1ecf6-774e-75fe 的真实成功 receipt 为 4ae898899957351b8d1c5a7c6bc6327284893d27；正常状态 ac69f0d6a2663d01be6fbb2192a3686da6b83d4b。39 包固定锁 2e57ba51cea8f9188b8099881d92517a9f99a4bc 保持；本次不重新安装、下载或探测版本。

## 固定请求和资源

CREATE_BUNDLE 只准备新目录及 11 个精确源/元数据文件。首项沿已审普通 h.text_editor create 自动建立新父目录；余项正常 binary_write 仅 host/path/data_base64/expected_version 四字段，expected_version=absent。ROOT 逐件核完整回读；存在时只核实同字，不覆盖旧文件。
P PROCESS 是独立新业务 key `ndu-epic16-bank-v11-p-root-20261218-v1`，不重放旧请求。解释器保持冻结 V6 路径，argv 为 -I -S -B -u /新shim 新shimSHA 新bindingSHA，stdin 为精确 P_BINDING 原字。
P 外层仍 600 s / 4 GiB / CPU100 / nice5；shim 仍从同 PID 起点扣真实耗时，给 worker 的 remaining <=576 s。只收紧已有 CPU affinity 到一个允许 CPU，不提高任何 RLIMIT，不建立额外父进程或网络通道。
4 GiB 是本业务实际 OS 内存上限，不是从元数据或媒体输出大小推导出的峰值证明。16 视频窗口串行处理，但 packet.decode 和 FFmpeg 内部缓冲先分配再经现有形状/帧数检查；是否足够须真实终态确认，原 P 的 87,011,328 B 峰 RSS 不保证新任务的完整峰值。
P 元数据输入仍 8 MiB，输出仍 4 MiB / 152 件。源码单文件仍 <=65,536 B；普通 H 启动小日志仍独立 <=4,096 B，不混入科学目录额度。完整原件超限则失败，不能截断、删除或更改计数冒充接受。
在原 445 路径已验证读集上，media +9 B、closure +1,820 B；新去重元数据预计 5,730,161 B，距 8 MiB 余 2,658,447 B。此为静态身份差分投影，不是新作业实际输入 receipt。重复读取量/RSS 不由去重字节上限替代。
完整 stage 为 11 文件 / 139,887 B。新增原失败/安装来源字段留在 closure 原字中，P 的完整源 manifest 证据及实际输入计量会自然计入。

## E 及训练门保持未准入

E 源原字保持 64 个固定 forward、原模型 revision f9972ac22e696a105c482202646979e33e4b5a1e、完整 15 资产及各 tower/processor/pooling/finite/归一化门。
E 模板指向新 v11 media_01 与同一新 closure，但 media-manifest/result SHA 和 memory_max_bytes 仍 null，stdin/其 SHA 仍 null，不能派发。12 GiB 仍仅候选资源建议，须 ROOT 另行明确冻结；E 原 600/576 s、8 MiB/295 件保持。
E 只有在新 P 真实成功、原件闭合、完整 manifest/result 及正常 H 来源确认后才允许补真值；旧失败 P result 绝不借给 E。
训练来源候选 69f13f849e84c54b936db6204681b7660b05a1d3 暂封存。它对旧 media SHA 的硬钉不自动支持新闭包；未来 P/E 实际通过后需最小显式身份级联，不能仅填实际 bank 到旧模板。

## 核验、接收与状态

静态核验仅涉及完整文本、精确单替换/三常量正逆、来源 hash、11 个 CREATE payload、P/E 参数与资源/路径一致性。没有 AST、compile、import、模型、科学、H 或 Git ref 操作。
ROOT 先审本包与独立 peer，再正常 stage/唯一启动；新 P 真实状态、stdout/stderr 与输出原件未产生。本包所有新 actual 字段为空，不宣称兼容性或科学成功。
新 P 接收须保存 normal H 终态与完整日志、全部实际小原件及 result；检查 16 完整上下文、零 encoder forward、源/原视频前后身份一致、完整 P 目录计量。接收科学内容按既有合同，不把普通 exit0 单独当 group_absent 或输入租约。
若新 P 仍失败，保留具体 traceback、完成前缀与正常控制平面事实，不自动重启、不丢旧失败成本、不自行更改资源或数据子集。
官方源证据是固定 tag 源码语义；本次没有声明已安装 binary 与该源码逐字等价。实际已导入版本与原错误共同支持这次唯一 API 修复。
