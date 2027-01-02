# 原保护与原父预算的 u512 原生入口草稿

新 author 仅通过 JavaScript 语法检查；尚未调用 author、生成 Core，尚未进行 Hepta parse/verify/compile、SDK、VM、native 或实际数组资格。正式数学独审针对 Root 的 R2 引理，见 MATH_REVIEW.json。当前没有执行准入。

## 1. TINY 不需要作为1074位分母进入受检域

令 D=2^53-99。原保护为 sI-mu-99V/D-196/2^1074>=0。若固定2^-432网格覆盖全部非零h_j*w_rj及mu，U=2^432(sI-mu)、T=2^432V是整数；原条件严格等价于 D*U-99T>=1。阈值1保留TINY，N=0仍拒绝，没有放宽原guard。

新Core author写了两个业务入口：原始F64特征、mu字与F32字段字进入原生解码，不接受客户端给P/Q/V、系数、K合格布尔或已知答案。宿主packet代码仅拼接原字和已绑定sign。

## 2. 解码与可检查域

幅度域：字段和parent绝对值<=2^16，mu在[0,2^16]，RMS在(0,2^16]。F64 normal尾数加2^52、k=1075-exponent；subnormal k=1074。F32 normal尾数加2^23、k=150-exponent；subnormal k=149。移除共同2因子，直到k=0或n奇数。该幅度域使n可装u64。内部零规范为sign=0,n=0,k=0，原字不动。

行入口另查原F64特征范围：exponent<1023，或exponent=1023且fraction<=9007；这是原1+2e-12允许词边界。2^53/10^12=9007.199254740992，最近整数9007；与精确1+2/10^12比较得到相同的可接受F64词集合。后24个q非负。两行逐列精确居中。

每个非零乘积要求kh+kw<=432，mu要求kmu<=432；预算用kd=max(kw,kparent)，非零差要求kd+kr<=432。零项无需指数尺度，但仍查有限/幅度/居中/RMS正性。未对真实354行检查这些前提；不在域内返回DOMAIN_UNSUPPORTED，不能声称原数学保护失败。使用未最小化指数是更严格的资格条件，不改变获资格输入的精确决定。

## 3. 无signed大整数的计算

96项s*h*w1、-s*h*w0按符号分入P,Q，V=P+Q。缩放后P_i,V_i<2^456，(Q+mu)_i<2^457。比较 D*P_i>=D*(Q+mu)_i+99V_i+1，两侧和全部中间值<2^511。只需原mul_u64、add512、copy512、cmp512，无一般512乘512、GCD、除法或sqrt。任一溢出返回使整次输出无效，不能消费取模值。

当前与parent都居中时，原差分RMS L1=两行物理L1=每列2*r*|w1-p1|之和。父字段不重基线。kd<=149、差值整数<2^166、乘RMS尾数和2的中间值<2^220；最后成本<2^472。预算精确比较 C_i<=4*2^432，不做浮点差值。

## 4. ISA、移位与写集

旧9个helper从固定原Core函数对象复制，旧NDU业务入口不复制。Fn构造器沿原作者文本。新shl512_bounded把shift<=432分成至多7个step=min(remaining,63)，每步调用原mul_u64乘1<<step；真正u64移位始终0..63。F32双词提取只移0或32；IEEE掩码提取固定23/31/52/63位。原mul_u64每次16个base2^32步，原add/sub/cmp为8个u64 limb。没有新增opcode、128位类型或浮点指令。生成后的类型/CFG/借用/后端资格仍须独审和官方验证。

输入readbuf和新1024B scratch mutbuf必须通过正式borrowed-buffer契约绑定不同backing与独占output身份。Core无宿主指针操作，不能仅靠length自行验证物理别名；不接受caller no_alias布尔。唯一写集[0,1024)，decode record最高写到951；权重、parent、特征原字只读。

返回0表示完整数学计算完成，此时math_pass为0或1；1为shape/header拒绝；2为域/结构不支持；3为算术溢出。非零返回全部丢弃scratch。shape/header通过后先清零scratch/completed；仅最后完整返回0置completed=1。失败scratch可变化，但稳定输入/parent必须原字不变。shape/header拒绝发生在初始化之前。

