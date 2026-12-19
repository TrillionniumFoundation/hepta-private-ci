# 单个持久 extent 网络阶段：源码契约

候选transfer_phase.py：c34e5632a15202da95986d1bd7819b5e8caa1271；SHA256 ab33cbccf1e908490afb08ef9d9ecf2b65c9ab50a39bf13a777bfbbaf8768bec。
只执行固定计划8e79b282d38ca272c06632b23b1fc5e020213cd4中的一个显式phase，不续阶段。
本次prepare没有运行候选、网络、H mutation、AST、模型或训练。

## 输入与定义依赖

参数为source SHA、plan SHA、canonical phase整数1..20、实际成功prefix receipt SHA；stdin是210097B原plan。
只读verify_01/receipt.json并核成功字段、10项完整观测、source/plan身份及精确hash；不接受调用者自报prefix成功。
ROOT在dispatch前必须收齐验证任务的正常H成功终态和原日志并与receipt相同；本源不伪称独立认证H控制平面。
helper来自verify_01/source.original.py，固定flat verifier fab5d10da45bc458e50031f3ff1cdae2b91c3bee，
14150B/SHA07ccb597c01a489e4e72a5563d0d46d37e6b302e620231c326bdcf3ce11031df。
先核同一raw/hash/stat，再compile/exec该raw，__name__不会触发其main。
明确设置helper START/DEADLINE为本phase；TASK为本任务，OUT=None、R空字典、CREATED=false、USED=0。
只导出check_plan/read_small/resource_state/fingerprint/identity五个函数，不导出其save/main/verify_prefix。
本phase OUT/R/元数据账本独立，不向旧verify_01写入。

## 网络范围

每phase≤16个extent、≤128MiB、两个worker，内部共享840秒checkpoint，正常H900秒/1GiB/CPU100/nice5。
先独占新phase_XX目录再HTTP；已存在即拒绝，不覆盖、删除、自动换key或自动重放。
全部306逻辑extent及20phase维持原计划，本请求只选一个，未选对象不发请求。
HF大文件按计划逐对象HEAD，最终200/全长/identity/无Transfer-Encoding/单强ETag。
权重须等冻结ETag；tokenizer HEAD只验证当次HTTP表示，最终仍须完整LFS，assembler核跨phase同对象ETag一致。
HEAD的实际final URL及signed query只在内存；日志仅scheme/host/path/query-present，错误不转储URL。
HF沿默认正常TLS/proxy及有限官方域redirect，每逻辑请求最多4跳；不改路由、凭据、限额，不重试。
EPIC禁止redirect，仅原URL/ETag/Last-Modified，正常匿名同源GET。
partial range必须206/精确Content-Range/总长/Content-Length/If-Match/identity；不200回退。
13个预列小完整model对象≤8MiB，明确200全GET并核原Git/LFS。这是独立的预列请求种类，不是range失败回退。

## 独立完成与失败保全

只在成功os.write后累计written prefix；另记response_read_bytes，避免把读到但未写的buffer计成已存。
完整extent先fsync/size，rename后立即更新retained_path，再chmod0444，再独立完整读盘SHA/stat。
每段SHA是本次观察身份，不是假造的publisher段签名；完整文件认证仍由独立assembler完成。
每extent即写独立records/eNNN.json；receipt绑定该原记录的bytes/SHA/Git身份。
单项HTTP或文件失败不清其他extent，也不取消其他正常的已选任务；所有任务仍受共同deadline。
不retry、不增加或重排新任务；未开始/不完整/失败仍在本批分母，complete要求整批全通过。
失败partial、rename后出错的实际final路径均保留；未完整读盘时partial_identity_verified=false。
保留错误类型、已写prefix hash、关闭及记录发布错误；不把未成功发布的记录声称已保存。
source/helper完整raw/plan/prefix receipt/selected phase、HEAD、每extent原记录均保存。
元数据每文件≤256KiB、累计写前预留≤1MiB；evidence仅列实际成功发布的小原件，失败.preparing仍保留。
最终receipt同样≤256KiB；边界或硬取消可能没有最终JSON，不能猜成功，实际H终态仍需接收。
840秒是检查点门，不保证瞬间打断DNS/IO/fsync/join；真实900秒外层由ROOT独立验证。

## 最终完整性

当前FSIZE仍须容完整1,488,915,288 B单文件；源不setrlimit，8MiB不是文件限额规避。
prefix receipt仅是快照，不是长期immutable lease；本源只读记录，assembler会重新读所有前缀和extent。
失败phase可能留下有效完整块。必须以后显式清单和重新身份核验才能使用，不能把失败phase改成功。
source/helper/prefix receipt原字再核，记录实际CPU/maxrss/elapsed、完整块IDs、已写字节。
本阶段不加载模型/codec/RNG，不重跑科学，不自动下一阶段。
full_model_verified/all_epic16_verified/encoder_accepted始终false。
