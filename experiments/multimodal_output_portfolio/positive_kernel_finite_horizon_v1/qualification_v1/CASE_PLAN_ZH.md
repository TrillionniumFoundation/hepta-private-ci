# 固定九案资格：源码交接与精确参考

本目录是一份新的资格合同，不改写原 source-only 传播器或其旧 HANDOFF。当前只有源码、协议和AST/compile准备；九案尚未执行。实际唯一运行由根代理负责。

## 1. 来源和资源

source/error_bounds.py 9020 B，SHA-256 1d965d15db96c24dd83726987305b9b2e0b78d440317fdc3bbb625aceeb92261，逐字继承已独审源码。

source/run_once.py 5007 B，SHA-256 c4c1832079c55ddf4dc4479b2252ee8517c3531b881a747e5dc97f0e067c2dbb，逐字继承已经实际通过的正核参考外层。它保留 experiment.py 入口，create-only actual_v1，科学子进程60秒wall/60秒CPU、256 MiB地址空间，原8 MiB单文件限制；超时/非零退出保留原两流、已有前缀和源前后，再归档核SHA/CRC/完整内容。外层控制和归档耗时如实另记，不称科学进程额度等于整个文件系统操作耗时。

没有模型、远端、目标、积分、求根或采样。没有自动重试、调整参数或放宽门。原模块的 source-only 历史记录不追认，本次实际结果属于新目录和新合同。

## 2. 固定案例与调用预算

| 案例 | 检验目的 | 候选API尝试数 |
|---|---|---:|
| Q01 | N=0，terminal误差保留，direct为0 | 1 |
| Q02 | F逆前误差缩半，后置fee不缩，总13/100 | 1 |
| Q03 | 两Stop的近似表平局选第二，d=7但direct=真regret=1/5 | 2 |
| Q04 | 两层完整world，27策略独立枚举、逐点和统一界 | 5 |
| Q05 | 仅初始U0加100，direct不变，symmetric加2Δd | 3 |
| Q06 | 不删除未来r1，direct从1/10到3/10 | 2 |
| Q07 | Stop不传播terminal1000，direct=1/50 | 1 |
| Q08 | 6个固定拒绝入口 | 6 |
| Q09 | Fraction/tuple显式JSON投影和按外部layout恢复 | 1 |
| 合计 | 16正常返回、6预期异常；9案 | 22 |

接口次数为 action_error 2、backward 8、same_table_defects 5、uniform_bounds 6、project_exact 1。dataclass数据构造、参考分数运算、记录和内部断言不另称独立实验。

Q03特意允许在近似平局时选第二动作；较小index破平局只规定Q04的选择器。Q05不重新枚举27策略。

## 3. Q04 独立手工核对

定义继续算子
\[
T(v)=\lambda[\max_K E_Kv+\text{payoff}]-\text{fee}.
\]
所有lambda、kernels、payoff、fee、critic和bias逐项写在PROTOCOL.json，不由预期结果反求或调参。

终端真值为(3/5,1/5)。layer1两状态的三个真动作值分别是：
\[
s_0:(21/100,\ 7/50,\ 11/50),\qquad
s_1:(8/25,\ 81/200,\ 13/50).
\]
故真Bellman子值为(11/50,81/200)。根的三个真动作值为
\[
(3/10,\ 6/25,\ 689/2000).
\]
这独立核实根给出的最优689/2000。

近似表由固定critic输入和原bias构造，分别是：
\[
\widehat Q_0=(57/200,\ 13/50,\ 11/40),
\]
\[
\widehat Q_{1,0}=(43/200,\ 113/800,\ 409/2000),\qquad
\widehat Q_{1,1}=(8/25,\ 641/1600,\ 57/200).
\]
所以选择(root0,s0=0,s1=1)，根实际策略值3/10，真损失89/2000。参考实现独立枚举3³个确定Markov策略，将每个完整政策、两个child值和根值全部保存；不调用候选的传播函数算最优真值。

对应d为root83/200、s0 7/200、s1 81/1600，terminal误差(1/50,3/100)。按证明独立代数推得：
- 逐点根最优值误差包络1617/3200；
- 逐点根策略值误差包络43/100；
- 更紧根direct regret界337/3200；
- 统一direct界1821/8000，统一symmetric界8461/8000。

资格既对照这些精确数，也逐状态检查真实值/策略误差与真实regret是否落在返回界内。它不会把candidate包络自身当独立最优oracle。

## 4. 拒绝和类型ABI

Q08固定6项：float误差(TypeError)、未归一概率(ValueError)、Stop非零灵敏度、kernel长度不符、uniform长度不符、lambda>1。预期异常的完整type/message/traceback先保存，六项齐全才验收；未知异常不解释为成功。

Q09保留负分数、同内容tuple/list、Fraction零与整数零、嵌套bool/None/string及大有理数。project_exact返回JSON结构后，JSON本身不能区分原tuple/list；仅由独立保存的原类型layout恢复。这项信息损失被明确测试，不把JSON list冒称原tuple。

## 5. 全部实际返回先保全

每案先写INPUT；每次候选调用先写REQUEST，完整返回或实际异常先写RETURN，之后才索引或用于后续构造。每案完整RETURN先写，再写并判断CHECKS。Q04独立参考枚举及Q09原fixture另外先保留。

值编码显式区分Fraction、tuple、list、dict和dataclass；预期float拒绝输入保留hex与IEEE754字。该格式保证完整值与类型，不宣称immutable对象的别名身份也被编码。

首次非预期失败停止后续案例，保存FAILED_PREFIX；不重跑或改变预期。若全部成功，预期returns目录78文件，外层归档89成员（78返回文件＋6控制文件＋protocol/manifest/3源）。这些是固定成功形态的静态计数；实际退出、文件数和归档身份只能在根运行后填入。

## 6. 启动入口

根审阅并冻结SOURCE_MANIFEST/PROTOCOL后，运行同字source/run_once.py，唯一参数为本目录绝对路径。它启动同源experiment.py并写actual_v1。当前没有actual_v1、真实请求、科学START或RESULT，本稿不补造它们。

