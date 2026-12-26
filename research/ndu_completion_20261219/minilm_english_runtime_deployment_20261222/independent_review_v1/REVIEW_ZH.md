# MiniLM resolve/deploy 最终独立源码审阅

## 结论与范围

审阅对象是最终 DELIVERY_INDEX `c1c042a89a0f6a547111470c5dad4439f38b115b`（12582 B，SHA256 f5ba9aef0f3cf682e03b86e69a6716d92a0609b8a04e5d44dcf2c22c0b3d980a），对应 SOURCE_MANIFEST `fffb32f0a485a31be51ed014cfa1489d780cd1af`。在已列源码、输入身份、接口与失败路径范围内，未发现需要修改冻结包的确定正常路径阻断。

这是源码与已发表 ABI 前件的独立审阅，**不是 resolve、下载、安装、数值 epoch 或科学资格已通过**。本代理没有执行候选、Python 解析/导入、网络下载、安装、H、普通宿主工具、HIA 或 Git ref 写入。仅读取 Git 对象、比较原文本/JSON/静态整数并保存独立不可变审计对象。

全文核读五个新 Python 共 1095 行、原 Owner 377 行、原 byte_inputs 245 行、固定 20 个 wheel/19 条依赖边/lock/6 个模型文件合同及全部最终元数据。31 个唯一 Git 对象共 197859 B 首末全文相同。最终 23 payload 共 150111 B；11 native 源 107289 B，加 freeze 2015 B 与真实 ABI 1282 B 为 13 固定物化件 110586 B，两个 Root AUTH 另计。

## 1. 固定来源与两阶段准入

`run_minilm_deploy.py` blob 5c2285d8038b8506a593ef7c73529aec179bd973，L35–59 先核固定 stage、批准 AUTH 的全 SHA、SOURCE_FREEZE 与每个源文件全 SHA，再导入本包依赖。最终 freeze bc02f8b83d09f025e5e007d20cc87ba19666b959 的 11 个条目与 map、manifest、core 逐字段一致。两个 AUTH 都仍 approved=false；deploy 的 resolution.accepted_by_Root=false，H/MF/RESULT/RESOLVED/publication/Root_review 均 null。两个请求仍带未填批准 SHA，不能据源码审阅自动派发。

原 ABI 正常 ref `c9cae113a56df959dffb768faa698125a55bd69b` 下四个原件已独立全文读取。ABI_ORIGINAL blob a8f46bb9cbae6cba20d346e667e2cf5483da40f7，1282 B，SHA b61353ddf301ba1cb8ea5f2fd937d03499fe3119037b745540ba3444aefc2ca9，与 H_READ 的原 text/hex 逐字一致。H 1a2b1f2288a-d253-2ea88 / ef91c972215cf3ab1e8333e51c0bc1e5aba3490ecb4a911bdb2d4459e049fc2d 为 exit0、complete/durable/terminal、1282/0 双 EOF；Root review 的 Python 首末完整对象一致。AUTH 的 terminal 字段明确投影自已发表 terminal_confirmed，没有篡改 ABI stdout。ordinary CPython 3.14.4/系统 ABI 可用，不等于数值依赖安装或算子已验收；numeric_epoch_admitted=false 保留。

resolve 只进行 20 个固定 release JSON 请求，并记录本地 venv/ensurepip 源码及实际 local pip wheel 的完整身份。部署必须等待 Root 全读 resolve 的 RESULT/MF/H、20 个 Owner 与 bootstrap 原源码。其后 L201–250 完整读取 resolve MF 各成员、成功 RESULT、RESOLVED_INPUTS；从 20 个保存原 JSON 重新构造 URL/大小/SHA，并与已批准投影全等。实际 bootstrap 在 deploy 前与 resolve 首末身份严格相同。

## 2. 下载、完整文件与 wheel 元数据闭合

`run_minilm_deploy.py` L167–188 核固定 release name/version、唯一精确 filename、bdist_wheel、非 yanked、冻结 SHA、实际正整数 size≤32 MiB；URL 必须是 files.pythonhosted.org 的 HTTPS/443，无凭据/query/fragment，末路径名完全相同。20 个 lock 名称/版本/SHA 与输入表一一相同，19 条图边闭合所有 20 个节点。6 个原 English 模型文件与固定 revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 相接，合计 23514300 B；没有改成其他模型或缩减 384 维。

