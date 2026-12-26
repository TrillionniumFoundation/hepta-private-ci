# HIA 标量版本资格迹核 V1：静态合同
状态：待实现/待独立审；0 新生成 HIA、0 构建、0 native、0 数值或数据实验。
本片固定八槽、每版本一个独立参数，包含 birth / advance / read。满槽拒绝 birth；没有截断、自动遗忘、祖先映射或参数更新。
不修改 B1、CJ04、旧 A1 或默认安装；本片不证明实际 owner 接通、模型学习收益或 RSI。
## 1. 来源与实现位置
已读 A1 的两生成器、emitter、build_hia、wire、native_child、ABI；七文件 SHA 与实际旧 BUILD_INPUT 的 source_files 完全相同。
A1 现有计算没有跨版本 trace 生命周期；可复用的是 Core 构造方式、整数/RNE操作、真实三缓冲 ABI 和构建/留痕流程。
拟新增 research/cell_system_audit_20261223/version_trace_q24_v1/，所有新源独立冻结；不改旧 helper。
应用 f0 为 (readbuf,mutbuf,mutbuf)→u32；C 入口是三对 pointer/size_t，返回 c_uint32。它不是默认 scalar service，也不是 H12 的 u64 返回约定。
编译仍须用固定 ef784 的真实 B3 映像；编译 transport 读取完整 u64 及高位状态，不能和应用返回混用。
## 2. 数学对象
固定 \(Q=2^{24},q=3/4,L=16\)，\(|b_{\rm int}|\le Q/4,\ |g_{\rm int}|\le Q,\ |E_{\rm int}|\le Q+2\)。
连续参考 \(s^+=3s/4+b_t\theta^{v_t}+u_t\)，每版本参数是独立坐标；新版本 birth 的导数为零，原状态/旧导数不重置。
\(b_t=b_{\rm int}/Q,\ g_t=g_{\rm int}/Q\) 是参考中相同的精确 Q24 值。当前读出 \(\ell_t(s)=g_t s\)，不冒称实际任务梯度估计。
原 tick 对全部占用槽执行
\[
E_{\rm int}^{v,+}={\rm RNE}((3E_{\rm int}^v+4b_{\rm int}\mathbf1\{v=\mathrm{active}\})/4).
\]
先组合 3E+4b 再舍入；不得拆成 RNE(3E/4)+b。E=2,b=1 时前者2、后者3；负号对应前者−2、后者−3。
read 返回每槽 \(c_{\rm int}^v={\rm RNE}(E_{\rm int}^v g_{\rm int}/Q)\)，不推进 tick、不再次量化或修改 trace。
birth/advance 要求 g=0，输出 credit=0；read 要求 b=0。每种操作均算一次真实 f0，不能把操作分离隐去成本。

## 3. 数值边界与反例
\[
|3E+4ba|\le4Q+6<2^{27},\qquad |E^+|\le Q+3/2+1/2=Q+2.
\]
\(|E g|\le Q(Q+2)=2^{48}+2^{25}<2^{49}\)；正除数只有4和Q，负号、余数两倍、商加一均在 i64 内。
A1 rne 原注释只声明 \(|n|\le2^{48}\)，不足以涵盖本片信用乘积允许峰值。新 helper 可沿用同一运算序列，但须独立声明/证明 \(2^{49}\) 界；原文件不改。
从实际零 birth 连续衔接的每槽链，单次 trace 末RNE误差≤1/(2Q)，所以
\[
|E_{\rm int}/Q-E_{\rm ref}|\le(1/(2Q))S_k(3/4)\le2/Q,\quad
|c_{\rm int}/Q-gE_{\rm ref}|\le5/(2Q).
\]
k 是该版本出生后的原 tick 数；后式包含 credit 末RNE，不声称取等。若 g 还近似另一真实梯度，需独立追加读出误差。
退休后 E=±1、±2 可成为 RNE(3E/4) 的固定点。连续参考仍衰减，整数迹不保证归零或每步严格收缩。
从 E=2 退休，整数保持2而参考是 \(2(3/4)^k/Q\)，误差可逼近2/Q。此负结果必须保留。
这些是每槽标量界。首版保留全部现存 N≤7 个退休版本，K=N，遗漏项为零；独立信用块界为 \(\sqrt{N+1}\,5/(2Q)\)。
八槽不意味着无限采用。以后若遗忘，须另算连续参考尾界；7退休槽的无穷尾 \(R(3/4)^7/\sqrt{1-(3/4)^2}\) 不是机器精度保证。
人工构造的边界帧只验证单步范围/算术；范围接纳不证明零birth历史。完整链必须用实际原输出的 state 字节作为下一输入。
## 4. 时钟与状态
每个状态固定8槽，slot0是active，其后从新到旧放全部退休版本；空槽全部字节为零。版本编号1…v，非空时 N=v−1≤7。
birth 只在 genesis 或 active 已经至少一次原 tick 后允许；后者才将旧 active 退休。不能在同一原时钟连续 birth。
birth 不推进原 tick；旧 active 的 trace 原值移动到slot1，已有退休槽后移，全部旧 trace 不改；新slot0的E=0、注入数=0。
advance 使原 tick 加1；所有保留旧迹乘q并末RNE，只有active注入b；active注入数加1，所有退休 age 加1。
read 对输入state逐字不变，只计算当前g的credit。read不是注入，不增加age或状态mutation revision。
每版本最多16次advance；全链最多8版本、128原tick。mutation revision=v+tick，范围0…136；read不改变它。
槽元数据包括version、birth_tick、retire_tick、retirement_age、injection_count、E、kind、reserved。
active的retire_tick用u64最大值、age=0、count=tick−birth_tick；退休槽count=retire_tick−birth_tick∈[1,16]、age=tick−retire_tick。
相邻版本满足新版本birth_tick=旧版本retire_tick，最老version1的birth_tick=0；因每次退休前至少1tick，退休gap A≥1。
所有版本都保留，故 tick=各槽注入数之和；active已存在时 v=N+1。genesis只有tick=revision=v=N=0、所有槽全零。
这些是可验证结构条件；任意外部帧仍不是生产来源授权。资格器另核逐调用完整前驱字节链，未来owner另绑完整epoch/readset/原件。

