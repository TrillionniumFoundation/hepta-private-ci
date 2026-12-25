# encoder.0 32×128 入口的条件正确性证明

## 1. 对象、结论与证明边界

对象为固定 encoder0_entry.hepta 的 f0，5571 B，SHA256 b21d92447ffea7ee92546c9b3c379ac021bf31373b239573a197710535d8bc13。v1 与当前 v2 的这一文件逐字相同；全部19个 block 均在本文覆盖。来源与行号见 SOURCE_BINDINGS.json。[S1]
原 f1–f14 来自固定 finite_binary64.hepta，28700 B，SHA256 9c79fd920948720c56b1f4713c17c9eb6a23ab17338ffd6394a3795ef717313b；没有修改算法或增加 verifier。[S2]

**条件结论。** 在第2节的 Core/ABI/内存语义与 helper 合同成立时，f0 对所有有效 buffer 描述符终止：容量/数据不满足时按实际分支正常拒绝，或者返回256并发布32个按固定顺序计算的有限 binary64 字。对正常拒绝，整个 output 保持调用前字节；对成功，output 前256 B是指定结果，其余字节保持，workspace 计数为(4096,4096,32,1)。输入全部字节在所有正常返回路径不变。
其中数值等价结论依赖 f8/f13 的 RN-even 合同；若仅假设它们是总的、无外部副作用的字函数，则仍可证明控制流、范围、计数和对这两个字函数的顺序折叠等价。
本证明没有执行 Core解析、编译、SMT、Native、参考算术、模型、资格或H作业。它不证明现有 compiler 确实保持上述语义，也不证明 f8/f13 的全域 binary64 正确性。原 lowering_refinement 与外部 buffer 机器证明仍待闭合。

## 2. 明确的前提

**C：Core及ABI语义保持。** 文本被正确解析为所列 SSA/block/call；整数比较采用声明的无符号类型；u64 wrap 运算模 \(2^{64}\)，usize 在固定 x86-64 目标为64位；load/store、借用生命周期、函数调用、分支、返回及 copy_range 保持相应抽象语义。源码到 B0/B1/B2/B3、module image、原 byte ABI 的全过程都须满足此条件。仅查到源码声明不能替代此证明。
固定 d3e2c901 的 hia_program_native.py 声明 usize/isize=64；range_guard 检查 offset≤length、size≤length−offset；bulk 的 copy_range 参数是(destination,source,destination_offset,source_offset,size)，其实现意图使用 memcpy。这里仅用它确定约定，并未证明实际 selfhost 生成机器码正确。[S3]
**M：有效且隔离的内存。** I、O、T 分别是 readbuf、output mutbuf、workspace mutbuf；其描述符长度真实、存储有效，整个调用中不被并发改写。三段实际可访问内存两两不重叠，引用在调用结束前存活。普通 load/store/copy 在已证范围内无外部故障，helpers 无合同以外的内存效果。
原 hia_selfhost_child.py 分别 create_string_buffer 分配 source、普通 output、workspace，再用三个(pointer,uint64 length)调用 entry；本资格路径采用普通 output。由固定 runner、Python/ctypes 分配正确性和三个 live allocation 的分离提供这一调用前提，f0 本身没有检查指针不相交。[S4]
若违反不相交，例如 O 与 T 同址且初值非零，bInit 会先改写 O 的前32 B；随后非finite输入可正常拒绝。因此不能删除 M 后仍声称“拒绝保持 output”。

**H1：f1 的 LE 读取。** 对 \(0\le p,\ p+8\le |I|\) 且 offset及其最后字节可由 usize 表示，f1(I,p)终止，返回 \(\sum_{t=0}^{7} I[p+t]2^{8t}\)，不改变任何 buffer。
**H3：f3 的 LE 写入。** 对 \(0\le p,\ p+8\le |T|\)，f3(T,p,w)终止，只把 \([p,p+8)\) 写为 w 的8个LE字节，返回0；其余字节不变。
**H4：f4 的 finite 谓词。** 返回 true 当且仅当 \(((w\mathbin{\mathrm{shr}}52)\mathbin{\&}2047)\ne2047\)，含正负零、全部次正规与正常有限数，排除两种无穷和全部NaN。
**H8/H13：有限输入算术。** 对两个有限 binary64 编码，f8/f13 总是终止且无 buffer 副作用，分别返回 IEEE-754 binary64 RN-even 加/乘字值，允许 overflow 返回相应无穷；次正规和有符号零按该舍入模式保留。精确抵消的和为+0，两个−0相加为−0；乘法的零符号为异或。此处不要求、也不使用其非finite输入语义。
H8/H13包含其所调用的 scalar helpers 的总正确性。本文不从“源码存在”或历史165810记录推导这些合同已成立；本次有限28例也不能替代全域合同。

