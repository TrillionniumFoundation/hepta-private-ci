# Retention64 正常 Colab 运输与唯一执行协议

## 1. 冻结对象与责任

这是 source-only 准备。request-id 为 `pft971240-joint76-retention64-colab-v1`。Root 完整审阅、核固定源身份、正常 plan 准入后，才拥有唯一 execute/inspect/collect。没有启动分词、tokenize、模型、前向、旧科学重放或新资格。本包没有自动续研、账号锁变更、接管/释放其他任务或重试。

原科学 V1 树 `2c8417a78f004c4768957e05cf55726a98d6a368` 保留。当前 R1 科学树为 `fdfddffe27e3e3ef5edd2952b34371b7eec95172`，24 件，266848 原始字节。唯一 Python 变动是 outer 的五处 inventory 完整性修补；四份科学主体、三 data、八依赖、64 文本、128 调用、候选及全部门槛原样。freeze 为 3431 B / `8c3bf01919004ae859b3d190ecc7acc236f7d66163768ccd0586fc2e2b19e1fe`。R1 已有独立静态 delta 接受，不把它写作已执行资格。

source 内 README / PREPARATION_STATUS 是科学包封存当时的历史准备状态，其中 transport 尚未组装的字段由本包完整的 NORMAL_PLAN_PREPARED_V1.json / ENTRY_BYTE_BUILD_V1.json 接续；原文件未因此重写。实际科学仍为零。

## 2. 一个自包含可执行入口

复用成功 native88 R2 的标准库运输做法：原入口 248289 B / `297c50a9d08cc2c9dae98011f57b4605a5483f524f25be422f2cb88cdb5cd298`，原 template blob `5a16735c0bde52dbafacb5a176f5839ed958b559`。新文件独立创建，不覆盖原源。

R1 science ZIP 为 70678 B / `47e84907eab3451b1a6fff8235270e6142bb9c4d0dbe0543605cf27df60df6b7`，24 个 ZIP_DEFLATED 条目、全部 raw bytes 266848。其完整 base64 94240 字符直接置于可执行 .py 中；不依赖待发布 URL，不把代码伪装成不计入入口预算的另一个 data 通道。正常 Colab 执行源码上限仍为 262144 B；本包另以 131072 B 更严上限实测构建，最终入口 127974 B / `8a8282de407e2045bff5e0cd7702fefd50a4d38f317c62ad65184942e70b0220`。

运行中先核 ZIP 完整大小和 SHA，再核完整 roster、原 freeze、各条目方法/flags/path/regular mode/声明大小、每条目 CRC 与完整 SHA。最多24条、266848原始字节，不接受成员覆盖或路径穿越。全部原始 source/data 再写入新 create-only source 目录；源ZIP和完整入口也纳入最终归档。冻结科学 outer 自身还会核完整 source 前后身份，并保留完整 SOURCE_BUNDLE。

若启动 Python 非 -I/-B，入口仅用 os.execv 在同一 PID 重启自身带 -I -B。随后只有原 outer 的一次 Popen 科学 child；没有新增科学 runner、测试 child 或重试。没有 AST/import/compile 科学源码的准备执行；真正运行时才导入原 frozen outer，调用 main 一次。

## 3. 固定资产与可重复利用的原件

固定四件的 URL、大小、完整 SHA 与软件锁见 ASSETS_AND_RUNTIME_V1.json。总 payload 30264332 B；三个 Hugging Face URL 均锁同一模型 commit，candidate URL 锁 `0295efb277e2b5b60dadb02b733cfebc15f9f3ee`。不取得旧 NPZ、旧 checkpoint 变体、旧完整科学结果或旧未知任务。

仅允许检查当前工作目录下已完成 native88 的 `pft971240_joint76_native88_v1/assets/model` 与 `candidate_rows` 两个确切路径。若存在，必须为无路径 symlink 的同大小 regular 文件，整文件 SHA 验证后复制到新 owned 目录，再核复制品完整 SHA；不会修改原资产。若缺失，才进行一次固定公共 HTTP 获取。若已存在但身份/类型错误，直接拒绝，不以下载覆盖掩盖错误。不遍历用户目录、HF cache、其他账号或任务。此准备没有观察当前 cache 是否存在。

所有 HTTP 为 HTTPS 公共 GET，关闭环境代理、没有凭证/cookie/install/range/resume/retry。HF 每件最多4个同许可 HF 域重定向；Git raw 不接受重定向。最坏4个资产获取、16个 HTTP open（含重定向），不等于只4个网络请求。每次 body 按固定大小 cap+1 探测；固定 Content-Length 若出现必须一致，Content-Encoding 必须 identity。最终完整文件 SHA 和回读 SHA 同时检查。30秒是整个准备阶段的期限，不是每件新给30秒；外部网路/平台故障不能转成成功或暗中换源。

