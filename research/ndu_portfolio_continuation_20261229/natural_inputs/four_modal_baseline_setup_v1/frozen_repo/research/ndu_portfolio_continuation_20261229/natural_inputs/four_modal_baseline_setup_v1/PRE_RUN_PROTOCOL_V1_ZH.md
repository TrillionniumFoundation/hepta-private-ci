# 四模态完整 setup 对照：执行前协议 V1

## 状态、范围与不可更改项

这是独立新阶段的 SOURCE ONLY 候选。原 57 源四模态 NDU 资格、原宏核、原有限 DAG 核与全部历史结果不修改。本阶段没有导入候选模块、生成新图数值、运行模型或 native。AST、字节身份和文件封存属于机械准备。

继承原 H36、四请求、四资源预算 (4726272 MAC,28 neural calls,619 events,68688 logical output bytes)、owner quota80、retained64MiB、六 F64 words 对应 delta1/rho.02/lambda.005/beta.1/M4/R.02、S=10^10、holding margin256，以及 (.6,.3,.4,.5) CU 的完成偏好。视频 .5 仍为声明偏好，没有改成语义质量。所有请求属于已有开发观察；不训练、不改权重、不新增 heldout 声明。

A 使用首次四模态 NDU 资格的实际 NORMAL 路径，仅只读复用。其完整原计划、36槽、setup实际W、终端状态/输出和费用须来自已成功、独立审阅并封存的实际原件。原 core_functional_passed 与 TAIL coverage 分开：coverage=false 原样保留，本阶段不补称已实际恢复过 TAIL，也不从类支持能力推断 A 执行了所有模态。最终 ACTUAL_INPUTS 与 RUN 必须等原件及独审固定，不能用本协议的待定依赖占位启动。

## 完整身份与共同问题

原 9083B 方案及 IDENTITY_CORRESPONDENCE_ADDENDUM_V1_ZH.md 都保留。来源字段确实参与 Binding 的身份准入；不同控制器不能假装有同一个完整 Binding。problem_contract.py 保留完整原 A objective，以显式字段映射固定共同 payoff/feasibility 问题；另以独立整数报价、阶段顺序、精确 binary64 rho 的 ceil 费用公式，逐项核全部2478服务前缀节点及各合法 WAIT 尾的预算与配额。

每个 baseline 使用自己的源码、policy 和 support 摘要，创建新的 owner/run 与一致绑定的五成员。模型的 generation、legal-actions、support、resources 不变；各自 objective 命名空间完整保留并验证。此对应只适用于分别一致绑定的结构性可行轨迹，不允许跨运行 restore、替换旧快照或忽略任何身份门。原核向外区间只对显式绑定的有限目标成立，DENY_ALL 始终不授予执行权。

环境绑定同时保留 A 原 ENTRY_RECEIPT 以及独立预执行 Torch build 观察 41eed8dc…；后者不是 A 科学入口原字段。新运行必须匹配实际 Python/Torch版本、git_version、完整 build config、version.py 字节身份、2threads/interop1；实际模型仍CPU float32，text私有seed2991。匹配这些记录不等于证明全部共享库二进制逐字相同。两种证据的时间和来源分开，缺失或不匹配不能自动放松。

## 固定实际策略与保存

固定顺序：[ndu，KINDS=(text,image,speech,video) 的24个 permutations priority，greedy_completion_per_remaining_mac，all_wait]。原 A 不重跑；其余26策略各在一个独立 child 中实际执行一次。

Priority 取优先序中第一个合法服务；greedy 在合法服务中最大化 completion_loss/max(1,该模态全剩余阶段MAC)，使用整数交叉乘，平局保留 KINDS 顺序；all_wait 从槽0进入尾。selector 不接收 A 输出、参考根或审计价值。完整 selector 表在真实 setup 准入之后构造、校验、提交；它是固定基线表，不伪造原 NDU 最优表。

服务保留 controller+model 两 ticket，WAIT保留一 ticket；首WAIT后持久TAIL，实际执行余下每槽WAIT。H36之后真实stop所有unfinished，再close；没有提前免掉holding或cleanup。保持原实际hook、outbox字节、owner余额、模型phase/状态与操作上限核对。每次服务后的原模型payload独立私有保存，终态保存全部五成员及原输出；owner SQLite与sidecars保留。公开metadata只含身份/收费/计数等。

每个 baseline 的全局 RNG 和参数哈希前后不变，raw输入只在该模态initialize读一次。原 A 只保存终态，因此不会重建不存在的 A 中间 hidden/RNG。输出 history 的实际共有前缀逐项比对；只有原件实际具备相同服务进度、phase和action_index时才比较完整明示数值状态投影。Text RNG可在相同实际readout数时比对。完整 adapter digest 与 Binding 从不被覆盖；比对仅选择明确列出的 numerical 字段。新增基线之间可利用真正保存的同进度状态互比，记录来源和未覆盖项；A自比只标reference seed，不算新增独立比较。

失败不退费、不自动重试；原轨迹、日志、逐项状态、已准入操作和hook保留。未完成路径的完整U为null；已知实际收费与未知量分开，不凭理论补成成功轨迹。26项全部成功才进入完整27策略比较，不能删除失败或较差项。

