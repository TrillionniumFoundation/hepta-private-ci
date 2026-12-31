# LayerNorm 参数取得边界：新增有限合成资格 V1R1

## 状态与范围

本包仅准备源码和 AST 元数据，尚未 import 或执行本包模块、资格、模型、数组审计、云任务或 HIA。根线程全文审阅后才允许一个 owned child 的一次新资格。不得将本协议或 prepared/frozen 状态记为通过。

三个生产模块逐字复制自 `layernorm_parameter_adapter_v1`，原目录不变：`checkpoint_layernorm.py`、`new_kl_parameter_patch.py`、`acquire_parameters.py`。固定 checkpoint、父 head、父三行、source freeze、capsule 和 target SHA 不作替换。cleanup 逐字复用 SHA `68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2`。有界 operator 从已审 R1 只改本任务的源码名单、schema、测试入口和结果门；保留读取返回字节立即计数与 owned cleanup；本 R1 只补正启动后未取得句柄的 unknown 成本及父/子成本范围。

这次不读取原 checkpoint、旧 NPZ、旧 capsule 或真实新 KL 参数，也不调用 envelope core。合成文件只在本次 create-only 输出目录下创建；不重跑任何旧 suite。格式 helper 成功不等于真实来源取得成功。

## 固定控制清单

只设以下 9 组，计划 64 个显式记录的生产入口或 helper 调用，其中 7 次正常返回、57 次预期拒绝。内部嵌套调用不另计为这 64 个顶层观察，但完整 caller-owned trace 保留。发生错误则记录实际已发生数量，不补齐或重试。

| 组 | 调用数 | 返回 / 拒绝 | 区分力 |
|---|---:|---:|---|
| F16 手算位映射 | 1 | 1 / 0 | 16 个显式输入/输出位对各重复 8 次组成 128 元输入；含正负零、最小/最大次正规、最小正规、1/2/2、最大有限附近 |
| F32 逐位保留 | 1 | 1 / 0 | 16 个有限位型各重复 8 次；不把浮点相等当字节相等 |
| 非有限和长度 | 10 | 0 / 10 | F16/F32 各正负无穷、两种 NaN；第 64 项拒绝留下 64 attempted / 63 returned；另测 dtype 和长度 |
| 76 项头布局 | 16 | 2 / 14 | F16 及混合 F16/F32 正布局；数量、两级重复键、字段、dtype、rank、bool/float 维度、重叠、孔洞、尾字节、体积、LN shape、metadata 拒绝 |
| 三成员 ZIP/NPY | 16 | 2 / 14 | 独立字面 NPY 头 + stdlib ZIP_STORED 生成正例；测试 EOCD、central/local、名称/偏移、size、extra、CRC、NPY 端序、payload SHA、行号、非有限、central 前孔洞、重复成员 |
| manifest / pin 入口 | 8 | 0 / 8 | 无效外部 pin 在 I/O 前拒绝；旧 schema、父 head/source 错配、合成父行和 bool 新32计数拒绝 |
| 小文件与显式 I/O 故障 | 7 | 1 / 6 | 新合成小文件正常读取；错 SHA/size、末级 symlink、注入 EOF、返回字节后 close 故障、主 SHA 错误不被 cleanup 错误覆盖 |
| 完整函数负路径 | 3 | 0 / 3 | tiny 非 checkpoint 在尺寸门拒绝；缺 pin 在任何 I/O 前拒绝；读取合成 manifest 后因父行错配在 patch/checkpoint 读取前拒绝 |
| 非空 trace | 2 | 0 / 2 | extract/acquire 在入口拒绝并保持调用者原 dict |

F16 的 16 个手算位对不是全部 65536 位型枚举。76 项合成头只验证 header helper 的布局规则，不与真实 checkpoint SHA 发生匹配。ZIP 正例只调用 `parse_patch`，其 parent payload 是全零合成 bytes；它不通过完整 manifest 的真实父行门。negative manifest 为触发较晚的拒绝，带有已公开的固定上下文字符串，但始终保留合成 parent payload 的真实 SHA，并显式断言该 SHA 与生产父行 SHA 不同。因此不存在伪造实际来源的成功例。

