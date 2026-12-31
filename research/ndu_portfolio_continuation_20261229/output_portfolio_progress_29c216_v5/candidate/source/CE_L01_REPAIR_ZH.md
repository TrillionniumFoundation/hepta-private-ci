# CE-L01：输出写前隔离的最小来源后继

## 原问题及保留身份

父包 SOURCE_MANIFEST 的 SHA-256 为 `43ac97d94946ce4e23641598f93428764ceb4c4760e7c714317c06a3939e93ab`，完整 source ZIP 为 101,099 B / `8bbb64d0a1a6385b2fa06aade9e442bd10e0020fd7827d85917b086853006cd6`。父包保持原字、SOURCE_ONLY/HOLD；没有该包的数学或保存消费者实际。

独立同行指出的具体路径是：在合法 input binding/root review 下，把 out 填为 `<q4_root>/fresh_child`。旧 Runtime 构造先创建 out 并写 LOCAL_BEFORE/INPUT_BINDING 等原件，然后 RUN body 才构造 Originals，后者才检查父目录与 out 的双向不相交。即使最终退出失败，已经在父命名空间增加了内容。问题是拒绝前写入，不能靠最后非零退出抵消。

## 新状态与控制流

新 source schema 为 `ndu.q4.candidate-source.v1r1`，operation key 为 `ndu-q4-candidate-enclosure-improvement-local-29c21622-v1r1`。新包不接受“与旧 MF 兼容”的任意来源；root review 与运行 argv 必须固定本包的新 MF。

Runtime 进入构造即保存 dispatch 的唯一 Clock，并置 `write_admitted=false`。首个文件系统写入之前顺序完成以下只读工作：

1. source/out 为 canonical 绝对路径、不同且互不为祖先；out 不由本模块预先创建。
2. input binding 完整读至 EOF，拒绝重复 JSON 键、浮点和未知字段；只允许 schema、q4_root、oracle_root 三字段。
3. 两父根的原字符串等于 canonical 绝对路径，当前为目录，非符号链接；彼此不相等、互不为祖先，且各自与 source/out 双向不相交。
4. root review 完整原字满足外部 SHA，并逐字段接本 source MF、固定数学 input SHA、binding 完整 bytes/SHA 和两个固定 parent admission pins；approved 必须严格为 true。
5. source_snapshot 完整验证本 MF、平面文件名集合、每一 source 原字 pin/稳定 token，并要求 MF actual=null、author_approved=false。
6. capture_self 与 verify_capture 读取、核对本机身份及已经设置的资源；此阶段不创建任何任务输出。

只有全部完成才初始化不可退款输出账本，执行 create-only `os.mkdir(out)`，随后发布 `write_admitted=true`，再保存初始化原件。`emit` 与 `fail` 均要求该标志严格为 true。dispatch 也只有在该标志和全部必要账本字段已存在时才调用 Runtime.fail；否则只以原 Clock.begin_close 安装原截止，再向外部 stderr 输出错误并返回非零。

Originals 构造仍重复执行同一个 `validate_parent_paths`；它位于已准入的新 out 中，之后才建立 originals 子目录。来源实际的完整 admission、两角色 manifest/receipt/process/result、全部 82 份原件与关闭期复读都仍保留。

## 顺序证明与失败边界

沿 Runtime.__init__ 的顺序控制流，首个 `os.mkdir` 严格位于上述六组门之后；这些门及其调用的 read_file/source_snapshot/capture_self 路径只使用读取、stat、readlink、散列和内存对象。若任一门抛出异常，控制流没有到达 mkdir，write_admitted 仍为 false，因此 dispatch 不会通过失败保全路径写 out。CE-L01 的 `<q4_root>/fresh_child` 在第 3 组门拒绝，第一处输出写入不可达。

若 create-only mkdir 因 out 已存在而失败，write_admitted 仍为 false，原有 out 不会被失败处理补写。若 mkdir 成功后收到信号，标志发布前可能只留下已获准的新空目录；这不改变父/source 字节，也不允许对既有目录补写。标志发布后才可在本任务已经准入、拥有的新目录保全失败前缀。

本证明针对这条单进程源控制流与明确的 canonical 输入。它不宣称实现了抵御外部进程主动改名、换 mount 或篡改目录层次的原子文件系统沙箱。正常执行合同要求 root 独占新输出位置，并保留前后原件身份检查。

## 数学与预算完全不变

四件文件 `ce_exact.py`、`ce_bounds.py`、`ce_extract.py`、`RUN_CANDIDATE_RECORD.py` 完整字节相同；所有固定 input、父数值原件、数学证明、NEXT_FORWARD_CONTRACT、ROOT_REVIEW/INPUT_BINDING 的结构原字均保留。完整 13 点、12 候选、6 个对称段和四证书不变，仍是纯保存算术；无新 graph/forward/root/旧 verifier 调用，没有应用参数更新。

Clock 类完整字节不变：120 秒工作、首次关闭后最多 60 秒且总不晚于 180 秒；同一实例、完整 tuple 发布、重复关闭只缩短、hard-close 不可捕获。CPU 90/120 秒、AS 768 MiB、单 CPU、nice>=15、输出 128 MiB/256 名/单件 32 MiB、父读取 256 MiB、外部 timeout 210 秒均不变。所有写前只读门使用同一个原工作钟，未增加额外时段。

新增的 parent MF 与修复说明都是来源元数据；source 成员数和 bytes 由新 MF 精确给出，仍受原 source<=64、source bytes<1 MiB 的合同约束。源码快照移到 mkdir 前不会删除任何 source 原字，完整源码仍在准入后的 source_originals 中保存。

## 未执行的验证合同

`PREWRITE_ADMISSION_TEST_PLAN.json` 固定八类来源/隔离负例以及一个正常分离控制。其预期状态是源推导，不是已运行测试结果；所有 executed=false、actual=null。未来执行需由 root 独立授权并为每例保存原始 argv/review/binding、外部日志/退出、测试前后目录清单与全部原字。重叠类必须同时核非零退出与父/source 完整命名空间不变，不能只核错误文字。

本后继当前仅有 AST、JSON、SHA、ZIP、原字差分等静态元数据检查。独立 peer/root source 审阅和新的真实执行未完成前，不能将该修复视作已运行通过；旧 43ac HOLD 也不会被改写。
