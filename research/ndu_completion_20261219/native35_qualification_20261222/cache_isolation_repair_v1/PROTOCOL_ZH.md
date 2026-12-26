# 固定四对 cache 隔离修复：源码合同

状态：源码已冻结；作者没有派发 H、读写宿主、执行 Python/AST/import 或改 Git ref。
Root 审核并发布后唯一执行。实际修复结果仍为 null。

## 1. 来源与写入范围

完整 inventory 为 H 1a2b0262154-d253-2b439 原 stdout2346863 B，
SHA256 1193568f2eabbc5c8e7b07b602981bce25d72d6e0ef6b9d9ede527f0f31a2b0b。
Root 在 d9d3a5d2916af97e8dfa84b175738b2fb8b5dde2 发表全原件、REPAIR_SCOPE、ROOT_REVIEW。
作者本轮只读两份小投影及原 inventory 源，没有重复运输2.3MB原件；repair H 会按整文件pin完整读取。
准入另读固定 v16 RESULT、CLI6 v6失败RESULT、CACHE_LINK_PAIRS、worker_inputs和byte_inputs全文，只核字节，不执行旧Python。

原 v16两次2268文件pin、10 alias及inventory2278行逐一连接；原5来源前后闭合。
inventory exit0只表示完整观察，其原link guard仍false。REPAIR_SCOPE本身不授权修复。
本次实际写入授权由单独approved AUTH表示；两份历史JSON原字保留。

仅修 scope 中 crossterm.pack、rules_rust.idx、rules_rust.pack、tungstenite.pack四对。
大小依次30241817、1961184、41746216、2299699 B，总计76248916 B；路径与SHA在PLAN/原scope。
固定8个名字不能扩张；普通文件、其余6对、未知hardlink名字、原sources/archives/失败记录不作写目标。
历史nlink17/17/17/45与早先14是不同观察，都不倒填为CLI6失败瞬间。机制仍未知。

## 2. Fresh epoch 与分支

每对先经canonical nofollow目录fd到达，两个名字须同完整九字段stamp/同regular inode、
uid/gid1000、0600、原大小、空xattrs；然后以只读O_NOATIME fd全文核原SHA与EOF。
O_NOATIME仅用于已证属于本uid1000的旧payload；root-owned解释器与普通来源用普通只读。

历史stamp仅诊断，不要求跨H的inode/ctime/nlink永远不变。
当前nlink=2：记already_valid，全文验证后跳过该对，没有新副本或cache mutation。
当前nlink>2且其它门全部通过：记repair_required，仅隔离这对。
名字缺失、不同inode、错误类型/owner/mode、非空xattrs、错误SHA、nlink<2或本次epoch变化均拒绝；
不能因此改范围、放宽link门或借别的文件补齐。

四个旧payload inode互异；新inode互异且不与任何旧inode相同。
old_current跟踪本H最近一次合法操作后的完整stamp，允许本身rename/unlink的ctime变化及确切nlink减少；
不把初始nlink/ctime错误地要求为全程不变。

## 3. 全部副本完成后才发布

新source/output/temp都在既有Native35根下的cache_isolation_repair_v1。
Root只创建source_v1、其五个文件和单独AUTH；run_v1/temp_v1必须absent。
这使未来CLI7已声明的23根完整覆盖新文件和失败残留，不添账外根。

正常四对流程：

1. private0700 temp中创建每个new_primary，逐块复制并累计每次真实read/write。
2. 仅给新fd设置原mtime/初次atime，fsync payload；建立同inode的new_alias。
3. 完整读回每个新payload，核SHA、两staging名字和恰2links。四对全部完成才进入cache发布。
4. 发布前重新完整核四份旧bytes、canonical名字及当前stamp；新stage也须保持前次完整stamp。
5. 固定primary→alias顺序：旧名rename到固定old_role；核旧fd/stamp；
   以os.link向空原目标发布对应new_role，EEXIST拒绝；删除本次new_role staging链接。
   中间新inode临时3links，完成该角色后回到2；完成一对后原两目标共享新inode且恰2links。
6. 全部8名发布后，完整核所有安装的新payload，才删除8个明确旧backup名字。
7. 仅rmdir空temp；再次完整核新payload、canonical名字、旧fd原内容和旧nlink的确切变化。
   每修对旧fd恰少2links；跳过对少0。原payload、mode、owner、mtime不写。
8. 所有来源再次全文SHA及同H stamp相同；最后观察旧fd/目标/stage并关闭fd，写完整报告。

这不是两名字原子事务。每个rename/link/unlink及涉及目录fsync单独记录。
新payload发布前fsync；每条journal intent和done分别写入并fsync。
证据仅是实际执行的这些同步操作，不宣称跨多目录具原子崩溃恢复事务语义。

## 4. 并发与共享inode边界

AUTH只确认Root是已知任务唯一dispatcher，并列有限已知cache使用者的实际closed H。
必含CLI6 v6失败H与完整inventory H；可以加入其它相关已知H。不相关只读科学H不因此被宣称阻塞。
external_writer_exclusion始终null，脚本不制造所有外部writer不存在的证明。