H1/H3/H4在 C 下有短源级论证：f1 的循环计数 t 从0至8，累计字为已读 t 字节的LE和；每次移位8t≤56且被移字节≤255，结果可表示于u64。f3每次写当前字低8位，再逻辑右移8，循环恰8次。f4右移52再以2047掩码，恰取11位指数，移除了符号位。这些论证仍依赖 C 的 byte/shift/frame 语义，不是机器实现的独立证明。[S2:f1 b0–b3；f3 b0–b3；f4 b0]

## 3. 字布局与被证明的数值对象

记 LE64(B,p) 为8个LE字节的u64字；W、x、b 是字而非宿主浮点值：
\[
 W_{j,k}=\operatorname{LE64}(I,6680+8(128j+k)),\quad
 x_k=\operatorname{LE64}(I,119864+8k),\quad
 b_j=\operatorname{LE64}(I,6424+8j).
\]
\(0\le j<32,\ 0\le k<128\)。这分别对应参数 theta.encoder__0__weight 的(32,128)行主序、128维真实输入行，以及 theta.encoder__0__bias 的(32,)；角色名与区间来自冻结 INPUT_BINDINGS。[S5]
在调用 f0 之前，qualification_io 负责固定119864 B模型整SHA、21角色及真实输入来源。f0只检查长度及其消费的 W/x/b 有限性，不验证21角色来源或其他未读取参数。

定义有限成功前缀的字递推，\(+0\) 为 u64 字0：
\[
 a_{j,0}=+0,\quad p_{j,k}=\operatorname{Mul}(W_{j,k},x_k),\quad
 a_{j,k+1}=\operatorname{Add}(a_{j,k},p_{j,k}),\quad
 y_j=\operatorname{Add}(a_{j,128},b_j).
\]
Mul和Add是H13/H8；每一步要求其结果经过H4为finite，否则立即走对应拒绝路径。这个递推固定先乘、再逐项加、最后加bias，没有FMA、重结合或tanh；不等同于任意BLAS/Torch的求和顺序。

| 对象 | 首字 offset | 末字 offset | 完整半开区间 |
|---|---:|---:|---|
| b[0..31] | 6424 | 6672 | [6424,6680) |
| W[0..31,0..127] | 6680 | 39440 | [6680,39448) |
| x[0..127] | 119864 | 120880 | [119864,120888) |
| workspace 四计数 | 0、8、16、24 | 24 | [0,32) |
| workspace y[0..31] | 32 | 280 | [32,288) |
| 成功 output y[0..31] | 0 | 248 | [0,256) |

## 4. 首部验证与初始化：b0–bInit

b0仅接受 \(|I|=120888\)；否则 bErrorLength 返回 \(2^{32}-1\)。
在长度正确之后，b1要求 \(|O|\ge256\)，b2要求 \(|T|\ge288\)；任一失败均到 bErrorCapacity，返回 \(2^{32}-2\)。
这些分支只读长度，不调用写helper；故长度/容量正常拒绝时 I、O、T 全部字节保持，workspace预填值也保持，不能把它解释成已初始化计数。
进入 bInit 时第3节所有使用区间均有足够容量。四次f3分别把T的0/8/16/24字写0，scratch [32,288)和O保持；随后进入 bRow(0)。

记 workspace 0/8/16/24四字为 \((M,A,B,C_f)\)：已返回乘法、已返回点积累加、已返回bias-add的登记数，以及完成标志。计数是u64整数，不是binary64数。

## 5. 外层不变量：bRow(j)

每次到达 bRow(v33=j)：
1. \(0\le j\le32\)，I等于初始 \(I^0\)，整个O等于 \(O^0\)；
2. \((M,A,B,C_f)=(128j,128j,j,0)\)；
3. 对每 \(i<j\)，scratch字 LE64(T,32+8i)=\(y_i\)，且该行所有输入和乘、累加、bias-add返回均已通过finite；
4. scratch尚未完成的行不作数值承诺；T的尾部[288,|T|)保持初值。

