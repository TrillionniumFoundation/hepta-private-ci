# B33 独立静态审阅与接收准备

## 当前结论与状态

已全文读 B33 最终报告、训练消费者链和最小修复设计；交叉核对本批三项普通功能结论的关键源码。未见阻断该批静态成果接收的实质报告问题。这里不把三项修复建议当作已经修改产品或通过测试。

本报告形成时，本地 executor 已离线。独立 metadata 接收器580行已经完整静态审阅，并正常 Git create/fullfetch 相等，Git 9ed28d7274195143e1bde1e956ca84568cde5d80；首次落盘请求在 CreateProcess 前被拒绝，接收器尚未执行。未来实际元数据结果应以另存原终态和输出为准，不预填检查数或正常结果。B33 当前仍是待 ROOT 接受的候选；既有正式 B32 1593/1595 不因静态准备自动增加。

B33 DELIVERY 正常完整 Git fetch 与本地全文相等，Git e75666042223888aba7793faa121160fcdda8aa7。首次按14000-token限制读取该大文件的输出明确截断，零全文信用；随后完整读取79371字符并与该Git对象逐字相同，才用于接收设计。截断历史不被覆盖为成功。

## 1. 已读材料与计数边界

最终报告 Git739fd49e4ab738bb55a0e823b3fc708a799a99ae，12544 B；训练链 f762b215a12fb9a4ede12c7b61bf1ab20900c3bf，9316 B；最小修复设计 f6d7db551b909421efe1831f9ca6d4cdf4eed120，7393 B。三件均全文读。作者 verify_metadata_final.py（1120f33b419976b4621ebf9df8abe40903bd0cca，18803 B）与前批独立接收器（326556f235ac705d76fd90faf2d452c9df8cd7ad，28845 B）全文读，但没有执行作者程序或被审项目。

四个关键实现源码全文已读：durable.rs 454行、durable_windows.rs 186行、manifest_inventory.rs 282行、executed_tool_calls.rs 431行，合计1353行。另读 ceremony.rs 全178行，lib.rs 180–370及models.rs 880–960明确范围。前三件的全文阅读发生在此前给P的有限意见中，本次不重复增计；后两上下文范围也不冒称完整大文件已读。

B33 的50件全文语义信用来自P的逐段阅读及显式read ledger。独立接收器只核原文字节、段界、原显示ID、SHA与集合；它自身不获得额外50件语义信用。7上下文源/9显示段和21部分注记均是零新增覆盖。

## 2. 三项普通结论的交叉核对

F33-01：durable.rs（8bb702983c429d341c36c141ef802dd6c362e702）的锁路径打开read+write，Unix执行flock；durable_windows.rs（b5bad5edda165f670863ab5c72a22d571e8e5563）的configure_open只给reparse-aware flags。Rust官方OpenOptionsExt说明默认share mode允许读、写、删除，custom_flags本身不提供锁互斥。因此本层Windows锁辅助接口的互斥合同确实缺少对应实现。

修复边界需要保留：verify_unchanged会以另一个只读句柄检查同一路径，不能把share_mode(0)塞进通用configure_open。只为sidecar owner评估锁专用READ sharing或合适的原生锁，并保留原身份、路径、只读不创建和Drop语义。尚未构造争用或执行Windows测试，不能保证任一候选已通过平台兼容门。

lib.rs实有prepare/verify_and_seal/verify_receipt三个guard消费者；ceremony.rs又固定/Volumes/T5的精确V1根。这支持报告将问题限为Windows辅助模块契约，不扩大为已经发生的Windows正式部署故障。非Unix签名测试后端的更广支持状况属于P已读上下文，本child没有新增密码机制研究或验证。

F33-02：manifest_inventory.rs（c679ca55a246777fac65c592cf3c49ff5c364516）实际相对Path直接to_str，随后规范key拒绝反斜线。普通Windows嵌套路径因此和slash-only key约定不匹配。按已核Normal components逐段lossless UTF-8转换再用"/"拼接是合适的最小设计方向；不能全字符串replace，因为Unix反斜线是文件名字节。原containment、深度、文件集合、hash、snapshot和空根内部表示都必须保持。现有文件检查是正常维护范围，未实施或复现外部利用。

