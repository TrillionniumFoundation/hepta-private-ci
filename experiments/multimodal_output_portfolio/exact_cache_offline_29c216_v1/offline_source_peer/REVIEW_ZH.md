# Desktop V3 离线准备与首 F 入口：独立源码审阅

**结论：ADMIT_SOURCE_ONLY_WITH_CONTROL_R1。** 科学源码清单 `a7f14550caacade28d595f61086588a58fcf5461bd1381b9a3fa17781d4cf314` 的离线准备及其继承 F/R 入口，在下述范围内未见确定剩余阻断。必须使用独立 CONTROL R1 的三份替代元数据，不能派发原 V3 包内仍含 V2 key 的三个模板。所有实际准备、F/R、模型结果仍为 null；本审阅没有运行这些函数或访问远端。

## 1. 精确来源和实际读取范围

本轮完整读取四个变更文件：`science/controls/desktop_prepare.py` 全 905 行、`desktop_contract.py`、`desktop_io.py` 和 `DESKTOP_ENVIRONMENT_CONTRACT.json`；完整读取 source 外 installer、F metadata builder、CONTROL、DESKTOP_ENTRY、desktop_normal、desktop_admission、desktop_environment、协议、交接及控制差分。核对已审 assembler 的真实源码定义，尤其 normal stdout、receipt、REPORT、SOURCE_BEFORE/AFTER、RANGES_ADMITTED 和 archive 的字段。F/R 数学实现本轮以 35 件逐字继承为依据，没有声称再次执行模型或获得新的全模型梯度证明。

独立标准库检查实际退出 0：435 项元数据关系、29 个 AST/compile-only（27 science + 2 控制脚本），0 warnings；science ZIP 42 成员、原 V3 delivery ZIP 80 成员及 CONTROL R1 ZIP 11 成员全部逐字对盘、SHA、CRC、EOF 和完整 namespace 核同。清单确有 41 payload，其中 35 件与 V2 原字相同，4 件变更，新增 2 件 V2 失败原件。全部实际读取文件及 SHA 在 `METADATA_RESULT.json` 的 133 条 inputs 中，语义审阅范围依本段界定。

| 对象 | bytes | SHA256 |
|---|---:|---|
| V3 science MF | 6287 | a7f14550caacade28d595f61086588a58fcf5461bd1381b9a3fa17781d4cf314 |
| V3 science ZIP | 136107 | 5b38ef13d718cc3ecf9cadfeb4d44d386214c3b810807243cfd908ec8f459a35 |
| 原 V3 完整 delivery ZIP | 507773 | 4b3e2bf5e025b9209257de84979445ab8fc8ecea009d91865edd91b3d08ed9d6 |
| CONTROL R1 MF | 1513 | 574de6ced0e364c621231e02e9c459a7b688078219898646c36dffbac686745f |
| CONTROL R1 ZIP | 7725 | f0a982f0969028f242ee105a324c67e32f17b6573bb728cbe8ee72ec7cdcd4bc |

## 2. 唯一发现的启动阻断及独立修正

**OFFLINE-CONTROL-B01：原 `metadata/NORMAL_CONTROL_PREPARE_REQUEST.json` 797 B / `f9c4d0e30287dea9f15c626f9b851c63e58052094cc17f84c4ccb547c3ba851e` 仍使用 `ndu-desktop-projection-29c21622-v2-control-prepare-first`。** 其 cwd、argv、MF 已是 V3，而 V2 key 之前已有不同请求，因此不能据此进行正常 V3 CONTROL 启动。另两个未执行的 ADMIT_FORWARD 模板也保留相同类别的 V2 key。

作者保留原 V3 全包，另封 `runtime_hia_desktop_projection_v3_control_r1`。独立逐字检查证明三个文件只替换 `/idempotency_key` 中的版本词，所有其他 JSON 字段及排版原字不动；science、INSTALL、实际 PREPARE、F builder 均未修改。Root 应取：

| 替代文件（CONTROL R1 的 metadata/） | 新 key | SHA256 |
|---|---|---|
| NORMAL_CONTROL_PREPARE_REQUEST.json | ndu-desktop-projection-29c21622-v3-control-prepare-first | e89d2804a4b96bb3bc375c029b3ec2afa2ba708c50ededb0fdc268378f00e34c |
| NORMAL_CONTROL_ADMIT_FORWARD_02.template.json | ndu-desktop-projection-29c21622-v3-control-admit-forward-02-first | 5aec62542ebe168331f54e9bc1c9103a39eefccc462be3f5bbf48bac7ea2b7c0 |
| NORMAL_CONTROL_ADMIT_FORWARD_03.template.json | ndu-desktop-projection-29c21622-v3-control-admit-forward-03-first | ddfff2bf37482595857b895934f3c2b193ebb33ed6b1d3571df009e2563f1709 |

不将原 CONTROL_STATIC 的 `passed` 扩为已验证 key 唯一性；原静态报告和错误模板完整保留。本修订不复用 V2 key、不删历史失败，也不改新版本原科学预算。

## 3. 实际 cache 准入闭合