初始 j=0 由 bInit 给出。j<32时转 bDotInit；它把 k=0、acc=字0传给 bDot，保持上述内存条件。j=32时不再访问下一行，直接进入 bPublish。

## 6. 内层不变量与转移：bDot–bNext

在 bDot(v44=j,v45=k,v46=acc)，\(0\le j<32,\ 0\le k\le128\)：
\[
 acc=a_{j,k}\text{ 且finite},\qquad
 (M,A,B,C_f)=(128j+k,128j+k,j,0).
\]
前k个当前行乘法与累加都已返回并通过finite；已完成先前行scratch保持，I、O保持初值。k=0的acc为finite +0，所以初始化成立。

当 k<128，bInputs 计算 n=128j+k，以f1读 W、x并各调用f4。任何一项非finite均到 bErrorInput；尚未调用本项算术，计数不变。两项finite才进入 bMul。
bMul以 f13 计算 p，**返回后先**用f3写 M=n+1，再检查p。若非finite到 bErrorMath；若finite进入bAdd。由C/H3计数写入完整、不会破坏scratch或O。
bAdd以 f8 计算新acc，**返回后先**用f3写 A=n+1，再检查新acc。非finite到 bErrorMath；finite时bNext令k←k+1，传递新acc，得到下一次内层不变量。
因此乘法与累加分别逐项执行；某一乘法已非finite时不会调用该项累加，也不会继续读取后面的模型字。

当 k=128，bDot跳 bBias；不会再执行地址 W[j,128]或x[128]。这点来自比较严格为k<128，而不是依赖buffer动态trap。

## 7. bias、保存与外层推进：bBias–bSave

到达bBias时 \((M,A,B,C_f)=(128(j+1),128(j+1),j,0)\)，acc是有限 \(a_{j,128}\)。
bBias读取b_j并检查finite；失败到bErrorInput。成功才到bBiasAdd，调用f8得到y_j，**返回后先**登记B=j+1，再检查y_j。失败到bErrorMath。
成功时bSave只把y_j写入T的[32+8j,40+8j)，然后令j←j+1回bRow。此前的scratch不交叠，I/O不变；计数正好是新j的不变量。
B统计bias-add已返回次数；它不等于“已保存行数”在每一个中间程序点：bias-add非finite正常拒绝时B已经增加，但该行scratch没有保存。这一差别不能被完成标志掩盖。

## 8. uint64不回绕及全部字节边界

以下界仅针对f0及H1/H3的索引/计数。f8/f13内部可能有刻意的wrap位运算，不在此宣称无溢出。
在 bInputs/bMul/bAdd，\(j\le31,k\le127\)，故
\[
128j\le3968,\quad 128j+k\le4095,\quad 128j+k+1\le4096,\quad
8(128j+k)\le32760.
\]
W首字offset≤39440，末字≤39447；x首字offset≤120880，末字≤120887；bias首字offset≤6672，末字≤6679。它们均小于120888，并远小于 \(2^{64}\)。所有 int.mul.wrap/int.add.wrap 在这些地址计算中均等于普通非负整数运算。
bNext只在k≤127执行，k+1≤128；bSave只在j≤31执行，j+1≤32；bias计数j+1≤32。M/A最大4096，B最大32，标志仅0/1。
scratch末字offset280、最后字节287；header最后字节31；output最后字节255。H1/H3的p+t也均不回绕，转换到固定64位usize不截断。
未访问角色之间的空隙不被读写。readbuf全部119864 B模型与其后1024 B输入都保持；此源级事实不要求未读取字节本身是finite。

## 9. 成功发布与正常拒绝表

bPublish只可由bRow(32)进入：32行结果已经在scratch且finite；header=(4096,4096,32,0)，O仍等于O⁰。
它借用T为readbuf，将T[32,288)复制到O[0,256)，结束借用，然后以f3把T[24,32)置整数1，返回u32值256。
容量与范围已证；M保证src/dst不重叠。成功时输出恰为LE编码 \(y_0,\ldots,y_{31}\)，O[256,|O|)及T[288,|T|)保持，header=(4096,4096,32,1)。
这是完整正常返回下的发布后置条件，不是256 B硬件原子写。如果copy/loan.end/最后标志存储中trap或进程中断，本文不承诺O不变，也不把缺receipt或部分输出作为正常拒绝。完成标志1本身不能替代完整正常返回receipt。

在下表中 n=128j+k；“输入对”指bInputs消费的W/x。“bias输入”已完成该行128项。

