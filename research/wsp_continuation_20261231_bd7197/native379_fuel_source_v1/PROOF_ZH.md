# 原379固定燃料优化：逐项等语义与静态成本上界

## 0. 状态与来源

本稿绑定原 Core 449248 B / SHA256 671d8b2aa779b0eb3e794e567949a519250e72071a8b6568374c57a5f9bae4c8（Git f639256ac57c064268362f8798e5070fe464d56a）和原21病例4a5714eb17bf7cf3ca9b887205fa9914af0dad39。原R2生成真实成功由Root保管；旧Core的10M燃料阻断材料为tree14c568813a38c0f84f187770e08db87ede678d04，旧文件不变。新优化器仅源文，未调用、未生成新Core、未编译、未执行VM/native、未运行参考或fixture。

优化器输入必须是上述完整原Core，由未来owner逐字哈希绑定；函数内部的20名字/模块/模式检查不替代这一完整身份。只替换protected_row2432、parent_budget2432、guard379_field_u2432_v1三个函数；原17函数对象原样保留，包括三个独立溢出病例入口及其被调函数。增加add3_bins2432、add5_bins2432、normalize_bins2432、prepare_coefficients379四个内部函数。新模块为protected_original379_u2432_fuel_v2，共24函数，无Core exports。业务entry与4个既定foreign-buffer入口名称、参数、extent、返回状态不变。

优化的是精确整数实现，不改变原379行、48列、354保护、原父预算、完整TINY、原F32/F64域、21病例、固定SDK10M fuel或任何实际接受权。17保留对象与新7函数必须由生成后独立derived-Core审查逐字/逐块核验。

## 1. 保护式逐项等价

记D=2^53-99，K=1223。原field_structure379已经对candidate/current/parent验证有限F32、两行数值中心对称；candidate/current原old48仍逐bit相同，parent posterior仍数值0。令candidate的第二行权重w_j=w1_j，则w0_j=-w_j。原行sign s=(-1)^sign_bit，原h_j，margin mu>=0。

原两个有符号项为s h_j w1_j与-s h_j w0_j，数值均为s h_j w_j。设t_j=2^K 2 s h_j w_j，P=sum max(t_j,0)，Q=sum max(-t_j,0)，M=2^K mu。原保存左右整数为
    L=D P,
    R=D(Q+M)+99(P+Q)+196 D 2^149.
中心对称只合并同列两个精确项，不合并不同列，不改变绝对包络或原符号。

每个正t直接向左加D t，向右加99 t；每个负t向右加(D+99)|t|=2^53|t|，左不加。margin另向右加D M，TINY另向右加196 D 2^149。因此逐整数、逐原行的L/R与原程序完全相同，不只是最终布尔相同。原比较L>=R保持；数学false仍计算及保存全部354行。

F64 h=m*2^(q_h-1074)，F32 w=n*2^(q_w-149)且尾数非负。绝对t的格点整数为(m*n)<< (q_h+q_w+1)。m<2^53,n<2^24，尾数积小于2^77。原feature域使q_h<=1022，q_w<=253，故保护shift<=1276；负项再加53，仍<=1329。没有执行浮点乘加、舍入、下溢或梯度。

## 2. 零、解码与完整拒绝

原官方329f runtime对于int.shl.checked先检查移位数，再对左移结果按u64 wrap。因此(raw_h<<1)==0恰好识别+0与-0两字，除此没有其他raw字被识别为零。这两字在原decode64中都数值0，允许于feature与后24非负q，贡献恒0。因此这条分支可以直接进入下一列；仍不改输入原字。

非零h按原字段提取exponent/fraction/sign。完全保留原range：
    exponent<1023 或 exponent==1023且fraction<=9007.
它蕴含有限性。后24列仍要求sign0；非零负q拒绝。随后使用与原decode64相同的n和q公式：subnormal n=fraction,q=0；normal n=2^52+fraction,q=exponent-1。原域与非有限拒绝没有放宽。

candidate第二行48个F32尾数及(sign | q<<1)在原field_structure成功后一次缓存。原decode32本身不改。每行先验证h，即使该列权重为0也不会跳过非法h/range/negative-q；只在合法h后跳过零权重乘法。margin仍调用原decode64(policy1)，sign_bit仍要求0/1，row ordinal/reserved仍由原入口检查。所有RMS仍在全部保护后调用原decode64(policy2)并要求严格正。

格式错误返回1、输出逐字不动的路径原样；不支持返回2、整输出discard的语义保持。unsupported scratch和当前未完成行的写入顺序可以不同，不声称旧/新非零状态的完整buffer相同。此前已完成行比较整数相同；其内容也不产生部分接受权。三个helper-only溢出例的函数及依赖原字不变，故其完整手写失败buffer语义亦不变。固定同artifact两角色的VM/native观测相等仍必须逐例满足，不能用discard绕开该门。

## 3. 三个32-bit digit的77-bit乘积

