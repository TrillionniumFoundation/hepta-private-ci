# V12：固定 Q147 原半径的 HIA 整数核证明

状态：只有源码和静态范围推导；0 官方 HIA parser/verifier/VM/native，0 新模型/solver。入口 generated_revision02/q147_exact_preflight_v12.hepta 直接读取参数字，不接收 Python 通过标志。初稿 generated/ 和 SOURCE_PRE_FREEZE_REVISION01.py 保留。

## 固定问题

父/候选各4324个binary64原字，原E6中心147字。检查全部有限、4177保护字不变、候选Q147对原E6的精确平方范数。Q147按每行48个w2再1个bias排列，网络索引集合[4128,4272)与[4320,4323)，并非连续147字。第四行w2、最后bias受保护；保护区+0到−0也拒绝。

原半径平方为 p/2^100，其中 p=501547100544088579179142412049=708199901541993²。这个公共常量恒等式给出精确边界及相邻前驱/后继资格样本，不涉及重新计算真实权重范数。

固定compiler 329f2fa161091262ae6f24bff91256a66047e4f5 的原字和SHA在primary_329f。其闭合scalar类型没有F64/SIMD，本核用有限机器整数实现F64原字的精确数学。

## 单位与总宽度

指数E=2047首先拒绝，包括NaN/正负无穷。E=0时m=f、k=0，否则m=2^52+f、k=E−1。原值=(-1)^s m·2^k·2^-1074；m<2^53，k≤2045，整数单位幅值<2^2098。实现先select max(E,1)再减1，避免E=0提前下溢。subnormal保留；±0的数值贡献为0但字独立保留。

每坐标幅值平方x²+c²加P；异号2xc加P，同号2xc加N。S=P−N=Σ(u−v)²≥0。单项P<2^4198、N<2^4197，147<256，故所有非负前缀和终值P<2^4206、N<2^4205、S<2^4206。264个u16 digit=4224位=66个u64足够。本轮严格147项，不扩范围。

## 乘法、归一化、carry和shift

取B=2^16。每个53位mantissa分成4个digit，最高仅5位。16个u64 checked乘积各<2^32；每条卷积对角线最多4项，raw coefficient<2^34。按k=0..7令t=a_k+carry、digit=t mod B、下一carry=floor(t/B)。初始carry=0；若carry<2^19，则t<2^34+2^19<2^35，下一carry仍<2^19。所有checked乘加实际在u64范围。乘积<2^106，8digit有128位，最后carry必0；Core仍检查，否则内部失败。

平方移位2kx/2kc，交叉项kx+kc+1，最大4091。拆为o=s//16≤255与r=s%16≤15，不执行单个u64左移4091。归一化digit d<B，acc digit<B，carry<B，则t=acc+(d<<r)+carry<2^31+2^17<2^32，下一carry<B。尾传播t=acc+carry<2^17，下一carry≤1；归零后停止等价于后续加零。到264边界仍有carry则失败，P/N总界证明有限合法输入不会触发。

固定HIA的int.shl.checked只检查count，会截掉高位。这里逐项证明：d<2^16、r≤15保证d<<r<2^31；输出封装左移0/16/32/48时最高位≤63，结果严格小于2^64。因此不靠“checked”名称声称数学安全。o≤255，前8digit最大索引262，尾传播最大263，不跨累加器。

## 减法、原阈值、比较

借位b初始0且始终为0或1。逐digit计算t=Pi+B−(Ni+b)：Pi+B≥B≥Ni+b，checked减法不会下溢，且t<2B。结果digit=t mod B，新借位为Pi<Ni+b。最终借位须0，与S≥0一致。66个小端u64正是S的528字节，无浮点累加、FTZ或舍入。

真实平方范数=S·2^-2148。本固定半径的门严格等价于S≤p<<2048；阈值是源码常量，实际2147位。它来自原有理半径，绝不从binary64重新平方。其他分母、非整数单位阈值必须另立精确交叉乘法及位宽合同，不能舍入或泛化。高digit到低digit比较，严格小于通过，严格大于失败，完全相等通过；比较前已写完整66分片。

## 字节边界

| 内容 | 字节范围，右端不含 |
|---|---:|
| 输入8×u64 header | 0..64 |
| 父/候选4324字 | 64..34656 / 34656..69248 |
| 原中心147字 | 69248..70424 |
| scratch P / N | 0..2112 / 2112..4224 |
| scratch乘积 / S | 4224..4288 / 4288..6400 |
| scratch余部 | 6400..8192 |
| certificate头 / 全S | 0..112 / 112..640 |

三个loan是readbuf70424、mutbuf640、mutbuf8192，均小于正式1MiB门，数量小于8。必须保留原ABI的mutable ranges不重叠检查。长度/头部错误返回1/2且输出初值不变；通过后全部scratch/certificate清零。有限性失败3、保护失败4、半径失败6、内部carry/借位失败7，只有0是此数学门通过。失败counter是已完成前缀；trap/timeout不承诺完整输出，不授权参数写入。

## 控制流、栈及费用

34个blocks、633个静态ops，一个leaf，无内部call、递归或allocation。最多441个mantissa乘积、7056个u16乘法、3528个乘积digit加入、112896个保守尾传播。source_bounds_v12.py仅扫描闭合源码，按证明访问上界得到参考VM tick≤2634997，低于正式10000000门。没有执行Core取得这个数。

固定参考lowering无machine plan时，scalar分1字、loan分2字，再加edge暂存/输出指针/临时槽，推导frame=7504B<64KiB。这不是实际native emission回执。范围与终止性依赖已列循环不变量，不是机器检查的全输入证明。正式资格仍需对实际选中的parser、verifier、VM、emitter与native源闭包做身份核验。

原V11已关闭，不给V12调用计入其lease或原2参数调用额度。新核资格和后继真实owner接合均须冻结新完整费用合同。

## 身份与科学边界

核会实算原字，但“中心来自原E6”仍须由真实owner绑定：从保留原artifact导出中心，核固定center SHA，绑定完整image/代码/lease/job，读取同一实际invocation的返回值和certificate。原中心packer仅核SHA，不颁发owner权限；不能接caller证明替代保留结果。

JSON/gzip其他字段、producer、工件原子切换/逆、Actor/PMF和风险收益质量仍在Python。V11好坏两端点都过原半径，行为质量才不同；此数学门不会代替fresh Actor/PMF。新源码未触动Pocket4、已安装release或旧owner。

## 独立符号意见及落实

N组独立纯符号审核确认单位解码、P/N公式与4206/4205位界，指出raw卷积界不能代替carry和移位的逐步证明，以及固定p必须非负且移位后可装入。上述归一化、加入、尾传播和4224位阈值章节逐项处理；该审核不是新Core运行资格。完整原意见保存在PEER_SYMBOLIC_REVIEW_N.json。
