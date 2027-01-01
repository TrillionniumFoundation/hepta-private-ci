# TV 联合律：固定 24 调用与完整 CDF 参考资格 V1

状态：SOURCE_ONLY，当前 0 AST、0 import、0 fixture 构造、0 candidate/reference/model/native/provider 执行。生产核仍为 97f1e433d607ab66fda066e86c6a6fedc57e8e29；原完整 15 件及 ROOT 独审只作依据，不重跑旧科学。新入口只适用于明确绑定的 Linux 单进程；实际准入、执行与 Git refs 由 Runtime 负责。

## 1. 固定科学范围

入口 qualify_tv24.py --out ABSOLUTE_FRESH_DIRECTORY --expected-source-generation EXACT_SHA256。Runtime 必须把解释器、host、完整十件 source-generation、实际父监督和新输出路径写入一次具体 RUN；此处不猜 host、不创建作业、不执行命令。

候选严格 P01..P10、R01..R14，原方案 12d58f30b5028ac3c18ebdfca80eeecadfdf71f3 的 10 正向 / 14 拒绝不增减。完整精确参数保存在 FIXTURE_SPECIFICATIONS.json 及每案 INTENT 中；P08 为 104 位 D / 105 位 CDF 加法，P09 为两个 4096 位有理值，P10 为 256 个完整标签。R09 在首次 checkpoint 抛出唯一原对象，R10 在 P05 的第 9 次 / 最后 checkpoint 抛出；R14 的非空 work 不被覆盖，仍计一次实际公共调用。

只在真实 API 调用紧前增加 public_calls；输入构造、意图写入、源检查失败不虚报已调用。每次真实回调先增加实际计数，再检查共同 deadline 与固定帽。candidate 全局 callback 帽 7,344 = 24×306；P10 要求实际 2,048 次 merge 赋值及 306 次 callback，pair-decision 只是其明确定义的单位，不等于全部 Python 比较。每案保留完整 work、返回或原异常、全 traceback、异常所附 work 是否同一对象、实际 CPU / monotonic 纳秒。work 的完整内容保存在 containing outcome.work；异常记录用 attached_partial_fields 关联该原件，避免重复展开同一大对象。

候选结束后必须读回全部 48 件 INTENT/OUTCOME 及 CANDIDATE_SEAL，全部 24 检查与真实计数通过，才 import 两个独立参考。不存在候选中途调用 oracle、免费补算或按结果换 case。

## 2. 两种独立参考

P01..P09 使用 vertex_cdf_reference，L≤4。以最后一个概率消去总和；非负约束 L 条，全部非空真子集 B 的 q(B)≤p0(B)+r 共 2^L−2 条。补集已经包含，因此这些约束等价于 TV≤r。参考不 import 生产核，不调用其 clipped-CDF、merge 或任何 helper。

对所有 d=L−1 个活动约束组合做独立 Fraction Gauss–Jordan。每列都推进 rank；遇到缺 pivot 仍检查后续列，因此保存的 rank 是完整系数 rank，不能把“首个缺 pivot 之前的个数”当 rank。每个组合都保留 active_indices、完整 rank、完整解或奇异矩阵、所有违反约束的 (原约束编号, 实际左端值)。对应右端与系数在同案完整 constraints 表，未用摘要代替。

维数为 0 的唯一顶点也经过一次同样的活动组处理。固定组数：
- L1：1。
- 四个 L2：4×4。
- 一个 L3：36。
- 三个 L4：3×816。
合计恰为 2,501。每 64 组发一批，共 45 批；最后不足 64 的批不补齐假记录。

每个 CDF 前缀是线性泛函。有界非空多面体的顶点可由 d 个独立活动法向确定，所以该完整活动组枚举覆盖所有顶点；在线性泛函的所有顶点极值与候选全部 CDF 逐项相等时，核实的是完整 TV 球的前缀极值。F 的非线性极值结论仍依赖已经独立审查的 FOSD 单调性证明；不能用“在顶点上算了 F”替代该证明。这里根本不计算 F、sqrt 或 h 逆。

P10 单独使用 transport_reference：stdlib 按 (精确值, 原位置) 排序，再从高端逐个把质量搬到最低位置，或从低端逐个搬到最高位置。两方向都遍历完整 255 个供体，共 510 条实际搬运记录，包括预算已用完后的零搬运。保存每条搬运前后的供体 / 接收者质量、剩余半径和实际量；剩余半径不是已花费用退款。完整两律及每个 CDF 必须与候选一致。

vertex 参考保留 caller-owned work、当前矩阵、当前活动组、未写完 batch、已找到的所有不同顶点；transport 保留当前 law / move 及全部 510 步。原异常附同一个 work 后原样重抛。driver 保存全 partial，不为补齐中途失败而重算。参考公共调用恰 10 次；固定成功回调数为 10,534 = 10,020 个 vertex callbacks + 514 个 transport callbacks。任何计数不符原样失败，不调帽迎合。

## 3. 顶点和输出容量的源码边界

