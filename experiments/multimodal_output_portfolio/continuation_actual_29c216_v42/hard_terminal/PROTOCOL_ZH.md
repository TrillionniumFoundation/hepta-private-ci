# 固定资格与下一生成实验的接口协议

本包有两个不同出口。A 是可以独立交根审后运行的六组有理资格；B 是真实 GC 可调用的
输出律/受限 proposal 库及预声明实验合同，**尚无完整 B outer/资源准入**。A 的成功不补 B。
作者只做源码、手工推导、AST/compile 和 metadata；actual 一律由 root 另立原件执行。

## A. 六组有理资格

固定入口 `source/run_qualification.py SOURCE_ROOT CREATE_ONLY_OUTPUT EXPECTED_MF_SHA256`。
允许 `python3 -I`，入口显式加入已核SHA的source目录；不导入text_law_bridge或NumPy。
KEY=`ndu-hard-terminal-boundary-six-29c21622-v1`。既有LR42或word资格不重跑、不混计数。

| 组 | 固定关系 | 独立预期 |
|---|---|---|
| Q01 | 零held梯度与跨硬阈值 | 0→20/21，held=0 |
| Q02 | 同一固定状态偏好映射、两种硬阈值 | held均正；80/89→0，与20/89→20/29 |
| Q03 | η4、等概率、factor=(1,1/4) | posterior=(4/5,1/5)，bar=±3/40，root seed2/3后±1/20 |
| Q04 | 同信息两行、对立两动作 | 至少一行CE regret≥1/2；只检查已证CE≤mean的有理界 |
| Q05 | 原joint(mean,min)与可选4H门 | joint3/5→13/20、NDU差1/21，I质量差−1/10 |
| Q06 | 共享同一logit的两相反信号 | 等种子抵消0，3/4与1/4种子和3/80 |

Q03真实收益定义为 `(0,log(2)/2)`，因子恰为 `(1,1/4)`；不数值计算log。
`log2=2Σ_{k≥0}1/((2k+1)3^{2k+1})>2/3`，故普通expected-return
logit梯度log2/8>1/12>3/40。资格只检查后两项有理不等式，级数证明在此明示。
Q06 root seeds是指定局部链式系数，不冒作实际native返回。
κ=A=0的有理子模型不是旧GC正参数盒的native资格。

成功路径：6 named requests、6完整returns、28固定关系检查。
内层helper调用：two_law4、affine_ndu8、joint_quality2、held derivative2；
不是16次独立科学实验。每例request/完整return先文件和父目录fsync，再保存检查并判断。
首错停止后续case，保留原traceback，不修参数/重试。

资源：单进程CPU soft20/hard22秒、AS256MiB、数学wall20秒；closing绝对截止
`min(entry+25, math_end+5)`。工作alarm先武装不可捕获`_exit(124)`截止再抛出；
同一截止贯穿source-after、ZIP、receipt与stdout flush，不取消timer后再退出。
外部normal建议40秒硬cap覆盖启动/不受Python调度的系统阻塞，无自动重启。
SIGXCPU默认终止；CPU/内存/磁盘/绝对截止失败只保证既有durable prefix，不保证末档。
每原件≤131072B、≤48件、数据总量≤1MiB；ZIP_STORED≤1MiB+32768。
ZIP外一个小receipt，工作/输出硬预算4MiB；入场free disk≥32MiB。
Fraction/tuple显式tag，运行计时float保存hex词，不混作严格数学输入。
ZIP逐字SHA/CRC/EOF回读；receipt在ZIP外防SHA循环；所有stderr原字保留，不假设空流。

## B. 新两结果文本输出律：预声明研究设计

### 1. 目的、数据与初态

探索真实输出回报路径能否更新生成参数。不声称新holdout，仅原已曝光两development
输入/旧三终端导出，不访问N7或未来目标。不作无法证明的全局首次运行断言；
唯一key与本任务已知执行登记由root原件绑定。比较新profile自己的before/after，
不把新baseline冒作旧三臂同目标。
封包前root已报告原同点整体J/H与成功状态；本作者没有读取其完整结果、十R或任何新W
trial端点。本设计仍标exploratory，不把已见aggregate或两个开发输入称新验证/holdout。

固定原B2 base23、kernel、原生成/critic起点和原两F embedding值。本实验不更新shared W，
不调用F/R、不重算foundation。root须绑定来源/normal/完整读回；库不创造ACK/PASS。

### 2. 参数与输出律

每实际node的text slot0为第一个原missing位置，仍须4 selected slots。
before目标读体前按94logits选top2；同分小ASCII先。trial复用同一support，不重选。
两个当前logits以温度1归一为生成概率；五风险终端用η4 normalized CE；
gross joint仍原 `(mean(q)+min(q))/2`。
本支持表仅覆盖两个已曝光packet的18个已声明node，来源为baseline公开信息而非target。
对新输入的泛化部署须另给可见信息support selector及其实际计算账；不自动沿用本有限表。

