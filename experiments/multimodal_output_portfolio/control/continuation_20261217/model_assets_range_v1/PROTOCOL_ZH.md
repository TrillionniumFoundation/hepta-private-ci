# 固定15资产的新独立 HTTP range 阶段

状态：SOURCE_CANDIDATE_ONLY；0候选执行、AST/import、模型、权重下载或H mutation。ROOT唯一正常启动。
旧asset job1a28a3e2d7b-774e-5fc8已真实failed/exit1，35件原件DELIVERY73e463b2b828dabb2725f83cb48412ed9cbcdd33完整保留。
旧524178767B stream前缀不是完整权重，retained_partial_identity_verified=false；新源既不读它，也不复制旧7小件。
新任务不是旧idempotency key重放；旧fenced unknown与实际失败两个历史均保持。

## 1. 固定身份与新命名空间

模型仍 google/embeddinggemma-2 revision f9972ac22e696a105c482202646979e33e4b5a1e。
API原6684B Git666e56891299a6b1e8bda3674c1d46bca97e3237/SHA b3b4a48986789f62fd96c7318e324c26409473c512776d7c19dc0624a2c5378b，通过stdin原字核。
15资产总1525810627B；完整权重1488915288B，最终必须等LFS SHA197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79。
实际V6 env receipt SHA1d3881510a5f3113eaed3280119a72d89d095781d4c1aee8e45d3c9d0e87dc26、runtime lock SHAd42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623固定，前后原字核。
只用原BASE Python3.12.3标准库。新task为 /home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-assets-range-20261218-v1；
root正常create仅新download_assets_range.py；run_01须不存在，独占mkdir在任何HTTP前，已有目录拒绝。
目标模型在run_01/model，range原件在run_01/parts；原V6 model/asset_stage_v1全不修改。

## 2. 单次有界 HTTP 协议

先对固定revision权重URL进行一次逻辑HEAD，保持method并只沿官方HF HTTPS域内正常redirect，最多4跳。
最终HEAD必须200/精确完整Content-Length/identity，无Transfer-Encoding或Content-Range，并给单个强ETag。
HEAD成功后，以其实际最终URL和ETag做全部range；避免把终端ETag误发给有不同表示的中间resolve资源。
这个URL仅存在内存；签名query不写日志、异常或新配置，也不读取用户token/账号/cookie。失效就失败，不刷新或换路由。
按完整文件偏移递增分12段：前11段各134217728B，末段12520280B，覆盖[0,1488915287]，无重叠无缺口。
每段只发一次逻辑GET，明确Range及If-Match；响应必须206、单一Content-Range逐字等计划、Content-Length等段长、同强ETag和identity。
200回退、412/416、缺字段、不同validator、截短或多余body都失败，不改成完整GET、不重试该段。
另14个小件共36895339B全部新GET200，核完整Git blob或LFS SHA；不从旧任务隐式复用。
HEAD结束后才开一个max_workers=3池，12 range+14小件共享池；最多3个在途网络请求，不另开第四下载器。
每逻辑请求至多5次open（最多4个正常redirect），method/Range/If-Match不变；HTTP失败仅保存有界状态/header，不读错误body。
默认urllib环境代理/TLS验证保持，无ProxyHandler({})、自设认证、netrc、凭据、路由或profile操作。
首个transfer失败设置协作abort；其他任务在后续检查点停止，记录未开始/partial，不把未返回项从分母删除。
在途阻塞不保证瞬间中止；无隐含重发、自动resume、重新HEAD或替代源。状态行统计的是应用open，非TCP包数。

## 3. 完整性与失败原件