`desktop_prepare.cache_admission` 第 241–387 行要求固定 cache root、assembler MF `668a3f8172b3d857487446d6dc16f4d4ec4a2ed943a4a84e10e428cdae9921a8` 和唯一 assembly key。四份正常原件必须来自 `service_originals/assembly/{REQUEST,START,STATUS,LOGS}.original.json`；从 canonical `start.job.id` 取 job，再核同 job、完整 args/cwd/executable/host/key/资源请求、成功 exit 0、无 retry/timeout/cancel、完整耐久两流，stderr 为空。

stdout 必须精确绑定保存 receipt 的完整 path/bytes/SHA。receipt、REPORT 和 COMPLETE_CACHE 相互绑定；receipt 必须无 closing_errors 且有实际完整 archive。整个 archive 先核 whole SHA，再逐成员核 CRC/EOF/SHA；原 source MF、完整 source_originals、SOURCE_BEFORE/AFTER 与 RANGES_ADMITTED 均闭合。receipt 的完整 members 字典和 expanded byte 总数与实际 ZIP 一致。这与被审 assembler 实际返回格式一致，不把 member 字典误作成员数，也不伪造额外目录前缀。

39 wheels 与 5 小资产通过 kind/name 的唯一映射绑定原固定 bytes/SHA、路径和 0444 标记，共 44 对象；新正文总量 226,687,266 B，旧前缀/整 wheel 的验收仍由 assembler 实际完整来源链承担。本程序不会只依据 COMPLETE_CACHE.passed 进入 pip。收尾前再次完整读取缓存元数据和原 archive 的 whole pins。原 assembly ZIP 持续保留在 cache 根；准备归档保留其完整引用及逐成员读回索引，不冒称把该原 ZIP 再嵌入一次。

## 4. 零网络复制、安装及失败保全

`copy_cache_payload` 第 390–455 行对当前 cache 文件要求 owned、regular、single-link、0444；先完整 SHA，再同 inode 描述符复制至新 create-only 目标。复制累积 SHA、原 inode/stat 前后、目标 fsync、parent fsync 和完整目标 SHA 全部通过后才记录 copy_complete。发生普通异常时先锁定原 closing deadline，尽力同步真实前缀并记录 sync 结果；同步失败不会被写成成功 ACK。

39 wheel 的新副本合计 289,775,794 B；缺失小资产最多 28,441 B，模型权重零复制。原模型全部 15 文件在安装前后完整重核，旧文件不覆盖。wheel 整体 SHA、固定 METADATA、名字/版本以及合计 1,050,801,795 展开字节保持原 V2 定义。

新源码不导入 HTTP 客户端或下载线程池，`urllib.parse` 只检查本地 file URI。五条命令依次为新 copied venv、pip bootstrap、其余包安装、pip check、环境元数据。pip 固定 `--no-index --no-deps --require-hashes --only-binary=:all: --no-cache-dir --retries 0`，39 个安装报告必须来自已核本地 wheel 的 file URI 和原 SHA；没有 whole-GET fallback。这是源码和保存报告的零网络安装门，不声称存在 OS 网络 namespace 封禁。

新环境只准原 Python 3.12.3/x86_64/little-endian、39 包和 11 份 Transformers 原源码；环境观察不导入模型模块。大模型的当前身份读取有明确 I/O 成本，没有写成零工作。V1/V2 失败费用、V2 commands 空及 model_calls 0 原事实均保留。

## 5. 资源、成功合取与首 F

保持 preparation work 900 秒 + closing 最多 120 秒、绝对 1020 秒，normal 1080 秒；关闭时限只锁定一次，到期硬退出。父 CPU 240/270，五子硬上界总计 225；工作回调的父子累计门为 225，成功 closing 和最终 receipt 为 235。失败保全不冒称仍满足成功 CPU 门，保守父子硬总上界为 495。AS 4 GiB、单 CPU、当前 MemAvailable 20 GiB、新盘 8 GiB、目录 50,000 entries / 6 GiB、inventory 8 MiB、原件 ZIP 32 MiB 均未放宽。完整 ZIP 关闭与重读之后仍采 elapsed/observed CPU，并由成功 receipt、正常返回共同准入。

首次模型 F 不能以安装或 CONTROL 成功替代准备成功。DESKTOP_ENTRY 在模型入口之前核 source MF、真实 preparation normal/receipt/完整 ZIP/环境 inventory、当前 15 资产及实际 executable。source 外 F builder 只序列化完整 preparation binding、两固定 packet 标签和八原 observed pins，明确 `actual_preparation_admitted_by_this_serializer=false`；其 source/template pins 全部实核相符。

两行各一次 F 与每行五列 R 的原算法/计数未改：F 每次 12 calls / 42 captures / 44 frames，R 每次 9 / 29 / 29，完整计划 114 / 374 / 378。R 仍需真实同点 caller 的完整列来源和 actual F；列名不创造 cotangent 资格。本包不能替仍锁定旧 provider MF 的下游同点或 shared-W 包自动改身份，后者如接新 V3 必须另作显式版本适配。

## 6. 当前尚未发生的事项

本报告不包含 75 次实际下载的独立再审、不包含实际 cache assembly、pip 安装、两 F、十 R 或 NDU 更新结果。已有 source-only 和标准库元数据结果不能提升为环境可用、模型/梯度成功、未触及数据或性能收益。Root 应先闭合全部真实 assembly 输入，再按修正 CONTROL 和原唯一 PREPARE 请求执行；失败时保留当前版本终态，不自动重放或改 key 绕过门。