仅`T_bias[0,:]`94个F64词可变。其余三槽、T_weight、IAV、drive、critic、gain、duration、
旧owner/输入/偏好映射/事件kernel不变。同图global J列只消费94词：
`d=g/max(1,max(abs(g)))`；step1/16、原±4盒投影。精确F64词解释的
`Σ g_word·(new_word−old_word)>0`仅为proposal过滤。
零梯度/抵消/投影无位移均保留，不换槽/step/精度、不追加搜索。
固定两个完整N2生成，即使zero direction也不借旧after代替；最终还须新J。

### 3. 实际前向与target顺序

每端点原GC.generate_row两行、18真实node；每node强制两个字节分别调用
原compose→serialize→decode→visible，共36 bundles/144 payload。
同node两个样本IAV payload须逐字同；文本除一个指定字节外、长度及其它字节须同。
不能造旧Frame、套旧18/72或48/192 seal。新144seal须包含36完整样本、
node/owner/packet/support来源、payload bytes/SHA、原call/return及整批typed readback。
只有真实seal后，才能新namespace消费旧3export并绑定36个硬回报。
after也完整生成/封存/评分，不用数学常量性代替实际新字验证。

库`emit_pair/score_pair`实现每node原函数调用，**不负责整个144-seal、target loader或
root origin admission**。generation/release必须来自未来完整outer，布尔字段不是来源证明。
缺此outer与正式source/normal门，B不得执行。原source不因此改变。

### 4. 数值与五列接线

两原hard Fraction完全相等时，用解析CE恒等式：原共同Fraction、概率bar精确0，
不调用gc_cells。IAV样本相同，这3列必须走该分支；文本也可能同分，合法无信号。
相异回报用原gc_cells normalized实表达式；完整原返回先保全，越[0,1]失败，不clip。
其F64值投影Fraction不是精确实数CE。

非零局部bar只放当前text output两坐标，其它raw/state/output为0，不反传one-hot forcing。
既有GC.reverse只消费一次同图tape，完整五列与共享参数路径保持；其它参数bar仅诊断。
原inverse外current/dynamic/critic费用按原位置扣一次，ψ不重复加。
严格实数接受须新consumer涵盖额外生成CE，旧9-path消费者不自动覆盖18-path。

### 5. 费用与部署口径

本候选**预声明保留所有原规范fee words/位置**，新增selector的增量规范tariff为0。
这不表示softmax/抽样/额外枚举在硬件上免费，而是原“完整文本块+一次Emit”规范单位
在本新profile中包含一次输出选择。每条部署路径emit一个结果，仍支付全部原common四块、
critic、selected whole candidate，不按gain/概率缩水。两结果全枚举/评分/反传是离线工作，
调用、CPU与I/O完整记录；不能从账中删掉。额外硬件价/selector价须另立price profile，
不事后改本次规则。根的固定图费用扰动界可用于该额外价格的敏感性分析。

本库不实现完整在线sampler。action→event sign→16ticks→active raw-flow→text outcome
须在同可见信息、预算/停止/失败/clock语义下同律，才能把递归期待值作为部署目标。
有限枚举不是Brownian极限、Merton连续分配或实测路径延迟优势。

### 6. 固定计算结构与未闭资源门

两个真实N2：4root、16common actuator、32active children/candidates、512physical ticks、
16native LINEARIZE；before一次5列reverse：8native VJP、80active候选PB、40common PB、
10root readout、80physical PB、10initial PB、10input PB，不reset live tape。
每端点36compose、144serialize、288decode、288visible，加36硬reward父call，
共792原Recorder calls（before-target468，评分324）。两端点72bundles/288payload，
不要把每端点144误写成全实验144。
每端点90个terminal列：至少54个equal-payoff分支，0至36个真实CE cell；
每cell两次原CE＋一次局部PB。exact quality相等条件是预定分支，上限不是actual预测。
既有GC聚合每端点47cell/94rawCE另记；新文本律最多增加36cell/72rawCE。

未闭项：完整generation/retention/144目标新门；whole-owner和非训练词比对；
完整source/interface pins；每阶段request/return/失败prefix；由真实对象图推导AS、
磁盘、压缩前量和normal绝对截止。不沿用旧32MiB或经验压缩率，不捏造B资源已可运行。

### 7. 端点接受语义

主要目标是新profile完整raw-log递归J严格改善，且proposal字位移过滤为正。
四normalized gross H全部报告，不把4H-floor变成原NDU必要条件。
接受以**新图实际端点**为准，条件伴随和g·δ正不是硬收益证明。
严格实数提升另须独立包络`J_trial.lo>J_before.hi`，本F64库不签发该结论。
来源、共同域、预算或端点完整性失败一律不接受，原负结果保留。
两开发行改善不是泛化，也不能把完整目标oracle当可见信息actor已经实现。
