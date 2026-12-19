# 固定 EPIC 缺块的一 MiB 共享恢复核心 v1

## 准备身份与范围

本稿是静态候选；未执行候选、AST、媒体下载或模型。源 fc27b10df397aba2643c424a0d1f2f08b0f0a535，37767 B，518 行，SHA256 96dcdefa0db25a603e89bc5d9095bc35805fd26e29e9dfad82ab7d89cd1b47f3。
同一源码只接受四个内置配置，每次正常 H 请求只做其中一个，新输出目录通过独占 mkdir 创建。
原 306 extent 计划、16 原视频、发布者 validators、完整视频 MD5/全 SHA 目标全部保留；本步骤只生成可供后来完整组装的 canonical extent。
ROOT 独占正常 source 放置和 process_start；本包的 PROCESS 是待审请求，不是启动事实。
所有旧失败、unknown、未来 fence 和不可确定成本保持原件，不改旧目录，不重放旧请求。

## 精确工作量

| repair_id | 原 phase | 完整重取 canonical | 新 GET 数 | 新 body B | 新 payload 存储 B | 新输出目录 |
|---|---:|---|---:|---:|---:|---|
| epic11_03 | 11 | e150,e151,e155,e160,e164 | 40 | 41943040 | 83886080 | recovery_epic11_mib_03 |
| epic14_01 | 14 | e200,e201 | 14 | 14558986 | 29117972 | recovery_epic14_mib_01 |
| epic15_02 | 15 | e224 | 8 | 8388608 | 16777216 | recovery_epic15_mib_02 |
| epic17_01 | 17 | e248,e252,e260 | 24 | 25165824 | 50331648 | recovery_epic17_mib_01 |

每个新 part 至多 1048576 B，从该 canonical 原 first 到 last 严格连续、无重叠无遗漏；尾段可以更短。
四配置合计最多 86 个新 GET / 90056458 B body / 180112916 B新 payload 存储；不是同一请求一次做全部。
R11 原已准备20×2MiB _02没有执行，本版明确变为40×1MiB和不同输出；不将旧11550B绑定中的20段篡改为40段。
R14 原2个欠块包含一块6170378B；故14段不是16段。R17只重取3个失败canonical，不重复其他13完整块。
旧成功 part、失败 partial 一律不读、不复制、不续传。新 part 与新 canonical 同时保留，存储计2×body。
上述新预算不掩盖已发生旧传输成本；五份原父回执报告的整次 written body 合计504084170B，包含各父阶段已成功部分。
旧两个11 unknown和14 unknown的成本保持null，不能视为0；不声称已统计全项目成本。

## 四类父来源

R11仅读完整失败 phase_11_successor_01 回执38843B/SHA d6d91f68c06937a68d6de0a350323e787df26477b86a53a734a3a17ab3089593、原 failed2 H状态、原source及5个 records。
其 legacy rows 是 transfers；原失败写入7340032,7340032,2097152,6291456,4194304B，不把它们要求为0或伪作fragmented记录。
R11还绑定旧 recovery11 job 1a28b3267c8-774e-66af的8份完整原文：start、同key reconciliation、retirement、两scope service、old output、jobdir、原process、原binding。
逐份bytes/SHA/Git核；旧process stdin必须逐字等旧binding，原资源/argv、原job/digest、reused无relaunch、future fence与两scope有限观测再核。
同一旧binding保原20×2MiB计划及failedreceipt身份；不要求等本次新40段plan。
新执行前后只观察该旧 recovery_epic11_01 是否出现；保存historical unknown、cost null、current_process_quiescence_verified=false，不证明全机静止。
R11旧phase11的另一层unknown/fence也通过完整父receipt和legacy_unknown字段保留。
R14绑定完整209300B failed2 receipt及9个相关原record；精确仅e200_p2 TimeoutError和e201_p2 BODY_INCOMPLETE失败，旧phase14unknown/fence不丢。
R15同时绑定原phase15完整204693B failed2与新2MiB恢复16099B failed2，两者唯一失败均e224_p1；分别写0和1048576B，不合并成一次历史。
R17绑定完整203619B failed2及15个相关原record；精确失败e248_p0/e248_p2/e252_p1/e260_p1，前/后分别保持TimeoutError或BODY_INCOMPLETE。
所有普通父原件均逐原完整receipt/evidence/record身份交叉核，前后重读相同；只读metadata不打开旧payload。
对fragmented父，失败canonical必须written=0、ordered_parts空、无retained_path，全部关联旧part无论成功与否均读取原record。
真实正常H状态来源真实性由ROOT准入；脚本里的字节匹配不自行制造H认证。任何父多出失败、原字变化或证据不匹配在GET前拒绝。

## 网络与完整性

沿已审c34 frozen producer + prefix helper的正常urllib路由，不清代理、不改TLS、不读凭据；仅固定data.bris.ac.uk匿名HTTPS URL。
每part恰一次条件GET；无HEAD、retry、Range fallback、替换镜像、完整200降级或自动下一任务。
206、Content-Length、Content-Range含总长、strong ETag、Last-Modified、identity编码及无Transfer-Encoding逐项精确核。
每part流写新exclusive partial；成功写入才更新hash/byte账；fsync后rename立即更新retained_path，再chmod及独立完整磁盘hash/stat。
网络失败保留已写prefix及原错误；流式hash不是失败partial的独立完整磁盘身份，partial_identity_verified仍false。
全部新parts成功才顺序拼canonical，新文件再次fsync、完整SHA/stat核并记录逐part来源；不宣称存在publisher extent hash。
完整视频MD5/全SHA及16样本统一assembly另行验收，当前all_epic16_verified/encoder_accepted/model_loaded仍false。

## 资源与发布

每次正常H900秒、MemoryMax1073741824、CPU100%、nice5；源码840秒共享checkpoint、每socket≤20秒、最多2网络线程。
4case上界40GET/40MiB是R11已授权范围；每个cfg仍钉自己的精确次数/body，不能任意传入任务或上调。
源码≤65536、stdin≤65536；最大R11 stdin57094B，PROCESS JSON68590B含escaped副本，后者不是child stdin长度。
元数据目录仍沿N.save总1MiB门、单件及最终receipt≤262144；不因为请求数翻倍静默扩cap。
预期完整产物件数含最终receipt：11=69、14=36、15=33、17=53；按每件实际大小计账，异常若超过原门必须失败保前缀。
源码518行因唯一legacy/unknown分支较旧409行增加；不是增加科学计算或另造执行框架。
完整FSIZE/原cgroup/磁盘/计划资源检查不变；一MiB分段不绕过后来完整原视频/完整权重文件的限制。
840只是checkpoint门，阻塞调用和最终出版由实际900外层裁决；脚本不声称自己证明外层终态或所有组清空。
最终receipt完整失败/成功均写stdout；目录出版失败保错误并exit1，不能以旧部分产物冒充complete。
新H终态、全receipt及各part/canonical原件须正常收回验证，最后ROOT才能将新typed来源交给统一assembler/P。
现有595653 assembler和4d09 P不自动接受本新schema；其适配与唯一新closure另审，不用准备包假填actual。
