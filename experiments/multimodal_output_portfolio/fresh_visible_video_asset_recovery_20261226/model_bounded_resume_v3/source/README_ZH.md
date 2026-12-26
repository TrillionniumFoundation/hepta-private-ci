# 固定模型恢复 v3：精确临时 DNS 分类与已返回字节续接

## 状态和范围

这是从实际 failed v2 独立建立的 source-only 候选。旧运行
`1a2b36b34bb-d253-32031`、源码与全部原字保持原样。没有新的 GET、
DNS、模型导入或科学执行。本候选需要根实际发布和单独授权。
wire schema 继续使用已有 v1 格式，自有 workspace/output/key 为 v3。

本次只关闭两个具体问题：旧分类器未把真实临时名称解析故障归入既有
有界重试；新运行需要复用旧并行作业已经完整保存的窗口及失败前缀。
不是以新的默认重试掩盖原失败，也不修改固定模型、资产或数值环境。

## 已观察事实与证据边界

原 normal 状态 failed / exit 1，非 timeout，无自动重试；stdout 240 B、
stderr 0，完整 durable。原 PROCESS wall 为 2726.631471748002 秒，7 个完整
小资产、385 个完整模型窗口，398 次 Range opener 准入。新返回和持久化
模型字节均为 808976384。原首个 fatal 在 window 388 / attempt 1 的
open_response，URLError message 的安全投影确认 Errno -3 临时名称解析。
旧日志没有保存 URLError.reason 的实际对象类型，不能把历史文本补称为
已保存的 socket.gaierror 对象。原私有消息不进入本包；只绑定其 SHA 和
白名单投影。最终主线程传播另外在途的 read_response TimeoutError。

旧 0..384 的窗口全部完成。window 385 的前缀 1310720 B、387 的前缀
262144 B 已完整 fsync/readback；386 和388各0B。4个失败 attempt 的
seal_errors 都为空。公共原档 5146614 B /
f6a920f4a3d525a5c6e725afd9bd7fe815e9e84159af314667440ce2cd92b4d7。
完整 inventory 687768 B /
09260c3c7f4c33f1db96bb84c497a509f658e2c06cda5c9897b8a8efd8690957。
公共 handoff 32464 B /
a51de6381889b6321ebe38ae4d8816f448deadcf0691d564f56c58cd6bde7955
原文包含本包；其正常状态和全部安全小控制均未改写。

## 最小分类修复

`resume_http.transient` 仍只接受 NetworkFault 封装。HTTPError 在解包前后
均直接拒绝。仅增加精确类型 `socket.gaierror` 且整数 errno 等于
`socket.EAI_AGAIN` 的肯定分支，支持直接底层异常及单层
`URLError.reason`。不按 message 匹配，不批准一般负 errno、EAI_NONAME、
EAI_FAIL、HTTP 403/503、身份错误或本地写入/保全错误。原每窗口最多3次、
全局最多16次 retry、1/2秒退避、4连接和全局 stop 规则不变。

公共 error_projection 新增 inner_exception 的实际类型/整数 errno；
外部消息仍只在 private 原件保存。首个 fatal 与最终传播异常继续分开。

## 旧字节准入与无重复下载

任何新 HEAD/GET 之前依次完成：18个纯分类/账目检查；原已成功 HEAD
来源门；实际完整重读并复制 477237522 B 原前缀；failed-v2 的 normal
状态、源、控制清单、完整公共 ZIP 的 SHA/CRC/闭包；全部398个原 raw part
的实际整文件 SHA 和记录几何验证。原失败仍是 FAILED。

完成窗必须覆盖每一个原区间且 attempt 之间连续；每个 read segment 的
长度账目闭合。两条 strict partial 必须精确匹配固定长度/SHA。旧0字节
失败也验身份和账目，但不产生可跳过的请求字节。原 raw part 只读复用，
不复制成新的返回原件、不计入新 network counters。最终 assembly 再次
检查其 stat、字节数和完整 SHA，按明确 imported_prior 标记定位到固定
旧根；不能通过任意路径字段指定文件。

待补模型区间为98个，合 202701382 B；其他未完成7个小/词表资产合
36864581 B，新网络锁定字节合 239565963。旧385完整窗不调度；
385/387的新请求只从各自已保存前缀末尾开始。原错误输出不覆盖、不回写。
完整模型最后必须达到原1488915288 B /
197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79，
并核全部15固定资产。HEAD/seed通过不等于完整模型通过。

## 固定请求和资源预算

成功路径实际新增 Range 窗口117（模型98+其余LFS19）、small GET5、HEAD2。
新 Range opener 最多133=117+16，全HTTP hop最多700=(133+5+2)×5；
body read最多2346=(133+5)×17。2MiB窗口、256KiB read、30秒socket、
最多4在途连接不变。新完整字节239565963之外只保留原1MiB准入余量；
不作无界网络重试。HTTP/身份/保存失败先停新请求，已有worker保存其实际前缀。

14400秒work /15000秒normal、1CPU、1GiB内存、600秒CPU、2GiB单文件、
4GiB输出、64MiB控制准入、256MiB返回metadata reserve、128MiB公共ZIP、
8GiB free-space均维持旧门。原实际平均约296694 B/s；按剩余字节机械外推
约807.45秒，只是预算依据，不保证网络完成或并行加速。任务成功即结束，
不空转至上限。成功路径新目录的asset+new-part约1765376590 B，完整大字节
留host；公共档排除 private、assets、returns，仅保全原身份和全部控制。

## 固定纯检查与归档

`qualify_resume.run(retain)` 在同一个已授权角色的首个网络前执行：
12个分类case、6个几何/剩余字节case，全部真实返回先 create-only 保全，
再断言；3个预期几何拒绝也保全。它不发 DNS/HTTP，不读模型输入。
本source准备仅做AST/compile和保存metadata，不把未运行case写成通过。

最后的失败/成功处理沿原 runner：独立尝试日志封口、source/job复验、
PROCESS、完整清单、公共ZIP、RECEIPT，任何finalization错误均使整体失败。
整个新作业仍只运行一次，unknown状态只读原job；模型导入/encoder/science
均为0。新模型source pin需要后续encoder显式新版本绑定，不能让旧5e16门
冒充已准入本次源。

## 与旧版的字节关系

resume_admission.py 与 MODEL_API.original.json 逐字继承。修改
origin_io.py 的结构化inner元数据、resume_http.py 的严格DNS分类和前置门、
resume_assets.py 的seed调度/组装与分账、run_model_resume.py 的18纯门和
独立prior计数。新增 resume_seed.py、qualify_resume.py 及安全原失败handoff。
仅计划/说明/新清单与自有路径相应变化。旧source、公开/私有原档完整保留。