取B=2^32，m=m0+B*m1，m0<B,m1<2^21，n<2^24。代码计算
    u=m0*n, v=m1*n+floor(u/B),
    d0=u modB, d1=v modB, d2=floor(v/B).
由展开，m*n=d0+B*d1+B^2*d2。u<2^56，v<2^46，所有u64 checked中间量安全，三digit各<B。product53x24只是作者级发射助手，不是新宿主数学输入；真实运行乘法仍是Core整数指令。

timesD采用D=(B-99)+B*(2^21-1)。对每个normalized digit d<B及0<=carry<D：
    z=d*(B-99)+(carry modB),
    next=d*(2^21-1)+floor(carry/B)+floor(z/B),
    out=z modB.
z <= (B-1)(B-99)+(B-1) <B^2；next=floor((dD+carry)/B)<D。归纳三个digit后，剩余carry拆成两digit，得到完整五digit乘积。所有u64加乘都安全，没有隐去高位。times99同理carry<99，z=d*99+carry<99B；得到四digit再显式补第五零字。margin使用同timesD，原53-bit尾数先拆两digit并补第三0，完整计算D*marginMantissa。TINY先在u64算196D<2^61，再拆digit与左移149；不替换为0/1。

## 4. 冗余bins与一次完整归一化

每一bank有76个u64 cell，cell的位权是B^i。它不是每cell一个u64 limb。add3/add5接收3/5个normalized digit及shift，分whole=floor(shift/32)、r=shift mod32。每个输出digit为
    ((d_i<<r) modB) | floor(d_(i-1)/2^(32-r)),
缺失端点digit为0。r在[0,31]，真实右移在[1,32]；两项位域不重叠，OR等于加。该计算给出准确n+1个normalized移位digit，再逐cell checked加到bins。它没有逐项执行宽mul/shl/carry循环。

add3只允许shift<=2299，最大写索引floor(2299/32)+3=74<76；add5只允许shift<=2194，最大索引68+5=73<76。base只允许128或736。指针均checked usize；两bank为[128,736)、[736,1344)，不相交。

每个保护bank最多48个feature贡献；右bank另有margin与TINY，最多50。预算bank最多96贡献。因此每cell<=96(B-1)<2^39。归一化递推x=cell+carry，digit=x modB，carry=floor(x/B)保持carry<=95且x<96B；绝无u64 overflow。每次处理两cell组成一个little-endian u64，完整写38个limb，最后要求carry0，否则状态3。所有各digit非负，归一化保持精确整数和。

## 5. 原父预算等价与宽度

对每列原parent第二行p_j，居中后预算是2R_j|w_j-p_j|。缓存没有重锚到current。有限F32的absolute raw word顺序与数值绝对值顺序一致，包括两个零符号都映到0。

若sign不同，绝对差为|w|+|p|，两个稀疏项均入正bank。若sign相同，较大幅值入正bank、较小幅值入负bank；相等可按固定larger=true分配，两项精确相消。每个贡献由RMS尾数53bit乘weight尾数24bit并shift(q_R+q_w+1)形成，shift<=2045+253+1=2299。全部48列后分别完整归一化正/负bank，再原sub2432算正和减负和。每列差非负，故总正和>=负和，不存在错误借位。

两bank分别受2 sum R_j(|w_j|+|p_j|)界定，格点整数均<2^2383；不能把相消后的小cost界错误用于各bank。得到的cost逐字等于原C*2^K。右阈值先清零38limb，再第19limb置512，等于2^(64*19+9)=4*2^1223。原<=比较不变，原parent old块不同正例仍cost2，而不是0。

保护L/R沿原证明：P,Q,V格点<2^1359；margin格点<2^2247；右侧<2^2302；预算各非负bank<2^2383。均严格小于2^2432，因此内部完整域无overflow。新辅助的状态3保留为拒绝门，不用于放宽范围。

## 6. 缓存、写集、全部输出原字

两bin bank只占[128,1344)。完整left/right落在原reg5=[1648,1952)、reg6=[1952,2256)。缓存48*16B位于[3328,4096)，行计算不写此区。准备decoder临时区3200；margin3224；预算RMS3248，均在缓存前。原未改变的save_comparison2432从原reg5/6复制全部304B到同一355个640B记录，record ordinal/kind/status字段不变。

原入口先完整清零231296B输出，保留原header/structure/ordinal/record/进度流程；仅在structured成功之后插入一次prepare_coefficients379。成功结束仍原zero_words清零[128,4096)全部scratch与缓存，并把104置0，completed置1。因而完整成功output每个字节与原参考合同相同。immutable input一字不写；SDK仍要求真实distinct backing借用/输出独占。

保留的shl/mul/add及旧unused内部函数可以使用其原scratch；新业务路径不调用旧accumulate_product/accumulate_cost。它们继续存在但没有进入本新业务call graph。三个独立helper病例使用各自buffer，不与整字段缓存共存。

