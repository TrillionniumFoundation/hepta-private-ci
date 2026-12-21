# B46：Session 输入、恢复与实际消费者全文审计

## 结果与覆盖边界

本批固定在 main 历史提交 `9b849ab60cb26677831b3fcac409317093e9585e`，tree `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。50 个原源码文件、1,293,147 字节、34,907 行已全部静态语义阅读；源码各自正常 Git 完整取回，字节数、SHA256 和 Git blob 身份均与固定全树核对。完整逐文件结论见 SOURCE_READ_NOTES.json，源身份见 SOURCE_IDENTITY_MANIFEST.json。

实际显示记录189条，其中187条完整；原 b46r059、b46r060 的工具输出被截断，始终零信用，分别由 b46r188、b46r189 以同源、同范围、同字节重新完整读取。只显示了某文件的一部分、只取回源码、只搜索名字，均不获得该路径全文信用。本批没有执行项目、测试、H、native、模型、科学计算，亦未修改生产源码或 Git refs。

固定树作者候选并集由 B45 的2243变为2293。ROOT正式已接收仍为B36：固定9b849为1793，DD25快照为1795；新增50和此前B37–B45均等待ROOT接收。全仓12636个blob中，固定候选并集外仍10343个路径。继承25个未定原分类的路径保留全文覆盖事实，不伪造类别，按类剩余量仍不精确。B46为38个普通实现、12个测试/测试支持源码。

ROOT本轮正常Git观察main为 `7e6060e2290d126527565933ba74a50836990ed0`。本报告没有把9b849或DD25的覆盖自动搬到该HEAD。DD25_TRANSFER.json只复用已封存的四文件tree差异证明，区分旧changed blobs和已独立读过的DD25新blobs。

## F46-01：外部会话导入的直接 ThreadStore writer 退出责任缺口

`codex-rs/app-server/src/external_agent_migration/session_importer.rs`（blob `85bb8f2baf4e67a310e3b0b5e20d8cf7246c8735`）554–562行直接调用 `create_thread`。成功之后，563–577行仅在append返回Err时显式discard。579–609行的metadata、standard persist和shutdown分别以 `?` 返回错误，没有覆盖这些分支的清理owner。创建后等待这些操作时的future取消，也没有本函数自己的生命周期guard。

这不是仅凭“少一个cleanup函数”的猜测。ThreadStore合同明确：create打开live thread；discard应释放live writer资源并保留已durable数据（`store.rs`，blob `112964b503ded380ea45eed2ae21ca8415218b2b`，80–81、144–152行）。LocalThreadStore将recorder与WriterLockGuard保留在共享map中；create返回后，调用者退出不会自然把该map项析构（`local/mod.rs`，blob `15ab5471416e214c496fe265173befd30b448b9d`，124–143、316–338行）。`local/live_writer.rs`（blob `3c48136272acd090451d200dbeb4020d5cf147d2`）155–198行还显示：shutdown可能在193行remove之前返回Err，故“曾调用shutdown”不能代替已释放证据。201–217行的discard才移除对应live entry。

本结论限于成功create之后的本地责任缺口，不声称取消create内部、运行时被终止或远端未知状态已经能够自动修复。不会删除已持久化历史，不取消权限、租约或owner资格。没有运行故障复现。

F44五目标修复覆盖LiveThread构造和Core Session初始化；此导入器直接使用ThreadStore，因此是独立消费者。不能因为F44正在跑原门就将F46-01记为关闭。最小修复和正常回归设计见 FUNCTIONAL_FOLLOWUPS_ZH.md。

## F46-02：diff路径渲染混淆POSIX字面反斜线和Windows分隔符

`codex-rs/core/src/turn_diff_tracker.rs`（blob `06a2cd022e9c71daad1e3d3973ac2fb538255a0f`）323–325行对左右display_path无条件做整字符串反斜线替换。PathUri合同恰好要求区分这两种字符语义：`codex-rs/utils/path-uri/src/lib.rs`（blob `a4731dfcc7a0ca9f0d93cb018df862039460b306`）350–389行按原URI的native convention生成relative path；714–724行仅在Windows convention把反斜线判作separator。POSIX允许其作为文件名内容。

因此当前渲染会改变这类正常POSIX路径的身份。缺口在路径文本，不在文件内容或Git blob完整性；本批没有对任何文件应用生成diff。现有tests验证Windows相对显示、普通add/delete/update/rename、cached diff及大文本还原；未包含此POSIX路径往返。纯rename不显示diff则已有明确原测试约定，本批不把它误报成新缺陷。

修复应从PathUri的convention/segments构造Git展示路径，并用对应header引用规则保留合法文件名；不能只是删掉所有Windows处理或继续全字符串replace。跨平台回归和预算应保持原门，不通过跳过测试解决。该兼容性问题和B33曾指出的清单路径规则属于不同消费者，不能共用修复完成结论。

## 实际输入、恢复、持久化链

1. `turn_input.rs`明确Started/Steered只表示路由决定，不等待hooks、context更新、rollout持久化或sampling。realtime text进入TurnInputRequest，再交给RegularTask调度。回复“已开始”不是推理已完成的证据。
2. `thread_settings.rs`把settings变更与recovery发布串行；旧Ready先durable撤销或被消费，新上下文才生效。`turn_input.rs`恢复还核对epoch、failure generation、reference context和环境。模型标签存在，不能推出数值weights已经加载。
3. `rollout_reconstruction.rs`重建history、compaction、rollback和world-state；配套2581行测试覆盖typed恢复绑定与历史保留。恢复的是模型可见请求上下文，不是训练optimizer/RNG/827123参数。
4. `turn_suspension.rs`先flush，再领取精确task/context/epoch的handoff，按停止producer、flush、关writer、发布lifecycle/event、释放fence的顺序收尾。caller timeout只报告仍在drain；非quiescent或不确定副作用保留fence。已加载descendants清单是snapshot，不是未来spawn封口。
5. `state/turn.rs`把caller reservation、host transition、running task与terminalization分开。observer被取消不能冒充owner完成；task UI类型Regular本身不赋予recovery资格。
6. `tests.rs`13,899行已全部读取。手工组装Session的夹具与真实Session::new的构造测试不同；前者的成功不能代替F44初始化等待点回归。所有原测试在本批都只读。

相关完整文件身份及准确范围均记录于SOURCE_READ_NOTES与COMPLETE_READ_LEDGER；跨B44/B45证据另列CROSS_BATCH_CONTEXT_READS，不重复增加路径数。

## 对用户主目标的直接意义

此批确认了可承接请求、历史、资源owner和当前环境视图的产品控制面，却没有发现它把原始文字/声音/图片/视频送入项目的小模型初值、递归NDU和Hepta neuron/cell的数值闭环。模型info、voice枚举、image payload整理、context window提醒与ExtensionData是不同层级的接口，均不能凭名字获得训练集成信用。

B43已独立核过的Python固定原型确实每叶保有四输出，并采用联合mean/min评分、至多两次修订；本批不会改回“只输出一种模态”的错误概括。缺口应落到实际原始encoder训练/充分状态、资源成本合同、数值权重加载、utility/adjoint一致性和产品consumer接线。见 GOAL_INPUT_FORWARD_BOUNDARY_ZH.md；旧固定catalog上界不自动适用于训练后fullθ。

## 后续固定范围与未完成项

下一B47固定50条未读路径、620767字节，优先Hepta governance provider/final-use与app-server evidence消费链、RegularTask/stream生命周期及control UI实际投影。NEXT_SCOPE_PLAN.json的语义信用仍为零，不能以已选菜单代替审计。

F46两项是静态发现和最小修复设计，未部署、未编译、未执行回归。原F44、已有科学运行及全部UNKNOWN/失败历史不被本包替换。交付保存在正常Git不可变blob中；本包不声称当前本地目录已准确materialize，local_exact为false。全仓审计和端到端全模态大模型目标均未完成。
