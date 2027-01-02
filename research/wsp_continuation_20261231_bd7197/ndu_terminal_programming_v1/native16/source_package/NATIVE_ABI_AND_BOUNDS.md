# 原生 NDU 端点比较器：ABI、位宽及接线边界

本文件对应新 author_ndu_compare.js 与 generate_core.js。它们是可部署的生成源码。初稿后 Root 另授权一次 V8 源构造，已实际调用作者一次并保存746320B Core（SHA 3a5f32c5c4df196a97c541f4fda52416684fc1801fb5c47cda028800294b6c95），27块入口模型903906 ticks。Node生成脚本未执行，HIA编译、VM、native均为0。Python新28项实际结果和这次源构造均不计为原生资格。

## 1. 输入域与共同目标

入口 ndu_terminal_gap_q64_v1(readbuf, mutbuf) → u32。两个参数必须来自不同 backing，input 精确 120 字节、output 精确 4096 字节；调用方不得以读写别名绕过此条件。Core 本身没有指针等同性观察。

输入为 15 个 little-endian u64：
前四词依次为 0x3144474e、1、2432、11。
随后 11 词依次为 sgn,a,b,c,d,e,f,v0,w0,v1,w1，表示
ell = (-1)^sgn a/b，beta=c/d，Delta=e/f，V0=v0/w0，V1=v1/w1。
sgn∈{0,1}；a=0 时必须 sgn=0；b,d,e,f,w0,w1≥1；其他词允许 0。
所有词均≤2^64−1。分数无需约分，因而相同数学端点可有不同输入字节；实际任务仍须固定完整字节与摘要。
V0,V1由输入表示为非负，Delta>0，beta≥0。共同目标不允许候选单独换 beta、Delta 或单位。

返回 0 表示格式和算术成功；返回 1 表示格式拒绝，output 原字不变；返回 3 表示算术 helper 报错，output 可为部分工作状态，必须丢弃。成功的 4096 字节全部确定：先清零，再写 8 个 u64 header，其余 4032 字节为零。
header 为 0x314f474e、1、2432、1、relation、branch、0、0。
relation=0/1/2 分别为精确相等/候选严格改善/候选严格变差；branch=0/1/2/3 分别为 beta=0、ell=0、T≤0、最终多项式比较。
不返回浮点近似 J，不把 equality 变成容差区间。

## 2. 清分母与分支

非零 beta、ell 的正分支设置
U=f b² c² e v1 w0，V=f b² c² e v0 w1，W=a² d² f² w0 w1。
负分支交换 U、V 所用的 v0/w0 与 v1/w1。
U≤V 或 U−V≤W 恰好涵盖 T≤0；此时改善符号直接与 ell 相同。
只有 U>V 且 U−V>W 才进入末次平方比较，保证平方前的符号条件成立。

设
P=U²+V²+W²+2VW，
N=2UV+2UW+4R1+4R2，
R1=a² d² f² b² c² e² w0² w1²。
正分支 R2=a² d² f³ b² c² e w0 w1² v0；
负分支 R2=a² d² f³ b² c² e w1 w0² v1。
正分支 sign(D)=sign(N−P)，负分支 sign(D)=sign(P−N)。

每个单项展开成 u64 因子的顺序乘法；不调用宽整数×宽整数，也不需要浮点或 sqrt。独立 Python 多项式参考与直接有理根式判号分别实现了这两个表达式；原 13 个成功比较病例的完整 4096B 预期已保存。

## 3. 1028-bit 数值界与 2432-bit 容器

U,V,W 各含 8 个 u64 因子，故均<2^512。
末级每个不含系数的单项含 16 个 u64 因子，故<2^1024；常数系数至多4。
P 的系数和为5，N 的系数和为12，所以 0≤P<5·2^1024<2^1027，0≤N<12·2^1024<2^1028。
这是 magnitude<2^1028，即 bit_length≤1028，不能写成 bit_length<1028。
所有积的前缀、非负部分和与已证明非负的 U−V 也在该界内。因此合法 Q64 输入不应触发 2432-bit helper 溢出；返回3仍作为硬拒绝保留。
此证明不覆盖 Python 原型允许的 2048-bit 每分量，也没有将其全部提升为原生可接受域。

