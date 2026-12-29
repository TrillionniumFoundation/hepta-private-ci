# 固定硬收益表上的 native NDU 信用链：一次有界资格

本片不产生新硬输出、不更新参数，也不重放原 G。它消费原 G 的完整保存返回、独立 19,343 项只读验收、随后真实成功的 C，以及 C 的独立 858 项只读验收。原 G 仍为正常作业 `failed/1`，原因是科学返回和 GROUP_CLOSE 之后的读回字段错误；不能把组合证据写成原 G 成功。

## 唯一数学矩阵

固定原 N2 开发样本 8/9、原物理 owner、20 个非 actor 参数块、初态 mode、输入、kernel、完整21节点状态、硬 gross/目标身份、费用和 ψ(state) 映射。仅重新求值 72 个 actor 参数：45 个 actor_w、3 个 actor_b、24 个 actor_mass。baseline 使用原 owner 原字；四个差分端点仅临时创建 actor 修改的 owner，不写回训练 checkpoint。

一次 fresh native session 执行 baseline 的完整递归 primal 和一次反向，再执行两条预定方向各正负端点的完整新 primal。总计100次 LINEARIZE、100次 cubic solve、20次 VJP；另 HELLO/QUIT 各1，共122个完整线请求/返回。不存在第二个 session、重试、增补方向、旧 C0 handle 或旧递归值复用。worker 二进制使用已资格原件，完整 SHA 前后核验，没有编译。native 返回仍为 `DENY_ALL` 的纯数值研究能力，不接 Runtime 权限。

每个 primal 有5次 actor batch、10次 C0 batch（N2，共20scalar）、5次 action CE、1次 context CE。baseline反向有5次 floor pullback、10次 C0 reverse batch（20scalar）和1次72词合并。depth2强制Emit用其直接标量值，不计算无用actor或三动作CE；这是显式新求值 profile，不能冒称与旧三列CE机器字逐位相等。

## 费用与同 owner 静态比较

叶边界从保存的 exact hard gross 转F64一次，扣9P。每次继续的18P位于implicit算子外面；动态根另扣7P+setup+copy+原initial extra。静态比较消费同一 G 已付费 static 的完整保存评分；使用 `float(gross)-9P-(float(6P+setup+copy)+extra)` 和原 `_context`。它是保存硬评分的静态重新估值，不是新static生成。exact static净收益与上述F64运算顺序之差逐row保留，不把它冒称向外区间。

外部CE（原 C）和递归NDU是两个函数。新结果同时报告旧CE值、新baseline NDU、同owner static NDU及差值，绝不拿CE梯度当NDU梯度。所有状态/风险系数固定于原物理轨迹；候选routing owner只改变选择概率，物理conditioning仍绑定原tree/owner。若将来允许driver或state变化，必须另行处理共同偏好评价，不由本片推得跨owner可比性。

## 两条固定方向及事前门

步长h=2^-12。D0仅把actor_b沿(1,-1/2,-1/2)移动。D1把actor_w第14行沿同方向移动，同时每行actor_mass沿(1/64,-1/128,-1/128)移动。其余方向分量为0。D1在每个非终端实际row的有效系数为remaining/52+sum(mass8)/64；读取的mass8须满足原实际域绝对值≤1+2^-24，因此depth0/1的系数严格为正。该门排除共同logit平移；它不证明实际目标的方向导数非零。

两个中心差分均要求所有数有限、|analytic|≥2^-24，且

`|FD-analytic| <= 2^-24 + 2^-16*max(|FD|,|analytic|)`。

端点顺序固定D0+、D0−、D1+、D1−。每端点重算全部新actor/C0/cubic/actionCE/contextCE并保留完整返回。误差或信号门失败即保留失败，不换方向、不改h或阈值。两条方向只检查所述信用链的两个投影，不声称完成72个坐标的FD资格，不声称F64程序的位级导数或严格实数外包。

## 保全与实际计数

复用已实际pure10 v2合格的group V4五个原字模块。不再执行pure10。完整回调先append再做语义/下一计算门；append返回仅表示recorded，flush/匹配GROUP_CLOSE才是durable。actor request里的完整owner、native完整线、scalar完整state/coefficient/primal/reverse以及全部FD端点均保存。不会把Path、loader、Popen或adapter对象交给通用walker。

固定成功计数为757个完整typed captures、2个最终events、759frames。paired操作372次（请求与返回各1）；另13个完整单返回。native贡献487个callback；hard-NDU五次求值贡献252；其余18为准入摘要、固定方向、静态比较、四个owner构造、两个FD比较和最终study。日志还独立记录observed callback、recorded及durable，失败不靠计划补数。

close后新reader逐个展开757完整图并比较包含原字数组的有序inert digest；核122个native请求/返回、100个本次primal handle、仅baseline20handle各反向一次、所有固定端点、两事件及最终study。源码和实际载入环境前后核验；子进程、正常operator终态、完整两流、两ZIP完整SHA/全部成员CRC/EOF都是成功必要条件。单次失败封存完整可读prefix；旧G/C/audit不修改。

## 资源与尚存风险

新工作120s（包含原件准入、实际计算及完整typed读回），子等待150s、normal240s，1CPU、nice15、2GiB。原native每命令5s、累计I/O60s、CPU20/25s、AS128MiB保持原字。原始新记录cap128MiB，science ZIP256MiB，outer ZIP512MiB，启动free≥1GiB。所有这些是事前工程上限，不是完成保证。

容量依据：原C whole outer为27,740,004字节，新只读准入保留该一份完整原档；原G记录只做整SHA及所需返回恢复，不再复制105,854,172字节journal。新增actor owner共享20非actor数组，记录器仍每次读实际原字/hash而按内容复用；新增native字段和5组递归数组有明确100/20界。记录时按cap拒绝，不把callback数当raw字节的普适上界。保存分相wall/CPU和group timing，不把wall全部归给模型；若I/O仍触限，按失败结束，不自动抬限。

## 与最终四模态目标的差距

此片闭合“真实硬边界→fresh native conditional moments/cubic C0→递归NDU credit→72 actor bars”。E/A/B是分类路由；固定action值下的CE最优点在simplex边界（保floor时为相应顶点），它不等于a∈R4+的连续模态资源组合。连续资源仍须显式预算和实际成本、a对joint drift/diffusion/跨模态耦合及硬输出的作用、同信息直接实现和强静态比较。

已有 `continuous_allocation_20261225` 研究不能忽略：已发布 blocker索引记录两个seed完成但未胜最强静态；本片只知道其清单/索引，尚未读完整源码，因此不重建或宣称替代该实验。root另读稳定449的完整原件。本片不追加路由toy。

当前固定实际表的非根gross下降、所有继续净值被同owner static支配的负结果保持。改变actor只能改变该表的加权递归估值，不能创造新收益。后续有收益的生成器/资源改动必须另冻，当前N2是曝光开发数据，不是新IID留出。
