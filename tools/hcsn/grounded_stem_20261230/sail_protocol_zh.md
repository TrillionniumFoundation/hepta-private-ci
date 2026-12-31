# SAIL 英语路线到可变长动作的冻结预案

目标是检验手工赋权的环境语义能否在另一张真实人类英语指令地图上改善动作生成。场景为虚拟环境，动作来自导航数据中的标注轨迹。系统不驱动设备。所有脚本为本次独立实现，不包含上游原文、地图文件、原始轨迹或上游程序。发布件只有程序、手工权重和聚合结果。

## 固定源与切分

使用 [lil-lab/navi 固定版本](https://github.com/lil-lab/navi/tree/275e90c1243e81f6fe9ed8f11c20928eec45e2e6)。[作者说明与授权](https://github.com/lil-lab/navi/blob/275e90c1243e81f6fe9ed8f11c20928eec45e2e6/README.md) 标明 GPL v2 或以后。配套的 [Navi Corpus](https://github.com/lil-lab/navigation-corpus/blob/e11d9c2f06a807bd7e8bc21d780ec97e58e8a6b3/README.md) 另列出处与同类许可。请向原作者取源，按其许可使用。

依据 [fold-grid.exp](https://github.com/lil-lab/navi/blob/275e90c1243e81f6fe9ed8f11c20928eec45e2e6/experiments/eval.chen.cross/fold-grid.exp)、[data.inc](https://github.com/lil-lab/navi/blob/275e90c1243e81f6fe9ed8f11c20928eec45e2e6/experiments/data.inc) 和 [maps.inc](https://github.com/lil-lab/navi/blob/275e90c1243e81f6fe9ed8f11c20928eec45e2e6/experiments/maps.inc) 取 SAIL 三折的完整分句迹文件与地图。令 m 为 jelly、l 或 grid，分别取根目录下 `resources/data/test.chen/{m}.settrc` 和 `resources/maps/map-{m}.xml`。不使用逻辑式、作者词表、Oracle 清洗集或其他折。原版 grid 留出方案允许训练使用其余两张地图。本次进一步只用 jelly 开发，l 作固定后验证，grid 作跨地图留出。非官方任务指标，不能与原文准确率直接比较。

固定时仅查看过 jelly，开发过程中看过失败统计并改过规则。没有参数拟合或梯度训练。开发轨迹文件的 Git blob 为 3d3b63463de0ccd863b8571043e59222890702e7，地图为 a59b4e9ce61ad2194e5f967f73ff8271c4059acf，原始 UTF-8 字节摘要在 sail_jelly.json。另两张地图均应先冻结此版，再读数据，分别登记源摘要、预测摘要和评分结果，不能据 l 调参后仍称为同一预案。三个环境不保证作者、用词、目的地类型独立。训练用手填规则跨地图重复使用，地图数太少，结论仅限有限面板。

## 推理输入、编码与分离

sail_source.cjs 只将地图公开的节点、边、物品、装饰与站号、路线的起始坐标朝向、原始分句文本交给预测进程。没有行 ID、用户 ID、目标属性、其余中间或最终位姿、每句动作数、隐式动作标记或金标。首姿态按原格式取第一条动作之前的位置。该句为空时其首尾相同。模型看得到人工分句及句数，这是提示。主评测将全路线动作拼接，句间只延续自身推断，不给正确位姿。所有地图节点同时可见，这比局部视觉导航容易。无命令时输出空串，空串也参加总分母。

sail_front.cjs 将英语操作、数词、先后关系和地点描述映射为控制符。朝向、可见物品、墙面、地板、走廊尽头、岔路、转向空间等候选的整数分值由 sail_weights.json 指定。候选为有限启发式语法，最长的跨句约束没有得到完备解析。环境内容可改变动作选择。初步解析中的碰墙使内部估计原地停留，最终严格评分中任何碰墙使落点失效。主要方案不使用目标站号去寻找终点。公开文本中的站号会被数词规则识别以避免当作步数。只有额外对照明确将其解释为目的地。

sail_predict.cjs 的命令行只接收私有盲输入和一条新输出路径。它不加载评分程序。sail_score.cjs 独立模拟，按先封存的预测 SHA-256 和同一盲输入摘要核对，再读取参考。按参数和模块依赖实现角色分离。防止人为偷看参考仍需由操作者隔离工作目录。为避免分发轨迹，请将中间文件留在私有临时目录，最终只保留聚合。

## 保守投影的保证与反例

对初步动作串 w，在公开地图合法路径上求与 w 单位代价 Levenshtein 距离最小的串。结点为已消费的输入长度和位姿，边为匹配、插入、删除、替换。转向恒合法，前进必须有边。Dijkstra 以距离为第一准则，同距离下依次给插转向、插前进、替换、删除附加 1、2、5、8 代价。总权重的距离倍率为 1+8(n+4N)，n 是输入长度，N 是地图节点数。无目标约束时删光产生成本 n，有可达目标时删光再走最短路至多 n+4N−1 次编辑，故最优距离路径的附加成本严格小于倍率。最短解不牺牲基本距离。正成本插入与零成本消费不会形成零代价环。状态数 O(nN+N)，每点常数条边，堆处理时间 O((n+1)N log((n+1)N))。若指定目标不可达，程序回退到无目标合法投影。

已合法的初稿直接返回，若某个金标串合法且初稿与其完全相同，这个正确案例必被保留。对不合法金标、编辑距离、分句归属及词义没有这项保证。在合成 2×2 场地，起点为左下角朝东，真值为一次前进，初稿为两次前进。投影为前进、左转、前进，与真值的距离由 1 增到 2。错误的站号约束甚至可把正确的单步初稿改错。sail_check.cjs 独立枚举 260 个短串与目标组合验证最小距离和 76 个不变项，另测 1456 条可变长控制展开。语义增益只能由同样投影的对照判断。

## 预定判据

所有方案均在整张地图的全部路线计分。唯一主候选 legal 是有环境语义的初稿 ground 经无目标约束合法投影。主对照 legal_no_map 使用相同语言规则但在初稿阶段不查地图，同样经过合法投影。分别在 l 和 grid 上都必须同时满足以下条件，任一失败均不升级。

1. 非空真值且整段动作全对数 nonemptyExact 严格多于主对照，始终报告总路线数、空真值数与空答案数。
2. 全部路线的动作 Levenshtein 总和 errors 不大于主对照。
3. 从原始起点重放主候选，全部生成的路径不碰墙。空串在地图上可执行，不计入非空精确数。
4. 实际 HIA v9 的逐段动作、最终姿态聚合摘要 replay 与独立直接执行相同，无拒绝或跳过。sail_score.cjs 中 pendingHIA 只代表前三项，不能单独通过。

固定次要报告包括整段 exact、逐句均对 exactByLine、累积公共前缀 prefix、最终位置 position、终姿 pose、分句控制和按真值至少八步的 long。multi 表示至少两句。consistent 单独诊断标注内部连贯子集，不能替换总分母。paired 记录同路线改变数、精确胜负和离真值更近更远的条数。额外对照包括无投影 no_map、简单关键词 lexical、关键词加同一投影 legal_lexical、只按明确站号找最短路径 station、将明确站号作为终点约束 named，以及全空 stop。任何次要方案都不替换主候选。投影可能在句界附近插入动作，必须同步报告 exactByLine。没有真实姿态逐句重置的分数。

## HIA 接口与运行

复用 c0ab4526dcd592c0fc4e59feeddcc9baa3b9c95f 的 compose_cell.py 与 compose_cell_hia.json。每个操作都是对 16 态的一行表，状态为 4×(待执行次数−1)+朝向。八行依次为前进、左转、右转、两次、三次、四次、掉头、清次数。掉头固定两个左转。用已有 HIA 图做倍增前缀组合，实际展开次数取前一状态，随后逐符号验朝向和地图合法性。每条路线前加清次数符号，使单符号路径也进入 VM。空间合规和语义解析依赖宿主，HIA 只负责已选择的操作控制组合。直接算法也能精确复算，无架构优越性结论。sail_hia.verify(blind_path, pred_path, expected, weights=None) 可选传入从独立子代物理读回的 8×16 整数表。本报告不声称已把该套语义参数写进子代。

在研究目录下使用私有绝对路径替换下列变量。先将 PREDHASH 的输出和源摘要单独封存，确认后才允许运行带参考的最后一行。Node 为标准库，Python 需与 compose_cell.py 相同的固定环境。sail_replay.cjs 是 V8 整数子集对照，不能替代真实 VM。

```sh
sha256sum -c sail_frozen.sha256
node sail_check.cjs
node sail_source.cjs "$MAP" "$TRACE" "$XML" "$BLIND" "$REF"
PREDHASH=$(node sail_predict.cjs "$BLIND" "$PRED")
printf '%s\n' "$PREDHASH"
node sail_replay.cjs "$BLIND" "$PRED" "$PREDHASH"
python3 -IB sail_hia.py "$BLIND" "$PRED" "$PREDHASH"
node sail_score.cjs "$BLIND" "$REF" "$PRED" "$PREDHASH"
```

## 开发证据

jelly 共 241 条、1289 句、2739 步，最长 14 句、40 步。原标注含 6 条全空、11 次跨句断裂、1 次句内动作与姿态不符，合计涉及 11 条路线。只按原动作串从真实起点重放，232 条可执行，231 条位置相符，230 条姿态相符。不得以连贯子集掩盖断裂。第一版将目的地编号当作局部物品提示，完整精确 40，定型前移除此提示，初稿精确 39。

|方案|整段全对|非空全对|可执行|终姿对|总编辑距离|
|---|---:|---:|---:|---:|---:|
|legal|51|45|241|59|1238|
|legal_no_map|43|37|241|50|1330|
|ground|39|33|155|47|1248|
|no_map|17|11|70|20|1372|
|lexical|7|1|73|8|1630|
|legal_lexical|8|2|241|10|1617|
|named|72|66|241|102|897|
|station|28|22|241|49|2248|
|stop|6|0|241|6|2739|

主候选相对主对照精确胜 14 负 6，相对初稿胜 12 负 0，但有 24 条离金标更远，逐句准确数从 778 降到 751。全部 241 条中 38 条输出为空。至少八步的 184 条只对 30 条。V8 的 3016 个符号展开为 1851 个动作，按输入缓存的图组合 10182 次、335 种，摘要见 sail_controls.json。该结果是开发证据，未测 l 和 grid，未运行实际 VM。

## 归属

按原作者要求列明 MacMahon、Stankiewicz 与 Kuipers，AAAI 2006，Walk the Talk。Chen 与 Mooney，AAAI 2011，Learning to Interpret Natural Language Navigation Instructions from Observations。Artzi 与 Zettlemoyer，TACL 2013，[Weakly Supervised Learning of Semantic Parsers for Mapping Instructions to Actions](https://aclanthology.org/Q13-1005/)。
