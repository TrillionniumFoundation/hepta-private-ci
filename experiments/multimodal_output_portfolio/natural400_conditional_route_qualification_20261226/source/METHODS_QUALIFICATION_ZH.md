# 条件计算路由：固定14组纯资格

本片资格对象是已发表 08bcbfea57783faee020df87cb3fac9aa2375e3a 中的 conditional_route_lp.py（SHA256 998166cb143ae3445193c81b53cf29f45de43f9a6d6b5542796edbca73718a7c），按原字复制。原理论、接口、source-only状态文档和旧manifest均作为历史来源保留；新执行授权只能针对本片的新manifest/协议，不能把历史“未执行”文字改成已通过。

这里不读取自然银行、joint RESULT、eval、原LP18结果或任何参数。原LP18的18项不重放。所有表都是手写的1至4行有理合成例；它们不是原8行自然训练数据。数学只说明声明系数表的性质，不能认证visible_class来自允许输入、真实费用或某个owner。

## 固定矩阵和独立参考

9个数学组共11个Problem：正风险斜率、负风险斜率、正负零三类、可见碰撞前后两表、强制公共合法动作、无自由类、严格不可行、收费前后两表、并列活动边界。第10组对前两已返回见证各做一次k=2向风险安全方向舍入，不重解LP。另4组拒绝无共同合法模式、同步行概率伪造、bool位数及非Fraction系数。

每个Problem只调用一次原relaxed solver和一次deterministic solver。独立参考没有导入原编译/目标/对偶代码：直接按原行权重和每类共同概率计算目标，枚举盒角点与单一风险平面在坐标边上的交点。最多3自由类，全部尝试（包括重复顶点、平行边、落在盒外的交点）保留。它另外直接比较每类两个端点的 L+lambda E，核精确对偶与互补，而不是只检查原verify返回True。

固定值由源码里的明确Fraction给出。例如C01/C02分别为q=1/3与2/3，loss=5/3、external=4/3、lambda=1；C03为(1/2,1,1)；C04可见分离时loss=1，相同可见类时loss=5/2；C05强制贡献A_fixed=5/2、E_fixed=3/2，最终loss=13/4；C09按原类顺序得到(1,1/2)。这些是冻结的预期，不是本片已经运行得到的结果。

预定公共调用：11 relaxed、11 deterministic、11 independent vertex、11 independent dual audit；2成功rounding+1 bool拒绝；1伪造verify拒绝；2原compile准入拒绝。固定输出规模为15个实际dual断点返回、31个deterministic角点、独立31角点+27坐标边尝试。内部Fraction primitive没有单独计数，不能把这些wrapper计数称全部算术次数。

每个返回或异常都先交retainer，之后才检查。成功预定117个事件：50请求、46返回、4异常、14组返回、1完整资格返回、1阶段请求、1阶段返回。逐事件保存完整输入声明、完整结果、原异常和顺序。任何真实失败不重试；未完成前缀仍归档，不能将计划计数当实际完成。

## 有限位舍入

新增 route_risk_rounding.py 是独立小接口，不改变原求解器。先用原Problem重建验证最优见证，q严格处于(0,1)的类至多一个。b>0时取floor(2^k q)/2^k，b<0时取ceil，b=0的零风险并列取static端点。所有其他类不变；输入k必须是0…32的真正int，bool拒绝。

逐项 b(q_new−q_old)≤0 保证外部矩不增加；对最优见证，loss增量非负且≤|a|2^(-k)。验证每个原行共享概率映射、完整moment和有限位整数性。这里没有调用随机数，也没有声称一次F64 uniform能精确实现任意有理概率。实际抽签工作、费用、真实输入可见性和采样器仍须独立合同。

## 原自然400边界保持

C0仍在完整static/dynamic模式内部；本纯LP只线性混合已经定值的完整模式指数矩。固定owner的路由不自动包含其他owner的all-nine；正路由费可能破坏旧static可行性，旧旁路必须另留。原cap52是全路径上限；添加正工作可能排除已有深度2的完整dynamic，即使平均费用低。代码不推断任何硬件费用或媒体后继，None须由独立来源准入给出。

C08使用精确费用因子3/2的声明表；不计算exp，不声称它是某次自然router实测价格。强制相同visible_class只能证明数学同q，不能证明类标签在部署时真实可见。

## 真实执行和原件

使用正常已授权rog durable h_process_start、同一固定Python3.14.4、isolated/no-site/no-bytecode、线程1、nice15、单CPU亲和。唯一first_qualification_q1；发布前验证source/executor每成员及root实际publication。outer启动snapshot中的child，不启动工作目录可变副本。

固定工作15s，child CPU10/12s、AS256MiB、FSIZE16MiB；Popen等待20s、outer总协作30s，outer CPU20/25s、AS512MiB、FSIZE32MiB，normal h 60s/512MiB。raw typed记录4MiB/128事件/单事件256KiB；固定成功117事件的字段和最多20顶点返回均小于每事件32KiB的宽结构界，117×32KiB<4MiB。实际门仍逐次检查；该静态布局界不是OS I/O成功保证。child8MiB/outer16MiB ZIP门在归档后检查，实际FSIZE亦施加。

复制旧checked_io/outer_support/identity/Fraction codec原字；记录器仅将原64事件改128及schema/说明，完整写入、fsync、读回、失败尾规则不改变。外层逐117记录独立解码，核请求/返回配对和全部case原返回；核实际exit0、source/env/limits、PROCESS、完整ZIP所有成员SHA/EOF CRC。它不重跑任何LP。

这是首次纯资格的source候选。AST/compile只能证明语法可装载，未运行14组之前不能声称数学资格PASS。真实训练、条件router和数据读取不在本片执行范围。