`deploy_network.py` blob 52e6763f3c4966bfcae3bdad82f14885ebfa045c，162 行：使用 TLS 链/主机验证及空代理设置，首 URL 与请求 kind/目标/上限全固定；允许最多 4 次白名单 HTTPS 重定向，无自动重试，不能称“零重定向”。model 重定向 query 只留哈希。逐块正文完整 EOF/实际长度/预期 SHA，xb 新文件、文件及父目录 fsync。每个请求最多多收 1 个用于拒绝越界的 body 字节，超帽字节不写入。TLS/HTTP framing 不在 body 字节账内。失败保留已写前缀；未证原进程组消失时，不对可能仍有 writer 的 partial 文件声称完整稳定 hash。

`deploy_wheels.py` blob fc1356098b8c5ac73ecce5263fc7b28a9c2ac3ca，L34–140：完整压缩原件先 hash，ZIP 名称/类型/大小写冲突/加密/压缩方法门，所有普通成员完整展开、CRC、长度、SHA；每个 RECORD 行覆盖唯一原文件并核 SHA256/size，唯一 RECORD 自摘要允许空。METADATA/WHEEL/RECORD 唯一且属于同一 dist-info。全部 archive（含 local pip）共同受 20000 成员、1 GiB 展开门，元数据成员≤8 MiB；解析后压缩原件再次完整 hash/metadata 核同。

L142–232 只从已核 packaging 25.0 wheel 导入其解析器并核模块来源；据实际 CPython/default marker 环境及空 extras 核 Requires-Python、filename/WHEEL 的标签集合和当前 sys_tags。每条活跃 Requires-Dist 无 direct URL/额外 extras，目标及版本位于锁内，实际活跃边集合恰等于冻结 19 边。作者的来源图不代替未来实际 wheel 元数据；新内容、缺边或标签不符应真实失败，不另选版本。

## 3. 私有环境与安装身份

`deploy_support.py` blob b025b4ecd36ec7ff205a0fbffcf3491f0da1af28，L64–122：读域仅显式 stdlib 根和 /usr/share/python-wheels，固定目录≤256 个名字；读取实际 venv/ensurepip 源全 hash 与 metadata。不搜索用户/缓存，不把源码接口说明当实装 CPython 3.14.4 的证明。WHEEL_PKG_DIR/回退 _PIP_VERSION 的选择必须由 Root 对 resolve 返回的**实际**源码及 local pip 身份复核，若不吻合则不准入 deploy。此项仍是明确执行前件。

run L311–344 将 local pip 原件经过同一全 ZIP/RECORD/标签/依赖门，立即再次核 bootstrap 身份后才由原 Owner 执行：
1. 新私有 venv --copies，保留未升级依赖的原 ensurepip；
2. --isolated、--no-index、--no-cache-dir、--no-deps、--only-binary=:all:、--require-hashes、--no-compile 的固定 lock 安装；
3. pip check；
4. stdlib-only 安装元数据 inventory。

PIP_CONFIG_FILE=/dev/null，精确 argv 以冻结源码为准。这里只导入部署/解析模块，不导入 ORT、NumPy、tokenizers 做前向；不能描述成完全不执行第三方代码，因为 packaging/pip 正是部署代码。inspect_minilm_install.py 的 21 个版本必须恰为 20 锁定项加真实 local pip，private prefix/site、完整 METADATA 与 RECORD 存在性门随后接完整 venv 文件 hash。数值库的实际加载 ELF、线程、原 8+4+1 科学资格仍属独立后继。

## 4. 原 Owner、失败与产物寿命

原 owned_command.py f63107c6786ada223029e7ea0a572b5ed796f783 保持原字。byte_inputs 父 93e1a1aa5d33713f5a4a52fdd0cc19d1a64a960a 到 b3bcd0074c02b81ec9da752cf35dd498c3a14338 仅说明和 ROOT 两行变化；edc7e53d… 为 2 hunks +2/−2，独立正反逐字重构相同。

