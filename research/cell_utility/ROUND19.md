# 第十九轮　五端学习、真实执行与有用功归属

[22:37 两仓快照](recheck/DEC26_2237.md) · [21:53 快照](recheck/DEC26_2153.md) · [增量回归](recheck/DELTA21.md) · [上轮](ROUND18.md)

**五机用新增样本算出了相同的联合模型，但在 4,700 段保留对话上，全合并比初始重解少答对 5 段。** 在同样的任务上，若把原 BP 模型换成重解过的读出头，再把后续数据的贡献合并计算，会误判在线学习有收益。这里已有多机的计算证据，仍没有真实外部用户的有用功结算依据。

## 真实语料上的编辑范围

在 [TicketTalk 公开角色扮演对话](ticket/README.md)上，16 个训练文件有 190,147 个决策位置。使用此前示范动作和文本判断下一次工具名或不调用，未执行购票。测试去重后为 4,700 段、46,987 个位置。完整命中要求该段所有位置都正确。

|问题|实测结果|技术决定|
|---|---|---|
|两层直接解能否替代反传|首次测试解析方案 702 段，反传 1,326 段。只计拟合前者较快|保留质量对照，不能只按训练时间选型|
|偏差是否只出在读出|[固定反传表示再解头](ticket/DIAGNOSIS.md)为 1,323–1,335 段。把反传限制在九个方向上只得 829–844|优先改善表示|
|残差二阶矩是否补足|[二阶解](ticket/QUADRATIC.md)为 823 段，仍低于两遍反传，耗时也较长|不能据二阶信息增多推断获益|
|增量更新是否提高后续服务|[八份启动](ticket/STREAM.md)，后八份先预测再纳入，共 9,411 段。仅重解一次增加 46、22、26 段。继续解头贡献 −2、−3、−2 段|单列重解收益，首次表示依赖的样本撤回时还需重学表示|
|原生计算有多快|[原生程序](ticket/NATIVE.md)及[八列版](ticket/BLOCKED.md)在 16 份上整数矩全部匹配。原生累计 10.931 降到 5.080 秒，含共同准备 12.947 降到 7.705 秒。数值库本机 0.415 秒|HIA 能承载精确的端上计算。现有跨进程实现未取得相对数值库的时间优势|

另在[整数权重最小编辑](neuro_joint/student_teacher_headtight/README.md)中，对 126 个不同旧头和 433 个已披露时刻，允许按时刻选位置时，两组各需 15–17、9–11 项改动。矩阵和目标也不同。这个有限范围内的改动下界不证明任意深度模型可无反传学习。

## 让 Cell 互相学习的约束

[真实五机](ticket/PEERS.md)在共同表示上接受 95,124 条新增派生训练行，五台分别构建本地、单向邻居、全合并等模型。25 份模型分配与 234,935 个返回动作先后封存，全部核对成功。初始头、本地、环邻、全量、排除本端的完整命中依次为 1,256、1,256、1,255、1,251、1,252。数据经中央转送，基础表示依赖 BP，五个设备由同一用户管理。没有测到自主发现邻居、独立节点间无中继交换或自动组织持续获益。

[所有 32 个来源子集](ticket/ATTRIBUTION.md)在本机重建。只有 16 段会改变整段命中，8 段涉及五阶交互。单独退出合计 −10，而全体变化为 −5。80 种单次增加中，14 种变好，45 种变差。即使容许事后选子集且所有消费者均不能受损，最多只增加 1 段。反事实没有算作实际消费。[公开核算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4514b99078f4adbda9a53eb6c5da9192b1ea376d/qualification/trajectory-useful-learning/coalition_cost.md)区分逐次安装、最终效果和同时覆盖个体要求的成本。

## 其他教师和用户反馈能否提供额外信息

* [三端迁移](neuro_joint/student_teacher_crosscell/README.md)每服务抽取 8,192 个合成户，十项同时下界均小于零。[完整分布](neuro_joint/student_teacher_crosslaw/README.md)确认图书服务在换词后丧失优势。[27 种教师分配](neuro_joint/student_teacher_crossmix/README.md)有两个双教师配置能赢选路受限的单教师。把搜索范围对齐后，[110,592 个候选包](neuro_joint/student_teacher_crossmenus/README.md)未给出四种条件下同时胜出的多教师方案。这个结论限于当前特征和读费，无法推广到所有基础模型。
* [匹配购买次数](neuro_joint/relay/direct_flight_spend/README.md)时，反馈的额外价值为零。[重复试验](neuro_joint/relay/direct_repeated/README.md)只看第四次是 37 对 36 个任务，算探索期均为 148/220。[限制改派](neuro_joint/relay/direct_reserve_choice/README.md)多成功一次，[固定前五次](neuro_joint/relay/direct_five_slots/README.md)无反馈也达到 154/220。[时钟核验](neuro_joint/relay/direct_five_clocks/README.md)中恒定偏移下仅有两个可能集合，任意重排则差距可从 −5 到 +5。适用范围仅为六份已见的模拟档案。
* 真实 SDK 接入模拟业务后，[近期反馈](host/native_cell/journal/weights/cross/active/delivery/feedback/drift/README.md)使同一先验少错 44 次，只减少 1 字节载荷。[压缩确认](host/native_cell/journal/weights/cross/active/delivery/feedback/frames/README.md)的 5,010 个配对请求返回一致，含审核、重发和撤回共从 236,876 降至 89,766 字节，首次往返总时却增加约 18 毫秒。这些数字不能当成线上带宽和延迟承诺。
* [公开侧同步成本](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/fa19e37103ef27c21a8d719d11753bb0e407a1ba/qualification/trajectory-useful-learning/priced_trials.md)对 5,120 个配对模拟面板复算。按上界选出的稀疏检查点在强信号下反而更贵。同步次数、及时发现和检测开销要分别计量。

本轮没有改变生产采集、部署、共识、采纳或付款权限。大范围语义迁移、自主路由对强基线的持续优势、撤回对所有表示和副本生效、独立真实消费以及新基础模型训练仍需各自证据。两仓最新来源核对也未发现足以使生产资格成立的新材料。
