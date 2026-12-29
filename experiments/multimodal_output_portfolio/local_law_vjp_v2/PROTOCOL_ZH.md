# 新局部 law / direct VJP：固定独立资格协议 V1

## 状态与唯一范围

SOURCE_ONLY；本地只写源、核身份、解析 AST，未调用候选或参考。Root 是唯一科学派发者和普通 Git ref writer。此协议不重跑旧80-case、scalar forward、seam补充、saved-DP或任何模型；不训练参数。

候选逐字复用已封 moment_partials.py（blob 75566172d8f18e71bac1616f2b0e797ea3c79f90）和 proper_scores.py（7d69b0ab909b997a7e213d3eb43beb436e05a747）。它们只给局部节点 partial / proper-score，不求控制或根。这里新增纯标准库独立值参考与固定资格入口。

新 multi-target/nonzero-z 包 766a6488a0e6fec82a02c8eaf64cdf1cd6981284 已另外冻结；本资格不导入它、不调用其 solver，也不以此资格替代其执行。solver_dependency=null 表示本任务没有该依赖，并非占位成功。全系统后续接合需独立协议。

## 1. 固定数学对象与原子顺序

H(V)=(1+Delta*rho)V+Delta*lambda*logcosh(V)
=E_p Y-beta*Delta*(sqrt(1+Var_p(Y)/Delta)-1)+k。

p先组成单个公开节点的完整条件 law。候选 law partial 是切空间代表；FD采用 e_i-e_last，softmax方向采用归一化 p_j exp(t*1{j=i})。不将不同公开请求的原子混成一个 law，也不把 count 当可微参数。

固定五个 base（完整常数见 cases.py）：
- constant_linear：四个后继均-1/2，p=(1,3,2,2)/8，Delta=1/2、rho=1/2、lambda=0、beta=1/4、k=-1/16、M=2。精确 V=-9/20。
- asymmetric4：p同上，Y=(-1/8,-1/2,-9/8,-7/4)，Delta=1/2、rho=1/2、lambda=1/8、beta=1/4、k=-1/32、M=2。
- asymmetric8：p=(1,2,3,4,5,6,7,4)/32，Y=(-1,-5,-7,-9,-11,-15,-19,-25)/16；Delta=3/4、rho=1/2、lambda=1/4、beta=1/4、k=-1/16、M=2。
- zero_atom：p=(0,1/4,1/4,1/2)、Y=(-7/4,-1/4,-3/4,-5/4)，driver同asymmetric4。
- zero_node：p均匀四原子、Y=0、k=0，driver同asymmetric4，精确V=0。

全部后继和值位于[-M,0]，beta M<=1；扰动域在源码中固定。zero_atom的零质量值仍合法，不静默删除原子。边界p_0只能向内扰动；不把该点声称为有限softmax可实现。

## 2. 独立值参考与解析预期

reference.py 不导入候选、不使用候选partial。它以全体无序原子对
Var(Y)=sum_{i<j}p_i p_j(Y_i-Y_j)^2
构造方差，使用 bounded x∈[-2,0] 的 log(cosh x) 直接公式；候选使用中心化方差、稳定logcosh分支。浮点相等不要求逐字。

lambda=0时直接用rhs/(1+Delta*rho)，rhs=0时直接用0。其余141个值以固定[-M,0]括区二分；最多96次更新，midpoint等于端点时停止，选观测残差较小的端点，平手选上端。每个端点、更新历史、输入、rhs、root与残差均保留。根残差绝对门4e-14。这个门与FD比较均不是全域roundoff证书。

constant_linear的解析预期：
- H'=a=5/4，partial_Y_j=p_j/a，partial_k=1/a。
- partial_Delta=-rho*V/a，partial_rho=-Delta*V/a。
- 在lambda=0的允许右方向，partial_lambda=-Delta*logcosh(V)/a。
- beta partial为0；全部law切向差和logits partial为0。

zero_node的解析预期：Y partial=p/a、k partial=1/a，其余全部partial为0。zero_atom的零质量Y partial为0。

解析值比较门：2e-12+2e-11*abs(expected)。该门只用于当前固定解析/线性关系，未用于扩大候选域。

## 3. 固定差分，不先试算或选择步长

所有差分固定 h=2^-16。中央D(h)=[f(+h)-f(-h)]/(2h)。边界p_0采用[-3f(0)+4f(h)-f(2h)]/(2h)。不根据结果选择h、缩小菜单、切换公式或放宽门。

asymmetric4/8分别检查全部后继值、n-1个law切向基、全部n个softmax logit方向以及k/Delta/rho/lambda/beta。共44个中央方向、88个独立值求解。softmax扰动的归一化是该方向定义的一部分，base p本身不被重归一化。

zero_atom另有1个前向二阶law方向和1个零质量后继中央方向，共4个新值；base f(0)复用原记录。因本任务没有argmax活动集，前一seam的Richardson补充不在菜单内。一般差分误差是光滑方向的O(h^2)及根/浮点误差放大；不声称测试门由统一机器误差定理认证。

所有FD用同一门2e-7+2e-6*abs(candidate_partial)，保存正负端点/边界端点、候选值、差分值、差值和门。共75个FD坐标，任何失败保留，正常数值失败不改菜单。

另以asymmetric4固定r=k/Delta=-1/16，分别扰动r和Delta，并在每个独立forward前按k=Delta*r重新组装：核partial_r=Delta*partial_k、partial_Delta_total=partial_Delta+r*partial_k。两方向共4个新值，明确覆盖奖励/时钟复合的直接项，不改变上述固定k的primitive方向。

## 4. 完整直接路径、batch 与共享参数