held nofollow fd、full pin、逐步stamp、canonical parent和EEXIST可发现多类干扰。
lstat后rename/unlink不是原子inode条件CAS。若并发者在检查和调用之间换名，事后检查只能发现部分情况，
不能证明未移动过不同目标；private staging也不等于排除了同uid/更高权限writer。
检查失败后不继续cache发布或删除，不自动回滚，保存实际已完成前缀。

解除8个已知旧名自然改变共享旧inode的nlink/ctime，未知其它hardlink也观察到该变化。
AUTH明确承认这一效果；未知名字从不寻访或写入，旧fd从不用于写payload/权限/owner/mtime。
“未知名字不访问”不等同于“共享inode元数据完全无影响”。

## 5. 费用、空间和时间

BUDGET.json是静态可复算计数/上界，不是本次实际结果。
C=76248916；四对全修有7个C全文payload读取阶段。13份固定来源前后全文核。
AUTH≤16KiB、freeze≤64KiB、三个报告最大读回计入后，正常requested read≤567691339 B、read calls≤632。
正常open/close各600、metadata读取957、另4次仅新fd的utime、namespace46、fsync160。
正常journal100条、文件write calls≤176，无short write时requested filewrite≤80508756 B。
因此旧r2的512-read/128-fsync帽不足；本版明确1024 read、256fsync及640MiB总read帽。

每次pread/write在调用前预约，short/failed call及部分返回均累计。
work read448MiB/总640MiB，work write96MiB/总128MiB；收尾有限额度不记免费。
工作90秒、收尾110秒、H120秒；在有界操作前查monotonic，不声称内核阻塞调用硬实时。
CAPS.rss_bytes=268435456表示向原H请求的MemoryMax上限，不是已测RSS；CPU请求100。
没有子进程/Cargo/模型/Owner/runtime安装。

新增物理payload最多C；按名字计额外峰值≤2C+maxB=194244048 B。
原名字移动到backup不增加旧hardlink；new发布至staging unlink之间短暂多一个新link。
复制前观察free≥本次需复制字节+16MiB；这是当前空间门，不是文件系统预留或外部占用排除。
未来retained root必须按真实新状态建新epoch，不能改写旧失败baseline。

## 6. 首错、部分完成和最终文件

每个namespace/new-utime操作先保存intent；syscall返回、目录同步、旧/新fd变化分别记录。
每个write/fsync/namespace调用在内存trace预登记，再写实际return或异常。
每个fd最多一次close尝试；close异常仍失败，不自动重试。

失败可留下partial copy、完整staged pair、部分目标替换、旧backup或已修好的目标加收尾失败。
都须保留，不能统一写成成功或回滚。temp只用rmdir删除空目录，不递归删未知残留。

RESULT保存报告前账/trace；terminal stdout保存报告生成后的账、trace、state、首错和输出pins。
journal written/fsynced分开，半写尾记录不冒完整记录。
严重IO/超帽可使报告文件未完成；若terminal也超过512KiB，则明确complete_prefix=false、exit1。
即使RESULT先写passed=true，后续manifest/readback/close/stdout/H闭合失败仍不是已接受成功。

Root验收必须同时核完整RESULT/JOURNAL/MANIFEST、terminal exit0无错误、原H完整终态和双EOF。
不更换幂等key重放、不清空run/temp、不因已改一半就自动重试。

## 7. CLI7与旧证据

本阶段成功只确认8个固定名字当前内容/pair gate与本阶段来源闭合。
没有再扫描其余2270名字；complete_2278_live_guard保持null。
CLI7须重新运行原2268+10完整guard、原tree/compiler及23根严格disk first/last。
Root填其已有cache_recovery实际RESULT pin/H/publication槽后才能批准；本脚本不批准CLI7。
CLI6 v6的single_new_cache_file、0Owner/0Cargo/0测试、原短目录都保留，不重标失败。

## 8. 复用范围和源码定位

父r2 isolate_cache.py为a277a941a766cb851db3efc025aaf03d9120388c，499行。
保留nofollow fd、普通源非O_NOATIME、只读旧payload、bounded pread/write、fsync journal及首错模式。
改为4独立payload/1cache根，新增完整inventory准入、fresh skip、先stage所有pair与syscall trace。
766行单入口不增加Owner或通用loader；父差分2 hunks +691/−424已正反逐字重构。
旧r2实际成功不代替本次实际验证。

inventory_admission/admission接来源；prepare_groups建立fresh epoch；
isolate完成staging与8名发布；final_verify/source_after/partial_observation接闭合；
main分离工作、收尾、文件报告与terminal。全部运行结果待Root。


## 9. 封存前首错次序修订

已审而未批准/物化/执行的755行前身e19f4e67保留。最终仅在directory、relparent、file_read、canonical_parent及output_json清理前登记正在传播的主错误，避免随后close失败抢成first_error。
ERROR_ORDER_FIX.patch相对该前身5 hunks +13/−2，正反逐字同；正常算法/范围/IO调用数/帽不变。源码增加369 B，因此双来源读上界增加738 B；新的source freeze、AUTH模板和材料map全部更新。