run L91–114 的 invoke 记录 started=True 表示一次调用 attempt；实际子进程启动以落盘原 receipt.started 为准，缺 receipt 不能推成已启动或已闭合。receipt 从落盘原 JSON 重新读入 STATE，不重新引入先前 live disk.samples 列表的 aliasing。原 Owner 的 wait/ECHILD、双 EOF、进程组消失、subreaper 与 first_error/cleanup 条件不改。

每 stage 只创建新目录，没有 rollback/覆盖/重放。L378–403 的失败尾部尽力完成源/ABI/bootstrap/resolve 首末核，先发错误不被后续尾核替换。L404–421 写 RESULT、全 output inventory、MF、最终 summary；晚期写入/readback/close/stdout 错误必须 H 非 0。Root 不能只按中间 RESULT.passed=true 放行。更早的 AUTH/BOOT/模块导入或 fresh 目录拒绝可只留下 H 原错误输出，源码没有承诺所有早期失败一定生成 RESULT。

## 5. 预算解释与独立静态算术

最终 BUDGET a59a8083… / PLAN 65aa7685… 与实际源码及两个请求相接。resolve 为 H300/work240/final280、512 MiB、CPU100；deploy 为 H900/work780/final860、1 GiB、CPU100。各 Owner 局部最大时长之和大于共享 work deadline 是已声明的可能失败，不是保证在该时长内完成。MemoryMax 是请求上限，不是实测 RSS。

- resolve 20 个 acquisition，JSON 正文合计≤16 MiB，单件≤2 MiB；deploy 20 wheels≤96 MiB 加 English6 精确 23514300 B，总正文≤124177596 B。独立4离线 Owner，故总20/30。
- 11源107289 B；pre-import 每源 boot_read 的 cap 是32 MiB，最多24项，加 AUTH/freeze 各1 MiB，payload-size 结构上界807403520 B。4 MiB源总门发生在读取后，不能当事前总预约。若把 `read(cap+1)` 的请求量也计入，上述26次读的请求量上界为807403546 B；固定本包实际源字节远小于该通用拒绝路径边界。
- 原 byte_inputs 的8 GiB/200000 calls 约束其显式 read_file/read_block，1 GiB write 约束其显式 write_new/copy；不应称所有父/子内核 IO 都由这些字段计量。原 Owner 的 pipe/log 以及返回 stdout.read_bytes 有原 stream caps：resolve 最多22282240 B保留log/1310720 B返回stdout；deploy 最多44826624 B保留log/7077888 B返回stdout。ZIP 展开、这些流和 installer 内核 IO各有独立范围。pip/venv 未被假算入父 meter。
- 全 ZIP 展开≤1 GiB、成员≤20000，按每成员至多一个碎块及 EOF，保守展开 read 次数≤1024+2×20000=41024；此为源码结构上界，非新增调用计数结果。
- 新 ROOT 采样2 GiB、余增长加2 GiB free reserve；10秒全扫与≥1秒 nominal free callback 有实际间隔，非连续或全局独占保证。安装树≤1 GiB/20000文件，输出树≤128 MiB/256文件；这些是各自门而非磁盘事务或成功预言。

以上预算范围在本报告中明确，不要求修改冻结 core；将来实际峰值/调用/失败仍应按原输出保留。

## 6. 最终元数据核验

独立完成 25 个原输入/lock/图检查、31 个最终 map/freeze/AUTH/request/count 关联以及真实 ABI 全字节关联。两 AUTH、两个请求、13 固定物化路径、11 源 pins、resolve 后才能填的 deploy 前件与所有未来 null 均一致。最终 core 11 源与 9ef0b782… 原字相同。具体首末读取列表和各精确身份见独立 READS.json；静态检查见 STATIC_REVIEW.json。

本限定范围无需源码修订。下一实际动作仍由 Root 根据真实 resolve 完成结果与本机 bootstrap 源审阅决定；本报告不授予 deployment/numeric/scientific success，不更改旧失败、旧 ORT1.23.2、原冻结模型或原科学判据。
