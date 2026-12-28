# Desktop V3：精确公开缓存到离线环境，再进入原 F/R

## 本版范围与当前状态

本包是明确的新准备版本，科学源码清单 SHA256 为 `a7f14550caacade28d595f61086588a58fcf5461bd1381b9a3fa17781d4cf314`。41 个 payload 加清单共 42 件；27 个 Python 仅经过 AST/compile，未导入或执行候选。作者没有执行网络、pip、模型、F/R、H 或 provider 操作。V1/V2 两次失败和部分文件保持原状，本包没有将它们改判成功。

V2 实际 `1a2bc608495-49c7-77f6` 在下载阶段失败；原报告 45,702 字节、SHA256 `5b2621dbf138ebb7a74a36171c301f8cdd5bd3ee65a129dcd2c87d93c17516d8`，commands 为空、model_calls 为 0。其报告和 receipt 原字进入本版源码。V2 的历史网络费用和 V1 失败引用仍记录在新准备报告中。

本版把资产获取与环境安装分开。AI395 固定 75 项公开下载、Mac 既有路由运输和 Desktop 精确组装是各自独立的实际作业；本包不替代其中任何成功证明。尚未取得完整实际原件时，离线准备拒绝进入 pip。

## 固定路径与实际准入

新 Desktop 根为 `/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v3`；科学源码位于 `source`，一次准备输出为 `preparation_once_v1`，新环境为 `shared_environment_v1`。旧 V1/V2 的源、环境和失败前缀不覆盖。

公开缓存根固定为 `/home/qian-qi/HeptaRuntimeTasks/ndu-exact-wheel-cache-29c21622-v3`。它必须由组装器源码清单 `668a3f8172b3d857487446d6dc16f4d4ec4a2ed943a4a84e10e428cdae9921a8` 的真实一次作业生成。固定 key 为 `ndu-exact-wheel-cache-assembly-29c21622-v1-first`。

Root 须把组装器四份真实正常原件保存在缓存根的 `service_originals/assembly/REQUEST.original.json`、`START.original.json`、`STATUS.original.json`、`LOGS.original.json`。这些文件必须是实际工具原文；不能将 receipt 或状态摘要合成为不存在的 START。准备器从 canonical `start.job.id` 取得真实 job，并完整比较 host、executable、argv、cwd、key、420 秒 normal、1 GiB、CPU quota 和 nice。它要求 succeeded/exit0、全部日志 EOF、耐久发布、stderr 为空和无 retry/timeout/cancel。

正常 stdout 必须逐字段绑定原 `assembly_once_v1.RECEIPT.json`。该 receipt 必须绑定同一 REPORT、完整 `assembly_once_v1.original.zip` 与 `complete_cache_v1/COMPLETE_CACHE.json`。准备器读取整个组装归档，核 whole SHA、所有成员 CRC/EOF/SHA、SOURCE_BEFORE/AFTER、归档内完整源码与固定组装清单、75 项原 RANGES_ADMITTED。不是仅检查 `COMPLETE_CACHE.passed`。

组装归档不再次嵌入准备归档，以免无意义复制；它的真实路径、whole pin、完整成员读回索引及所消费的四份正常原件、binding、receipt、REPORT 和 cache manifest 完整保存在准备输出。收尾前重新读取所有缓存元数据和原归档，核相同 whole pins。实际原归档继续保留在缓存根，后续交付不能把这个外部引用宣称为自包含归档副本。

## 零网络准备与原身份不变

离线准备没有导入 `urllib.request`、`urllib.error` 或下载线程池，没有 HTTP fallback。`urllib.parse` 仅用于核 pip 官方报告中的本地 file URI。39 个 wheel 的版本、完整 SHA、METADATA 身份和固定展开字节 1,050,801,795 不变；15 个模型资产及 11 个 Transformers 源身份不变。

每个实际消费的缓存文件必须是当前 owned、单链接、0444 普通文件；先完整 SHA，再由同一 inode 描述符复制到新 create-only 目标，核复制后的完整 SHA、旧 inode/stat 不变，并执行 file 与 parent fsync。失败时在同一 closing deadline 内同步实际已写前缀，保存真实错误；不能按缓存声明直接复制未验证字节。39 个 wheel 的新物理副本合计 289,775,794 字节。若五小模型文件仍缺失，从缓存精确复制，最多 28,441 字节；已经存在的文件必须与原资产 SHA 相同，不覆盖异字。

模型仍位于 `/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v3/first_resume_v3/assets`。不复制或下载 1,488,915,288 字节模型权重。整个模型的当前完整身份在准备前、安装前及安装后重新读取；这是实际 I/O 成本，不记作零。

