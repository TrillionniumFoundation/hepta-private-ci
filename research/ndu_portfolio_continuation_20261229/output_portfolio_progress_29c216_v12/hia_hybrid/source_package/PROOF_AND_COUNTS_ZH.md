# 接线正确性与有限规模

## 一、数学父不变

父固定正例域：计数权重p_i=c_i/Σc，正质量支持上h>0、β≥0、v_i∈[L,U]，并以outward guard证明β(U−L)<1。零计数原子照旧保留输入、在moment中略过。

signed密度 r_i=1−β(v_i−m)/sqrt(1+Var/h) 满足 r_i≥1−β(U−L)>0，因此此域G0=G+。原值为
G=m+hβ−βsqrt(h(h+Var))
 =m−βVar/(sqrt(1+Var/h)+1)。
源码保留原 rationalized 计算链及现金费用区间外减，没有改变γ=1现金平移语义。guard无法证明时保守拒绝，不把真实合法但未证明的输入叫错误数学对象。

## 二、邻数替换

对非NaN binary64原字u，next64按符号与方向做无符号整数±1；±0进入最小正／负subnormal；朝外的±Inf保持，朝内的±Inf落最大有限字；NaN及非法方向返回固定qNaN。ABI与26-op HIA原源／实际对象已固定。

C仅调用向±Inf的扩大，加一个环境probe +0→+1。hybrid宏在先include math.h后启用，父C的math.h include guard不受宏改写；原C逐字include而不是复制重写。每次真实对象返回转回double并进入原数值链，绝无host nextafter fallback。不保留errno/fenv异常副作用等价；原父没有把这些副作用当作数值结果条件。

新reader独立采用整数位规则，不调用next64，不调用math.nextafter。连续序号／case顺序／唯一(case,node,site,direction)防止遗漏和重复归属。它消费全部记录；每个interval扩大返回必须接回原节点lo/hi，square/sqrt的零clamp按精确Fraction核。guard的三个返回接原保存guard；保守拒绝时核width/product/margin有理不等式。环境probe也必须是首个记录。

C函数实参求值次序不固定，因此同node的上下两次扩大不强行排序；方向和site仍唯一，guard三条独立statement则要求连续且有序。这保留ISO C实际ABI而非错误地假设从左到右求值。

## 三、完整保存而非独立重算

原reader负责数学trace：pairwise Var与端点平方检验不用构根；原8变异完整base+patch注册保持。新reader先完成该原链，再核调用流。在新HYBRID_RESULT之前出现失败，即使留下旧RESULT passed也不能称hybrid通过。全source/object/input、编译与原程序退出0、完整stdout/stderr和两个trace的稳定字节，由执行计划规定的root外层独立接链；仅header的对象SHA字符串不能证明实际链接了该对象。

## 四、源级计数

设一个实际admitted case有m个正计数原子，m≤16。每endpoint：
- 两个初始化literal；
- mean每原子5node；
- mean intersect 2node、variance初始1node；
- variance每原子7node；
- spread/cap/intersect/radicand/denominator/penalty/raw/final共21node。
故每endpoint恰26+12m node；两endpoint后最终fee减法另3node，共55+24m≤439。

每endpoint至多20+16m次neighbor：mean每原子6、variance每原子至多10、常数链至多20。两个endpoint＋最终sub两次＋三个guard，总≤45+32m≤557。固定44case即使全以最大admitted图计，至多19316node、24509次neighbor（含一个环境probe）。拒绝case更少；这些是源推上界，不是新actual计数。

40000次调用硬帽对应最大不可退款trace预留：
512 + 40000×256 + 256 =10240768 <10485760 B。
固定case结构更紧：512+24509×256+256=6275072 B。每条真实call格式严格小于256B，begin≤512B、footer≤256B；无完整日志裁剪。

每node JSON行≤256B，case id≤32 ASCII、节点id≤10000、两个word均16hex。44case最多每case5条非node行，加begin/complete，共222条，每条≤512B。因此数学stdout≤19316×256+222×512=5058560 B<5MiB。父parse仍保16MiB硬帽，不用实际成功大小反推。固定输入必须按原pin进入；本计数不外推任意替换输入。

父reader两个JSON输出各仍用128KiB读取门，新两个JSON各≤16KiB；它们失败不会成为hybrid成功。root外层仍对所有raw文件保16MiB FSIZE、完整流与总原件，而非把本地预算冒作云4MiB资格。

## 五、实际资格边界

旧32边界只证明那些实际HIA calls，旧29/15数学实例是原C的历史实际；本包没有新编译或新数值结果。新运行必须逐段成功、保完整原件；根审模板不预填。可信平台条件是原已使用的Linux x86-64 LP64、binary64环境与同ABI linker/object；禁止fast-math，禁FMA收缩，保持rounding-math，并沿已成功HIA链接使用-no-pie。任何不支持、超帽、非有限interval或保存关系失败都不升级为通过。