`os.read`/`os.close` 三个故障控制明确标注为注入；patch 只在局部 context 内生效，退出即恢复。close 故障先关闭真实 owned fd，再抛出合成 OSError，检查 fd 确实已关闭。任何生产 hash、大小、expected roster、父行或 lineage 常量都不 monkeypatch；资格前后记录并比较这些常量。

## 明确保留的未覆盖部分

完整 `extract_layernorm` 成功、完整 `acquire_new_kl_parameters` 成功均为 0；这次不能验证真实 28,143,920 B checkpoint 的完整流读成功、两个真实 target digest、真实新 KL manifest/patch pin 或全模型 outside/body 不变证据。没有制造同大小伪 checkpoint 来绕过 SHA，也没有把内部 helper 正例提升为真实来源资格。

后续真实取得必须独立冻结可访问的 checkpoint 路径、已完成新 KL 科学结果和独立数组审计的身份、manifest/patch/candidate-row pin，再准入一次取得。四份 4096 B 参数缓冲不是来源 I/O 总量；source/header/target/payload digest、CRC 与 Python 成本都由完整 child 成本覆盖，生产 trace 的文件字节/哈希 ledger 只表述它确实计数的范围。

## 有界入口、失败与成本

`qualify_parameter_adapter.py` 只启动一个 `python -I -B test_parameter_adapter.py` 子进程；测试安装禁止额外 process 与 socket 的审计钩子，不宣称该钩子是安全沙箱。create-only 输出目录禁止覆盖原记录；一次失败保持原样，不自动重试。

- 1 CPU affinity；地址空间 256 MiB；CPU soft 10 s / hard 12 s；主 wall 30 s，owned cleanup 最多另 5 s。
- 每个子进程文件的 OS 写上限 512 KiB；stdout/stderr 各 64 KiB 是验收上限并由父进程有界轮询监测，不能称瞬时写入硬限 64 KiB。controls 验收上限 256 KiB，receipt 128 KiB。
- 合成常规 fixture 单文件至多 16 KiB、声明总量至多 64 KiB；正常设计只有三个小常规文件和一个 symlink。未写出完整合成 checkpoint。输出失败留给 outer 的日志、终态和成本，不冒称完整 control 证据。
- 每份 source 64 KiB、8 份 source 总量 192 KiB、freeze 32 KiB；父进程所有返回读取累计 1 MiB，含超限探测字节。读取返回后立即计字节，再关闭，避免 close 异常遗漏已返回 I/O。
- 子进程每个 observed API 在调用前记 attempted，返回或已验证拒绝单独记；partial trace、失败组和后续有限组均保留。fixture 创建、源 import、I/O、哈希、JSON、CRC 和子进程自身输出的成本计入完整 owned child。父进程 cleanup 的 CPU 记入 parent；等待和有界 cleanup 的墙钟包含在 child wall 中。
- 有限 wait4 + 原 68fb cleanup 收终态；V1R1 在 wrapper 收尾处修正未返回句柄分支：Popen 已尝试但没有句柄时，终态和执行保持 unknown，完整 CPU/RSS 为 null；若根本未尝试启动，child CPU 为 0、RSS 为 null。另列已观察 reaped 成本。晚于 wall budget 观察到成功也拒绝；不能用 test-body 的小计替代 whole child 成本。parent CPU/wall 在最终 receipt 的 JSON 序列化及写入前取样，不是整个父进程退出成本。
- 每份执行 source 前后逐 bytes/SHA 核验。控制须 9 组均通过、64/7/57 实际计数相符、生产常量不变、真实取得成功覆盖为 false，并同时满足 child exit 0、完整成本和 source 不变，outer 才标 passed。

根线程待审命令的参数为同目录 `SOURCE_FREEZE_V1.json` 的实际 SHA 和新的 `qualification_v1` 目录。准备期只允许 AST parse/hash/打包，不执行该命令。Library 保存完整准备包后交根线程；没有 Git 写入。
