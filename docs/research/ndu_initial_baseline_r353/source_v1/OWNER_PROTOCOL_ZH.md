# R353 单次正常 CPU600 执行合同

当前状态 SOURCE_ONLY_UNEXECUTED；Root 唯一派发与普通 Git ref writer。本作者未导入或执行候选，没有 NN/P160/root/solver/Torch/训练/采样/H 调用。

## 入口及三个私有输入

公开入口为 `LAUNCH.py`，无参数。正常 hepta-compute 已创建单个受限 child，入口在该 child 内调用 `owner.run` 一次；不再创建科学子进程、不安装依赖、不换 session、不 kill PID、不自重试。优先正常 Colab/Kaggle 可用且 task-owned 的 CPU600/as16g profile；账户、真实 plan request-id、私有 manifest 与 staging 路径由 Root 绑定，不在本包猜造。

三个私有输入固定为 `r353-source.json`、`R350_SAVED_INPUTS.original.tar.gz`、`R350_EVIDENCE.original.tar.gz`。单件必须小于4MiB，总计小于8MiB。公开 launcher 只含源码包 pin/allowlist，不嵌原提案参数或完整旧结果。源码 JSON 逐成员 pin、create-only 写入0400、fsync、完整读回；真实 source before/after 也须相同。

旧输入归档3499785B/e9bb0f…含164件20968207B；R350实际归档921536B/9fa3ee…含130件4381067B。两个归档均 `O_NOFOLLOW`、同 fd before/read/after 九项元数据与完整 hash；只解包到内存，不提取父源码执行。每个成员必须在固定索引内、唯一普通文件、exact size/hash；拒绝链接、sparse、PAX、unsafe path、额外成员、非零 tar 尾部。gzip 读到EOF校验CRC。结束再逐件内存 hash 和同路径完整物理读取，前后元数据/hash必须相同。

## 固定顺序与新准入

先读取原完整菜单和R350 RESULT，核全部16提案在各seed内的80个初态words一致，保留所有原endpoint pins。旧64case逐件接合原输入、NN/forward身份、完整最优值区间及原实际成功状态；不重算旧 NN、forward 或控制。

seed顺序34101→34102。每seed新建一个原 `Work`，在同一块中先读取32个旧case，准入该seed的独立 `InitialPoint`，再依 public_0..3 做四次新直接初态 NN 与 saved-forward。每次固定借用旧 joint/r3 同context的 q 与五个中心，不根据任何新值改变。新 `InitialEncoding` 有独立token和一次消费；原 `RadialRay`/`EncodedIntervals` API以及十个父科学模块原字不变。

`InitialPoint` 自身吸收该点的失败；完整冻结调用链由 `driver.run` 的异常边界调用 `WorkBlocks.fail`，停止所有后继。不得把这个有限程序的保证扩为任意 Python 调用方都具有账户隔离。Python 私有token是普通接口身份约束，不是对恶意反射的安全边界。

每seed四次完整求值落盘后才计算32个context gain和16个split gain；完整第一seed的证据/比较/block均成功保存，且`blocks.finish`成功后，才可创建第二个Work。失败时记录首异常对象、已有输入、完成的cases、当前NN/control receipt和Work，不消费下一seed。core异常时未返回的局部根记录不假定存在。

## 数值目标与接受含义

初态下界是固定可行q的value下端，上界是value上端加完整20维support-gap上端。旧64最优值区间只读相减，得到64个context gain；每split两项原权重1/2用P161整数端点合并，得到32个split gain。

成功完整性要求2admission、8NN、8forward、40返回根包围、64旧case接合、64context/32split比较；不要求任何gain为正。严格负、精确零、包含零的未决、异常、已完成前缀全部保留。gap宽度不触发新控制求解、根搜索、细化、换中心或重复执行。`adopt=false`；原eval已观察；物理成本未标定。

## 预算与监督

两块均使用原始精确 `Work` 类型。`budget.py`原字保留，外层守卫包住原bound `hit`但不改原类：每seed2M，总4M，整数4096bit，P160，共享从launcher STARTED起480s绝对科学截止。该数学账记录显式区间/级数检查点和整数参数，不等于全部Python指令/字节。JSON、hash、读取、复制另按文件字节/期限记录。

所有准备、部署、输入接纳也消耗同一整体时间：科学480s、收口580s、alarm590s、正常父wall600s；内层CPU550/560s、地址空间1GiB；外层用正常cpu600/as16g。没有第二科学child逃离监督。单结果2MiB、总raw evidence32MiB、512文件、trace1MiB；唯一压缩产物`R353_EVIDENCE.tar.gz`严格小于4MiB，完整allowlist/hash/CRC/逐字roundtrip。超限就是失败，不分片或改变输出菜单。

归档收新source、bootstrap、输入索引/前后观察、所有新结果和失败前缀；不把两份已独立保全的旧归档再塞进新archive。只在正常plan显式声明这一个artifact；两个attestation保留件由planner自动添加。正常execute仅使用真实plan request-id。

任何写入/序列化/close/归档错误均保持首因，后继错误单列。磁盘错误、硬截止或平台终止可能使最终receipt无法写出，这时只能保留已有原stdout/物理前缀，不能声称完整完成。旧R350成功及更早失败不被本次成功/失败覆盖。

## 最小继承差异

六新模块为 `initial_input`、`initial_network`、`initial_saved`、`menu`、`prior_results`、`comparisons`。原 `driver`换成固定初态菜单；`inputs`仅增加两个固定归档spec；`owner`接第二归档和前后身份；`protocol`换新身份/固定计数；`archive`仅换index schema。`budget`、`evidence`、`archive_validation`与十个父科学模块原字。launcher仅新source allowlist/pin及R353身份。完整父本和正反差分随包。
