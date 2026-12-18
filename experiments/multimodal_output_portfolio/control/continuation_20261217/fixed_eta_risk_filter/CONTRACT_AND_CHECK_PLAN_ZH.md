# 有限风险滤波：精确参考实现与唯一原路径核对计划

状态：首跑前冻结；两Python源均未AST、import或运行。不得用本计划代替实际结果。
目标是证明一个固定合成joint-law算法闭环，不是自然数据、神经训练、统计泛化或生产授权。
依据理论 f1c8589028a296b8593b0430174042c6c0fb8d7c；理论/独审已发布cbfb3b62b39de289865241466d648d6e78914f43。
理论独审为e00d597dc6ff170c4addb4a1af28c29bc0914b97。

## 1. 精确数学域与输入边界

η固定为ln2，net reward和terminal均为整数，故exp(-ηr)=2^{-r}完全用Fraction计算。
S/O/A各1..2，H为1..3；每(k,s,a)联合row含1..8个唯一(s′,r,o,count) atoms。
count为1..16且每row总数≤64；实际概率精确count/rowtotal，不经过F64或Q32投影。
reward及terminal在[-4,4]；known action cost为0..3；observable budget为0..12。
输入维数、tuple层次、索引、mask及整数均拒bool；belief/reference向量只收Fraction、不收float。
输入Fraction分子/分母各≤2048bit；递归进入的新状态重新检查，同样fail closed。
该bit限是函数入口域，不声称每个临时乘法均≤2048bit；固定维数/深度仍给有限算术规模。

Kernel冻结原tuple并验证joint keys/质量，保存canonical输入SHA256与row totals。
不可变性是可信Python调用环境内的frozen dataclass/immutable tuple；不防反射或恶意重写host。
工作计数器是显式算法预算，不是不可绕过的沙箱，也不计全部Python验证/JSON/OS费用。
每个atom visit及DPP/terminal节点收费，主共享limit250000；超过即失败，不自动增额。
一个Work(1)另作固定拒绝例。真实CPU/RSS/wall上限由ROOT父入口实施。

合法菜单=当前time mask且cost[a]+future_minimum_cost[k+1]≤remaining。
future_minimum_cost是各未来层mask内最低known cost之和；本模型cost不依hidden state或观测。
所以该前瞻可行性精确，不是用期望费用代替硬预算；未知duration/hidden-cost chance约束不在范围。
fixture reward已扣cost；budget只扣资源units，不从reward重复减费。
物理更新保留b、ν与真实p；参考更新保留ρ/q，零物理p时physical_update拒绝。
reference_update在相容support锥内返回零risk、b=None，只作零贡献分支；mass0时β为None。
DPP输出partition和确定tie规则的policy tree，不计算log近似CE；不归一化后丢mass。
非零risk与b严格同支撑且budget可续，才保证物理正概率history的完整policy。
strict-subset cone的tree可含None，不可直接部署；rho0返回0只是代数零质量约定。
尤其rho0且budget不可续时，该0不是空策略集的最优值；部署须另拒绝或补合法策略。

## 2. 固定三个模型

主模型：S/O/A=2、H=3、prior各半、initial budget6、cost=(1,2)、
每层mask3、terminal G=(0,1)。每个k,s,a枚举s′,o∈{0,1}：
count=(3若s′=s否则1)×(3若o=s′否则1)，rowtotal16。
a0的gross reward为2·1{s′=0}；a1为4·1{s′=1}；net=gross−cost[a]。
该joint law有hidden-state persistence、informative observation和hidden outcome相关净reward。
所有observation历史有正概率；budget6使全部128个二元history-policy合法。

Regime：S/O/A=2、H=2、prior各半、cost0、budget0、mask=(1,3)、terminal0。
第0层只允许a0，s′=s，o0/o1各半，reward=1{s≠o}且不交给actor；
第1层s′=s、唯一观测o0、reward=1{a=s}；a0/A、a1/B。
共4个有效后续policy：(0,left,right)，按left/right词典顺序完全枚举。
Mass：S/O=1、A2、H1、cost0、budget0、terminal0；action0 reward0、action1 reward1。
完整三模型canonical fields与identity进入实际verification，不仅报告hash。

## 3. 六组及固定规模

1. 主模型128策略：7个decision节点按observation-prefix breadth-first编号，
   code∈[0,127]第i位是节点action，共1+2+4节点。
   每策略原oracle展开2初态×4³atoms=128路径，共16384条。
   q=(1/2,1/2)与(1/3,2/3)分别过滤，每正prefix核ρ=Lν、b、β/mass及实际预算。
   全128值须与原oracle精确相等；两次DPP等于128值最小值，返回policy也须对应枚举同值者。
