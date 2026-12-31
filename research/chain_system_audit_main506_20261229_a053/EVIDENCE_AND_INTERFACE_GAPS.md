# 来源、资格与普通接口缺口

## 固定来源

| 对象 | 固定身份 |
| --- | --- |
| Chain main | 660e56ddb933c9a30740599d86ea932d07dc6f5e |
| Hepta baseline | 59dbd4fab62684ea17d7f4590e3ecc58f790c009 |
| Hepta audited main | 5062087888e095631bcf48bd84d299dbfef5f3e9 |
| baseline tree | e854be0e5d60eb0d519bf5bba84f5e08d87f4dcb |
| audited tree | e45c7ad3e875e8dc666b787170792b11f9b008c1 |
| 已发布 typed R0/R1 | a70b3b9ba73f5038a96cbda0cc4691c3942e6361 |

Git compare 返回的 300 文件、100 commit 上限不足以充当完整差异。本次比较固定根 tree，排除未变子树，再完整枚举变化子树；research/ndu 对过大递归响应改用子树分解。所有纳入清单的树响应均无截断，清单包括 mode、type、size 与前后 blob。共 965 个变化叶子；三个顶层组的统计为 36+470+459，其他根项未变。

语义源审覆盖 55 份 core 当前/旧正文、11 依赖与 9 研究文档；另有 32 份重点研究材料、8 份工具状态材料及 NDU 后续完成原文。存在范围交叠，不能把文件数量相加当成唯一文件总数；也没有声称已语义阅读全部 965 项。

## 保存资格对账

| 资格 | 原保存记录 | 与 506 对账 | 能说明什么 |
| --- | --- | --- | --- |
| authored publication | 87 pass、0 fail、820 skip、4 binaries | 21/21 pins 当前相同 | 指定作者发布、查询与历史恢复用例 |
| time bridge | 162 pass、0 fail、0 skip、1 binary | 6/6 pins 当前相同 | 指定时间类型和准备接口用例 |
| 旧 stopping pair | 80 pass、0 fail、820 skip、4 binaries | 19 个 main pins 中 9 同、10 变化；9/9 依赖同 | 原来源局部资格，不是当前完整树资格 |

87 与旧 80 的覆盖存在重叠，不能加成 167 个独立通过。source pin 对齐不等于本轮重新编译或执行。完整私有原运行流没有在本轮全部重新取得，结论依据公开保存资格及逐项 source manifest 对账。

作者发布构建历史包括零测试构建、82 pass/4 fail、一次取消、86 pass/1 fail 和最终 87 pass；失败涉及 abstain fixture 与 Fleet generation 的先前修订，均保留。不能只保留最后的绿色汇总。[作者发布资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/research/hcsn_authored_stopping_publication_20261231/QUALIFICATION.json) · [时间桥](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/research/hcsn_selection_time_bridge_20261231/QUALIFICATION.json) · [旧 pair](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/research/hcsn_stopping_pair_consumption_20261231/QUALIFICATION.json)

## 源码接线图

| 当前调用点 | 已实现的行为 | 仍缺的普通业务连接 |
| --- | --- | --- |
| native_cli_shared_learning → run_intelligence_with_durable_learning | request/response 持久化、Observer capture、Commit | 真实数据进入独立评价与下一请求采用 |
| authored publication/history CLI | 原决定和 ACK 绑定、当前 trust/CURRENT 检查、发布/冷查询/恢复 | 默认 AppServer 下一任务使用已发布 Cell |
| shared_terminal_stopping_runtime | 两模型、同目标、同先验下比较固定数学值 | 独立长期评价与 Selector 准入 |
| SelfEvolutionUnixTimeV1 | 一次 Unix 微秒取样、毫秒投影、溢出/epoch 检查 | 普通 Owner freeze/snapshot 后调用新准备接口 |
| native_run_control | reserve_native → run_once → settle_native | Chain Credit 与实际模型用途的端到端结算 |
| native_app_server / FinalUse | 绑定实际 model/provider/turn 的使用记录 | typed Cell artifact 被真实执行器消费的证据 |

两次 Load 和一次 Compare 是三个 actor 请求；不能把它们记成一次跨请求原子事务。Compare 内部验证同一当前 Owner 下的两个模型与目标；其 DENY_ALL 输出是数学建议的权限边界，不是授予执行权的选择结果。

## Cold CLI 重定位

旧 V1R2 基于 59db 与既有 R2 只读 overlay。固定 506 已加入 StoppingComparison、Authored 及两种 AuthoredOperation。直接用旧 native_cli/bin 全文覆盖会移除这些功能，且现有测试还会引用缺失枚举。

最小重定位必须以 506 完整文件为基底，仅合入历史检查的类型、参数和早退路径，保留新增 profile 与交叉拒绝规则。还必须保留五份 R2 overlay；当前 native_terminal_durable_learning 没有候选要求的 reconcile_stored_capture_read_only，原 reconcile_capture 会查询 Observer，不能当作等价替换。

