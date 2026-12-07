# 原生 Circuit 搜索：认证观测复用的完整成本对照

本轮针对上一个原生实验实际测出的瓶颈实施并验证优化。原搜索在每个候选连接对重复执行相同源的状态推进、编码及认证接收。新的私有缓存先通过原接收器取得数值观测，在同一不可变训练请求内供候选头拟合复用。

两份预先固定请求，8个交错原生进程，1,344次实际原生fit，全部候选artifact字节、训练/plan摘要、验证误差、部署字节目标和最终选择精确一致。两个任务的完整子进程CPU比值（原路径/缓存路径）为4.1022908177与4.0500188634。实际搜索消息字节数分别减少80.9512439443%和80.9523005406%。这是有限候选搜索的局部成本收益，不能作为整个foundation model训练、BP替代或真实网络吞吐的倍数。

## 先确认原瓶颈

原debug六任务实验在[PR8087](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8087)单独封存。本轮先构建完全未改数值代码的release版本，SHA256 02011625251bbf85186c3923364327887446d8141b7dd0b20d68f5c5ab268af1，构建15.253807708秒。两份固定旧fit请求各168次原生fit，全部非计时字段与原debug模型精确相等。

这两次完整原生运行耗时4.863182917/3.291120416秒，CPU为3.361641/3.272870秒。其中原生codec计时3.110715746/3.055835718秒，所有solver调用合计0.000371838秒。第一进程较大的墙钟开销保留，不删除为所谓热身。协议据此冻结缓存对照，而非把原debug/release差异归功于缓存。

## 数值复用边界

固定cover是[0,1]、[2,3]、[4,5]、[0,6]。每个episode、policy、fault执行4次原transport::observe，所有缓存值都来自原认证receiver。source0重复执行并比较两份不同profile域的数值和计数。没有从原输入直接填receiver、跳过MAC检查、把一个profile下的packet改成另一个profile，或从JSON恢复缓存。

每源state、发送决策、固定丢包/延迟规则和receiver序列状态在本profile中独立，完整论证见FACTORISATION.md。候选使用两个已接收数值向量的拼接；原训练episode顺序、Q24特征、标签、原生ridge objective、参数和选择顺序保留。缓存只存在于一次不可变FitRequest的内部，既无公共constructor/Deserialize，也不进入任何权限或部署路径。模型推理继续调用原transport。

逻辑部署目标与真实搜索工作分别记账。CacheReceipt.logical_training_wire和logical_validation_wire保留完整84候选的逻辑计数，其elapsed明确为0；Model.training_wire/validation_wire及actual字段只记录真实canonical-cover执行。缓存不声称已经实际发出所有候选的wire流。

## 冻结、测试与身份

原release对照协议提交3063496f108547cc74e109d0196bf39211209c11。
缓存协议在实现前冻结为78b08a3a35511dc0e26e5bff23b598d1a203b5d9，CACHE_PROTOCOL.md SHA256 6ccfc27e7160de9fe9f909360dca9c6fbdf3ff8428a6ffb07d4011dacff9359c。
实现f0f048e912d8fc8991d43a9e9d853a863fe74f0f；测量运行器和证明再冻结为f9f5ec2830d7b7c523f48bd0f22da447d2ef9096，实际受验及测量codex-rs树均为adefc1f9d82b446e4b77fa27bfa2916069b471d6。
测量release二进制SHA256 c3d7c8d8eb545f52aec1e78bb2ac4459417bd468842d37b11b181054e1949cd3。

定向just test实际4/4通过，0 skipped，Nextest 18cff68a-b297-42ee-84b1-bb757cb6f55c，测试0.820秒，含编译whole command8.078515541秒。新增两项为完整original receiver对照，以及实际original/cache完整候选模型对照；不是静态常量测试。3个边界episode × 21对连接 × 4policy × 3fault=756个原transport结果逐项核对，包含缺失、零值、负值、重复事件、早到和最后tick事件。另一个测试真实执行原搜索与缓存搜索的各168次fit；保留原例子的1次fit，故测试内共337次fit。

