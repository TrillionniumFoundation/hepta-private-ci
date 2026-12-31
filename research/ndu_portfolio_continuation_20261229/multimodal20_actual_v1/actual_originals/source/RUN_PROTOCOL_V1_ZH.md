# Multimodal20 pocket4 有限资格运输 V1

状态：SOURCE_ONLY；生成元数据不导入候选或参考。当前科学次数为 0。
运行必须另行绑定 ROOT 正授权；不能把源码门或 metadata BUILD 当作实际通过。

## 原科学和唯一身份

原完整 90 件包：0e139e2bc3790e5739584ac2994b5218571f27eb。
ROOT 源码接受：3e20803eed1be03c568350e92b6fb12ee5f27136。
原 SOURCE_FREEZE_V1.json 为 22,940 B，SHA256
826e640782055ca9549aa944c827376eda6afb44e7dc384516c9516c4529eb93。
86 个冻结 payload、原 90 个完整文件均逐字保留；原 freeze 没有 generation 字段。
唯一 request：ndu-multimodal20-pocket4-ca8ebade3ce1-v1。
唯一 H 科学 key：ndu-multimodal20-pocket4-actual-ca8ebade3ce1-v1。
跨所有路线最多 1 次科学；不自动重试，不因日志或转存失败重复科学。
source、actual、launch 三根均为新独立 pocket4 路径，以具体 RUN 为准。

## 固定调用和名单

原 CLI 仅有 --bundle 与 --output，没有 --freeze-sha256 参数。
20 候选 = 17 evaluate_at + 3 optimize；正常 10 返回、10 预定拒绝。
1 次 fixture 工厂，候选产物 84 件封存后才导入并调用 11 个独立参考点。
5 个参考根，18 个节点值诊断、35 个梯度坐标诊断、34 个解析关系。
解析关系不追加候选或参考根；固定 eta 不在候选内部优化。
模型、encoder、训练、自然校准、真实物理费用实际调用均为 0。
BUILD 只解析原 q_contract 的字面 CASE_IDS/ERRORS/POINT_COUNTS/TOP_FILES，
核原 OUTPUT_LIMITS、原入口 CLI，生成严格 126 normal / 127 allowed / 84 preseal。
每个候选的四件原件和各参考点的三件原件必须完整；不根据实际目录扩大白名单。
结果读回只验证原字段、原工作账本、封存、导入顺序和引用；不重算候选或参考。

## 解释器、时间和资源

沿既有 pocket4 /usr/bin/python3.14 的真实环境观察，具体 RUN 绑定完整
sys.version、18 个解释器/stdlib/shared library 文件的 SHA256 与大小。
BUILD 和实际开始/结束均按原件核验环境，不把旧观察当新主机资源可用性证明。
CPU affinity 固定 0；每进程硬 RLIMIT_AS = 512 MiB。
H 的 memory_max 请求独立记录；未证实 owned aggregate cgroup，
因此 aggregate_owned_cgroup_memory_verified=false、bytes=null。
科学硬 RLIMIT_FSIZE = 4 MiB；单 JSON writer 上限 2 MiB。
原 q_clock.Clock 独占科学 SIGALRM：240 秒 phase、270 秒绝对收尾。
外层不安装 Direct13 科学计时器；science_child 进入原入口前要求计时器为空。
supervisor 总树 270 秒；driver 持久超时 288 秒；capture 与 H 总共 300 秒。
flush、disarm 后仍检查持久超时；任何已有 primary 必须保留原 traceback。
父、子退出与 ECHILD 全部是正常成功门，不以超时任务失联代替树已停止。

## 容量和完整归档

科学全部原件含 partial/manifests：8 MiB、192 件、原 126/127 字面名单。
actual 含运输原件、科学 stdout/stderr、所有失败：24 MiB、224 件。
两个 host 流另各 4 MiB；static 原件 4 MiB；实际前可用空间至少 512 MiB。
归档 payload 上限 40 MiB、ZIP 上限 48 MiB、384 个成员；
完整 worker 原件加 ZIP 的后验累计门为 96 MiB。
24 + 4 + 8 = 36 MiB；40 MiB payload 留给 receipt/成员 manifest。
224 + 128 + 2 + 2 = 356，低于 384；原 static 会按实际 count 逐件封存。
40 + 48 = 88 MiB，96 MiB whole-worker 另留收据/目录外围的明示余量。
这些输出门是逐写/清点/后验保留门，不冒称活进程文件系统 aggregate quota。
capture 只在监督进程树完整退出后归档；每成员 bounded read、CRC、大小和 SHA
全部核对，封存后重新核 original inventory，完整 ZIP 与 receipt 在进程返回前 fsync。
任何 archive/receipt/退出失败永久留原件；不得把 partial ZIP 宣称完整。

## 远端持久与外部 Git 字节载体

当前本地执行器 offline。使用已授权 pocket4 受限路线，不重复已失败云准入。
用户云资源偏好不等于全部云永久不可用，也不接管别的 lease 或 UNKNOWN。
同一外部编排提交 H 一次，仅观察同一 job；权威终态和安全字段完整保留。
只在原归档 receipt 与固定路径/bytes/SHA/上限全部验证后采纳可信 archive。
按 native file_info 的同一 version 分块读 ZIP（每块不超过 65,536 B），
每块 base64、offset、bytes、chunk SHA 和 before/after full identity 保存不可变 Git；
每个 Git blob 全文字节读回。receipt 同样保存，再保存完整 carrier。
不能把版本化块的 native SHA 报成 JS 本地独立全 ZIP SHA 计算。
原 H 私有 nonce、SSH endpoint 与控制字段不进入公开 carrier。
Library 当前 unavailable，必须明确 TRANSFER_GAP / pending materialization。
远端路径不是本地文件；不得假称 Library 已上传或因转存 gap 重跑科学。

## 运输继承和检查边界

actions_io.py 与 completion_supervisor.py 沿已实际核验的 Unsmoothed32 原字节。
新差异是 request/path/schema、原 M20 CLI、名单/结果字段和独立容量预算。
保留父运输文本及精确差分；本次不执行任何父科学、不改旧实际或 UNKNOWN。
metadata BUILD 仅使用 stdlib AST/hash/JSON，最多一次；生成件保持原字节。
最终 AUTH 必须含 authorized、request_id、run_sha256、
maximum_scientific_executions_all_routes、aggregate_memory_scope 与
complete_source_packet_blob；AUTH 自身另行 create-only 并 exact readback。