本轮已完成这一 SOURCE_ONLY 合并候选：16 个源码路径，6 修改、10 新增，共 207,895 B；其中 13 个候选与原 V1R2/R2 相同，只更新 CLI、bin 与历史测试三个文件。原历史测试正文逐字保留，新增一个交叉 profile 测试定义，覆盖三种 profile 的五条断言。候选共 44 个 cold 相关测试定义：旧 23、新 1、R2 worker 14、R2 owner 6；另保留六个当前上游父测试，静态定义总数 50。它们未编译、未执行。

完整源码补丁 125,809 B，SHA256 e5a7e805ea2d96c25ce67f317e50b905c7562f927932bb2db338aa550524b586；相对旧保留候选的差异 11,735 B，SHA256 4fe4a28cde246f47dd59c60ceca03c6255a9510b73ec8223f9839e66e79cf139。187 项来源、字节及反向差分机械核对已完成；这些不计为 Rust 测试。

用户已授权持续推进；本候选本轮限定 SOURCE_ONLY，旧 E08 自动审查拒绝的运行不能重派或变体绕过，实际工具链亦不可用。原候选说明中“没有执行授权”的笼统文字应按此纠正，不要求用户重复授权。配置打开、普通 daemon 恢复和 shutdown 仍有各自副作用与时间边界，不能称整个 CLI 全过程为纯只读。

## 新字节门的真实验证层次

旧基线候选的 11 项新机械回归由一次 controller/worker 执行完成，controller exit 0，worker exit 0，分别 2.2269779749999543 s / 2.0245490239999526 s。33 条 start/success/stop 事件齐全，8 个运行输入的前后身份相同；没有 output truncation，原 worker 已回收。

| 原始流 | bytes | SHA256 |
| --- | ---: | --- |
| stdout | 1063 | f4ed722da53994d1ce2ca4f188ee1d77ffb665708845515b0c058c4725ced359 |
| stderr | 1962 | a0fe00cbf245d579c6b434782e36b3b3f0959cd1721f464e3361995a11dfe189 |

实际最大域 fixture 为 S=4096、C=16、N=65536。已有 dumps 返回中的 Gene 长度 1,028,364 B、Memory 长度 1,257,604 B；静态全域上界分别 1,056,768 B 和 1,310,976 B，均低于 2,097,152 B。观察没有增加 dumps 调用。fixture 是有限实测，全域覆盖依赖静态推导。

两个 adapter 候选与原实际源码相同；506 的 model 已有自己的正长度和 2 MiB 门，重定位候选保留上游语义后只加入行数与宽度预检。新 model 为 8,622 B，SHA256 32110ae7fbca6fee7d4f75f8be0edeb643e358f205032bd17a17d8cbd6bc9b58；新五项测试为 8,097 B，SHA256 cd4793a0e295acf2d944f2825525a401193e004cfe0f2c453f420a53e63a703d。**这五项已完成一次实际运行，5/5 通过。**

新五项 controller/worker 均 exit 0，分别 0.9890346259999205 s / 0.792297430999497 s；15 个 start/success/stop 事件齐全，6 个冻结输入前后相同，未超时、未截断，worker 已回收。新五项仅导入受测 model；0 adapter、close、旧测试、native、Owner、网络调用。最大域既有返回观测为五次 Gene 1,028,364 B、两次 Memory 1,257,604 B，没有为统计另行调用 dumps。原始流及完整包身份见 [MODEL506_FIVE_ACTUAL.json](MODEL506_FIVE_ACTUAL.json)。

旧十一项与新五项是不同固定输入和测试集合，不能合并成一个完整产品套件。宿主输入 bytes 进入接口前已经分配；文件读取、网络输入、解压、深度、RSS 与解析时间仍需自己的预算。旧 adapter 测试采用显式 receipt 替身；native、Owner、模型网络和生产资格计数均为 0。候选代码尚未经新格式门发布。

## CI 与未知任务

当前完整树 CI 没有通过证据：Hepta 两个 push workflow 和 required job 取消；Chain required baseline 失败、CodeQL 取消。旧 B05 首写、旧 P2P V95 pure-checker 和原 Colab custody 的 unknown 身份各自保留。较晚不同 job 的 Colab 成功不能结清原 unknown；缺失文件路径也不能反推从未执行。

本地执行器离线与 H tunnel 断连使新执行、原状态回收和新代码的真实格式入口受阻。文档新增可通过连接器独立保存；它不授予候选代码的实际测试、fmt、CI 或生产资格。

## 后续验收顺序

1. 在原身份下恢复未知任务证据；与新增未执行的候选保持区分。
2. 为已经通过的新 506 model 候选完成真实格式门与可审代码发布。
3. 为已完成源合并的 Cold CLI 候选取得正式工具链与普通入口资格。
4. 在原 Owner 内把真实 freeze/snapshot、双时间准备、独立 Selector、真实 Cell 消费和 FinalUse/Credit 接通。
5. 使用独立自然任务与完整费用检验保持和净收益。
6. 在独立运营者和持续负载下验证完整 release 取得、保留、修复与版本回收。

原 31 个 blocker 的编号、能力和闭合条件不由本目录修改。指定 profile 的完成范围保留；普通产品门仍按原业务条件判定。