新release构建2.685303709秒。测量完成后just fix/fmt均exit0，分别7.302457458/0.119599083秒，没有改变任何源文件，树保持相同；未因样式重复测试。保留已有Cargo patch/metadata警告，不宣称strict全仓Clippy。无依赖或lock变更，也没有全upstream工作区测试声明。

## 8个原始运行结果

A是原fit，B是fit-cached，使用同一个新release二进制。顺序为66231的A1/B1/B2/A2，再66323的B1/A1/A2/B2。每项168次原生fit；每个任务/模式只有两次重复。RSS是wait4针对实际被收割的那个子进程的ru_maxrss原始平台值，保留macOS记录，不以历史累计最大值冒充每次峰值。

| task | 模式 | 完整子进程墙钟秒 | 子进程CPU秒 | ru_maxrss原值 |
|---|---|---:|---:|---:|
| 66231 | A1 | 4.709046 | 3.393651 | 28622848 |
| 66231 | B1 | 0.836243 | 0.823675 | 30343168 |
| 66231 | B2 | 0.838513 | 0.825867 | 30490624 |
| 66231 | A2 | 3.399942 | 3.373250 | 27197440 |
| 66323 | B1 | 0.841872 | 0.827015 | 30425088 |
| 66323 | A1 | 3.380994 | 3.361501 | 27033600 |
| 66323 | A2 | 3.413002 | 3.390897 | 27131904 |
| 66323 | B2 | 0.854181 | 0.840236 | 30326784 |

两个任务墙钟比值为4.841892631和4.005769256。第一个任务的首次A启动有明显额外墙钟开销，因此CPU比值及完整原始逐次数据更便于判断，未删去或事后重排任何执行。共享宿主的前后load记录均保留，不能将两次重复推广为一般速度分布。

每个缓存请求有4,096个私有条目，16,384次真实transport调用，对照86,016次逻辑候选观测；duplicate source检查4,096次。缓存的数值record payload与episode-id字节另列，BTree节点、allocator和其他进程内存不混作这些payload。实际子进程峰值从约27–29百万平台单位变为约30百万，完整表保留了时间/内存取舍。

8次测量的每个Model都先完成全字段比较才通过。A去掉4类计时字段后与冻结旧模型完全相等；B仅另外用明确的logical wire计数替换actual search wire字段后比较，所有数值和artifact字段仍精确相等。comparison使用禁止NaN的规范JSON，结果摘要、模型、receipt、输入和二进制哈希都封存。

## 完整成本与边界

对照外层进程实际18.683334417秒，CPU17.242193秒，包含输入解析、模型序列化/写盘和独立比较。各原生计时、cache construction、内部fit、solver与外层时间互相嵌套，不能直接相加。COSTS.json分别列原release构建/336次初始对照、337次测试fit、新构建、1,344次交错测量和最后样式步骤，总计2,017次本轮原生head fit；不把上一研究的拟合又算到此轮。

实际应用消息字节指内存中确实执行编码/验证的包，不是物理NIC字节。缓存减少了搜索的重复工作，部署推理的消息profile与完整成本仍由原实验定义。本轮没有新增fresh样本、教师调用、反向传播、GPU训练或系统能耗测量。没有更改标签、MSE门限、候选策略或regularization，也没有把之前的fresh评估重复记成独立新试验。

下一层目标仍是具有真实轨迹、独立用途的在线Cell训练与更一般的可学习网络。此缓存实现不能授予ModelUpdate、ParentUse、Evaluation、adoption、唯一工作或奖励；所有数值观测维持DENY_ALL。固定两源feature的可分性不适用于跨源attention、共享拥塞/重放预算或耦合接收器，后者须建立新的证明及协议。
