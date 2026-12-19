# 完整固定输入 assembly V2：显式保留 e052 失败和恢复来源

## 精确状态

源 assemble_inputs_v2.py 为 Git 6f37bcaa341c9bfe331e215e1336d821410cb1b3，564行/34666 B。
SHA256 f155d061a70a993ce2f3d045bb626ff611276671fe5659e3d101647d4e616e89。
本次仅静态源、原字身份和文本差分；无候选执行、AST/import、H mutation、模型、下载或 ref。
旧 eed59d88184aaf964c2e9c90714beab55df303d8 与其 peer 538617b7d4261ca9e1e391434e23e81c68994359 保留；旧 all-complete 门未改、未执行。
V2 是独立新源、新 schema、新输出目录；旧静审不覆盖新恢复映射，须追加本增量独审。
目前 phase6–9 和恢复实际成功原件未齐，PROCESS_TEMPLATE 不可派发；ROOT 仍唯一正常 H 启动者。
原 phase6 只读运输失败不能推断其业务终态；恢复源 placement 未确认，恢复 process 尚未启动。

## 不变的完整目标

原计划 8e79b282d38ca272c06632b23b1fc5e020213cd4 /210097 B/SHA652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92 不变。
31对象、10旧前缀、306 canonical extent、20 phase 不变；仍需全15模型资产1525810627 B和全16原视频1956384776 B。
模型固定 google/embeddinggemma-2 revision f9972ac22e696a105c482202646979e33e4b5a1e。
权重仍是完整1488915288 B单文件，最终LFS SHA197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79。
prefix 仍为真实 job1a28a8c49fc-774e-6225、receipt8ead1febf31be081c6c8c70e9135db23124bb455/10194 B/SHA985d09aa489dcc983d0dffb9381b0a10300efd736878f00bd3e78fe91d0d6fe9。
helper fab5d10da45bc458e50031f3ff1cdae2b91c3bee 与 producer c34e5632a15202da95986d1bd7819b5e8caa1271 保持实际原字。
同一 verified raw 非main定义与本阶段 START/DEADLINE/OUT 重绑不变；只复用五个只读 helper 函数。

## 明确的唯一缺块映射

原 phase4 job1a28aa50ba7-774e-6349 的正常原 H status 为4cc2d15961151aea4ff1517a108fbb1873466d6b，failed/2且完整 durable。
原 receipt422616efeeeaadcdf25929e670e2baa51a190b0d 为40425 B/SHA3669d01d4da5388c1c2bd4defbbaa6ea336a3652e8d151f60e88df9deab8b00c。
该原件明确15块完整，唯一e052失败；写入7340032 B、partial_identity_verified=false，不等于可复用7MiB。
V2逐字身份绑定该确切失败status/receipt及独立record；任何另一失败、其他缺块或变更的旧回执均拒绝。
旧 e052.partial 从不打开、修改、删除、拼接或计入coverage；15个其他完整块仍走原独立全盘校验。
独立恢复由1bf7fc3aad9ee72195bfeea95262d04b06e2fed4产生，SHA d609a9a90348012d403f1e64dc832f6085949845c7f98ccb2bb29102a4c5be70。
它只能在 TASK/recovery_e052_01 重新取得901666127..910054734的完整8388608 B；实际恢复终态必须 succeeded/0且complete/durable。
V2精确核恢复source/producer/helper/plan/prefix、原failed status/receipt/record、binding、HEAD、selected extent及新record。
恢复自报旧partial未读/未复用、旧文件未改、单块完整、额外8388608 B及written一致；这些字段同时受已核完整source、ROOT认证终态和实际全盘读取约束。
调用原未改check_http对新块核206/Range/总长/identity/强ETag，并与其他模型阶段同对象ETag一致。
新块实际路径/size/SHA/stat与真实恢复record绑定，随后仍由stream_input完整独立重读，不能仅看complete=true。
最终对象 ordered_provenance 中该块kind=recovered_extent，replacement保旧失败与新成功的各自receipt/status/record身份。
producer_phases仍原样载入phase4失败；extent_replacements另载恢复链，original_phase_failures_preserved=true。
仅 canonical e052 被来源替代；canonical coverage不增减，额外8MiB网络尝试单独计费，旧7MiB未验收量不计入完整覆盖。

## 绑定与正常派发

stdin schema为hepta.fixed-inputs.assembly-binding.v2，严格五字段schema/collection/prefix_status_original/phases/recovery。
model必须完整phase1..9，recovery是job_id/receipt三重身份/terminal_status_original的精确三字段对象。
epic16必须完整phase10..20且recovery=null；本版本不允许视频缺块，也不将模型恢复套到视频。
每个phase必须提供真实独立完整原receipt bytes/SHA/Git及正常H原text；恢复job不得等于任何原phase job。
这些原H文本由ROOT在派发前独立认证；本地JSON解析不是H数字签名验证，程序不调用或代替控制面。
示例模板目前只绑定phase1..5实际原件（包括failed phase4）；phase6只给已知job ID，缺终态/receipt，7..9和恢复保显式占位。
真实全部原件到齐后ROOT生成完整stdin、核UTF8≤65536、填其SHA、冻结一个独立新key；不得执行当前模板。
源实际位置TASK/assemble_inputs_v2.py；新输出为assembly_model_02/model或assembly_epic16_02/media，独占创建、已有即拒绝。
同解释器/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python，Linux3.12.3，-I -S -B -u。
argv仍只有source SHA和完整stdin SHA；新增source本体34666 B，因此本体read_small上界65536，未改变输入/输出/内存/时间限额。

## 原完整性与资源门继续成立

原prefix、每个complete extent及所有metadata均按真实路径和原字身份读取，禁止symlink/非普通文件/多硬链；fd/path stat前后核等。
有序来源严格从0到完整末字节无重叠无缺口；旧重复range partial始终排除。
新全文件按实际os.write计数，fsync→rename即记真实final→chmod444，再独立重读全文件SHA/MD5/Git/stat。
模型12 Git+3 LFS全身份，EPIC全16 publisher MD5+实际全SHA，任何一个不通过即整个collection不接受。
最终全部原metadata和helper再读核等；这是可观察的稳定快照，不宣称长期不可变lease。
900秒外层、840检查点、1GiB实际cgroup、CPU100/nice5、完整单文件FSIZE准入均与V1相同；无网络、模型import、codec、RNG或子进程。
840不是内核阻塞IO硬墙，必须收实际H权威终态；磁盘余量仍为计划后续存储5887147860 B加1GiB观察，非容量预留。
每项metadata≤256KiB、所有新metadata含receipt≤1MiB、最终receipt≤256KiB，不足就保留失败，不删原件或截断当通过。
计划完整读取并末尾复核，但新目录仅保存计划精确引用；原210097 B原件已在prefix完整接收包中。
恢复原receipt/status另存原字，旧phase4原receipt/status也保留；每对象完整来源写objects记录，最终receipt只引用完整记录。
失败保留实际partial/final路径与已写字节；只有最终全盘hash通过才有verified字段。硬取消可能没有完整最终JSON。
schema hepta.fixed-inputs.assembly.v2；complete只在全15/全16实际文件和元数据/资源门均通过时置true。
full_model_verified只指完整固定资产；all_epic16_verified只指完整原视频；model_loaded/encoder_accepted/science_executed均false。
first12 addcc源不改；自然bank P需另审新schema/16对象来源适配，绝不伪造旧single-GET成功receipt。