F33-03：executed_tool_calls.rs（668b06e11df41a3b7bfb55d62e61a91952ab3f33）仅用turn_id.is_some判断其他外层metadata是否存在。父类型models.rs（e8bcab9c981c7e613dec75b3c42aa1ed091c9877，已读912附近）还会序列化Some(create_time)和Some(content_item_kinds)。清理attempted字段时只有整个结构等于Default才去掉wrapper。因此当这些合法字段保留而turn_id为空时，helper的"精确贡献"会重复计入wrapper，结论是保守高估与可能提前裁减。

这不是预算绕过结论。统一wrapper保留判据并用完整serde序列化前后差作普通独立期望合理；保持8KiB/32KiB、现有fair/recent规则、skip_deserializing与局部可信truncation语义。没有执行这些回归，也不修改Responses metadata协议结构。

官方API依据仅为普通兼容合同：
https://doc.rust-lang.org/std/os/windows/fs/trait.OpenOptionsExt.html
https://doc.rust-lang.org/std/path/enum.Component.html
https://doc.rust-lang.org/std/path/constant.MAIN_SEPARATOR.html
这些事实已在前一有限peer中通过官方文档核读，不用于外推Windows当前部署。

## 3. 对全模态研究目标的审阅意见

报告区分真实请求/文件/会话消费者与数值模型训练是必要且一致的。图片处理器、音频/转录/实时事件、模型目录和工具metadata有实质产品用途，但fixture、mock模型输出、目录能力字段或objective="ndu"不能证明新encoder forward、recursive NDU伴随、数值全θ更新和checkpoint恢复已接入默认产品链。

本child全文核了报告与训练链，并核工具metadata语义；没有在本轮重读两套数千行realtime测试，故这部分详细测试分析继承P的完整读取证据。没有将协议内容一致性库的普通使用扩展为密码分析。两个未定事项——stream partial-prefix和consuming runtime的部分完成证据责任——应继续保持"待具体消费者合同核实"，不能从静态接口单独宣布生产故障或重跑UNKNOWN操作。

## 4. 独立 metadata 接收器的实际适配

依据实际B33 schema，未直接把B32数字替换后即运行。关键差异已经编码并完整审阅：

- 正式前置使用FINAL_PREDECESSOR.ROOT_ACCEPTED.json的四个flat Git字段；原pending快照保留。B32已正式1593/1595，B33候选1643/1645。
- 40 payload共3185501 B，50原源762263 B/21338行；174尝试、172完整、2拒绝零信用、4替代段，补充plan为带replacements的对象。
- 全仓分类减少24实现+26测试；Hepta部分只减少16实现+14测试。20个app-server/core/protocol消费者不得从Hepta目录余额扣减。
- 原50源的完整行并集、每段实际字节/SHA、拒绝段的精确替换以及作者完整note逐项相互绑定；fetch本身仍零语义信用。
- 7上下文/9范围、21部分注记保留零信用；下批50件873201 B仍未读，不预加覆盖。
- 固定9b849与DD25的已验收8棵树/4个prompt叶子变更证明逐字段绑定；新50件须完全不碰那4个变化blob，旧DD25已接受1595行全量身份仍核。此步骤没有查询实时branch tip，不能把固定DD25映射写成最新main查询。
- 原作者metadata终态582037/session20376→5e509e exit0和完整7646检查回执逐字绑定，并核其8输出pin。只验证保存原件，不重新执行作者verifier。
- 原作者准备时b32_candidate→b33_candidate单字段纠正保留未执行稿；本child的纯字符串适配guard一次提前失败、一次离线CreateProcess拒绝也另存，不伪称receiver失败或项目失败。

预算沿B32：15 CPU/30 wall秒，单文件8MiB、总读取64MiB、输出合计8MiB；stdlib限定读取Library下固定输入及独占新actual_one目录。无subprocess、网络、H、source import/AST、模型、solver、codec、项目测试或ref写入。完整输入后像须再读；失败保留真实FAILURE和原终态。未完成时不能发布normal receipt。

## 5. 后续接受条件

本报告的静态结论可以先作为独立peer保全。只有实际元数据入口正常完成、其全部输出和输入后像完整回收后，才可把独立验证结果交ROOT接受；最终正式覆盖和Git发布仍由ROOT处理。若环境恢复，按已审源码与固定INPUT执行一次纯metadata即可，不运行项目来凑检查量。

全仓12636路径、固定候选1643之外仍有10993路径，这个集合数量不是科研blocker数量。普通接口修复、数值训练可行性和全仓源审分别有各自验收依据；本批不替换ROOT其他研究负结果、预算失败或未知历史。