## 5. 具体 ABI（小端；冻结前提案）
输入832 B，输出容量至少832 B，workspace长度必须0；应用返回u32。checked host在调用前检查非空输入/输出地址区间并拒绝重叠（含地址端点溢出），不给f0制造alias；裸f0仍以独占、有效且不重叠内存为前提。workspace为零长，不读写其指针，也不要求其有非空区间。
输入由24字绑定头、8字操作控制、72字状态组成；输出由相同24字绑定头、72字下一状态、8个有符号credit组成。每字8 B。
| 字段 | 输入word offset | 含义 |
|---|---:|---|
| magic/version/role/slots/state_width/parameter_width/fraction_bits/profile | 0…7 | magic=HPLVTI01；其余1,1,8,1,1,24,1 |
| input_binding | 8…11 | host对完整输入的绑定，计算时本字段清零 |
| context_id | 12…15 | 非零上下文标识 |
| predecessor_state_id | 16…19 | host对输入576 B state原字节的绑定 |
| command_source_id | 20…23 | 非零命令/来源标识 |
| opcode/expected_revision/target_version/reserved | 24…27 | opcode=1 birth、2 advance、3 read；reserved=0 |
| b_i64/g_i64/reserved/reserved | 28…31 | 只允许对应操作参数非零 |
| state | 32…103 | 下表的完整状态 |
输出magic=HPLVTO01；其余头字段回显，下一状态在word24…95，credit在96…103。输入/输出布局不同，不能把整个output直接反馈为input：只取实际输出state的576 B，重建下一操作控制和输入绑定。头0…7均为精确常数，8…23均是有定义的标识，没有未用位。
所有四个32 B标识须非零，但核只检查结构及回显，不在核内计算hash或给予权威。host必须独立核实际输入/前驱字节与绑定；这些字段不提供生产owner、单写者或防重放。
| state word | 类型/域 | 含义 |
|---:|---|---|
| 0…2 | u64 | HPLVTS01、version1、profile1 |
| 3 | u64≤128 | 原tick t |
| 4 | u64≤136 | mutation revision=v+t |
| 5 | u64≤8 | 当前version v |
| 6…7 | u64≤7 | K、N；非空时K=N=v−1 |
| 8+8j+0 | u64 | slot j的version；占用槽应为v−j |
| 8+8j+1 | u64≤128 | birth_tick |
| 8+8j+2 | u64 | active用UINT64_MAX；退休槽为retire_tick≤t |
| 8+8j+3 | u64≤128 | retirement_age |
| 8+8j+4 | u64≤16 | injection_count |
| 8+8j+5 | i64 | E；在[−Q−2,Q+2] |
| 8+8j+6…7 | u64 | kind=1 active/2 retired/0 empty；reserved=0 |
slot j≥v的8字全部0；genesis保留合法state头且v=t=revision=K=N=0、全部槽0。非空active count=0时E必须0。
正常birth在revision上加1；advance同样加1。target_version在birth必须v+1，在advance/read必须v；expected_revision必须等于输入state值。
read可读刚birth的零trace；genesis仅允许birth。重复输入可以产生重复输出，这是无持久状态的纯核；原件去重/提交语义属于未来host。
## 6. 验证顺序、状态转换与零写
固定返回：成功832；结构错误0xffffffff；输出容量不足0xfffffffe；满槽0xfffffffd；操作/前驱条件错误0xfffffffc；计数/L上限0xfffffffb。
顺序为输入/workspace长度→输出容量→头/独立范围→安全的状态结构关系→操作参数/expected_revision/target→L与计数上限→birth满槽。
不通过前一阶段不得读后续内存或计算依赖减法；不得用eager bool.and或select假装短路来保护不合法算术。
验证全部slot种类、零空槽、版本顺序、原时钟、出生/退休邻接、注入和、range、reserved后，才计算全部下一状态/credit。
birth在非genesis且active count=0时拒绝；active count=16可birth，但不能advance。满槽不覆盖任何旧版本。
所有输出标量在唯一写块之前准备好。普通拒绝不写任何输出或workspace；成功只写前832 B，多余输出尾部保持原哨兵。
本片不承诺坏指针、alias、并发输入修改、进程崩溃或信号中断时的原子性；这些调用违反前置条件或结果未知，不能据此重派。
资格器将保存三缓冲调用前后原件、完整u32返回、子过程终态；未知调用不当作0成本，也不自动重试。