| 正常返回位置 | u32值 | 返回时M | A | B | 完成标志 | output |
|---|---:|---:|---:|---:|---:|---|
| bErrorLength | 4294967295 | 未初始化 | 未初始化 | 未初始化 | 原字节 | 全部保持 |
| bErrorCapacity | 4294967294 | 未初始化 | 未初始化 | 未初始化 | 原字节 | 全部保持 |
| bErrorInput：输入对 | 4294967291 | n | n | j | 0 | 全部保持 |
| bErrorMath：乘法 | 4294967290 | n+1 | n | j | 0 | 全部保持 |
| bErrorMath：点积累加 | 4294967290 | n+1 | n+1 | j | 0 | 全部保持 |
| bErrorInput：bias输入 | 4294967291 | 128(j+1) | 128(j+1) | j | 0 | 全部保持 |
| bErrorMath：bias-add | 4294967290 | 128(j+1) | 128(j+1) | j+1 | 0 | 全部保持 |
| bPublish完成 | 256 | 4096 | 4096 | 32 | 1 | 前256 B为结果 |

所有正常拒绝block本身只有const/ret。此前唯一潜在O写发生在bPublish，而bPublish没有返回这些错误码的边；故在M与helper frame合同下，全部正常拒绝保持整个O。
表中计数精确性限正常返回边界。f3逐字节存储，helper返回与计数写入之间也存在程序点；trap/强制终止时header可能滞后或出现部分字写。不能据此补造已返回调用数，更不能把未观测工作记0。
例如原固定后缀控制的计数可由表直接代入：最后W非finite为(4095,4095,31,0)，最后bias非finite为(4096,4096,31,0)，最后乘法overflow为(4096,4095,31,0)；这只是条件源推导，不是执行结果。

## 10. 终止性与成功路径工作量

外层j只取0..32，内层k只取0..128；所有普通分支段有限且helpers按前提总返回。
在内层header取秩 \(R(j,k)=129(32-j)-k\)。k++使R减1；在k=128之后完成bias/save并进入下一行k=0时也减1。最后j=32的发布状态取R=0；控制段不含其他回边。结合有限阶段顺序，可得整个f0终止；遇到拒绝会更早返回。
这给出算法终止性，不给出900s、20s或任何实际CPU/墙钟完成保证；超限、信号或loader失败仍由真实执行记录判为未完成。

成功路径源码层helper调用数为：

| helper/操作 | 次数 | 含义 |
|---|---:|---|
| f13 | 4096 | 每个W×x一次 |
| f8 | 4128 | 4096项累加+32 bias-add |
| f1 | 8224 | 8192次W/x读取+32 bias读取 |
| f4 | 16448 | 每项输入对/乘积/累加4次，加64次bias输入/结果 |
| f3 | 8261 | 初始化4+乘计数4096+累加计数4096+bias计数32+scratch32+完成标志1 |
| copy_range | 1 | 256 B成功输出发布 |

由H1/H3实现还可推源码层字节load为65792、字节store为66088，加一次256 B复制；这不计helper内的全部整数指令、编译、runner、IO或CPU费用。
登记Linear口径是4096 MAC及单列32 bias-add；不能把它改称硬件FMA数量或全资格成本。本文不推导任何速度优势。

## 11. 仍需独立提供的前提与证据

1. f8/f13及其scalar依赖对有限binary64全域的RN-even、±0、subnormal、overflow、总性与frame合同；有限case只能检验给定点。
2. 固定compiler/自举链/链接/loader到实际image的语义保持，包括u32零扩展返回ABI、resource借用、memory bounds、调用约定；本文源中顺序证明不能代替 lowering_refinement。
3. 外部三buffer的真实有效长度、pointer range、非重叠、生命周期及无并发改写；原runner的单独分配是实际调用设计证据，仍须对应到本次真实receipt。
4. 当前输入确为已绑定seed7103/原首行及21角色父模型，由实际输入来源门和完整SHA提供；f0不提供来源认证。
5. 实际终态、输出完整性、预算、异常与中断留存，由原执行链/Root核验；本文不增加verifier、owner或新的执行gate。
6. 本文只覆盖encoder.0仿射字运算；没有tanh、后层、策略、四模态或NDU收益结论，也没有与Torch/BLAS逐位相等的证明。

SOURCE_BINDINGS中的实际源文件已只读完整取回，冻结f0/库均与原v1相等。以上所有数值是源码常量或符号推导；没有执行任何资格或模型。
