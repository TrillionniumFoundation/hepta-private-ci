# B36 接收器静态等价与新合同

## 载体及执行状态

receive_metadata.js 是独立元数据程序。它不导入原作者 VERIFY_METADATA.js、50 个审计源码、模型、优化器或工程测试。当前编制阶段没有执行它，也没有执行 RUN.template.js。所有依赖均以正常不可变 Git 全文为载体；Library 绝对路径只是逻辑身份，不打开、补造或声称存在本地同名文件。

ROOT 独占未来的一次执行。RUN 模板的 INPUT_PIN=null 在任何工具调用或状态写入前抛错；INPUT 的 binding_state 也为 B35_FORMAL_ACCEPTANCE_PENDING。四个实际前置对象未到之前，没有可派发的 PROCESS 请求。后继绑定不得只填写数字。

## 与已审 B35 载体的关系

| 层 | 保留或变更 |
|---|---|
| UTF-8、SHA-256、Git blob 身份 | 保留正常已审的 3103 B helper；元数据功能用例保留。 |
| JSON | 保留完整解析、重复键拒绝、深度上界与大整数精确表示；不会先规范化原 JSON 再当原件。 |
| 原文缓存 | 每逻辑路径一次完整原文 hash；每次引用仍校验期待身份。缓存对象及 pin 冻结。 |
| 后像 | 全部 98 逻辑路径分别重新 hash 第二次正常完整 Git 文本；缓存不能替代后像。 |
| 分段 | B36 作者使用 LF-only，故替换 B35 Unicode splitlines；两项功能用例与实际每段 bytes/SHA 均保留。 |
| payload 与 source | B36 为 34 payload、50 raw source，加 DEL 及 13 外部对象，共 98 逻辑路径；依赖不是复用 B35 总数。 |
| 继承 | 额外明确绑定 B35 的实际独立 RESULT 与 ROOT 正式固定/DD25 两收据及完整集合。 |
| 分类 | 保留 43/5/2；精确路径补集和含两项未分配分类减量的部分分类统计分别核对。 |
| 恢复 | 以 frozen recovery_v2 原件为规范；两拒绝和两替换完整核对；旧四次拒绝历史不拼入新有效记录。 |
| 补丁 | 两项实际 diff hunk 对完整旧源的逐字前后像关系；不执行或应用到项目。 |
| 预算与失败 | 60 秒协作工作门、4M 检查、8 MiB 单件、64 MiB 读入、8 MiB 输出；失败出版另有 5 秒／32 检查／128 KiB 门。 |

SOURCE_RELATION.json 记录 B35→B36 的纯文本正反重建，以及 RUN 模板的正反重建；这些是字符串元数据校验，不是接收器功能测试。原始 prepared draft 的唯一文本定位失败（两空格与一空格不符）另留记录；它未执行候选或写出错误源码，不伪称一次接收失败。

## 数据谓词和依赖链

首先完整验证固定 9b849 的 12,636 blobs／1,671 trees 清单，随后要求实际 B35 正常 RESULT、ROOT 固定 1743 与 DD25 1745 确认。B35 作者 frozen coverage 必须与 ROOT 接受的 blob 完全相同；独立 RESULT 必须指向已冻结 B35 JS source d0c041a260884f53661daf8fc60821f23022f30e 和 INPUT 9e7d5eaf22591c0424d63a213e0269cd250688cd。独立 checks 与 ROOT 收据互相绑定。编制时没有预填 checks。

原作者以 B33 1643／1645 为正式前序、B34／B35 100 项为 pending 的历史，仍逐字段不改。新程序核这 100 项恰是完整 B35 与完整 B33 集合之差；它们现在是否已被正式接收由新 ROOT 收据证明，不由作者历史 JSON 自行升级。

每个新增路径同时核固定 tree、DEL 原始源、scope、source identity、source note、normal fetch、refetch、canonical recovery note 和全部有效 read ranges。note 的两字段 string→单元素数组及 local-path 状态变更按原关系重建，不任意丢字段。全 50 源重新逐字核范围、范围 hash、连续覆盖和 EOF；104 次尝试中两拒绝零信用、两替换明确指回。重新运输本身不加语义信用。

最终固定集合必须为完整已接受 B35 的 1743 项与本批 50 个不重复路径的并集；全部既有记录保留。DD25 只依据已有四文件树差分及 ROOT 接受原件，核完整 B35 DD25 1745 项再加本批 50 项。作者原 150 项 candidate（历史 100 加新 50）也逐一对应。新 main 7e6060e… 不在这个合同的迁移范围内。

本批剩余路径精确 10,843；部分分类总和 10,845 因两项 class 仍 pending，不当作多出的真实路径。NEXT_SCOPE 的 50 个路径只验证身份、互斥和菜单，保持语义未读，也不执行下一批。

## 原始输入和输出的界限

规范依赖由 98 项完整清单固定。模板已确定其中 94 项共 13,186,870 B；四个 B35 正式对象的 bytes、SHA、Git 与最终总量必须等真实收据确定。模板的总 bytes、unique objects、最大单件均为 null，不能用推算值蒙混。正常实际计划完成后，完整两遍总量加控制文本必须仍在 64 MiB 内。

运输可以引用已完成的 B35／B34 两次正常 Git 文本对，但只按完整 bytes/SHA/Git 相同复用。不同缓存中同身份的两次文本若不同即拒绝。缺项由 ROOT 的新 RUN 两次 normal fetch，任何一项不足即在 core 前停止；保留每次工具原响应和已完成的 pair，无自动重试。新 pair 即使被多个逻辑别名使用，core 仍逐逻辑路径独立核原文和后像。

正常输出固定为 VERIFIED_UNIONS.json、READ_COVERAGE.json、INPUT_POSTIMAGES.json、RESULT.json、MANIFEST.json。失败则以独立预算写 FAILURE.json，保存实际 phase、checks、最后读取路径、已见身份及已出版输出；不会再次调用已经耗尽的主工作门。ROOT_ATTEMPT 和 ROOT_RECEIVER_ORIGINAL 属于载体原件，必须单独正常 create/fullfetch 保留。

60 秒是 cooperative Date.now 检查，不能证明每一条 JavaScript 指令均可中断。Git 运输和 Git 出版延迟在计时外。CPU 和进程内存均未测量、未按 Python RLIMIT 限制。沿用 B34 v3 正常预算不表示 B36 已经测过时间或必定在预算内完成。

## 四项实际绑定和最终派发

唯一待补的外部对象是 prior_dd25_coverage、prior_fixed_review、prior_dd25_review、prior_receiver_result。必须读完整实际原件，核其 schema 与 draft 中的确切字段，不把任何作者 candidate 或未完成 ROOT 状态填入。

绑定后另存完整 DEPENDENCIES.json 与 INPUT.json：前者补四针和据原件求得的总量；后者补同四针、plan pin、运输总量、实际 prior_formally_accepted 和明确 concrete 状态。原 template 作为历史保留。RUN.js 只将 INPUT_PIN=null 替换为实际完整 INPUT pin；科学／数据谓词、cache、预算、菜单不随结果改变。

随后给出准确 PROCESS bootstrap 和独立版本 pin，ROOT 全读后执行一次。当前包没有实际 receiver 输出；最终 1793／1795 仍由 ROOT 对正常输出另行确认。两个既有 B34 失败、B35 作者 unknown、B36 自己的恢复历史均不得被新正常结果抹除。
