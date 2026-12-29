# HIA boundary replay V1R2 独立增量审阅

## 结论

**ADMIT_SOURCE_ONLY_HR_B01_HR_B02_CLOSED。** 固定对象是 V1R2 manifest `0872fb5efabc116ac1ab346524214eddc59b6a5f5d40ad265698a7623e48ff3a`。原 V1R1 `07ab2043…` 及原 HOLD 报告不改。此次完整增量范围没有发现另一个确定必须修复的阻断。这个结论不是 control fixture、真实 acquire/invoke/release 或 saved reader 的实际成功。

本次新读 public_lifecycle.py 全120行、四例 control 脚本全193行、execute/read_saved/replay_contract 全部差分及相关上下文、完整 PROTOCOL/REVIEW_DELTA、外部 installer。原完整 peer 中已读的其余科学和来源模块通过逐字继承关系继续限定适用，不把新增两控制文件的静态阅读扩大成任意服务的正确性证明。

## HR-B01：真实返回登记先于返回保全

PublicLifecycle.acquire 普通路径仍先保全完整 PUBLIC REQUEST，再经原预算门调用真实 service.acquire_slot。真正返回后，同一对象先进入 operation 的 return、return_observed 和 owned，之后才调用 Store 保存 RETURN。因此已确认的 RETURN 写失败不再把真实能力遗漏在 finally 清单外。后续原 generation/slot/image/new-id 门仍在 execute 中原位置。

异常保存失败进入 operation retention_errors 和全局 errors；ordinary acquire 继续抛原异常。未返回的 acquire 不捏造能力。此审查关闭的是原已定位普通 Store 异常路径，不承诺进程突然死亡、硬限终止、不可恢复内存耗尽或无法观察到服务返回时仍完成清理。

## HR-B02：释放不依赖已经失败的 Store

release_all 首先进入原 Budget 的同一个绝对 closing 期限。每个 owned 项反序安排单次 release_operation_index；REQUEST/RETURN 保存均为 best_effort，但错误必进入 control errors。真正 release_slot 前只使用预算门，不使用 Store.check 或成功日志 ACK 作先决条件。故持久化失败不会在尚存关闭期限时人为挡住实际释放。

真实释放异常记 call_attempted=true、return_observed=false、return=None；后续已登记能力仍有自身一次释放机会。第二次 release_all 拒绝，不重试未知结果。若预算绝对截止触发原 _exit(124)，只保留既有耐久前缀；没有承诺截止后继续释放或归档。

execute 保留主异常；cleanup/service-close/lifecycle保存/post-state原件的次级失败分别记录，不能通过新的晚发异常把主错误静默覆盖。成功要求无主错误、无 closing errors、PublicLifecycle.complete 精确通过、原16invoke和8context均闭合。因此 best_effort 只改变失败后的清理先后，不放宽成功保全门。

## P01：新增独立数据连接

reader 现在核四个 operation 的完整字段和固定索引；八个独立 PUBLIC REQUEST/RETURN 文件的完整字节必须等于同一 lifecycle 的规范序列化。两项 owned 的 acquisition/release 索引严格为0→3、1→2。实际 acquire 返回、owned lease、相应 forward/reverse registration lease 直接相等，再沿原已有连接到16个 numeric request。

此前的 P01 只是独立 reader 覆盖缺口，生产者构造原本正确。本次补齐该直接连接，不执行新的 F64 或 HIA 运算，也不把外部 normal 的 root 准入职责搬成内部 reader 已完成。

## 不变的科学、来源与资源范围

32件原字继承；7件修改；10件新增；0删除。旧已有Python仅 execute/read_saved/replay_contract 三件变化，新Python只有 public_lifecycle 与显式 fake control 资格。HIALawClient、boundary_replay/origin、two_atom Core、联合82准入、saved_inputs、Budget、Store、run_once/read_once、BUILD_REQUEST 全部原字。

真实来源仍是已成功联合82 1a2be4db3a1-49c7-c68e 的16份原件，而非 standalone733。旧 R3 retained state 通过同owner公开 acquire/invoke/release 使用，不复制数据库。成功矩阵仍为2 acquire、8 forward、8 VJP、2 release，135回调事件、8个新176B tape、104+64精确F64词。两次本地 expected-Core source construction 明确存在；没有新增官方 emit/build/evaluate、VM、Rust、模型、codec或目标调用。

producer work900/close60、CPU840/870、AS1GiB、normal1000秒；reader300/60、CPU240/270、normal420秒；原128MiB/4096成员保全上限均不变。真实运行是否在这些门内完成仍是根首次 actual 的问题。

## 四个控制 fixture 的有限范围

完整静读四个 fake cases：正常顺序；acquire RETURN/ERROR保存失败；两项cleanup REQUEST/RETURN持续保存失败；未知release不重试。它们只调用新控制类和明确假对象，无HIA/native/模型入口。其脚本的20秒不可捕获终止保持到stdout flush及 _exit，无最后取消timer窗口。

本审阅没有调用这些 cases。脚本可由根单独做控制资格；即使通过也不等于8F8VJP实际资格。没有为过去失败补写 actual 或改变旧HOLD。

## 实际元数据核验

独立脚本只使用 pathlib/hashlib/json/zipfile/base64/ast/compile。实际完成226项元数据关系：49payload与物理全集；50个ZIP唯一成员、全CRC/EOF/逐字；packet精确解码；32原字继承；7改/10新范围；25包内AST加1外部installer AST，0warning。源包144842B SHA 745258febadfb79ccba05b18f5ea45a7a30a92de71e0b900f00d6e3abfa71d59。

候选import/函数、控制fixture、reader、H、native、数值运算均0。完整原源ZIP、旧/新MF、原HANDOFF、原peerHANDOFF及作者patch随本报告保留。metadata/IDENTITY_AND_AST.json 与 metadata/FULL_CHANGED_FILES.patch 是此次独立检查原件。
