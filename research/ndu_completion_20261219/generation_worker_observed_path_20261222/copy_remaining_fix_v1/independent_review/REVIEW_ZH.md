# Worker-host 七个新 Python 模块独立窄审

## 结论

原 v1 存在一项确定的失败边界缺口 F1：copy_file 的剩余 384 MiB 预约没有传入真正读取的 read_file，因而两次 lstat 间的文件替换可先超出剩余复制额度，再因 SHA 拒绝。
未发现第二个正常路径确定阻断。GET 固定源/关闭链、真实 Cargo 三个 artifact 的选择、四个借用诊断和四个运行测试的名称/回执接合，在下列限定静态范围内一致。
这不是运行通过结论。Root 已告知原 dependency H 已开始；本审未查询该活动 H、未运行 GET/Cargo/rustc/fixtures，也不把原运行改写成带修复版本。

## 读取范围和身份

仓库 TrillionniumFoundation/hepta-private-ci；源根 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v1/source_v1。
主清单 12270 B / d4e45a567958632693f3d725004a1237f1459f639e8972546f5a138c679bbbf4，blob 126aaf32e763557c4df1ea236d47735ff3cebb6f。
本轮首末全文读取 20 件共 1274027 B，完整文本与 SHA 都相等；逐件记录在 READ_IDENTITIES.json。
七新 Python 共 66378 B，全部全文审查：worker_dependencies、byte_inputs、worker_inputs、worker_disk、worker_build、worker_checks、run_stage。
另读协议、请求、bindings、freeze、两文件原适配 patch、AUTH 模板、四 Rust borrow 文本及完整 dependency plan/lock graph。
plan/graph 做完整 JSON 字节身份与各 registry 记录的 checksum/官方 URL 接合；不把 1262 个包的清单当作这些包代码均已审查。
原 owned_command、四 cache/tool helper 和原 owner/wrapper 的实质语义沿用已完成审阅，本轮未重复全文审计它们；未重新读取真实旧 10453 树或全部缓存正文。

## F1：复制前预约与实际读取存在两次独立取值

worker_dependencies.py 原 SHA 4ba444677a5079315b9b70ce9a03d6a8a3691e30d918dc7938a3c5d5aeb24871，copy_file 为第71行起。
原函数先 source.lstat()，检查 st_size <= 64 MiB 且 <= 384 MiB−STATE.payload_bytes；然后打开新目标，调用 read_file(source, deadline, 64 MiB, dest=...)。
read_file 会重新 lstat，并仅相对于固定 64 MiB 检查 file_size_bound；它没有得到前一次剩余额度或 stamp。
具体反例：合成 remaining=4，首次源为4 B，read_file 自己 lstat 前替换成8 B且之后保持稳定。原 reader 的 opened/read/after stamp 都可通过，8 B 已写入，然后 complete_copy_source_pin 才拒绝。
因此整体工作仍失败、原 IO 实际计数仍在，且没有错误的成功 SHA；缺口是严格的失败路径累计复制帽，而不是正常字节正确性或 Rust 判断。
STATE.payload_bytes 仅在成功返回后增加，不能把它当作该失败件已实际复制字节的总账；实际 IO 和失败文件必须继续保留。
已按 Root 要求另制 create-only 最小候选：将 limit=min(64 MiB,remaining) 同时用于原前置检查和真正 read_file 参数，一 hunk 3增3删，不改 reader/GET/原帽。
附有旧版阳性反例、新版复制前拒绝、稳定正常复制三个固定用例；未执行。当前活动 v1 及其实际返回仍单独核收，不追认为已修复。

## 依赖获取与复制链

固定图 1262 包 = 170 workspace + 1087 registry + 5 Git；新缓存 2268 名称 = 原1283 + 837个人已列 archive + 148单次 GET。
本审完整解析后，1087个 registry checksum 与 plan 相同；全部148 URL都精确为该锁定 name/version 的 static.crates.io archive；无未知方法或不安全相对名称。
原1283条固定总字节159400052；837本地和148远端的实际大小待运行取得，不能由文件名推断已存在或已取全。
GET 使用默认 TLS 认证、禁用代理、固定 HTTPS URL，redirect 抛带 fp 的 HTTPError 后交 finally 关闭，拒绝非200、URL变化、内容编码及重复/超限 Content-Length。
每 URL 一次调用，无重试；每阻塞 timeout<=15s。主体按64KiB且按剩余缩短，额度耗尽至多1B EOF探针；实际返回先计数再拒绝，256MiB+148B总返回帽保留。
每成功 archive 必须完整EOF、实际原锁 SHA、flush/fsync、关闭和完整目标回读；关闭失败在无先前错时提升为失败，有先前错时单列保留。
本地源的原真实 reader 核普通文件、canonical path、单链接或特定允许项、完整 EOF 和 opened/read/after stamp；成功源末次再核完整 SHA+同次metadata。
全阶段失败即停，active/局部观察/GET record/实际 IO保留；收尾仍尝试源、已复制文件、旧 cache和磁盘。未完成复制不冒充 complete cache，build 要求真实依赖 H和RESULT/CACHE_MANIFEST，空AUTH不通行。
F1之外，正常顺序和成功结论门未见确定误接受。