五条准备命令与 V2 相同：新 copied venv、精确 pip bootstrap、其余 38 包安装、pip check、完整包/解释器元数据观察。安装使用 `--no-index --no-deps --require-hashes --only-binary=:all: --no-cache-dir`；官方 pip 报告必须确认全部 39 包来自本地已核 wheel 的 file URI 和相同 SHA。环境元数据观察不导入 torch、transformers、numpy、PIL 或 av。新 Python 必须实际为 Desktop 3.12.3/x86_64/little-endian，当前可执行文件原字先后核同，不能借旧已丢失 venv 或 Colab 身份。

## 冻结预算与关闭边界

准备仍为 900 秒 work + 最多 120 秒 closing，绝对总 1,020 秒，normal 1,080 秒。父进程 CPU soft/hard 240/270 秒；五个子命令硬 CPU 保守总 225 秒，父子保守硬总 495 秒。观察到的父子 CPU 在工作回调中须不超过 225 秒，成功 closing 回调及最终成功 receipt 须不超过 235 秒。这是既有合同，没有因下载失败放宽。

准备 AS 4 GiB、1 CPU、nice 至少 15、实际 MemAvailable 至少 20 GiB、新工作盘至少 8 GiB；完整共享环境目录最多 50,000 entries、6 GiB、inventory 8 MiB。准备归档上限 32 MiB。仅创建本版 namespace 和五个指定小模型缺文件。没有主机设置、共享服务或其它任务进程变更。到绝对 closing 截止硬退出 124，已耐久前缀保留；不能保证截止之后新写 receipt。

## Root 唯一执行顺序

1. 取得 peer 后，执行 `metadata/NORMAL_INSTALL_REQUEST.json`。它只物化 42 件源、在实际 Desktop Python 上做 27 次 AST/compile；源不存在时 create-only，已存在时必须同字。该步骤没有缓存消费、HTTP、pip 或模型。
2. 执行 `metadata/NORMAL_CONTROL_PREPARE_REQUEST.json`。CONTROL 只生成本版唯一 PREPARE_BINDING 与正常请求，不启动准备。
3. 全部 75 下载和运输原件齐备后，执行独立组装器，取得全量正常返回、receipt/归档及 whole-cache 结果。将其四份真实 normal 按前述固定位置保存。
4. Root 读取 CONTROL 真实生成的 `PREPARE.NORMAL_REQUEST.json`，核其字节与 `metadata/PREPARE.NORMAL_REQUEST.expected.json`，再启动一次。预期请求文件是源码级精确参考，不是实际 START，也不代表准备成功。此前失败 key 不重用。
5. 准备实际 succeeded0 且全量 readback 完成后，Root 填写真实 preparation binding，用 `controls/BUILD_FORWARD_METADATA.py` 序列化两份 F CONTROL 请求。此工具只序列化元数据，不独立宣称远端准备通过；冻结 DESKTOP_ENTRY 在模型导入前再次核完整 normal、归档、环境和资产。

首两 F 的原 packet identity 仍只是已有原 GC 准入标签：02 为 `d5b3e58e7e560371c82bfde44b0154e457820b210aa151cd6ec75db01fecce90`，03 为 `3236ca1723131ea42faabc1e558de9cce550f4a635e846a9afa50292c360b406`。四个 observed payload 每次全字核同；新 NDU caller 仍须真实 admit_packet，不因标签预先获得成功。

## F/R 与同点 NDU 的边界

35 个继承 science 文件完全同字，包括 F/R 数学、typed 保全、ep_environment 薄适配、39 包/15 资产/11 源的实际检查和五列 R namespace。只有 4 个准备/路径/合同文件发生变更，另加两份失败原件。

固定两行各一次 F；每 F 为 12 named calls、42 captures、44 frames。每行五列 J/H_T/H_I/H_A/H_V 各一次 R，每 R 为 9 calls、29 captures、29 frames，合计计划 114 calls、374 captures、378 frames。每个 R 为四个 final Linear replay、四个 pool、一个共享 W VJP；不重新运行 tower。两 F 和十 R 的共享 W 必须保持原字，各列两行部分梯度求和，不额外除 2。

这些只是冻结计数，当前没有 F/R 实际成功。R 仍要求新同点 NDU caller 真实产生的完整 common-return、原 ACK、指定列的来源与完整正常/typed证据；列名本身不证明梯度语义。当前范围为 fixed towers 的最后共享投影权重；F32 算子和种子转换如实记录，不声称完整 encoder/tower 梯度或精确 IEEE 程序导数。本版不改变目标、费用、窗口、原 NDU 源或旧实验结论。
