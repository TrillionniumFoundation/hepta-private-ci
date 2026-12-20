# index3 Torch observable transport-v4：冻结运输修复执行合同

## 1. 交付边界

本包准备官方 h.binary_upload 分块上传、独立文件 staging 和后继科学请求；作者没有调用 H、上传、启动 staging/science、导入/编译项目源或移动 Git ref。ROOT 是唯一执行与发布者。prepare_metadata.py 只进行字节、哈希、JSON、压缩/解压和精确差分核验，正常终态 e74531 exit0；555 项核验加 2 项验证记录自身发布检查通过。

上一版 STAGE_PROCESS.json 为 1,057,209 B。本版为 **11,999 B**，stdin 为 **0 B**。1,045,638 B wire 内容移到独立上传文件，数据本身没有省略。这个变化减少 process_start 单请求承载的数据量；既有超时的根因仍未确认。

## 2. 新身份与原身份

| 项目 | 本包固定值 |
|---|---|
| task | /home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v4 |
| science unit | hepta-two-stage-index3-torch-observable-v4.service |
| stage key | ndu-two-stage-index3-torch-observable-stage-v4 |
| science key | ndu-two-stage-index3-torch-observable-science-v4 |
| upload_id | ndu-two-stage-index3-torch-observable-wire-v4 |
| wire 文件 | /home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v4.STAGE_INPUT.json |
| wire 身份 | 1,045,638 B；SHA256 99d7869d5379783b64d6ca2c347d25fc00c791062bf77d2ce23c92d63ca08d2d |
| 科学源 | validate_index3.py，50,621 B；Git 249b50503347323d5dc9c4c194ac735fbe55c694 |
| stage 源 | stage.py，11,248 B；SHA256 58378b3ece84d9f0c87945b5606d27526350cb7664d434796d8aa4be2c65e2e8 |

日期串是沿用的任务身份，不用来报告当前日期。wire 文件位于已有 HeptaRuntimeTasks 目录下，与新 task 目录并列。上传不创建 task 目录，stage 仍以 exist_ok=False 创建自己的目录，旧 v2/v3 namespace 不复用。

原 v3 job1a2937ab190-774e-c4cd、digest b2438388828e713db37ec53281bec8d77a9da4fb979b15692446cd9be67ae1ce 的首次 MCP timeout、same-key 对账 reused:false、FileNotFound 和正式 future fence 完整绑定在 history/observable_v3.ROOT_STAGE_OBSERVATIONS_AND_FENCE.json，原 Git73b1a37e784dc9e17df25d44cc511788c3b76e47。其 retired_unobserved / future_original_launch_fenced=true / retirement_publication_confirmed=true 已有 ROOT 原始记录，但 historical_execution_outcome=unknown、current_process_quiescence_verified=false 仍保留。不得重放原 v3 请求，也不把 fence 或目录缺失写成“旧 stage 从未执行”。

原 v2 未知与 fence、c1b8 科学失败、import-only 证据均保留。v3 原始记录说明其 SCIENCE_PROCESS 从未调用；这与旧 stage 是否曾执行是不同命题。

## 3. 精确代码与输入差异

科学 validate_index3.py 与 v2/v3 **全部字节相同**，SOURCE.diff 为空。原 28 个科学函数、22 个阶段输出、16 KiB 阶段日志限制和原数值菜单不变。

launch.py 只改 TASK 和 UNIT 两个字符串。INPUT.json 只改 16 个输入 path 的 task 前缀；源 SHA、候选、runtime profile、16 个输入的字节数/内容哈希不变。RUN.json 只改 task、unit、launcher/input 的派生 SHA/Git，共 6 个值；科学资源、服务属性、调用预算、carrier 输出上限和清理行为逐项相等。

stage.py 的全部改动列在 STAGE.diff 和 EXACT_EXECUTION_DELTA.json。除 TASK 新身份外，仅增加 WIRE_PATH/WIRE_PIN，使用已有 read() 按固定长度与 SHA 读取 wire，保留原 wire SHA 参数核验，结束前再次 read() 核对全部 wire 字节和首次记录的文件版本，并把路径/后验复核状态写入报告。精确逆替换恢复 v3 stage 每个字节。没有新增 import、子进程、科学调用或定时器；原阶段目录数量与输出上限不变。

21 件 staging payload 中，18 件与 v3 全文相同，变化的只有 INPUT.json、RUN.json、launch.py。17 件原始输入/constructor 来源仍逐字保留。checkpoint 不通过网络下载或重新构造，仍读取已固定的本机原文件，复制全部 3,308,492 B 并复核原件后像。

## 4. 上传计划与一次调用文件

BINARY_UPLOAD_PLAN.json 绑定 16 个完整 chunk 请求、COMMIT、FILE_INFO 和一个不自动调用的 ABORT 请求。每块最多 65,536 个解码字节；前 15 块各 65,536 B，末块 offset983040、62,598 B。各请求的 data_base64 已实际冻结，作者以严格 base64 解码后拼接得到完全相同的 wire，未使用占位符。

每个 chunk 和 commit 都传同一 host、path、upload_id、完整 size/SHA256，并明确传 expected_version 字符串 **"absent"**，表示创建新文件。不是省略该参数。只有完整 commit 和随后正常 file_info 的 path/size/SHA256/link_count=1/非空 version 全部匹配，上传调用文件才标记 verified。官方工具承诺 commit 前不改变目标，并在 commit 校验全部长度与 SHA；这些声明保存在 API_DESCRIPTIONS.json。本包不假设未说明的 upload 成功返回字段。