scratch 使用 7 个 u2432 槽，每槽38个u64/304B，offset=128+304r，r=0..6；最高端2256B，处于4096B输出内。只有固定 header 与该工作区被使用，成功最后完整清零后再写 header，故不存在工作区残留成为输出身份的问题。


## 4. 复用 helper、成本模型与实际状态

完整旧 Core 为 449248B，SHA256 671d8b2aa779b0eb3e794e567949a519250e72071a8b6568374c57a5f9bae4c8，Git blob f639256ac57c064268362f8798e5070fe464d56a。复用前9个完整函数对象：zero_words、set2432、copy2432、get32、put32、add2432、sub2432、cmp2432、mul2432_u64。它们的规范 JSON 摘要为 5810f916c2887744c3ba6a6c091eed6902d653da85e487fb124a5c80900c627d。
新构造器不修改旧对象；只新增一个27块无环入口，最终10函数，无 public exports。

按“每次函数进入、每 op、每 terminator 各一 tick”约定，helper最坏界为 zero_words(512)=5127，set2432=392，copy2432=464，get32=16，put32=23，add2432=sub2432=811，cmp2432=502，mul2432_u64=5489。mul 的76次循环包含 get32/put32，不能只数表面 op。
最重多项式路径最多160次mul、13次set、1次copy、1次sub、8次add、3次cmp及两次完整clear；helper合计上界902859 ticks，新入口自身另计。生成检查按实际27块DAG逐条取最长路径，要求合计<1000000。
这是给定计数约定下的源码界，非已观察VM执行；正式执行须绑定实际VM计数实现。fuel充足也不保证外层墙钟充足。

generate_core.js 是独立Node源码入口：固定旧Core、author全SHA与稳定FD/路径前后身份，受限JS context只调用一次makeProgram；随后检查继承、ABI、无exports和成本，create-only写Core/intent/result并fsync/readback。源码工作界10s，Root仍须独立绑定20s外层/256MiB包络及Node身份。失败保留原目录前缀及stdout/stderr，不能由缺RESULT推定作者未被调用。
Root另授权本轮可作V8源构造/形状检查；其真实调用与产物若完成将另列generation事实，不冒用Node入口的执行或资源记录。任一方式都不是HIA解释或native运行。

## 5. 端到端接线的剩余边界

原生wire只有端点有理数，不含金融来源。实际owner须关联原始kernel/语义版本、已验证p/q/muC/nuC、g0/F/h、端点wire及真实Core/VM/native完整返回；任一层失败不得采用字段。
Python的十个身份摘要只能限制已声明版本，不能证明部署中law确实未变。目录stage身份变化也不等于新金融law。
矩缓存风险偏好无关，可显式重用矩计算另一beta/Delta目标；但旧目标改善结论不能跨目标复用。

下一层最小原生接线可固定n≤8、m≤4：在独立清分母位宽域验证两侧逆残差，再计算H=NB、Z=N(KH+L)与混合矩。可验证外部提出的N，无须先实现一般原生矩阵求逆；所有残差必须实际原生计算。
该层尚未实现，不能把Python逆/矩计算包装成原生完成；还缺一般分母乘积静态界、有号累加与有理比较ABI。当前Q64算子不覆盖Python2048-bit分量域。
state充分性、随机费用二阶矩、终值支付可控性与固定policy条件均需独立事实，不能由算术资格代替。

## 6. 固定16例下一资格接口

13个合法比较沿本次已运行Python新例的输入身份和独立完整输出SHA；另3个固定格式拒绝为短输入、零分母、负零。可以从手写词/输出header与零填充重建完整字节，并逐SHA对回已保存13项，不能把重建称为先前raw字节已保全。
每例output初始fill=0xa5；format返回1必须output全原字不变；成功返回0必须4096字节与独立expected完全相同，输入亦不得变。
同artifact两role的下一提案固定2compile、32VM、32native。只构造冻结bytes不重算dot/模型/旧12例。实际新native未准入，Root独占；完整backing/runner返回保管是执行要求，不能仅hash比较冒raw custody。
