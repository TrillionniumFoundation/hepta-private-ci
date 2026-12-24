# 原固定轮子的显式分段恢复（source only）
## 保留的真实失败
原 B 的 H 1a2a9e338b1-d253-20435 已 exit 1，complete/durable/terminal 与双 EOF 均真；失败为程序 archive_work_deadline，不改称成功。本包绑定原 RESULT 4519 B/0c1a7841…、MF260 B/1d63e870…及 Root 在终态后核得的 partial132710400 B/ac3ebd38…。原 HTTP 返回28901376 B、前三原 Range 完整、第四只返回3735552 B；原文件、原 key、原 H 和费用全部保留。
## 唯一固定对象和顺序
原 official Torch URL、196260719 B/f152f41d…及十二个原 Range SHA 均不变。阶段名只有 r03–r11、complete。Root 先仅派 r03，实读终态/完整 range SHA 和吞吐后才决定其余逐个请求；计划并发为1。后八段的 AUTH 必须实际绑定 r03 的 H0/RESULT/MF，汇总必须实际绑定全部九段。没有自动派发、重试、换 key 或全体下载回退。
r03 先完整 SHA 核原 partial，再读取 [128974848,132710400) 的3735552 B；仅请求 [132710400,137363455] 的4653056 B。新响应自身 SHA 实际记录，但没有伪造其预知 SHA。只有旧片段与新后缀组成的完整8388608 B核对原第3号 Range SHA 后，才标 full_original_range_SHA_verified。
r04–r11 分别请求原完整 Range，原每段 SHA 均重核。每个 H 使用自己的新目录、新 key、AUTH 和 RESULT/MF；失败/UNKNOWN 保留，不能向 complete 传作成功。
complete 从原 partial 重读并分别核原103809024 B prefix及前三个完整8MiB原段；第四旧片段不再次直接拼入。随后顺序拼九个新完整段，核完整原Torch SHA。NumPy/pip只从固定原本地输入复制；九个原先未尝试的依赖只按 Stage A LOCK 的官方 URL/完整 SHA 获取一次。原 ZIP 路径/类型/32768成员/2GiB展开规则保持。
## 有限预算
每个 range：H240s、工作210s、收尾230s，1GiB RAM、CPU100%，一个 GET、32MiB/8件输出。complete：H600/work540/final580，1GiB/CPU100%，九个 GET、512MiB/32件输出。原 B 的 H600 与实际失败没有被增加或重放；本次明确新增的最坏串行 H预算为2760s，工作预算2430s，收尾预算2650s。此总量须由 Root 逐阶段授权。
每阶段自有文件读取先预约：最多256次打开、4096次 read、1GiB请求字节；bootstrap另列3次、最多196611 B请求。HTTP使用原 identity/精确206 Content-Range（依赖200）及禁止 redirect；timeout改为至多15s且初始受剩余工作时间限制，实际返回字节先记账，再检查截止。超限必须非零并保存已发生费用。
新 Torch 网络63550319 B，依赖10199856 B，共73750175 B；加保留的原返回28901376 B为102651551 B，没有重复下载旧已返回部分。每个失败阶段最多一个实际返回的越界探针字节，成功EOF探针返回0。HTTP头/协议开销不冒称已纳入实体字节。
每段只有 artifact、RESULT、MF；汇总十二个 archive加RESULT/MF。最终检查完整已写集合、输出总量和程序截止；保存的 RESULT 不是独立终态证明，Root还必须读真实 H0/complete/durable/terminal/bothEOF。首错与 cleanup 分开，超时或失败不会被保存动作改成 passed。
汇总的4GiB安装峰值公式改为 2×ZIP展开总量 + 当前完整 recovery ROOT字节 +128MiB ≤4GiB，明确包括旧失败partial和九段文件；没有丢掉历史磁盘。实际当前树同时要求≤4GiB/65536项，仅读元数据，不打开控制侧件。未来 venv/lib64 的新身份不在本次未安装树中。
## 来源与调用边界
resume_common 派生自已发表 B 的固定源码；文件/HTTP/ZIP核心主要沿用，显式差异为每阶段时间/次数、r03后缀未预知SHA但整段强门、owned输出一次完整hash、分段终态。resume_admission 核原失败、Stage A固定lock、真实前段H；入口只执行固定模式，无任意 URL/path。
普通源码按完整 manifest逐字首末读回；不把工具控制侧件当源码，也不读取或删除它们。零安装、零模型/AD/LP/SMT/Native，本包不为 C、导入资格或物理端点放行。C 后继须绑定实际 complete 的新H/RESULT/MF；原失败 B 永远不能满足 C 成功门。
## 当前状态
本包只是可审源码和精确请求。所有新增 H/下载/安装的 actual 字段仍为 null；Root 是唯一 dispatcher 和 Git publisher。保持原13件/19件字值源及所有已完成科学结果不变。
