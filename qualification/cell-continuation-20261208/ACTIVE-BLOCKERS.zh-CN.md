# Hepta 连续研发的当前阻塞状态

检查点：2026-12-08 10:29 纽约时间；研发继续。没有创建每小时续研任务。
12月7日与12月8日之间有中断，不能将两段相加宣称连续20小时。
当前本地整合源21bfd78包含新PRETEST Rust与已执行的Python机制检查；
远端正在执行的正常入口仍冻结6cb367e。不同源码、工程门、科学收益、
正式采用和RSI各自验收，原失败与UNKNOWN完整保留。

## A—E 当前验收

| 阶段 | 已实际验证的部分 | 尚未闭合及下一项具体工作 |
| --- | --- | --- |
| A 真实学习闭环 | count真更新/发布/跨进程逐byte恢复；新的普通入口两次均完成真实Qwen特征与程序，分别在TRAIN解析和Decision精确join失败；Tool原生初次更新与两次ACK真实发生。 | 第三普通入口当前活动；还须训练/真实发布/冷恢复/下一任务完成。全父参数gen3持续更新和实际选择采用继续开发；shadow分数变化不等于采用。 |
| B 系统净收益 | 原16任务强ordinary 16/16，冻结Hepta 12/16，自适应15/16；迁移主指标NULL，ordinary更便宜。 | 同初态/信息/底座及含所有搜索失败的总预算，比较ordinary adaptive、冻结Hepta、七Cell；新任务、保持、校准和成本联合达标。 |
| C 机制收益 | 完整v3工具记忆实际发布；新consumer通过12+4项机制检查。八原起点GN/BCD全部16终点已完整核验。 | Tool记忆实际影响下一合法任务；PERC信息/校准、MEM旧知保持、PRED跨时间稳定、ACT停止、VERIFY独立信用。GN/BCD保护项仍失败，不能以TRAIN总J下降关闭。 |
| D 结构发育 | 既有连接、迁移、split/merge资产及固定rank3优化。 | 首个真实结构候选在完整搜索/迁移/评估成本下优于固定结构，且下一任务改善；固定rank3优化并非此项。 |
| E 递归改进 | 完整改进器/目标分离验收与人工数学、工程改进。 | Hepta自身生成后代改进程序；在新任务族、同目标初态、同总预算下提高改进效率。当前研究人员的改法不算系统RSI。 |

## A1 正常入口：失败原件、修复和唯一活动身份

1. 源1439aaa的第一次实际normal：CREATE和PROGRAM成功；2次Qwen forward、313 prompt tokens；TRAIN报`invalid type: map, expected f64`，0梯度/fit/发布。命令75.315623661s。119原件1,865,337B，公开115成员296,484B完整逐项回收，5个种子只在owner。
2. b593修复严格原JSON数值解码；fe353整包实际645/645、27 skipped，但整体覆盖门保留FAILED（默认test=false漏两CLI测试）。显式同源CLI另2/2 PASS，不能把原门改写成647。
3. 源fe353第二次normal：2次Qwen/313 tokens，TRAIN成功解析但精确原Decision join拒绝；0梯度/fit/发布，命令40.212867401s。Ledger规范化候选顺序是abstain,left,right，原消费错误地比较left,right,abstain。
4. 源6cb367e仅修正规范顺序join，支持集/所选动作/概率/签名/时限不变。真实回归1/1 PASS；原wrapper只识别复数`tests run`而保留FAILED_OR_MISSING_COVERAGE。独立只读原完整日志核对1/1，0新测试，未重写失败。
5. 第三原身份`ca1a-native-normal-readout-third-identity-6cb367e-v4-20261208`首次start因MCP timeout为UNKNOWN。原RESULT读取失败，库存完整分页最终报服务端entry bound exceeded。按工具明确幂等契约使用原key/完整stdin/argv/cwd核对，返回job `1a2564254fe-e37d-1ccce`、reused=false、launched；不能称找回旧job或证明旧请求未执行。原out/execution create-only前置门保留，未换namespace、未改源码；已观察UNIQUE_NORMAL_ENTRY_STARTED。本检查点无终态，forward/fit等未知，不填0。

第二次完整公开archive已在原端完成：356,354B、120成员，SHA
`e269f252ab0318c56edd0a4dfac37d4446c207b5bb657511d63539711ff69577`；
本地仅回收首65,536B，尚不能称全量回收。第一、第二次已知共4次
Qwen/626 tokens只是这两次原任务的账；第三及其他全项目成本另计。

## A2/C1 ToolState：真实发生的部分与消费缺口

原14次工具调用/3冷owner的13→26、26→27任务原件不变。此前三个
公开进程处理旧原件得到22,265B artifact，不能和当前native gen2混称。

源fe353的真实native Tool owner工程链在60s harness达到TIMEOUT。
初次child PID2908941确实exit0，实际CPU0.105127787s/wall0.109666063s；
初次完整返回18.841657884s。Model/roles/Dataset/Artifact/Memory五项
原postcheck均PASS；根与gen2两次publication ACK，grants_any=false。
真实gen2完整payload22,405B，SHA
`9a2429551c286d96555b804bd6059b994591e591f3e28d7ea15f1f3cd639a773`。
RESTORE-FREEZE通过，但无第二worker INTENT/STARTED/TERMINAL或CHAIN，
不能声称冷恢复成功。整测试仍1 TIMEOUT、0 PASS、391 skipped。