该核仅实现精确signed-lower和原父成本。原certify额外核真实两个F64 dot之差的误差包络，仍须独立保留。old24不变、四词模板、354原角色/sign/mu、完整容器、实际缓冲身份和AlwaysRestore由原权重事务闭包绑定，不因本核返回而自动成立。

## 5. 静态循环成本

单row：48列、96乘积、49次F64解码、96次F32解码；规范化至多49*52+96*23=4756次halving。原mul_u64最多96*(1+7)+7+3=778次，即12448个base2^32步；add512最多100次；最终cmp512一次。mu缩放已计入。零项只减工作。

单budget：48列，192次F32和48次F64解码，规范化最多6912次halving。每列对齐两个F32整数最多3+3次移位乘法，再乘RMS、乘2、最终移位最多7次，共15；加最终预算常数移位7次，mul_u64最多727次/11632个base2^32步。每次比较或加减都是8-limb有界循环。无递归或搜索。

以上不是完整Core指令总数，也不是已实测CPU/wall。应先生成、统计真实Core，再冻结正式资格与实际行范围。Session.evaluate(built,built)的baseline/candidate各跑一遍；不能沿用旧NDU18次账或把一个case当一次VM/native。当前新目标调用全0。

## 6. 超域处理和更宽limb备选

若只是网格超过432，现有源码不获资格。独立合同可用有向舍入构造充分的正证书，但灰区必须NOT_PROVEN；不能把该保守程序当原保护可行集的等价判定。当前源码不实现这种舍入分支。

保留幅度界但覆盖所有F64分母，共同K<=1074+149=1223。margin保守界<2^(K+79)<=2^1302，budget<2^(K+40)<=2^1263；统一21个u64 limb（1344位）足够。若还放开幅度到原finite类型全域：|w|<2^128、|h|<=2、mu<2^1024、r<2^1024。V<2^136；含mu的margin比较可保守界于2^2302内（36limb/2304位）。每项预算<2^1153，96项总<2^1160，K=1223后<2^2383；38limb/2432位可统一覆盖。K=1223时TINY整数阈值<2^210，反而不是主导位宽。

这是共同整数表示的充分宽度，不是任何算法的空间下界。推广须把原helper固定8/16循环、buffer布局和carry证明全部重封并过新资格；放开幅度时，当前u64 numerator解码记录也必须改成有符号指数配合宽位移，不能复用本包的有限幅度decoder。本次只实现u512受检域。

## 7. 真正来源/API和下一实际门

固定Hepta源码commit329f2fa161091262ae6f24bff91256a66047e4f5。旧实验source/author_core.js与source/ndu_conditional_bound.core.json在CI tree b404fa9881d32b429bf783a1bf5035f8a8ca607a。helpers对应zero_words/set_u64/copy512/get32/put32/add512/sub512/cmp512/mul_u64。原200B NDU输入、704B输出及旧业务magic不能直接承接本包，必须独立ABI/magic/工作量。

沿旧source/qualification_phase.py的正式路径：Session.client.result(hia_artifact,source.kind=path,expected_sha256,max_bytes)捕获已冻结Core/工作量；hia_context绑定真实profile/预算，hia_candidate import core-json；Session.verify、emit、encoding、evaluate(built,built)；Session.read保留实际measurement/cost/ELF。path捕获不可改成超限inline文本，profile上限不自动调高。旧资格测得的是buffer SHA，不自动保留raw native bytes；若新消费者要以输出pass位作实际决定，必须通过正常buffer/lease接口取得并绑定真实输出字节，不能Python重算代替。

本包没有输入owner或dispatcher。下一步依次是：独审author和ABI；Root授权一次metadata生成Core并核9继承helper；官方源/环境资格；绑定当前两字段或新真实候选及原354行/parent/RMS；逐字资格；再冻结唯一native范围。两表示的业务范围为708行和2个原父预算，不能被几个边界toy替代；固定329f workload.v2每组cases最多512，故710不能合并成一组。预定按两表示分为两个subject，各354行+1预算=355例；分别evaluate(built,built)对应4次compile、4个VM batch/1420 VM调用、4个native batch/1420 native调用。独立边界资格及未来lease读回另立scope。

直接包原F32/F64字有助避免在Python离线生成整型系数再把它冒作原权重消费。JSON来源的旧24特征/mu/RMS须按已冻结原CPython解码/pack路径保全实际F64字和摘要；不重新生成feature，不读新标签、不重score、不改parent。