每part独占.partial文件，stream只计已成功os.write的字节；长度到界即拒超量，fsync后独立完整读盘SHA/stat，匹配才rename并chmod0444。
段SHA是此次观察值，不是预先可信的资产签名；其意义是传输/落盘一致，最终可信准入仍要求完整固定LFS SHA。
12段全部通过后按偏移拼接新完整文件；拼接时再逐段hash/stat核，完整串联SHA等LFS；最终文件再独立完整读盘hash，仍等LFS才发布。
完整单文件1488915288B必须满足原有效FSIZE；绝不通过分段让一个原本不准入的完整模型变成准入。
parts保留，不删除失败partial或旧任务；输出完整模型与parts同存。chmod0444只称owner文件模式，不是immutable provider lease。
源码、原API、真实env/lock、固定计划、HEAD、26项记录、assembly、15项manifest及最终receipt全在新run_01保存。
metadata预留总≤1MiB，单件与stdout≤256KiB；预留在每次写入前计入，失败.preparing也保留。原始signed URL query不属于公开回执。
硬杀、写盘失败或发布超限可能没有最终JSON；ROOT须保原H状态、完整stdout/stderr、实际文件前缀，不能假称完整回执。
部分快照不是原子全目录snapshot；任务目录按正常同owner独占使用，不承诺抵御同Unix用户恶意篡改。

## 4. 不扩大的预算与真实可行性

普通H仍900秒、memory_max_bytes1073741824、CPU quota100%、nice5。脚本共同checkpoint为START+840，socket≤20秒，所有下载/part复核/拼接/最终复核共用。
不设置或提高RLIMIT；只观察实际cgroup1GiB/1CPU和FSIZE完整权重准入。DNS、fsync、线程join及最终发布不能被checkpoint硬抢占，外层真实H终态仍必须收。
应用正文计划总1525810627B，没有重复range正文；实际网络协议开销/重传/被立即拒绝响应的内核缓冲不受这个应用字节等式硬限。
完整parts+模型需3014725915B，新free观察门加8GiB余量=11604660507B；不是磁盘预留，旧任务不清理。
旧单流只观测524178767B/303.311985s，约1.728MB/s；整套正文840秒下限约1.816MB/s，还需预留hash/写盘时间。
在该旧前缀速率下128MiB约77.66秒，是条件估算，不是带宽测量或此次保证；不把3线程假定为3倍总吞吐。
此新协议能避免单逻辑响应必须持续传完整1.49GB，但未证明旧中断原因，也未确认实际终端Range/强ETag能力。
若HTTP能力或预算不满足则保留明确失败，不增900/840或并发，不删除原件后重试。

## 5. 正常依据与后续门

RFC 9110 §13.1.1、§14.2–14.4规定If-Match、range、206/Content-Range；服务器可能忽略Range，故必须实际检查响应。
官方来源：https://www.rfc-editor.org/rfc/rfc9110.html#name-range 及 https://www.rfc-editor.org/rfc/rfc9110.html#name-if-match 。
Python urllib官方文档说明默认环境proxy及timeout语义：https://docs.python.org/3.12/library/urllib.request.html 。
这些是协议依据，不是本provider已跑通的证明；本候选没有使用任何隐藏输入功能。
assets_verified只在15原件全部hash闭合且source/env/lock前后同字时为true；model_loaded与encoder_accepted仍false。
首12科学源addcc972aa8efa5e0e042fc5db1e13fa235c9ec8保持不改；之后只把model-dir/model-api实参绑定本次成功新路径，另由ROOT准入600秒/12GiB科学阶段。
此次不导入模型，不发forward，不处理EPIC媒体，不复跑旧Colab19件或先前失败环境。

## 静审最终两行修订与在途源发布

最终source aef1476f31c0d0ed40b56bd9d3a57305a4f20de1，451行23248B/SHA0eba637ce0d827815b87d6d06aa44dda1ed5fae47c43e7237cbf53c1c0816160。
相对afb09ba616b3b0c149073c9b2e36d5b5b2adc706，只在transfer和assemble的rename成功后立即记录final retained_path，再chmod；完整/已核标志仍待chmod成功。两处逆替换逐字恢复旧源。
ROOT报告旧源create已在途且未启动range。必须先正常读取真实远端源；若仍不存在可用final create-only，若是精确旧前像则用实际version约束的正常原子替换，再独立binary_read核新字节。不能对未知前像强覆盖，也不能用旧SHA启动。
