# 固定权重 Range 传输：最终源码独立静审

结论：**PASS_STATIC_FOR_FINAL_SOURCE**。本范围的失败回执路径问题已在最终两行修订中闭合；未执行候选，也未证明 provider 实际接受 Range 或本预算一定成功。

## 1. 阅读与冻结身份

- 全文读初版 451 行，最终只改两处已核行；最终 source aef1476f31c0d0ed40b56bd9d3a57305a4f20de1，23248 B，SHA256 0eba637ce0d827815b87d6d06aa44dda1ed5fae47c43e7237cbf53c1c0816160。
- 全文读原 65 行协议及最终追加段；final protocol 7ea527761fc8174875b1840a8fae29bc7b91ed11。
- 完整读取 PROCESS 7c037056f98b091d1a561c428cc2d1ab8d568125、create afd6359a28c31be4e5cdade138be99ff7fd6e063、plan 60943821192d7eadbebb3a736c6ef224fd6e9ca4。
- 独立重放两行 delta a84dc58e850cba3e482f62c38306f8b62a1bf4dd，唯一匹配并精确恢复初版 afb09ba616b3b0c149073c9b2e36d5b5b2adc706 的其余全部字节。
- create content 与 final source 原文相同；PROCESS 除 source SHA 外逐字等初版，plan 只换 source pin/SHA。
- stdin 实际 6684 B，独算 SHA256 b3b4a48986789f62fd96c7318e324c26409473c512776d7c19dc0624a2c5378b；15 原资产、revision f9972ac22e696a105c482202646979e33e4b5a1e、总1525810627 B均匹配。
- 环境绑定要求原成功 V6 receipt/lock 和六个真实命令成功、组已消失；本审未重新读取其全部环境原件，不冒领新 H 终态。

## 2. HTTP 与完整权重身份

HEAD 严格要求最终200、完整长度、identity、无Transfer-Encoding/Content-Range及单强ETag。
各range直接使用该HEAD的实际final URL；query只留内存，日志只记录受限scheme/host/path，错误不转储URL文本。
只沿受限官方HTTPS主机正常redirect，method/headers保留，每逻辑请求最多4跳，不做GET错误body、200回退、重试、resume或重新HEAD。
每range须206、精确Content-Range、精确长度、同强ETag及identity；If-Match与原完整LFS身份是不同检查，最终仍须LFS。
计划12段连续覆盖0…1488915287：前11段各134217728 B，末段12520280 B，无重叠缺口；另14新小件合36895339 B。
HEAD完成后仅一个3线程池，共26个逻辑GET；默认环境proxy/TLS不被改写，也不引入凭据或另一路由。

stream只计成功os.write部分；每part先fsync，再完整读盘核SHA/stat。part SHA是本次观察身份，不是外部可信段签名。
拼接时再次逐段核身份/连续偏移，完整串联及最终独立读盘均须固定LFS SHA197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79。
全部小件按原Git blob或LFS身份核；最后15件总长、source/env/lock原字前后复核。assets_verified不由ETag或仅尺寸置真。

## 3. 失败回执修订与生命周期

初版在rename后chmod、最后才改retained_path，chmod错误会使回执仍指已经不存在的partial。
final在transfer及assemble的rename成功后立即记录final路径，再chmod；complete/verified仍待后续成功。
两行修订不改变成功的数据域、HTTP请求、预算或原文件内容，且不把chmod失败提升为成功。
首失败设置协作abort；其他任务保留未开始或实际前缀，所有26项仍在分母内；在途阻塞不保证即时停止。
新run目录必须不存在；旧失败partial/小件不读取、不清理。元数据写前预留，失败.preparing保留。
硬杀/写失败/元数据超限仍可能没有最终JSON；原H状态、双日志和实际目录必须由ROOT收取。chmod0444不等同不可变provider lease。

## 4. 预算与实际验收边界

PROCESS固定900秒、1073741824 B cgroup、CPU100、nice5；源要求实际leaf memory.max=1GiB和cpu.max一个CPU，无setrlimit。
**完整1488915288 B单文件先通过原有效FSIZE门**；分段没有绕开最终文件准入。
shared840秒checkpoint涵盖读源、传输、复核和组装；socket≤20秒，fsync/DNS/join/尾部发布不是内部硬whole界。
完整parts+模型3014725915 B，加8GiB余量只作free观察、不预留；元数据≤1MiB、单件/stdout≤256KiB。
未假设3倍吞吐，不承诺900秒完成；真实outer终态和完整原件仍是验收条件。
model_loaded/encoder_accepted保持false；此次传输不执行模型、媒体、RNG、训练或旧科学门。

## 5. 调用前绑定

ROOT应先处理在途旧create的真实结果：只对实际不存在路径create-only，或在精确旧前像及真实version约束下更新，再读回final字节。
不能用旧SHA启动或把本静审等同实际部署。后续只接受最终source/argv/原stdin的唯一正常任务。
本审仅Git原字读取、文本/JSON/整数字节计划与hash核对；无AST/import、候选运行、H、tree/commit/ref。
