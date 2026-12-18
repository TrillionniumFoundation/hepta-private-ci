# Recursive NDU 等位移对照：唯一候选执行合同

状态：仅源码与静态字节检查；未 AST、import、数值评价或执行。
本门不重跑原五组验证或原两个 proposal，不抽样、不搜索步长、不选择或部署策略。

## 1. 冻结对象与原证据

原 core `abaa899a0e42b568e3c0e8c27669eb43ce17fae5`、verifier
`dd0176f4c01bcfa42ea6a0451959406af169eb00` 仅作为身份输入，绝不导入或执行。
原 verification 为 `956eed9e36111e8cb6d0049d864b7b205dc55405`，187459 B，
SHA256 `e5874c872d0b3ae224740ab1014c7ed4d8a9667d690fbf084e6c3ed8f4281e46`。
按原字节顺序切为 49152、49152、49152、40003 B 四片，不解析后重序列化。
执行时逐片核身份，拼接后再核完整三重身份、原五组通过及两源 before/after。
切片末尾不得补换行；完整原件及其失败/成功历史保持不变。

原报告确认同 RATE=1/64 的两次更新都增益、遗漏 g_y 的增益较大。
这两个原 value/gain 原样进入本门报告，不重新求值，不删除或回填 accepted。
正确性仍由原 adjoint/多项式/差分检查确定；单步收益大小不替代它。
原 p 是直接概率坐标，范围 [1/4,3/4]^3，不是 logit 或共享神经参数。

数学证明：`05cb214ac43b6394d4c2682a68d08befda565e02`；
独立全文审阅：`a968f605d688144bd7a4ab66466d020804aeb0d5`。
两者不作为额外执行输入，也不声称本门证明自然任务收益。

## 2. 唯一固定新评价

令 p=(1/2,1/3,2/3)，g、d 是原报告的正确与遗漏梯度，
A=g·g、B=d·d、C=g·d，s=A/B，alpha=1/64。
原正确点 p_C=p+alpha g 的值只读原报告；新增
p_M=p+alpha sqrt(s)d，与 p_C 的原 p 空间 L2 位移严格相同。

执行以 a+b sqrt(s) 的两个 Fraction 系数保留精确值。
乘法用 sqrt(s)^2=s；符号在异号情形比较 a^2 与 b^2 s，
不以浮点 sqrt、Decimal 或容差判号。若 s 的分子分母都为平方则精确退化为有理数。
每个保留有理数分子/分母位长上限 2048，超界失败，不放宽精度。

独立闭式目标为
v0=31/128+(9/64)p1，v1=233/512-(23/128)p2，
F(y)=3y/4-y^2/8，
J(p)=-1/64-p0/32+(3/4-p0/2)F(v0)+(1/4+p0/2)F(v1)。
它来自原声明的递归 driver，不能改写成路径现金 CE。
新增恰一次二次域目标评价 J(p_M)。核共同位移、合法域、J(p_M)>J(p)，
以及 J(p_C)-J(p_M)>=alpha A(1-C/sqrt(AB)-alpha/8)>0。
L=1/8 是原整个概率盒的 Hessian 上界，非样本拟合。

## 3. 单独声明的共享参数机制

令 c=(C/B+A/C)/2，w=g-cd；已知 g·w>0、d·w<0。
只考虑新的一维类 p(theta)=p+theta w，theta=0 为原点。
在同一个 |Delta theta|<=1/64 约束下，正确/遗漏线性模型分别选 +1/64 与 -1/64。
这两点有相同原 p 空间 L2 位移，恰做两次有理数目标评价。
核合法域、相同范数与 signed margin
m=alpha(g·w)-(1/16)alpha^2||w||^2>0；
正确增益>=m、遗漏增益<=-m，两个结果均完整保存且 adopted=false。

这是用已知精确梯度构造的机制案例，改变了参数共享类；
不是对原三个独立参数实验的补写，也不是自然控制器普遍下降的结论。
原独立概率盒的最优点 (1/4,3/4,1/4) 与最优值 124547/524288
仍由既有证明描述；遗漏的正对角预条件方向不因此必然改变该盒最优点。
不新增最优点求值或优化迭代。

## 4. 验收与工作量

固定三组：original_artifact_admission、matched_original_probability_step、
declared_shared_parameter_step。成功必须三组齐全、所有精确不等式通过、源前后一致。
目标评价计数严格为 matched_quadratic_field=1、shared_rational=2；
old_proposals_reevaluated=original_groups_replayed=rate_searches=0。
无 RNG、exp/log、旧 core/verifier 调用、模型、采样、训练或自动采纳。
每次新目标评价前记录候选；异常保留已完成组、部分参数/结果、完整 traceback。
输入、原报告、各新点、精确二次域系数/范数/margin、源快照和完整 receipts 均留存。

## 5. 原资源合同原样复用

普通 macOS CPython 3.9.6，stdlib only，-I -B，optimize=0，nice=15。
父从启动计全阶段 wall=10 秒，含读源、快照、子进程、校验和最终发布。
子 CPU soft/hard=5/6 秒、CORE=0；相对 duration<=8 秒，不跨进程比较绝对时钟。
父的原 deadline 始终权威；kill/reap/进程组消失共享额外最多 2 秒清理窗。
成功末次 publication/stdout 仍须在父 10 秒内。失败不得自动重试或换输入。
观测父与子 peak RSS 之和<=256 MiB；这不是 RLIMIT_AS、硬 RSS 或 affinity 保证。

平坦 source 目录恰九个固定文件（六个原件输入、比较源、本文、runner）。
每文件<=64 KiB，全部原输入<=256 KiB；snapshot 同次 bytes 精确复制。
所有原输入加本次拥有的全部输出<=2 MiB，不扩大原包络。
单子报告<=1 MiB；日志各<=64 KiB，两个 final JSON 各<=64 KiB；输出最多 32 文件。
final inventory/receipt 预留与最后实际总量检查沿原 runner，超时/超限均失败留档。
预期工作只有固定小量 Fraction/二次域算术，尚无实际时间或内存适用性证据。
原 runner 为 `f9a76896396bbf8ca19819de5bc45f5e94af2e75`；只改 scope/pins/CLI/结果验收。

Root 以 text create 原字节准备九文件，再仅一次调用：
`/usr/bin/python3 -I -B <SOURCE>/bounded_runner.py --source-root <SOURCE> --output <FRESH_RUN>`。
SOURCE 与 FRESH_RUN 为绝对、规范、互不包含路径；FRESH_RUN 必须不存在。
外部 RUN manifest 绑定所有九文件及源路径，不放入平坦 source 目录。
任何首跑失败完整保留，再修订须另行审阅授权；本协议不允许自动试跑。