新stage_planner直接完整重算v3，保留14来源/2窗口/6事实/24兼容双射；
全局矛盾和当前上下文不相容均HOLD。12项纯规划检查实际通过；独立
13文件consumer的4项检查也通过，其中一次实际公共子进程读取旧gen2。
所有当前任务前缀明确合成，0新工具任务/0训练/0科学N；不计作下一任务收益。
原10文件生产者hash与历史runtime完整保留，不被当前consumer覆盖。

普通Tool owner factory、完整历史proof/Memory正文join、真实发布与全
祖先冷消费代码仍PRETEST。接下来完成derived publisher/cold、再以明确
新操作身份验证真实完整链。新Tool测试harness只为该完整链设180s；
Memory120s/Replay90s/Model60s/child25s等生产限额不变。

## A3 时间入点与真实连续学习

单样本零初始化BCE始终在一个输入方向的span中，不能靠增加原样本步数
创造新的排序方向。3073持久值中1025可训练，2048为固定归一化值。
下一代必须从完整真实父参数warm start，完整D2含旧行与新增实际Outcome。

新来源session已从原Memory policy revision1前进到2，gen3不得再拿旧
REPLAY-USES的revision1请求后继。冻结方案显式只读恢复同一仍有效原
NEXT session，所有原签名/完整grant returns和SQLite当前revision均核对。
到期HOLD，未知/partial不补签；本次数值预算保持5,000,000us。

真实Registry的with_verified_use在consumer调用前释放内部Mutex，
因此新末端source entry可以在ModelUse等待之后再读真实protected time、
Memory/Replay/角色窗口。实际writer/cut保持到标量返回；根检查在最后
时间读取前完成，后续只做时间比较/dot。新代码13cffd2仍PRETEST，不能
拿旧645/2/1测试结果替它背书。语义是调用入点检查，并非计算全程授权
不可撤销；已返回标量先保留，后置失败不能抹掉实际成本。

## C2/PRED：GN/BCD 仍有保护失败

固定8个原K20起点，GN8次fit、BCD48次fit，合计56；显式rank-SVD32、
QR32、Cholesky8、三角求解16、新终点梯度16、目标计算96、检查点88。
原GN全部alpha1接受，所有16终点原件完整保留。H的GN J/K20为
0.941174、0.855692、0.878093、0.835035；BCD为0.993104、0.985382、
0.964578、0.950420。

坏结果不能删：H/930823/860203的GN family1/K20为1.07667929；
两个H GN mesh/K20为1.199455、2.127172。按事后保护描述（非新gate），
GN四view×family加mesh仅2/4满足，BCD0/4。与旧CV两族TRAIN比较均4/4
改善，不代表新任务、时间稳定或保持。

成本排序也翻转：H增量GN0.269373491s、BCD0.531279308s；纳入具名
曲率缓存仅给GN、QR共享等已列区间后GN2.247215076s、BCD1.795483125s。
历史UNKNOWN/未计时尾部/运输等继续单列，不能称全项目总成本。

完整25,090,846B/397成员archive在ROG，SHA
`356369df58d4afd5e37bac25749b09485d362aafe4f57978197bd2e30db48b72`。
根66ce6c8独立核验308索引JSON/8链/88 manifest/3872数组描述和全部
16终点/事件/费用公式；88 NPZ仍远端，不能称本地raw arrays已全回读。
旧600 UNRESOLVED曲率标签保留，rho=0条件窄界不构成严格证书。

下一只读诊断已冻结八个原GN方向、64原数组、32固定乘法，0fit/新方向/
future。完整约化残差Jacobian包含head重拟合与残差项，不能拿总J包络
抵消替代单族风险导数。协议和reader已审，数值尚未执行。近似slope符号
只用于定位假说，不宣称严格一阶冲突或有限步越界证明。

## 七类功能角色

| 角色 | 当前已接入/推进 | 下一闭合证据 |
| --- | --- | --- |
| PERC | 真实冻结encoder、严格公开曝光与来源身份；ACK不造目标标签。 | 同信息预算下有用信息、失配检测、校准。 |
| MEM | 真实v3发布及完整消费器；来源/窗口/矛盾不丢。 | 新事实影响真实下一任务、旧知保持、撤回失效。 |
| PRED | 同起点GN/BCD、完整风险与时间项诊断。 | 未见时间/任务及保持收益；与学习诱发表征漂移分开。 |
| CTRL | shadow和ModelUse排序权限分开，末端来源门。 | 合法实际选择差异及收益，全决策信息/概率/成本保留。 |
| VERIFY | 独立角色/原Decision与Outcome精确join/历史冻结。 | 目标相符独立标签、校准和确认窗口；签名不等于科学独立。 |
| ACT | 实际CAS、fresh read、停止、UNKNOWN/create-only。 | 新策略影响下一实际动作，失败/停止成本可回读。 |
| LEARN | 真ModelUpdate/发布原ACK/完整权重与runtime；gen3连续来源设计。 | 非零父参数真续学、全祖先冷恢复和独立收益；D/E另外验收。 |

## 资源

Colab原allocation曾为UNKNOWN且库存冲突，kernel0、owned=false；Kaggle
原查询403/提交UNKNOWN。新的只读同key云观察首次timeout后，现获
ROG job1a256451709-e37d-1cd03、reused=false；尚无其终态，不更新科学
资源状态、不分配/kernel/换账号。云确认cohort继续保留。

H曾多次MCP timeout，目前已知文件/原操作读取恢复，完整库存接口触
entry bound。原件回收与当前实际normal继续；源代码合并、证明和有限
机制检查并发推进。无假时钟、生产TTL延长、故意拉长20小时作业。