## 完整费用与三次离线审计

对每条实际轨迹，独立整数重算所有slot_fee、进度、资源、quota、终端完成偏好、stop与close费用。J36=-terminal_loss/S，Jk=g(J{k+1}-slot_fee_k/S)，H(g(v))=v，H(u)=(1+rho)u+lambda logcosh(u)。完整U=g(J0-(10000000+W)/S)。实际stop与close已在terminal_loss，不再额外套g。A的W取原实际返回；baseline的W=0仅表示没有native工作计数，总宿主规划计算不为零。

来源检查、输入哈希、模型载入、共同图/独立整数公式核验、selector表构建、setup准入/保存和整个child wall分别记账；这些观测不偷偷加入或删除已声明目标的收费。A原件未分别记录的宿主阶段保持未知，不反推分项，也不把不同算法的一次W或wall写成重复CPU加速基准。

全部27实际轨迹和费用封存后，才生成三个连续九分支的 fixed-path 审计图。每图root9条setup边，后接各36条实际槽边和terminal：38层334节点333边，最大层宽9。节点采用layer-major的 node(i,k)=1+9*k+i (k=0..36)，后继+9；不得按整链顺序违反原parser排序。四BIND分别绑定共同目标、真实generation、费用规则与实际轨迹/状态映射。全部三个精确input先封存，再按顺序调用原 finite_moment_ndu_probe。

原有限DAG binary ca7ae31b…/23645016B、源码freeze4cae5250…、实际20有效12拒绝资格12c4c12a…及seal8e1e1b7f…固定；30秒/10^7原生工作门、外45秒与root gap<=1e-8不改。没有新的NDU部署求解，只有三次事后审计；所有原input/stdout/stderr/receipt和W保存。审计费用单列，不反馈决策，也不回收进入已完成的setup以制造自引用。

每个root ACTION区间覆盖对应完整固定路径U，各generation首状态的policy区间给J。读取全部27条，不只读每图获选root action。A新固定路径J区间须与其原完整policy区间相交。审计核保持DENY_ALL；图本身是真实固定路径的数值评价，不是新执行授权。

三个native原件全部seal后，才导入独立 Decimal reference。100位context，真实F64参数通过 Decimal.from_float 无损载入；负域root bracket [v/(A-delta*lambda),v/A]，A=1+delta*rho，bracketed Newton最多80迭代，残差门1e-80。27*(36+1)=999次请求全部记账；exact(profile words,Decimal RHS数值) cache，每次lookup仍留记录，另报unique roots与iterations。参考公式使用Decimal exp/ln，不读取原生点解来求根。Decimal结果保留完整字符串；float(value).hex只作诊断，不用于区间或通过门。与native端点的比较使用 Decimal.from_float，固定1e-70比较余量；这是独立高精度核验，不是新完整舍入证明。

最终优势用原F64端点的精确Fraction差：NDU相对某baseline为 [LN-Ui,UN-Li]；对26个baseline最大值为 [LN-maxUi,UN-maxLi]。精确有理数是主记录，80位Decimal仅向外显示。下界>0才称严格声明目标优势，上界<0则严格劣势，其他为未决。任何正收益、较低W、必须完成某模态都不是资格通过条件。

## 资源、门和失败

这是新协议，原240秒NDU资格不变。新科学树固定600秒、最多2CPU、整树2GiB硬门；每process AS2GiB、实际affinity1或2、Torch2threads/interop1。主entry内部总540秒；每baseline child内部40秒/父外45秒，仍受总截止；三个审计各原生30秒/父外min(45,总剩余)。唯一scheduler正常云准入优先；无法满足冻结资源合同则保留实际准入证据并用已授权隔离后备，不能暗降整树限制。运输必须使用独立OS driver、原已资格subreaper，整树停止/ECHILD后才读取最终日志和打包；本源码entry不冒充cgroup或进程树隔离。

通过门依次是：全部精确来源/实际输入/环境；原A真实成功及完整身份；26真实固定策略、两ticket与四轴/输出/相同前缀/费用；全部27轨迹封存；3个完整固定路径native结果；999个独立参考请求与54个区间比较；源和输入全程不变。科学异常、timeout或任何门失败保留原件并终止，不调阈、不换策略、不重跑。已有A的TAIL缺口保留，新的baseline实际尾执行不自动等于崩溃恢复资格。

公开白名单可含冻结源码/协议、root与child的SOURCE/ACTUAL_INPUTS/ENVIRONMENT/ENTRY/RESULT/FAILED等metadata、各TRAJECTORY/PROBLEM_CORRESPONDENCE/PREFIXES及比对JSON、进程日志/receipt、全部fixed audit TSV/布局/原native日志/receipt、Decimal参考/比较、最终价值区间与身份清单。所有PT、原输入/权重、SQLite和sidecars仍私有；同目录的私有内容不能整目录公开。最终运输白名单与字节帽在实际依赖封存后单独冻结。

本阶段仍是四个独立历史请求、确定成功条件、完成偏好与冻结收费的有限开发模型，条件方差为0。它不闭合统一语义跨模态质量、自然随机风险识别、泛化训练或总CPU最优性。
