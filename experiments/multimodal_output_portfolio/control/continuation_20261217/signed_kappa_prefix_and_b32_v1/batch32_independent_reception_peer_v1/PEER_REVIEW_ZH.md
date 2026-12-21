# Batch 32：独立接收与有限静态 peer

## 结论

本次独立纯数据接收正常完成，原调用 a5dbba、exit 0。receive_metadata.py 的源码与 INPUT 已在运行前正常创建不可变 Git blob、完整读回并核相等；只执行了这一份已审的本地 metadata receiver，没有执行被审项目、Rust、数据库、H、模型、solver、codec 或测试，也没有移动 refs。

接收器正常核验 36 个 payload 共 2961016 B，50 个原源码共 953728 B、25951 行。205 个阅读 attempt 中，201 个完整分段连续覆盖源文件，4 个截断尝试保留零信用，并由7个完整补读精确替换。7份上下文、8个显式范围保持零新增覆盖。

正式前置仍是固定树1543、指定 DD25 树1545。通过验证的是1593／1595候选并集；本 peer 不代表 ROOT 已正式接受，不更新作者原覆盖文件。全仓12636个 blob 路径尚未全部审完。

## 固定身份与实际回执

| 对象 | 身份 |
|---|---|
| B32 DELIVERY | 118b3c24f5d85ce10f09f2049b48e46d20c6ca9d，77501 B，SHA a889ede0606742d4ef156276df7a4135da4b5a16331525dfa16ab93cf27d277f |
| B32 REPORT | 2c084eb76dec8af7d2f36064161fdb403d99b57b，16108 B |
| 新 receiver | 326556f235ac705d76fd90faf2d452c9df8cd7ad，28845 B，SHA e9d6743b6c714d432d1396d99f360cddb67f0c743e8e0a9f4746220ad89ae199 |
| 新 INPUT | 2a2d68f7ebd3b2ae54629dcc6b1b7ad6d7046789，5093 B，SHA e49cdba6f143e0b25011947f2a53b128a6be2416fcead1ba7526c5277a04bfb2 |
| 实际 RESULT | 3e789e844f73ee73a47ebbdd53c5163082909e48，1817 B，SHA 5405fb38cf48e61732c724b32c3059daa9bb5b6fe5267ee665e5254f3ce81cf4 |

实际结果为172742项元数据检查，内部工作计时CPU1.270562807s／wall1.2840246409978135s；shell原回执 wall1.50231126s。计数含重复JSON键、各字段身份、字节范围和集合核验，不是项目测试、模型调用或新增语义阅读数量。累计完整输入读20620310 B，五份输出550927 B，在预先固定15 CPU秒／30 wall秒／64MiB读／8MiB输出界内。

完整原调用保留在 EXECUTION.original.json。RESULT、VERIFIED_UNIONS、READ_COVERAGE、INPUT_POSTIMAGES、MANIFEST全部保留；没有失败后重跑、源补丁或把输出改为预期值。该任务没有新的科学结果。

## 为什么没有直接照搬 B31 脚本

B31 ROOT_RECEIVE.py（Git1b72cdcd24e6946db80f6e6bfc95211627a5bead，9317 B）与 ROOT_TRANSFER_DD25.py（7096c3b23f526affc2aaf8a679812d1d839f7725，5900 B）均已先完整读过。

B32的schema不同：SOURCE_IDENTITIES现在直接是50行list；READ_LEDGER.rows保留全部205次尝试，不能把其长度误当201完整信用。rejected也在同一ledger中；旧源码脚本所需的READ_SEGMENTS／REJECTED_READ_SEGMENTS不存在。新的接收器按B32真实schema重建对应关系，并把完整SOURCE_IDENTITIES、scope、fetch、notes、分类与DELIVERY源列表逐项交叉核验。

作者verify_metadata.py也已全文审查。它会生成或核对作者的覆盖派生文件；本次没有执行它。新receiver只读取并独立核这些派生内容，写入独立peer目录，不接管作者或ROOT的文件名。

## 身份与阅读范围核验

每个payload都按DELIVERY原pin核完整bytes、SHA-256、Git对象ID。50个raw源逐个与原固定树条目、源码清单、逐文件笔记和fetch记录相等；所有本地路径约束在声明目录内。传输记录read_credit=0、semantic_read_complete=false被保留，不能通过传输记录宣称读完。

所有accepted范围从第1行开始，无重叠、无缺口，到实际EOF。每个范围的完整字节切片与计划、tool chunk ID、SHA及read_ids/read_ranges一致。四个rejected没有被丢弃，也没有加入完整信用；七个替换段分别按顺序拼回原被截断的准确范围。