## 新构建树、缓存及磁盘

actual_parent 只消费固定完整 v5 RESULT 与原 materialization 输出；prior passed/无首错/原源前后同及10453树均有门。
copy_parent 按固定两个 literal patch 改两文件、新增一测试模块；未改 Cargo/lock/BUILD。成功目标严格10454件110228477 B，全部新树和原树末次复核。
新 CARGO_HOME 与新 target 明确隔离；原 v5 cache 使用旧严格 checker；新2268源全SHA两遍。
只有预声明 Git pack 可以接受两个owned名称的 nlink2，别名完整字节再核；这些 primary不采用一般文件的同次metadata完全相等规则，以容纳Cargo增加硬链接，不能据此声称所有新cache inode/ctime都原封不动。
磁盘meter为原assets加整个新root按路径保守计费，2GiB不扩；只容许固定源LICENSE和固定nucleo许可证关系，后者实际目标字节只首次读取、随后metadata核同。
这是周期采样并明确非原子，不冒称OS实时硬磁盘配额。原目录/source门未被一般放宽。

## 编译和四加四的真实产物接线

唯一 Cargo 命令仍为实际 codex-hepta-infer-worker-host 的 generation_execution 测试，原profile/target/default features/lock/offline均明确。
select_artifacts 消费本次成功命令完整 JSON：精确manifest/src/kind/profile测试路径、唯一build-finished=true和唯一executable。
worker-host与hepta-ndu两个真实 rlib同样须来自本次 JSON的唯一lib条目、落在新target内且同一dependency目录；没有猜文件名或借用旧二进制。
这些路径完整pin后交本次rustc --extern，并于末次再核SHA。没有用旧hepta-ndu八例代替worker-host本轮资格。
C01真实退出0才继续；C02/C03/C04必须原owner实际退出1且原首错精确child_exit_nonzero，原receipt.passed=false保留。
原stdout/stderr完整byte/SHA须与receipt相同；wait返回、ECHILD、group absent、双EOF和无cleanup错误均必要。expected rejection只在上层另外记录。
三负例分别要求唯一E0502/E0515/E0594，并且primary span包含固定第6行；本审全文核四Rust小件，操作行与该门相接。无关编译失败、超时、导入/API错误不能变成借用通过。
运行测试要求完整四预定名字各出现一次，明确running4和4passed/0failed/0ignored/0measured汇总，零测试不能通过。
六个子命令的stdout未计reader部分按cap预约，原流正文回读仍计正常IO；不得把reservation当作实际返回长度。

## 预算、失败和结论范围

每阶段H600s/4GiB/CPU200；work540s、最终stdout后580s；compile450s、四rustc各10s、四路径命令30s，共六命令，同一绝对work deadline。
7核和freeze相接的37 payload共1488136 B，原bootstrap4MiB/64次门足够覆盖该固定闭包；12外部身份由后续source_identities核。
正常GET预扣至多256MiB+148B于8GiB读总帽；新reader/count、1GiB写、8MiBmetadata、256输出与2GiB磁盘门均显式，F1是上述复制边界例外。
各final check单独尝试，原first_error先保留；命令的原owner异常、validation error和原receipt分别保存。未运行phase/case不会填为通过。
RESULT、manifest和最后扫描失败产生非零及FINALIZATION_FAILED；程序passed字段自身不代替Root完整H/EOF/原件核收。
结果内IO与elapsed有明确保存时点，末尾写入/回读不能凭前置snapshot宣称已包括；build另在stdout给after_full_readback，dependency的末段仍由代码上界与真实H收尾约束。
本轮完成的是限定源码审阅与最小修复稿。尚未独立观察worker编译、四路径、四借用或新依赖执行结果；不认证物理MAC、decoder完成、神经推理、完整policy law或任意build script的OS隔离。

## 独立修订交付

七件修订/fixture包的 SOURCE_MANIFEST.json：2654 B / 6811bcc1c534d6875987ab9891af9b8b99db2208bb31ea52775ec9a97db26762，blob 738b682756964ce3da0ea737df3c1ed5ac40fc25；完整逐件 pins 均在该清单。
新 candidate 的完整 SHA 为 69acb30518528d2f2423e0a6a899bc7f5a33e720331e24f08510ab17cfd80a9b；原活动源未动，fixture 也未运行。
