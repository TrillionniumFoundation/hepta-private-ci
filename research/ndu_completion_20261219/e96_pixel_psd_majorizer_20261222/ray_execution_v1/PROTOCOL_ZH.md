# 固定保存数据的 PSD 射线与96字入口

状态：source only。仅创建不可变 Git blobs 并全文读回；未物化本目录、未导入候选、未运行资格/射线/字值/模型/AD/LP/exp/log，未写 Git ref。Root 唯一决定发布、物化、授权与H调度。原 ray core9、原 T17实际原件和所有旧试验不改。

## 1. 三个独立阶段

同一个 run_ray.py 接受 qualify、old、sharp_quarter。三个阶段使用不同输出子目录、AUTH和唯一key。qualify是24个已冻结 ray oracle加2个配置内核oracle；old使用原 T 上包；sharp_quarter仅逐整数执行 ceil(q/4)，不重标旧结果，也不重做T生产。

所有阶段以固定 /usr/bin/python3.14、-I -S -B、-X pycache_prefix=<本阶段run>/pycache 启动，完整argv在REQUESTS。Runtime仍核原158文件、真实加载模块/映射与首末身份。-B保持不写缓存；不能省略-X后声称等价。原NumPy/Torch venv身份未被复用。

qualify采用H60秒、work45秒、final55秒、512MiB、CPU100。每个实际配置各H900秒、work840秒、final880秒、2GiB、CPU100。各请求单次；没有自动重试、自动profile fallback或旧key重放。

## 2. 实际来源与顺序

INPUT_PLAN完整嵌入原纯内点word输入计划，并与原8917B文件逐字段相等。原19数据、原numeric三元数据和全部旧64身份检查保持：原三个seed、512 IDs、96列顺序、STEP600原字、原2048行、均匀root目标、epsilon=1/512、eta=5、r=1/16、八个2^-k。

原numeric H及三interior proposal来源通过未改word_lineage验证完整RESULT/MF、独立check/API和6432条保存products。这里不选primary、不求解新LP。随后对每seed重新运行未改pure_interior_witness：primary=None，合格时selection=interior_certified_only、原混合alpha=0。该原alpha与新射线alpha是不同量。

另消费T已闭合17原件，MF逐项相接；全部六gzip完整SHA读取，三个T_ROWS仅字节核、不解码，三个T_VERTICES用于后续构造。T的原source/runtime首末、64输入首末、原H、checkpoint/W与旧96字checkpoint同一。原16个T oracle只消费实际记录，不再次运行。

每个可用seed依次准备构造矩阵/T、形成射线并保存完整读回、独立重解原矩阵/T并重建射线。两个ray各写2561条证明记录：2049个原线性外包及512组精确l、q、全半径二次值。两个T准备都从同一原gzip独立解析512行并核EOF；sharp配置两次都逐系数变换并计费。

## 3. 固定候选和分类

射线仍用alpha=floor(2^20 min(1,min_{q_i>0} -32l_i/q_i))/2^20。原l_i<=0、q_i>=0；q_i>0且l_i=0给alpha_cap=0。完整512组l/q保存，所有并列限制索引保留，不只输出一个成功布尔。

正alpha才按原八槽形成96字。每槽沿未改RN-even/至多一次inward规则，精确重建实际s，独立复核原2048行、p=g·s和p/4，再核全部512个a_i·s+s^T T_i s/2。构造文件保存后全字节回读，独立核读取该保存文件；末次库存还将API原写pin与实际完整SHA比较。

原interior未获证、alpha_cap=0、cap正但固定20位网格alpha=0分别保留；其八槽为not_run且qualified=null。字值被拒绝或外包未决保留原状态，不能算端点失败或实际改进。whole stage passed仅指来源、调用和保存分类完成；physical_method_success、delta、machine_difference_bound、actual_endpoint_feasibility全部null，actual_nine_gates_evaluated=false。

最多63个保存API=3原interior检查+6矩阵准备+6ray+48word。新Account最多60个Work=6T准备+6ray+48word；原矩阵/纯内点检查/来源Work另保留，不把新Account当全部费用。若分支未运行，实际调用数按已执行分支核等。

## 4. 旧与sharp配置的严格关系

旧T原件不改。sharp的每个非负grid160整数q变为(q+3)//4，每项实际执行add、floor、mul并核q<=4ceil(q/4)<=q+3和结果<=q。每次prepare额外147456次注册整数操作，六次共884736次；原scalar/位帽不变。

SHARP_QUARTER_ZH.md是独立已审证明的同字副本：固定整段W/skip/target/配对权重与原理想tanh→sigmoid图，旧精确T/4仍为PSD上界。保存顶点q已经含两次向上取整，因此新系数相对原精确T/4的误差<5/4个grid。s=0额外二次宽度同零；不得用严格号作零步改善。

新adapter不把理想梯度与保存AD向量判成相等，不把delta/B置零。没有新的稠密H矩阵逐元素上取整、重归一化方向或外部集选点。任意连续名义可行性仍不等于实际96字/九门通过。

## 5. 有限资格与后继准入

原24例保持14返回/10指定拒绝、28个Work，覆盖精确cap/正负零与严格端点、4096/32768位、完整T解析、RN-even/inward/零方向。新增Q01手算ceil序列和old对象原样返回；Q02拒2221bit输入。新总26=15返回/11指定拒绝、30个Work。Q01未执行完整sharp 512×96循环，不把它描述为该循环或来源/模型资格。

资格每个Work的attempted/returned和失败均保存，预期负例只接纳预声明标签；前后全局deadline不在预期异常catch内。未执行分支保留空/未完成状态。核心资格和profile资格各自独立Account；不混入真实阶段60个Work帽。

实际阶段只消费本新freeze资格的8个原件和真实H投影，全文source/runtime首末必须与当前完全相同；不重跑任何oracle。未来资格H/result/MF在模板中为空，由Root收齐实际后填，不能用本source-only发表替代。

## 6. 错误和终态

普通格式need、I/O、close、deadline与算术帽错误均由外层首次primary锁存；cleanup另列。每个已开始API及T准备的观察与原Work保留。失败不变为alpha=0、不可行或零增益。每个Book来源pin（包括numeric元数据和资格原件）在末尾重读，ReadSet原输入另按已有before集合末读；失败未读项不伪造。

final阶段只清理、核身份和保存，不继续算法。RESULT后仍须完整最终库存、所有原写pin相等、末次deadline与stdout flush后deadline。迟到失败单列TERMINAL_ERROR并真实非零；H终态及双EOF由Root另收，任何源码或RESULT布尔不能替代它。

后续物理producer必须消费本新外层profile/qualified、保存ray和独立check，再走原实际forward及全部九门。当前只是名义候选生产，不承诺固定八槽中存在成功，更不声称全局最优。