2. Regime4策略×4路径=16条；原值9/16、1/2、5/8、9/16，两q的DPP均1/2。
   普通posterior相同而ν不同；collapsed任意固定混合的9/16由两个端点同值推出。
3. 主budget3强制每层a0；DPP/过滤值等于已保存a0原oracle值。
   原law不变，不重展开第二份路径；budget3选a1、budget2继续均指定拒绝。
4. Mass2策略各1路径，原partition1和1/2、β相同而mass不同；DPP必须选action1。
5. 真p0物理拒绝/reference零贡献；ρ翻倍值翻倍；ρ0返回0，不对log0求CE。
6. 20个明确输入/不可变性拒绝，逐一核异常类型和原因子串，不将任意异常当通过。

总原oracle134个policy、16402条完整路径；主128之外只有固定4+2小例。
过滤对照265次（128×2+4×2+budget1）；8次成功root DPP、2次预定DPP拒绝。
拒绝共23=域20+预算2+zero physical observation1；无增样、调参、种子或搜索。
上述是首跑前计数，不是已观察结果；实际work/路径/完成prefix必须保存并核验。

## 4. Oracle独立性与保留原件

oracle不调用filter、aggregate、tilt、terminal_value、DPP或model.legal。
它直接从原rows按count/rowtotal展开隐藏s、reward r、observation o，
逐路径累计net reward+terminal，再用整数2次幂计算目标并累加真实物理概率。
策略查表仅看已观察o-prefix；预算只按声明cost逐路径扣除，不把隐藏s/r给actor。
这种有限隐藏路径穷举不是MC，也不依赖oracle与filter重复同一动态递推。

original_paths.jsonl逐leaf保存
[label,policy_code,states,rewards,observations,actions,remaining_budgets,probability,terminal,total_reward]；
Fraction为[numerator_string,denominator_string]。所有134个policy的全部路径均保留。
失败不删除既有路径/完成policy；main/regime pending_policy保留当前oracle及逐q已返回结果。
log每policy flush；OS强杀可能丢最后缓冲段，不补造未到达结果，最终gate须非零失败。
报告保完整128值、三kernel原字段、DPP树、各组值/拒绝、源前后SHA及实际work数。

子输出仅两文件：original_paths.jsonl≤1792KiB，verification.json≤256KiB，总≤2MiB。
每path行另限256B。按本固定fixture的ID、长度、reward与概率整数可保守界每行≤100B，
故16402×100=1640200B小于path cap；实际字节仍是首跑验收，不因估计解除门。
stdout小摘要；父须保全部stdout/stderr与原文件。文件发布失败或OS kill时不保证子报告。
candidate_accepted=false、production_authority=false恒定；不会改任何旧模型/门/结果。

## 5. 精确源身份、唯一命令与真实资源

Python≥3.9标准库；无numpy/torch、网络、RNG、exp/log或旧求值器。
核心只从同次读取并核hash的raw bytes compile/exec一次；实际执行前ROOT核完整源快照，
子完成后再哈希两个源。此处不把路径前后hash单独当抗敌对TOCTOU隔离。
主250000计数之外，父必须实施单核、CPU5/6秒、whole10秒、AS128MiB、FSIZE2MiB。
这是拟采用的短stdlib固定门；代码不自行设置OS限额，不声称一定在该预算内成功。
一旦超时/异常保完整prefix并失败，不自动改q/模型/策略数/预算重跑。

核心 finite_risk_filter.py：Git 8cd799671b7d25d0e8a6ba2268e5c275e5c4af05；SHA256 728c42a91722a1af91a3e1b38b8791bb8ff2e23f9b12960f5047f9b03af364c6。
检查 verify_finite_risk_filter.py：Git 3b40b9e3b2db7d6689861437a15b8a86057377e6；SHA256 fa07c63a9600037bca59fefe0f1f1349a01560045d8df07b5ee9ca993657aa7c。

materialize两个源及本计划，run_01须不存在，精确argv：
~~~text
python3 -I -B verify_finite_risk_filter.py --core finite_risk_filter.py --out run_01 --expected-core-sha256 728c42a91722a1af91a3e1b38b8791bb8ff2e23f9b12960f5047f9b03af364c6 --expected-source-sha256 fa07c63a9600037bca59fefe0f1f1349a01560045d8df07b5ee9ca993657aa7c
~~~

当前只冻结未执行。ROOT独审后拥有唯一实际执行及原件归档。
这个参考没有学习/压缩真实encoder，不假定实际自然系统存在该有限hidden-state K；
将来真实接线须提供同一联合law、观测信息、费用/预算与terminal的可核来源及总体误差条件。
当前Rust joint predictor的observed-state/net-reward接口不因此变成hidden-state动态滤波器。
