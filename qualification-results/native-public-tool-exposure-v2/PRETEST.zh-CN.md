# 独立原生公开工具观测入口：源码完成，Rust 联合 gate 待执行

基线为 runtime 已封 `13cab8f10ad38069103a8a5047533bcb04a6c9d0`，独有 worktree `hepta-tool-observation-native`。本阶段只新增 `policy_eligible_tool_exposure_v2.rs`、对应测试、完整原公开 fixture、最小 lib export 和 Bazel compile_data。没有修改 runtime 正在推进的软件 Feature/Outcome/Memory profile；完整 v2 Python 七文件 child epoch保持不变。

`PolicyEligibleToolExposureV2::from_original_bytes` 接受整个 canonical public body和原字节SHA，严格上限8193 B、唯一末尾换行、ASCII字符串/精确i64整数/null及全部字段集合。它保存完整原字节，给出独立类型的 public context、operation、resolution、observation；mutation双计数和read的stage_revision均保留，staged0与不存在分开，stage_base必须等于该read的durable version。bool/float/越界计数、缺字段、未知私有字段、旧v1 profile、非canonical重复key/额外空格以及改字节但仅重哈希，都不能绕过实际格式检查。

这个类型只证明“这些原字节满足公开v2格式”。它不持有current-cut、role signer、Native Outcome、Dataset、ModelUpdate或Artifact权限，不构造goal error/failure概率，不提供fresh/current布尔快捷方式。原resolution=new仅描述原事件第一次执行，不能当作今日或下一任务新鲜读。scope_rejected/UNKNOWN保持独立类型与原请求scope；集合层如何隔离同key不同bytes由未来真实来源/Dataset owner处理，不能从单条parser推导完整集合权限。

测试fixture是刚完成的真实14调用公开原件capsule，原bytes16220、SHA`3441e4771820f3eb1174d2ae0e3c1631840f28d870566f64783a08996e084e88`；不是伪造native执行。它含4probe、6read、2stage ACK、2commit ACK。本阶段准备5个Rust测试：原14body完整SHA与typed值保持，私有/goal/旧profile拒绝，双版本精确类型与optional0，scope拒绝/UNKNOWN保持，历史replay与重哈希非canonical拒绝。所有手工边界都是格式反例，不是追加工具结果；不执行旧14工具或神经forward。

当前本地执行环境没有rustc/cargo/rustfmt可执行文件，本阶段不得记成Rust测试PASS或已fmt。源码/fixture会交root进入实际已存在的Desktop联合`just test`与后续`just fmt` gate，再保存真实编译、测试和格式化原件；失败也必须保留。测试代码中的完整fixture已逐byte从原capsule复制，但这不代替Rust执行。

未来正常接线需要真实Observer核对原请求/回执，并由实际host将完整公开body写入Memory source；current replay读取、撤回与Dataset借用保持host权限。只有原先冻结的goal目标、对应实际action/intent和真实fresh执行原件完整join，才能构成独立的typed任务Outcome。这14条body自身没有goal，因此不能被凑成14个goal-error训练标签。历史接收签名只能证明今日接收核对，不能倒签原执行custody。

软件Qwen新零头链继续使用明确的software-view和其实际有限测试Outcome。若以后给工具state/action提取神经特征，必须另立公开goal/动作view、prompt template与basis epoch，不能把这条stage-CAS profile塞进软件hidden-suite-failure prompt或沿用其目标含义。
