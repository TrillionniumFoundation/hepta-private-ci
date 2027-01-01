# Capture 根：本轮只读追踪的具体缺口

没有取得可背书的当前绝对capture根；没有猜路径、扫描账户、改profile、读凭据、上传或注册path artifact。小N资格独立使用原inline格式，不解除N64或140真实输入路径条件。

## 原已发行证据

研究commit de29efa5e6ae428413415101b961ac11abbebbf4 的 hia_q16_gate140_prepared_v1/metadata/ARTIFACT_PROFILE.json（blob e443ebd8a501d7d3840072221e9613010b0cc0b6）完整290 B只给inline字符65536、path字节8388608、administrator configured roots only、root_count1、root摘要a070fca02db275ed770a95fe2a9d86da89a5d0b0a77d0dd562c7bdedbbcf092e和symlink_capture=false。

原正常profile读取receipt blob b9bd757da0a8e499522d33c3185bf86db9b22253给issued artifact a-7f3dcd5c8a4445459669778bf1395a9b / SHA446331ac5e87a161a49a3df0330aabf3d38273b481c4637ebc15ff28635c1d1a / URI hia://artifacts/c28057fef18d43b9af3b5147ba143392，以及x230 job1a2cfb5ef0b-17916-3c7 succeeded/exit0。它没有根路径。原四artifact和后续复用均inline utf8，不存在可复用的source.path。本轮只是Git读取原件，未重发该HIA read。

仅在自己的indexed13原process_wait回执中查明确path/cwd/argv/config字段，没有绝对路径候选。没有查globalledger中别的任务参数。

## 本次接口

h_hia_describe(section=manifest,max_bytes=32768)只读调用一次，返回MCP -32603 request timed out；未取得新manifest/配置，未重试。该次错误不证明根不存在或未配置。本轮无新context/build/VM/native。

当前h_effective_config契约明确省略private paths、environment values及raw policy，没有假定它能披露根而额外调用。hia_read须使用server-issued ref，不能根据ID拼URI；h_binary_upload是传输能力，不提供捕获授权。

## 固定源码依据与覆盖

Hepta commit2c9b23acfc4d25293797acc22221b1cf0e3e443c：
- hepta/hia_agent_worker.py，blob f1162ca66439dfc8a5df5076e7925a92344352b2，26276 B / SHA4b9d389057fd3a8c5ef74832f9f18fcc854910aa9d7379e70c28032ea91c7be2。只读CLI及service构造段：--artifact-root为可重复管理员参数，传入HIAAgentService(...artifact_roots=args.artifact_root)。没有当前argv。此仓库worker SHA不同于indexed13安装记录66cafa...，仅作固定源码说明，不冒充当前部署闭包。
- hepta/hia_agent_store.py，blob b7810563a5fcdeb450832861e38d132fae89e984，24044 B / SHA3b009fff3c6dda6884ced18ad7fb090dd664d01d909ecb73e693749077c55d83。完整capture_path函数要求absolute、禁止遍历、在已配置roots中选子路径、再以no-follow目录fd逐层打开。它消费roots，不发现roots。
- 已发表service摘录说明trusted roots构造时resolve且只投影数量/摘要；这些代码不能给出部署实参。

目录tree仅定位文件，不称全文审计全仓；以上相关段、完整profile/原receipt和原来源报告已读。未用样例、TMPDIR、owned state root或摘要来推测路径。

## 最短未闭合步骤

需要正常授权来源提供当前worker真实--artifact-root，或相同安装/profile下本任务合法source.path及所需host/destination。目前没有可核安装配置绝对路径，不能无依据read_multiple_files。取得明确路径后才可冻结目标、create-only写入、核原SHA并按原profile捕获，不需改权限。

N64 body33312 B的hex已66624字符；小N24 workload55423字符是真实较小的独立资格，没有通过拆namespace、扩新载入格式或放宽profile绕过原限制。当前路径缺口是部署实参未取得，非已观察权限拒绝，也非科学失败。