固定两个公开树，每树有两个四原子child和一个四原子root。三个共享theta坐标同时改变每层logits、实际后继值、k、Delta、rho、lambda、beta；全部仿射系数在cases.tree_spec中固定。root的两个后继是真实计算的child值，不是预填常数。

在theta=(0,0,0)运行完整forward，根cotangent固定(-3/2,5/4)。root传给child的cotangent包含risk/implicit权重；每层law、clock、reward、后继与两树的共享参数贡献全部累加。对三个theta坐标分别±h时，两个公开树的全部六节点重算。1次base+6次扰动=7个batch forward、42个节点值；6次候选VJP。不得只重算一个profile却宣称共享参数FD通过。

这是参数化节点树的局部链路资格，没有神经encoder、Torch、生成器训练或控制策略。非零根cotangent测试也不把负权重解释为实际用户偏好。

另对asymmetric4/8用(-3/2,5/4)核seed线性，对asymmetric4用0 seed核零cotangent。无额外根求解。零cotangent下的非法root必须仍被拒绝，见固定拒绝菜单。

## 5. 伪增益与真实事件 proper-score 语义

真实合成law固定为Y=(0,-1)、p_true=(1/2,1/2)，Delta=1、rho=1、lambda=0、beta=1/2、k=0、M=1，没有控制动作。坏事件预测概率依次固定为q=(1/2,1/4,1/8,1/16)。

解析预测值与导数：
Vhat(q)=[-q-(sqrt(1+q(1-q))-1)/2]/2，
dVhat/dq=-1/2-(1-2q)/(8sqrt(1+q(1-q)))<0。
真实值始终为-sqrt(5)/8。q=1/2的首个参考值复用于真实law，不为每个预测q重跑同一真实值。

每个q枚举真实事件0、1，并始终按真实权重各1/2计算评分期望；不能用预测q作为“真实事件”权重。保存每个事件的log score/Brier及梯度，核：
- E_true grad_logits logscore=q_vector-p_true；
- 向量Brier的超额期望=2(q-1/2)^2，E_true概率partial=2(q_vector-p_true)；
- 预测NDU随q下降而升高，真实值不变，真实期望logloss/Brier反而升高；
- q<1/2时，预测收益ascent降低坏事件logit，proper-logloss descent提高它。

另对8个log-score返回的两个logits各作中央FD（16方向/32参考评分），对8个Brier返回的概率切向作中央FD（8方向/16参考评分）。proper-score参考使用直接概率负log或平方距离，不读取候选partial。

此“真实事件”是预声明二原子合成law的完整枚举，不是假称采集了外部世界的新观测。实际业务还需要预测先封存、事件后到达、动作覆盖和独立确认；本资格不能证明自然law已校准。

## 6. 固定拒绝与首错

8个node拒绝：负概率、质量不为1、越界后继、rho=lambda、NaN cotangent、非正root门、zero seed下不相容root、原子形状不匹配。另2个log-score拒绝：bool事件、无限logit；2个Brier拒绝：负概率、非单位质量。期待的异常类型/消息前缀固定，错误的拒绝同样记失败；这些是指定拒绝案例，不是生产成功。

异常首先登记type/message/location，再清理diagnostics；清理失败单列cleanup。未完成reference/candidate的输入与已返回值留在active上下文。正常比较失败继续完成固定菜单；非预期计算/资源异常停止并保存此前完整前缀。外部硬杀只能保证已经写出的记录前缀，不能冒称未返回调用完整完成。

TRACE逐条无缓冲写，正常收口fsync。RESULT中计数不含它自身写入；最后stdout返回RESULT/TRACE实际bytes/SHA和最终计数。写RESULT失败时另留FAILURE及stdout；任何错误不改为complete/pass。

## 7. 唯一入口与资源

source/launch.py只允许进程从-I -B启动，先逐字核SOURCE_FREEZE，再invalidate_caches并唯一runpy law_qualification.run。没有child、warmup、自动重试、安装或网络。源与freeze前后完整metadata/hash相等；Python/math二进制前后身份留stdout。

计划H硬帽120秒、CPU100、512MiB，科学正常合作线60秒。序列化、fsync、准备、前后身份、异常收口由外层120秒全生命周期硬帽覆盖；60秒不是失败收口保证。TRACE<=8MiB、RESULT<=2MiB、FAILURE<=4MiB。运行期源码只读，产物为全新目录；stdout/stderr由唯一owner完整保存。

固定128个命名检查详见check_menu.json；不是128个自然任务。确切调用和上界另见RESOURCE_PLAN.json。SOURCE_ONLY制作期间的所有候选/参考入口计数为0；实际成功与否只能由Root之后的唯一运行产生。

## V2 启动器身份修正（科学协议 V1 原样）

V1 的唯一实际 H 在 math.__file__ 采集处失败，未到达 launcher_ready 或 module_begin；原完整失败与请求保存在 lineage。此 V2 使用独立 root/key ndu-local-law-vjp-282018-v2，仅更改运行时身份分支，固定候选、参考、菜单、阈值、科学次数和预算均不变。

math 有 __file__ 时继续绑定原文件；无 __file__ 时必须同时核对 sys.builtin_module_names、__spec__.origin=built-in 和 BuiltinImporter。内建分支绑定实际进程解释器、Linux 已加载 libpython/libm/libmvec/libc/musl 的文件身份与映射设备/inode，前后相等；任何不支持或不相容身份拒绝。最多两次 64 MiB 二进制 snapshot，总 128 MiB 原预算不变；另将 /proc/self/maps 两次各 1 MiB 元数据上界及两个超限探测字节显式记账。完整意义与限制见 V2_REVIEW_ZH.md；该身份分支未在 SOURCE_ONLY 阶段执行。