## 7. 实现分片与资源
拟独立新增 version_trace_q24_v1，不改A1旧文件：wire/ABI约100行，Core生成器约250–350行，专用小RNE/emitter复用片段约100行，两个字面参考合计约150行。
生成器采用固定8槽展开、分阶段基本块验证；真正HIA入口只有f0，读取原3缓冲并写出完整状态。没有scalar服务替身、模型库或新的owner注册表。
构建/资格/只读产物checker分成小文件，确切源码行数与生成Core大小在文本完成后冻结；本稿的估计不作为已实现结果。
纯trace存储固定8×8=64 B；完整state576 B由64 B头、448 B槽元数据、64 B迹组成。输入与输出各832 B，workspace0不代表进程/栈/RSS为0。
占用v槽的逻辑迹仅8v B，但本ABI的实际state不会随v缩小。单次advance最多8迹更新；read最多8信用点积；birth只搬移有限元数据与迹。
新核的实际Core对象、ELF、frame/最大调用栈及加载器资源必须另验，不能借A1旧库数值资格认定已经通过。
## 8. 有限资格计划草案
拟最多256次应用f0；确切病例和顺序将在源码阶段静态冻结后由root审阅。没有训练数据、E集、参数搜索或任务收益比较。
先做真实零genesis→birth→advance→read→birth链；每一步只用上一真实返回state，不能用reference重建有利前驱。
同一原输入独立算signed整数oracle及Fraction连续参考；比较全部state/credit/返回/拒绝零写，而非只比较一个损失。
必含：新birth保留全部旧迹；每个旧版本继续传播；八槽占满后的第九birth拒绝；同tick重复birth拒绝；每版16步上限。
必含：±2退休固定点；整体RNE的奇b半格反例；signed边界；b/g越界；read前后state逐字相同；long-output尾哨兵与workspace非零拒绝。
必含：非法版本/age/邻接/count和/空槽/reserved/expected_revision/target/标识/长度。分层拒绝均核全部buffer，无缩窄断言。
人工合法范围帧可验证单步上界，但单列为“无出生历史的算术资格”；只有真实零birth链用于2/Q与5/(2Q)误差断言。
构建调用、应用f0、预派发拒绝、host原件检查分别计数；记录CPU/wall、状态字节、全部异常与确认/未知调用，失败停止。
尚无实际生成/构建/native结果；不以拟定256上限充作已完成数目。

## 9. Colab/Kaggle可行性与真实阻碍
旧A1 Colab wrapper为12,563 B，原B3 export归档1,300,028 B，映像679,927 B；旧计划单文件4 MiB/总8 MiB，展开上限6 MiB。小核文本/输入规模有望适配，仍须对最终payload实测字节。
这只说明历史输入规模，不能证明当前readiness、动态库执行权限、Linux x86_64、工具链或资源硬上限兼容；没有新的allocation/execute。
已读原B3 child：它在读取映像前将RLIMIT_FSIZE设为16 MiB。root已记录旧Colab在该设限步骤失败；本片没有重取那份失败原日志，不把转述称独立复核。
因此不能把原child无条件直接放回同云profile。可供root选择的新task-local transport必须遵守实际继承硬限，只在其允许范围内设限，并保持固定B3、三借用输入、完整u64返回与对象检查。
该transport若获准，是明确新封装源码、另立身份与失败原件；不修改旧child、不提高云profile限额、不自动切换服务。若必须原child逐字复用且硬限不足，则构建被该具体条件阻塞。
可先在兼容环境仅构建，再把同SHA小ELF及冻结源码送Colab做唯一有限数值资格；编译源/对象/库/加载器/原件必须完整绑定。此路线也须root另给GO。
没有已核的当前Kaggle可用性证据。本稿不声称可用、不启动云任务、不在ROG正式研究旁重编。
## 10. 验收边界
本片只定义有限版本迹的确定整数更新，及声明连续参考上的误差界；integer映射没有通常的精确实导数。
独立版本块、固定q、已知b/g与完整出生历史都是前提；前向漂移、真实梯度估计、迁移导数、route/direct-loss与祖先传播均未实现。
未来若接owner，仍须完整authority、epoch、原deadline、实际提交/重复/未知readback与成本；这次非持久纯核不能替代它们。
下一个版本才讨论误差预算截断与祖先map。当前默认满槽拒绝，既不清旧迹，也不通过隐藏遗忘声称无限版本能力。