顶点工作集上界不是 816。r=0 时 TV 球是单点；r>0 时，将 p0 与任意正均匀律作足够小混合，可得到严格满足所有子集半径门与非负门的点，故相对 simplex 内满维。L4 的三维多面体至多 18 个面；由 V−E+F=2 和 2E≥3V，V≤2F−4≤32。L3 多边形最多 9 个顶点，L2 区间最多 2，L1 为 1。代码在追加独立顶点前执行这些上界，仍完整枚举全部活动组；所有可行重复解也保存在 batch。

批记录使用完整精确 Fraction；全部值只因编码需要转十进制字符串，未转浮点。每组序列化后必须≤1,600 B；每批必须≤64×1,600+1,024 B。L4 三案 N*r.den≤50，系数为 -1/0/1，三阶 determinant 的 Leibniz 上界为 6。Gauss–Jordan / Cramer 中间有理数可由这些 minors 控制；最后补齐概率的分子≤2,100、分母≤300，违反约束左端分子≤1,800。固定记录形状因此落在 1,600 B 内。P08 只有一维，最多四条违反项，104/105 位整数仍落在同一记录帽；P09 的 4096 位 value 只参与顺序，不进入约束系数。

Writer 使用以下真实分类门；未知名字拒绝，任何 attempted 路径不得重写。总 normal 7 MiB，额外 1 MiB 失败预留，总 8 MiB / 128 件，不使用表格替代代码门：
- 24 个 candidate INTENT 各≤16 KiB，24 个 OUTCOME 各≤64 KiB。
- 10 个 reference INTENT 各≤16 KiB；9 个 small OUTCOME 各≤16 KiB，P10 OUTCOME≤384 KiB。
- 2,501 个 batch records 各≤1,600 B，45 个 batch 的额外 envelope 各≤1,024 B。
- SOURCE_BEFORE / SOURCE_AFTER 各≤128 KiB；有限失败路径的额外 SOURCE_AFTER_FAILURE≤128 KiB。
- FIXTURE_SPECIFICATIONS≤64 KiB。
- ENVIRONMENT 8 KiB；CANDIDATE_SEAL、REFERENCE_SUMMARY、QUALIFICATION 各16 KiB；ORIGINALS 64 KiB；COMPLETE 4 KiB。
- FAILED 单件≤1 MiB，仍计入 8 MiB 和 128 件。

上界合计：完整成功原件≤7,172,928 B / 122 件；再保守计额外失败 source 与 FAILED，为≤8,352,576 B / 124 件，分别小于 8,388,608 B 与128件。该宽松成功字节界低于 normal 7,340,032 B。全部容量门按真实序列化字节、真实已 reserved 字节和 attempted 文件数执行，失败尝试不退费。详细固定加和与源 snapshot 编码上界在同包 SOURCE_AND_CAPACITY_BOUNDS_V1.json；这些是静态证明，不是实测。

## 4. 一次运行的保留与终结

从入口第一行 monotonic 时刻起，共享 30 秒科学 deadline，60 秒外层监督；1 CPU，RLIMIT_AS≤512 MiB，RLIMIT_CPU≤60 秒。Runtime 必须将 stdout/stderr 各限 1 MiB，并在同一次实际调用中将完整结果、stdout/stderr、source 前后原文和真实退出状态收束归档；不能用未来另一次会话的缓存存在性代替交付。外层亲自记录实际 PID、exit、解释器和资源收据。新资格不使用模型、自然标签、训练池、SSH、私有控制目录或旧进程。

每次保存：先保留 pending 完整对象，按类型/容量门序列化，reserve 费用，然后独占 xb 创建，明确 write / flush / fsync / close，最后完整 hash/字节 readback。所有首错与 secondary 保留；成功 prefix 文件不代表整次运行成功。科学 deadline 真正耗尽后不再执行任何候选/参考；只做一次受界 source 终结观察和失败保存。主错误不被 cleanup 错误替换；如果存储本身无法保留，FAILED 或 stderr 必须明确失败，不能宣称完整原件交付。

source_generation 覆盖十件明确排序的 active 原文（原生产两件、七资格 Python、本文）；每件≤65,536 B，全部≤1 MiB。读入时拒绝 symlink / hardlink，核前后 stat 与全 hash；运行前后全文相同才可 PASS。这只能检测相应变化，不能宣称对恶意同 UID 写者取得原子快照或覆盖所有 mmap 竞态。

成功必须同时具备：全部固定检查通过；真实 public calls=24+10；全部原件同次完整读回；源前后不变；QUALIFICATION、ORIGINALS、COMPLETE 完整；实际进程 exit=0；不存在 FAILED。最后一次 deadline / stdout flush 失败会改为失败，不能只凭已出现 COMPLETE 接受。ORIGINALS 自身与其后的 COMPLETE 由外层完整 inventory 纳入。无自动重试、换 key、调参数或删失败原件。

## 5. 可说明与仍未闭合的范围

通过只说明该固定合成族中的精确联合律、CDF、边界拒绝和原件留存。它不证明自然条件律校准、future drift、共享未知行参数的全局极值、真实 h 逆数值包络、旧 32 位 Chance/Fraction consumer 接入或自然净收益。生产结果中的 DENY_ALL 及未验证标志不被该资格改写；105 位中间量也不因 Python 整数可处理而自动准入旧接口。
