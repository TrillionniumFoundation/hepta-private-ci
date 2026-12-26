# 单份模型/环境恢复 V2：保留两次真实 V1 失败

## 已发生事实

V1 实际源 a26bac57f0822424e863d06bff1b45e304ba56e2 / manifest 4b6de679…。
model job 1a2b2ad6b09-d253-2ff81，17.44201939299819 秒，exit1；7 个小资产已复制。
权重请求正常官方重定向到 us.aws.cdn.hf.co，200 与 Content-Length=1488915288 已记录；
实际只留 5837074 字节，SHA f84dd0c45ccdcd2647e040349fd74bd702daed8f6041e153b7b5700495ce8de1。
旧错误只留 ValueError 类型，没有 message/trace，不能从事后源码断言其精确抛出行。

resolve job 1a2b2ad913a-d253-2ff86，51.08002222899813 秒，exit1；12 个 PyPI 返回及 1 个完整 torch index 已保存。
447873 字节原 index 的 SHA 为 02ce3d75fbe167fd27237e070333e482778286bbcff1c282528a1a6a63d6a766。
其精确 2.14.1+cpu 有 33 个链接，包含 cp312 / manylinux_2_28_x86_64；全部由官方下载索引指向 download-r2.pytorch.org。
V1 hostname gate 只接受 download.pytorch.org，因此未生成完整 39 包锁。版本并非不存在。
独立原件读回已核两个 archive 的完整成员/CRC/字节以及实际短权重文件，原失败状态均不改变。

## 三个角色

model：新的 desktop owned workspace 内只创建一份完整模型。原 V1 小文件和短 prefix 均不改。
先核原失败 source/control/archive/normal terminal 闭包。仅把旧 5.8MB prefix 复制到新 partial；
它不是已证明正确的独立模型前缀，内容正确性仍须最终整个固定 revision/SHA 才能确认。
模型三个大资产使用有界 Range，五个小缺件仍固定完整 GET，七个已存小文件复制原字。
全流程0模型导入/encoder forward，不把资产恢复当科学通过。

resolve：完整校验原失败的 13 个已完成 metadata 原件，复制并重新按固定版本解析，0重取这些网络返回。
仅新增四个逻辑网络调用：torch wheel HEAD、torchvision CPU index、其 wheel HEAD、typing-extensions 固定版本 JSON。
CPU HEAD 仅能消费程序刚从官方 index 选出的精确 URL，版本、文件名、SHA fragment 和平台门不变。
download-r2.pytorch.org 仅是该原始官方 index 已明确指向的主机，不使用替代镜像、账号或认证绕行。
返回39项固定旧版本锁后停止，等待根核实际终态/完整原件再授权 environment。

environment：只在同源 V2 resolve 真成功后另授权；39固定 wheel、独立 venv --copies --without-pip、
正常 pip --isolated --no-index --no-deps --require-hashes、pip check、10关键transformers源字及完整venv身份沿V1合同。
没有本阶段安装授权。旧 V2 视频实验环境门不删除，不将新 wheel 文件系统冒称历史完整文件系统复原。

## Range 合同

HEAD 必须200、唯一精确总长、identity编码、无 Content-Range，并给唯一有界强ETag。
每个GET以 Range 与 If-Range 从当前已保存偏移开始；只接206、精确 Content-Range=start-end/total、
唯一精确本段 Content-Length、同一强ETag和identity编码。每次返回字节先 write-all，fsync 后记录返回身份。
每段最长8MiB；跨3个大文件最多512个GET尝试和3个HEAD。不是无限重试器。
正常EOF若留下正长度短前缀，下一请求只从真实已保存的新偏移继续；从不重新请求已完成偏移。
零进度、HTTP错误（包括401/403）、强ETag变化、Range不被接纳、读取抛错或写入失败均终止。
IncompleteRead 携带的已返 partial 先尽力保存，再原错误终止，不借异常自动重试。
完整 SHA/Git blob、长度和全文件读回全通过后才改名为最终资产。所有旧源/失败/短文件不动。

网络正常重定向仍限已冻结公开HTTPS主机，不读取 token，不添加 Authorization/Cookie，不修改owner/env/profile。
签名URL的query仅由原HTTP重定向客户端使用，日志只记录是否有query；不把query或任意外部异常文本写入原件。
外部异常消息只存hash/长度与脱敏占位；明确列出的本源码固定消息可以保存原文，另保存 traceback 文件名/行号/函数，不保存locals或源码行。

## 预算、保全与解释

V2 model 固定3600秒工作/3780秒normal operator、1CPU/1GiB AS，文件2GiB，输出2GiB+64MiB，准入8GiB空闲。
这是因有界分段控制开销另定的工程窗口，不把17秒旧失败误说成超时，也不保证一般网络完成。
resolve 仍180/270秒、512MiB；environment仍1200/1380秒、2GiB。
唯一完整模型总1525810627字节。大资产/venv只在desktop原地保留，不再打一个巨型副本ZIP或搬到ROG。
控制原件单独归档并全量校验；旧5.8MB短文件是保留的失败证据，不是第二份完整模型。
原HEPTA_RUNTIME_JOB_ID不改，source/解释器/limits/affinity仍逐次准入和读回。

本包 source-only。每个角色新固定 key、独立 role_v2 output、schema hepta.encoder-recovery.authorization.v2。
没有根实际Git commit、完整源码核验与单独授权不得启动；environment仍需root直接核同源resolver实际exit0。
