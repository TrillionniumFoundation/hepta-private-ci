# 三个研究 FP64 叶：单次有限资格（SOURCE_ONLY）

Root 唯一派发。这里没有运行新 H、编译、参考或 native。已有实际前驱只有预检：ROG `1a2c180954b-49c7-14f33`，digest `7c2a9c9a88129ecb4446de461a42c91c596bfd9316c905bd0772e2b9031a884f`。Root 报告 H0/full/durable/synced EOF；stdout `13d6c2af51199300f94f3d2ac3308e26f8a2fcff`，53505 B / `fc7ca84a4b6fa8e2ae12af16e643fcbbfee6c4539d9fda7dbbee7c1f3e777ce3`。offset32768 的一次观察错误由 Root 保留并在同 job 恢复。该 H 的 START/fingerprint 不在本包，不重构它。

## 来源和权限

源父 `403063d8892c787822b97875673c39fe97b943bd` 的52件研究compiler（695781 B）及三个候选均逐字保留。新 root `/home/qian-qi/ndu-hia-fp64-leaves-282018-r340-v1`，key尾缀 `-qualify`；已存在就拒绝，不复用旧产物。不改 installed service、official schema、issued profile 或普通 refs。

实际 Python launcher 为原 r330 venv，`-I -B -S`，解析为 `/usr/bin/python3.12`；GCC实际 `/usr/bin/x86_64-linux-gnu-gcc-15`，ld实际 `/usr/bin/x86_64-linux-gnu-ld.bfd`。执行前后整读129身份，核完整bytes/SHA/九字段metadata；原GCC发现的cc1/as/collect2/ld/plugin路径解析也复核，不重跑发现命令。34 HIA selectors及列明的GCC/loader覆盖变量非空则拒绝。额外只记录实际加载的模块和maps，不遍历个人目录。

这不是完整OS动态读取闭包。原compiler guardian仍使用原`-B -E -s -m hepta.hia_agent_exec`，不擅改其源码；52件不等同整个Python/GCC/loader执行环境。报告明确已观测身份范围。

## 预算和次数

单H600s、CPU100%、2GiB、nice15；bootstrap与工作共用起点，普通截止+500s。首次收尾设min(begin+550,now+45)，之后不重置。GCC一次≤60s，每个HIA compile≤80s，均受剩余时间限制。65件完整来源create-only部署、整读后才导入；源≤1.5MiB，stdin≤1MiB。wrapper累计读≤512MiB、写≤16MiB、journal≤4096事件/8MiB、每ELF≤1MiB。这些是wrapper计数，不冒充compiler/import/supervisor物理总I/O。

完整成功时预声明：assemble4（3正例+P01负例），verify10，emit6（含compile内部重发），compile3；另1次GCC小helper构建。顶层原工具日志7行（GCC1、ld version3、ld link3）；GCC自身cc1/as/collect2/ld不算成单进程。API入口由只读sys.setprofile计量，不替换函数。每叶保存Core/object/text/build receipt/双流/ELF；implementation SHA必须为`1bce6bd84adb214e8b26a4a0ca0cb842f9c174eaff04faf0b016634162bd4275`。

加载4个全新ELF前再核实际pin，复制入memfd整读后加WRITE/GROW/SHRINK/SEAL并持有fd。预声明96次候选调用（residual42/slope32/scale7 22）、63次新exact整数oracle、580次MXCSR helper调用（get386/set193/mask1）、186次mprotect。失败只报告实际前缀，不补填预期次数。

## 24设计，不是24 native调用

原设计完整在`QUALIFICATION_DESIGN.parent.json`。R01–R07/S01–S04/V01–V03/A01–A03/F01/O01共19组展开为96行，5组R08/S05/V04/A04/P01为caller/profile接合。原case不删、不随机挑选。R/S覆盖独立舍入、signed zero、subnormal、每输入槽Inf/qNaN/sNaN及中间overflow；V覆盖七字段正负/零seed、signed zero与最后乘积overflow的全输出拒绝。ABI覆盖空/短/长长度、null/wrap/extent/alias及合法相邻页。F01有五个完整MXCSR模式；DAZ能力不够就失败，不跳例。

R08/V04只检固定fixture身份错配的调用前拒绝，不证明logcosh/tanh/真实模型tape。S05由实际R01零residual返回驱动fixture早停，分支内零slope调用，残差/斜率从不融合。A04要求整个u64，高32 ABI与低32 Core均逐项核。P01是私有snapshot v9拒绝，非official服务验证。O01真实residual返回和原页先durable保存，再触发fixture checkpoint拒绝/publish=false；不是实际NDU EpisodeCounter资格。

## 数值、ABI、失败保留

oracle只用整数按原2mul+2add、1mul+1add、7mul逐次RNE；不调用float/libm/候选解释器/旧参考。63次中24输入nonfinite早返，预计165个逻辑二元算术；实际计数另记。位数硬帽8192、算术硬帽2048。没有求根、生成七偏导或模型forward。

所有大word/地址/status保raw hex或十进制字符串。C返回严格u64，不能截u32。每次完整保存4096B source/output页；成功只准指定输出区改变，ordinary拒绝整页不变。分离source调用期间只读；相邻页全字节比较。ABI数值门不证明任意指针来源，本harness只用真实持有映射及声明应被拒绝的数字。

MXCSR设置/读回后直接调用并立即再读，无timer/日志/浮点算式夹入；整个word包括flags/rounding/FTZ/DAZ逐字恢复。nonfinite输入本来被叶拒绝，不能据此声称已验证一般NaN payload计算输出。

build/load/case/oracle/native intent先journal+fsync。首错保留、cleanup逐项继续且分开记late error；已返回u64/原页在后验拒绝时保留。首次失败停止后续行，无fallback/retry。CPU fault/外层终止/unknown只保证既有durable前缀，不冒完整返回或RESULT；只观察原job。

原compiler的TemporaryDirectory正常清理保持原语义；未出版的临时链接字节不冒称已归档，已保存Core/object/text和原错误日志保留。原异常的cause/context链也记录。继承的canonical Core整数token保持原字，外部审阅须无损解析，不能经unsafe Number重写。

正常输出含BEFORE/AFTER、全部build/command/ELF、journal、案例/覆盖/计数、RESULT。RESULT内`outputs_before_result/read_records_before_result`是自身写入前快照，stdout另给自身pin。Root按manifest逐件info→固定version连续read→info完整回收；不重做科学。

接受需H0/full/durable双EOF、complete=true、无first/late error、源/runtime首末同、全部设计及次数接合。成功也仅为三研究叶有限观测；完整scalar control、implicit root、七偏导来源、同forward body、真实费用/单位/协方差和全局owner/account仍是后继。