## 7. 固定329f VM计步与解析上界

固定service对该foreign-buffer reference传steps=10000000。_Machine.invoke入口1tick，每个op1tick，每个terminator1tick；嵌套call另计被调入口/内部。以下不是wall/CPU估计，也没有运行Core。

原对象精确成本或上界：zero_words(n)=10n+7；load_word32=16；decode32<=41；decode64<=62；copy2432=464；sub2432=811；cmp2432<=502；save_comparison2432=952。新源码手计：add3_bins=63、add5_bins=87、normalize_bins=1165、coeff准备<=4280。具体生成Core须再核完整block/call/loop边界；下表给留有余量的合成界。

- 单保护入口<=24000：全非零正项是成本最长分支；手计每列<=321，零分支更短；152-cell清零、margin/TINY、两次normalize及完整cmp均已计入。每行仍48列。
- 每次保存完整比较<=1000，共355次；预算比较也计一次。
- 主入口每保护额外op/term<=64。
- parent_budget完整48列<=27000。
- field_structure全部48+12检查<=18000。
- coefficient准备全部48列<=4600。
- 主入口其他本地op/term<=1000。
- 完整输出清零与末尾scratch清零共294094。

由此整个完整字段上界
    354*(24000+64)+355*1000+27000+18000+4600+1000+294094
    =9218350 <9250000 <10000000.
声明上界9250000保留750000 fuel余量。此界对整个受支持整字段域成立，不依赖21例恰好稀疏。提前unsupported/format不能增加完整路径成本；三个旧helper病例另按原固定bounded循环核，不经过354行。单次VM是每个case的上限，不把42case累计tick与单次10M混同。

生成阶段只能生成源码和检查这些静态条件；最终derived review必须读取新Core全文、核17保留对象、24函数/无exports、4内部helper、3替换体、循环38/48/354、原21例不变及上述块计数。任何不符合都保持qualification false；不能通过提高fuel、删除case、切换selector、跳过baseline或修改SDK来处理。

### 7.1 从静态block cap机械合成，不把手计值当cap

shape checker除了逐块核actual operations<=cap，还直接对这些cap、完整call顺序与已核CFG计算路径上界。每块权重为cap+1（terminator）加全部被调函数上界；每函数另加入口1。已冻结旧helper界沿原对象身份继承。对唯一循环header h、上界n，去掉唯一backedge后分别求true与false分支的最长路径；循环上界为
    (n+1)*weight(h)+n*longest_true_to_header_or_ret+longest_false_to_ret.
这对提前失败保守：即使失败路径只能执行一次，也按n次最长body路径计价；所有权重非负。原已核初始化0、每次+1、索引透传、条件j<n、无其他CFG cycle，使该式覆盖所有路径。计算顺序先callee后caller，不假定目标执行时间。

机械cap结果为：add3<=69，add5<=93，normalize<=1245，prepare<=4523，protected_row<=21690，parent_budget<=26406，完整业务entry<=8396239。21690比只计正常结束的较紧21678多12tick，来自上述对提前失败尾部的保守组合。它与较紧源码手计63/87/1165不同，不能混标成同一种计数。

checker硬核全部合成结果和21690<=24000、26406<=27000、4523<=4600、8396239<=9218350；再核9218350<9250000<10000000。上述8,396,239是用声明cap组合出的更紧整入口上界；对外仍保留原9,250,000声明门，不减少21例或改变执行限额。

本次准备只对冻结cap字面量做了一次元数据算术交叉核对；未调用optimizer、shape checker主体、Core interpreter、参考函数或任何fixture。未来一次生成将对实际生成Core运行shape checker，因此仍须实际shape报告及独立全文derived review。

## 8. 后续唯一执行与原始输出边界

旧449248B Core及其blocked gate永久保留，新Core具有独立source/generation身份，不能宣称与旧Core逐字相同。新优化器将精确旧Core作为输入，只做确定性IR转换；新增transform_calls=1，原旧数学author不再重跑。这不是SDK、verifier、VM、native或fixture调用。

后续仍固定21例、2compile、42VM、42native、同artifact双role和正常profile。独立完整支持域oracle/两个format哨兵/三个helper字节oracle保留；6个unsupported只有discard合同，不伪造独立完整scratch oracle。每个VM/native runner入口先记attempt；完整原return对象先落盘，再按官方_value_observation投影，prepared native逐原函数/参数/顺序与本次baselineVM投影绑定。原stdout/stderr若从正常runner frame观察，应保存原bytes与身份而非把return内hash称为原stdout；raw backing buffers另有严格保存门，不能把hash观测叫原生输出原字。

本包不签实际CPU/wall适用性或提速，不引入新parent/current/field、solver、score、RNG、模型或接受权。原node/lib/SDK/输入物理身份、生成后Core审查、完整环境metadata、Root单次admission及外部终态仍是不同门。
