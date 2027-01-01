# 固定 joint76 V8 Householder 构造：独立静态复核 V1

## 结论与来源

已全文阅读未引用 tree `9526c4c83434f8bdb4c41e22676afeb7996eccae` 三份原件，未发现阻断这一次固定构造的数学、索引、置换、参考隔离或取整接线错误。结论已在 Root 实际调用前发出；本报告仍只记静态审阅，不把后来的执行通知算作本人的数值验证。

- Core blob `15279f087ac38019bfb75bb0c737d735a26eb1c5`，12376 B，SHA256 `5a6e9e0ba84cebc06215c87c3f575b04810a51799b3eb39cc6bc974abb0541f1`。
- Protocol blob `1acd8d507aef359414d32e8ddbee6ce0340ca794`，2453 B，SHA256 `baf494736ed64cc566894cafead3893c25cf22ccd6b69f05d116bf21dc464a4a`。
- Freeze blob `1e8d6bbd5c3cab9f6de2924c43391e10daa0f7e0`，381 B，SHA256 `877f46295d98634c454ca4876fe60b16e8f120c0f3c1c4fe41b0bae678a2bc7a`；内列2件均逐SHA/bytes吻合。

没有执行 Core、QR、模型、NPZ、旧solver、资格或云任务。本报告操作数来自固定循环符号求和。原输入只做文本长度/编码/hash检查，没有解码胶囊数组。

## 1. 固定输入与位模式

L55–81先门控原输入86463 B及SHA。已有原件经本次元数据检查为86463个ASCII字符、86463 UTF8字节，SHA `1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316`，故字符串长度门不会错拒这份固定原件。

胶囊42008 B及四个实际使用片段都有固定SHA。数值构造只用teacher12×128、旧protect32×128、parent3×128、新exposed32×128，共10112个F32词；旧候选片段不作数值解码。little-endian F32有限值提升为Number/Float64Array是精确值提升。X依旧protect32、teacher12、新exposed32组成128×76，三行增量右端D只在teacher12列非零。该D不是绝对约束PX+D，P在构造后单独相加。行ID固定[0,2502,4797]，12×3 target转置索引正确。

L45–53将36个正常F64 hex的符号、偏置指数、52位尾数拼为BigInt，再DataView按位读取；没有十进制parse或浮点缩放近似。接口限固定正规hex语法，不是通用subnormal/零字符串解析器。

## 2. QR与最小范数方向

L84–109逐步重算剩余尾列范数并选首个最大值。pivot交换整列（含既有R上部）且同步permutation；前代取b[p*N+permutation[i]]正是DΠ对应项。

精确算术下，当前首元α、长度s>0，β取α反号的s，v0=α−β，v=(1,tail/v0)，τ=(β−α)/β。H=I−τvvᵀ将尾向量送至βe1；signed zero的β选择也合法。v0、τ及显式算术均有域/finite门。这不是缩放范数算法，极端浮点数据可因非有限或零pivot拒绝，不宣称普遍数值认证。

最终关系为R_full=H75⋯H0 XΠ=[R;0]，Q=H0⋯H75。满列秩下最小范数增量满足Rᵀz_p=(DΠ)ᵀ[:,p]、δ_p=Q[z_p;0]。L112–116读取R[j,i]、j<i，正确执行Rᵀ前代；Y后52行保持零。L119–125按75→0顺序左乘反射，最终得到H0⋯H75Y。delta[p*128+i]=y[i*3+p]转置正确。

在Q正交坐标中约束只固定前76个坐标，余52个取零给唯一最小范数解。这是精确算术公式的解释，不把浮点H当精确正交证据。非零对角不能替代既有精确rank76/共同对偶原件。

## 3. 取整、参考隔离与结果口径

L132–137先计算P+Delta，再对384词各做一次DataView.setFloat32；没有先取整Delta，也没有参考补词。F64输出3072 B保存浮点相加后的绝对行，不是Delta。

参考1536 B先按固定SHA准入，但construct没有读取reference/referenceHex，胶囊旧候选也未数值解码。构造返回后才比较384词共1536字节，signed zero编码差异也会报告。没有warmup、调参、重试或fallback。

字节相同时，可复用的是同数据、同行序、同字节原件的192条存储保护门；字节不同时是有效差异观察。均不证明新的native logits/EOS、新独立留出或新的精确最优性。

228项floating residual是Delta X−D，half-energy是½||Delta||²，都在F32存储前计算。它们不是(P_stored−P)X−D或stored exact能量，也没有包括P+Delta的加法误差，不能替代严格F32审计。对角比已明确“非条件数”，没有条件数上界或精确rank判据。

## 4. 静态成功路径计数

令t=76−k、h=128−k=t+52。每步QR的五类受计数算术为：

2ht+4+(h−1)+(t−1)(4h−2)=6t²+307t−151。

各项依次为尾范数，sqrt/两sub/一div，反射尾归一化，其余尾列更新。Σt=2926、Σt²=149226。完成固定循环且无异常时：

| 阶段 | 显式算术次数 |
|---|---:|
| 76步QR | 1782162 |
| 一批三RHS前代 | 17328 |
| 反射作用三列Y | 82080 |
| P+Delta及Delta能量 | 1153 |
| 228项浮点残差 | 58596 |
| 对角比 | 1 |
| 总计 | 1941320 |

按类型为multiply966686、add643386、subtract324064、divide7108、sqrt76，共1941320，低于4000000 cap。结构上76反射步，QR/三角/Q作用/残差各一批；10112输入F32词、36目标F64、384转换、1536参考比较字节。这些是手推预期，不是本peer运行结果。

计数仅包括包装的add/subtract/multiply/divide/sqrt，不含abs/max/min/取负/比较/内存/索引/置换/hash/编码/BigInt及内置内部成本。attempted在cap前增加，returned在运算返回后增加，validated在finite门后增加，普通失败可保留差别。

## 5. 失败及成本边界

输入身份、非有限、零对角、cap失败返回failed及已发生普通计数；工具进程中止/资源耗尽能否保留对象仍受环境限制，没有独立进程级保证。completed_different_reference被协议允许，不以有限残差冒充严格认证。

内部Date.now不是严格单调时间，也不含源码准备、返回序列化、工具和发布开销。CPU/RSS为null、whole_process_cost_available=false准确；没有Linux wait4或AS/CPU实测，不可把工具内部秒数与旧whole-child秒数直接称为等口径加速。

Root应绑定实际使用的冻结源，分别保留完整结果及工具终态。本peer不改源、不扩cap、不要求重复资格。以上结论限固定构造和记录接口，未预写数值/native成功。