ROOT_UPLOAD_CALL.js 是完整的 ROOT 一次调用代码：按不可变 Git blob 取计划与 18 个请求对象，先验证所有请求，再顺序发送 16 个 chunk、一次 commit、一次 file_info。每一步保存实际原响应；任何异常停止，没有自动重试/abort，也不启动 stage/science。再次从头运行会因已保存 attempt 状态拒绝。若连接中断，应围绕同一 upload_id/offset 和原始响应对账，不另起身份掩盖未知。

ROOT_STAGE_CALL.js 是独立的一次请求，读取上传调用保存的 verified 记录并核对固定 wire 身份，随后只发本版 STAGE_PROCESS。ROOT_SCIENCE_CALL.js 是另一份完整的一次请求；ROOT 仅在阶段正常终态与完整来源复核通过之后运行。三份文件各自在独立 functions.exec 调用中使用，不能直接串接成一个 JS 模块。作者只作静态阅读，未运行这些文件。

## 5. staging 与 science 的门槛

stage 使用原复制的 Python3.12.3 可执行文件，按 -I -S -B -u -c 执行明确 inline stage 源；原 argv 源 SHA 验证继续保留。上传 wire 通过已有 regular-file/link-count/no-follow/前后 stat/hash 读取合同进入 READS，最后复核相同版本及全部字节。仍只有 21 payload、25 件报告前 staging 文件；STAGING.json 独立追加。

ROOT 必须取得正常 stage exit0、complete=true、同一 runner/science_input、environment、完整 namespace 和输入/原 checkpoint 后像。新增 wire_path、wire_bytes、wire_sha256、wire_postimage_unchanged=true 及 originals 中对应文件版本必须匹配上传来源。stage 源无 science/subprocess；正常数据 staging 不等于科学检验通过。

后继 science 仍先用原 baseline 72 个实际 Torch policy 概率词与 counts 全同门槛，再评估同一个 index3 候选的 72 个节点。677d checkpoint 的全部 827,008 个非 policy 浮点词保持逐字不变；candidate policy460B SHA88102b197b1c66dcb20115e082d87700817f101eaa3978a1b7ef6ddee0d75990 与 CANDIDATE SHA4ca899ca19e1b60262e8ae6a46c2cb5cbcc6654412566fb0e08a57622bf9025c 不变。

连续概率、fine64 的 32κ 检验、Hamilton16 和三个 NDU profile 都保持原科学菜单。本包不新增编码器、前向树、梯度更新或候选选择；只解决该固定短验证如何运入数据的问题。后继完整科学成功仍要求正常 exit0、同一 unit 已停止、7 件完整输出与 manifest；部分日志、准备完成或上传完成都不能代替这些证据。

## 6. 全部原预算保持

| 层 | 固定预算 |
|---|---|
| 科学工作/发布 CPU | 26 s / 29 s |
| 科学工作/发布 wall | 75 s / 80 s |
| 科学 alarm / RLIMIT_CPU | 85 s / soft30、hard31 s |
| science service | RuntimeMax90 s；MemoryMax1 GiB；swap0；CPU100%；单核0；nice15 |
| launcher carrier | AS128 MiB；CPU20/21 s；alarm115 s；H timeout120 s |
| 数据 stage | AS128 MiB；CPU20/21 s；工作 CPU18 s、wall90 s；alarm100 s；H timeout110 s |
| 传输和展开 | wire ≤1 MiB；展开 ≤2 MiB；chunk ≤64 KiB；stage 总输出 ≤12 MiB |
| 观测 | 22 个既定成功阶段输出；最多32条、每条≤1024 B、总计≤16 KiB |

不重设 HOME、home 或 CODEX_HOME，不提高预算，不切换 backend，不安装/下载依赖，不宣称两个独立 cgroup 的总内存等于1 GiB。原本地可执行文件和 checkpoint 身份来自此前已核验来源，下一次实际环境是否仍一致由已有运行门槛判断。

## 7. 准备历史与交付验证

第一次元数据装配 f9474a 在写出装配文件前失败：ROOT 原始记录中的 nested raw request_fingerprint 整数12845255184519950653，与顶层 JSON 数值副本12845255184519950000 不同。prepare_metadata.attempt1.py 和失败终态完整保留。修正只在元数据层单独断言这两个既有值，继续要求 exact job_id/request_digest 和其余每个 job 字段相等，原始记录一个字节未改。该数值副本不作为操作身份权威件。

随后 e74531 exit0 完成 555 项核验和 2 项验证记录发布检查。它绑定 46 件 v3 冻结原件、21 payload、所有原预算、精确科学源和 16 chunk 的完整拼接；v3 原包的每件后像仍相同。PREPARATION_ATTEMPTS/METADATA_NORMAL/RECOVERY_FENCE_BINDING 记录详细范围。未执行 AST、项目测试、stage、Torch、H 或 ref 写入。

交付清单中的完整内容通过不可变 Git create/fetch 相等核验保存。此动作不是分支发布，实际发布由 ROOT 完成。本包不声称全仓审计、全模态训练或所有科学 blocker 已完成。