FULL_READ_MANIFEST、COMPLETE_READ_INPUT、READ_LEDGER和CURRENT_COVERAGE的新50份note内容一致。已有1543行的全部字段原样继承；新行只有明确新增scope字段。分类是29实现／20测试或测试支持／1例子，剩余repository、Hepta和目录分类数均独立按集合更新复算。

这些检查验证作者阅读证据的完整性和身份一致性。此接收器没有自己重做50份完整语义阅读；READ_COVERAGE显式给receiver_new_semantic_read_credit=0。我的新增源码阅读仅是下述有限函数上下文，且仍不重复计入全仓覆盖。

## 前置与 DD25 迁移

B31 固定ROOT回执2ebf77342808242da17dc71a73d36aebd4572e68，DD25回执08582f7881b449952be991a7eac4712f15fcda87，均正常Git完整取回，并与本地及B32复制件一致。完整前置集合分别绑定1c83e62322e2d5e9dc5ecf78454108d724d31752和820ecea2c339a96e7a36ff4846e2042e5545a285。

初始B32队列仍记录当时B31 pending的历史措辞；FINAL_PREDECESSOR单独绑定后来的正常ROOT验收。新接收器使用后者，并不改写初始文件。因此不会把初始1493和后来的1543混为同一时点。

原完整树为9b849ab60cb26677831b3fcac409317093e9585e／87bc796d1993c52fb13ebd1a45edd7b0cc446af2。指定映射树为dd25ea192c1be82044066706d38d894f74865ee6／7dbed7e359f00a64af682449c248624fe734c2d7。

DD25迁移依据是已由ROOT完整重建并正常接受的四文件tree proof290d327d44097f7da1f6ca7942a703872cadd311与ROOT回执ed7a2a3849c679a78664614a9dfa4a502ab26f38。本次重新核旧完整树身份、proof的old/new root、四变化叶子和前置DD25全部1545行，确认本批50个新路径不在变化集合中且没有重复信用，才构成1595候选集。没有额外假定所有旧blob自动在新树有效。

本次没有查询实时分支tip，也没有重新执行ROOT那八棵目录树的重建程序。因此结论精确限于这个固定DD25身份，不外推到随后任何main或修复分支。

## F32-02 有限独立语义补审

另外只读了 qualification.rs 的1170–1298行，涵盖此前完整性检查结尾、整个roles_have_distinct_authenticated_identities及邻接函数开头；固定blob为96a2e70141900db02cadfde08c208294d8618068。正常读块5204a1，无执行。

该回溯函数的集合所有权问题可直接由正常控制流确认：当当前层的principal插入没有取得新项时，短路逻辑不执行signing集合插入，但循环末尾仍无条件remove该principal。于是失败分支没有维持“只能撤销本层成功取得的项”的基本不变量。

报告提出的修复方向正确：未取得principal时直接跳过该候选；取得principal但没有取得signing identity时只撤销刚取得的principal；两项都取得且递归失败时只撤销这两项。所有失败返回均应恢复调用前集合。成功分支的既有选择、资格、角色独立性和签名身份限制保持。

这是一项普通分支状态维护的静态确认。没有构造权限绕过样例、外部攻击输入或测试，没有评估密码算法或保护强度，也不宣称任何真实系统已经被影响。它不等于我重新审了qualification整个文件或所有上游准入。

## 对报告其余结论的边界

REPORT、FUNCTIONAL_REPAIR_DESIGN和CONTEXT_RESOLUTIONS均已全文读；它们把provider观察与内容幂等分开、把qualification-only错误原子性与生产authority分开、把PairFleet失败收尾责任与实际已观测泄漏分开，措辞没有用fixture名称冒充产品闭环。

C32-01正确标为“写入成功是否承诺冷可用性”的接口决策，报告保留已有测试会主动要求有界读取拒绝的事实，没有声称现有断言失败。原paired-process调度疑点也已明确撤回，冻结note仍留历史，不再次计为缺陷。

除F32-02的有限函数之外，本peer没有独立全文复核这几项跨文件实现链；这些语义结论仍归于作者的50份全文审阅。元数据全过不能替代对后续生产补丁的具体审查与原CI门禁。

## 后续范围

NEXT_SCOPE的50件、762263 B确为固定树中的未读且互不重复路径，仍零信用。原始多模态encoder实际消费、forward／global NDU与真实权重回写的产品闭环，不会因为本批process/evidence/fixture源码齐全而自动闭合。

ROOT可在审阅本peer与完整原回执后正式接受本批、发布结果，再独立安排具体功能修复。所有作者原件、正式前置、历史截断和研究负结果保持；本任务没有生产源码改动、部署、远端操作或Git ref变更。