固定 Python 3.13.18/x86_64 与五个 package 版本，只读 importlib.metadata 检查，无安装、升级或模型 import。实际 provider 是否有该版本由正常准入决定，本包不声称当前环境已合格。收到 plan 后须核 profile 仍对应 `ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc`。

## 4. 科学接线和负结果

INPUT_PATHS.json 是仅 model/tokenizer/tokenizer_config/candidate_rows 四键的绝对路径 map，完全符合新 retention64_inputs 的 flat schema。它的完整 SHA 与 R1 freeze 传给原 retention64_outer.main。原源码完成64次固定 tokenize、泄漏筛选后才创建模型，最多128前向、4096 input positions，四份完整32行 NPZ。旧 fixture 152 的说明文字保留；实际排除循环是240条元数据，不能通过删输入或补分词挑选结果。

统计门不变：全部64个新前缀严格测试原 1/5000，另外报告 argmax、三编辑行和完整词表近似 KL。一个完整负 gate 仍为科学完成，不自动 retry；driver 的 completed_negative 会正常封存，不要求 gate=true 才算运输成功。它不是 iid、总体概率、OOD 或泛化证明。

隐藏/outside/模型来源/恢复/调用总量等完整性失败不可当作正常负保持。只有 child 终态明确、原 outer completed、完整 source/inputs gate、inventory_complete、archive 成功时，transport 才置 scientific_completed 与 all_outputs_complete。没有完整终态时 retention_gate_passed 保持 null，不把未执行当作失败样本。

## 5. 生命周期、资源、截止与成本

正常 profile 完全不变：public-ml-600s-work1g-art32m-v1。同 PID outer/transport 的 CPU soft500/hard510秒、AS8GiB、单CPU affinity/nice15、FSIZE32MiB、NOFILE128、CORE0；科学 child 原450/460 CPU与480秒 wall。原 outer 自己有550秒 wall，包含读源、等待、owned cleanup 和第一层完整归档。transport 准备≤30秒、收尾/原字节封存≤10秒，最终观察≥595秒拒绝；provider请求600秒。AS是地址空间上限，不冒称RSS上限。SIGKILL、平台断连等仍需 provider 外层终态证据，不假设 Python finally 必然完成。

原 wire_process_cleanup_v2 原 SHA `68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2` 和 no-handle UNKNOWN 修补不动。Popen attempted 无 handle 时不得声称零 child 工作；unknown 的完整 CPU/RSS 为 null。科学 child wait4 是完整 child 观察；parent/transport 是同一进程，prep/outer/pack/self 的累计 CPU 重叠，不能相加。

每次文件读取返回的字节在 with 退出之前入账，失败保留部分 attempted/returned；包括 source/原件复制/HTTP/body/ZIP 的实际应用层字节。HTTP header、TLS、DNS、provider服务成本没有测量，明确 null。最终 RESULT 自己写入不在其 io 快照内，但在 child wait4 内。transport 最终结果 serialization/write/fsync/stdout 也在其 cost/io 截止之后，不能声称已计完发布之后的父进程成本。

## 6. 完整归档及普通失败

新科学 outer 已生成完整 ZIP_STORED archive，所以 transport 只原字节封存该 archive、完整 OUTER_RECEIPT、原sourceZIP、完整可执行entry和两份准备metadata。不会再次展开任何NPZ或丢掉全词表原输出。最终archive仍 ZIP_STORED，≤31MiB；外部OPERATOR_RESULT≤512KiB；总≤33030144B，严格小于32MiB。见OUTPUT_BOUND_V1_ZH.md的完整账本。

R1的 raw inventory 完整性必须是真值。部分扫描/身份/归档失败保留可得到的原件，但all_outputs_complete=false；包含哪些对象逐项列SHA与missing对象。不保证操作系统错误/超限之后总能保全所有原件，未收齐不能冒称全raw。transport失败也不会重新运行模型来补文件。

外部 OPERATOR_RESULT create-only 写失败时，不覆盖其部分文件，记录failed_receipt_publication与可能过时状态，并独立尝试同一完整、≤512KiB JSON到stdout，不以一个digest摘要冒充完整回执。stdout失败仍exit1。所有非受控平台级故障的完整终态/资源需Root按正常HeptaRuntime观察；未知旧任务不变。

## 7. 派发请求

NORMAL_PLAN_PREPARED_V1.json 给出确切正常CLI plan参数、request-id、source绝对路径、两条artifact路径、profile与idempotency key。只有plan带--json；execute/inspect/collect不带。此包没有调用这些阶段，也未做source staging。Root审阅后仅按正常通道派发；不另启试跑、分词预览或旧资格。
