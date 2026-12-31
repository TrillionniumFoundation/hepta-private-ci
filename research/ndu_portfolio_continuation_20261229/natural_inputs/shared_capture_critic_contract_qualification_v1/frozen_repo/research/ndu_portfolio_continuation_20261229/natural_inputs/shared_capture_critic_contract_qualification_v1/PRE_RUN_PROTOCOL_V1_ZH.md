# 固定任务偏好与 critic 版本合同：52 案元数据资格协议 V1

## 状态与边界

本目录目前只有 SOURCE_ONLY 候选。当前准备只允许保存源码、计算身份与 AST 静态解析；不得导入候选、调用资格入口、Tensor/模型/native/NDU 根求解或训练。待主根完整源审和单一 runtime 执行门之后，才允许一次固定资格。没有自动重试、改案例、改判定或补跑失败路径。

继承原 `shared_capture_critic_contract_source_v1` 的全部 13 个源码/文档逐字不变，包括 6 个合同 Python、2 个文档与 5 个实际纯元数据依赖。新包只增加 7 个资格 Python 与本协议。使用原类的规范包导入，不清空 sys.modules，不复制替代类，不改原 10 字段 BindingSet、已封存 selector 或真实 Owner。

该资格不拟合 critic，不建立新模型代的回报 law，也不核验实际付费 owner 事务。所有构造的 owner、weights、新 generation、训练回执均标为 METADATA_FIXTURE。新 bank 的合成 SHA 只测试版本链拒绝/接纳，绝不声称对应的新输出文件存在。原实际 21 行 train bank 则逐字校验；其中原训练 capture 已参与模型拟合，不附统计置信界。该库的评分元数据不是当前 query 的未来输入，fixture query 只使用首行的过去 capture/past SHA/三个整数特征。

## 唯一输入与身份

入口必须使用 `python -I -S -B`，所有 CLI 字段必填：repo、source-freeze、freeze-sha256、core-freeze、bank、input-locations、output。repo 为本候选 science_repo。source-freeze 与其 SHA 必须在批准的运输 RUN 中固定，不能临时生成放宽。core-freeze 原件 8439 B，SHA `95ad727b84bc586c01f09a036755ddae8ab3e62a325a417aa2d0bdac3e44dcd2`。入口核全部 21 份源与 13 份继承子集，并在结束重新逐字读取。

原 bank 为 35193 B、SHA `146a33b838aa7f639e7778a4d2f8e22a4e1c61116c4d8781cf15558be5db63b0`。原 INPUT_LOCATIONS 为 14784 B、SHA `b8f4e2a78621226edcfa2caa7f0a8a5d95e109ed7655940a43929db5c3e2da77`。位置文件只提供已封存 collector/scorer receipt 身份，资格不据此宣称外部回执真实性已验证，也不沿 locations 读取媒体或大回执。原 bank 中的 raw/canonical hash、21 capture 顺序、train 标志、模型代、数据和来源合同都走实际核验方法。

输出路径必须新建且不存在；已有输出一律拒绝，不覆盖历史。正式运输需保留所有源、输入身份、退出码和失败输出。只读输入文件不因文件名或 fixture 标签获得执行权限。

## 固定 8 个正例

P01 从原 catalog 构造任务，并证明 descriptor 返回的深层副本改变不修改任务身份；P02 原 21 行 bank 的原字节、canonical、来源、顺序和 train 校验；P03 精确 target_for 与十字段 VersionBundle；P04 足额四轴剩余预算下十计划完整响应；P05 同任务、同模型、同 bank 的新 critic 元数据代；P06 新模型、重建 bank 和新 critic 的合成父子元数据链；P07 revision 不变但四成员 epoch 更新后独立新 query 成功；P08 四轴预算全零时仅 no-output 计划的响应。

P05/P06 只允许新 request，不允许 active-run 重绑定。P07 是独立新快照的元数据资格，不是实际 owner 恢复。返回 authority 必须 DENY_ALL，selected_action 必须 null，外部 admission、实际训练/重建标志必须 false；未知误差、regret、输出改善和完整 setup 价值保持 null。

## 固定 44 个拒绝

N01–N06 分别拒绝 profile NaN、精确 binary64 beta*M>1、rho=lambda、delta=2、布尔资源价格、超出固定 rate 域的价格。N07–N08 对依赖链均合法重建的不同 beta/价格任务拒绝同任务更新。

N09–N14 分别拒绝 raw hash、canonical hash、模型代、train 中 validation 行、capture 顺序、collector 来源错误。N15–N18 分别拒绝 critic target 的任务、模型、bank、train split 过期。N19 拒绝十字段 BindingSet 中 law 绑定错误；N20 拒绝未经证明的非 null critic 误差界。

N21–N23 分别改 live image owner 的 epoch/revision/committed state，真实重算四成员 anchor 后拒绝旧 query；N21 保持 revision 不变。N24 付费 query 的四成员 Binding 集合错误；N25 past SHA 改变；N26 future flag；N27 预算变化；N28 在 query 已复制之后修改原 PaidQuery.features，保留修改前后实值，核 query 字符串在修改时不变，旧 query 应拒绝；finally 恢复原字典且再次核字符串。

N29–N31 分别拒绝响应 query/critic/target 身份错误；N32 漏计划；N33 重复计划；N34 非 canonical 顺序；N35 +Inf F64 word；N36 超出 [-M,0]；N37 authority=EXECUTE；N38 非 null 响应误差界。

N39–N42 在其余字段合法的新模型链中分别复用旧 raw bank、collector receipt、scorer receipt、critic training receipt；N43 父模型错误；N44 未支持的 active_run_rebind 模式。所有变异保持固定，N39–N42 不通过制造更早 target 错误取巧。

每个拒绝必须同时匹配实际异常 type 恰为 ValueError、原始 message、最终 traceback 的文件名与函数名；更早或无关异常只能失败。N01 与 N35 分别覆盖 NaN/+Inf。没有为了凑计数把一个案例悄然增加一组随机变异。

## 逐案取证与验收

固定执行顺序 P01..P08 再 N01..N44，52 个唯一 ID。每案开始前将预期、变异说明、事前 fixture 摘要挂到 QUALIFICATION.active_case 并 fsync；调用后先保存实际结果/完整异常、after、fixture_unchanged，再写追加 CASES.jsonl，之后才更新主汇总。所有 before 都是新构造的纯 JSON 摘要，不引用可变历史 list。N28 另保存实际字典快照。

普通预期拒绝继续下一个固定案例；错误路径也保留且主门 false。TimeoutError、KeyboardInterrupt、SystemExit 等预算/过程失败保留后立即退出，不继续案例。取证异常另列 retention_errors，保留原 primary traceback，不能被复制/写文件失败改称预期成功。输入/source gate 不通过时，不导入核心；可用标准库保存预检失败报告。没有已存在报告就声称完整输出。

通过同时要求：8 正例、44 拒绝、固定 ID 顺序、各例具体检查/异常路径/fixture 不变全部通过、全部源和4个输入元信息前后字节一致、已加载所有 shared_capture 模块实际路径来自冻结名单、无 Torch/NumPy/SciPy/ctypes/subprocess 导入、无留存错误。小型布尔门不能证明真实 Owner 事务、critic 误差、当前 query 的实际付费观察或输出质量；这些结果继续 DENY_ALL。

## 固定资源、输出和计时

拟执行 child 为 1 CPU affinity、RLIMIT_AS=128 MiB、每文件 RLIMIT_FSIZE=1 MiB、SIGALRM 10 秒；在 source 身份检查与任何候选导入之前设置并读回。入口不声称整树 cgroup 已建立；本包没有子进程启动。拟外层硬帽为 1 CPU/256 MiB/20 秒，由 runtime 在独立运输回执中实际核验。仅报请求值不能替代实际读回。更严格但不兼容的原 AS 硬帽在导入前拒绝，不自动降门。

仅四个结果名：CASES.jsonl、QUALIFICATION.json、IDENTITIES.json、RESOURCES.json。每个 <=1 MiB、共 <=4 MiB；单条 case <=64 KiB。开始前保存和追加记录计入真实时间；正常结束禁用内部 alarm 后做最终身份/输出留存，仍在外层20秒内。entry_elapsed_seconds 的截止点是进入 finally，明确不含后续最终读回/写入；外层 wall 必须另报，不能把此字段当端到端完成时间。

若输出失败或超限，保留实际 partial、stderr 和外层回执，失败，不拆作第二 job 继续，不删除承诺取证。当前不创建执行 RUN，也不建立云分配、科学进程或 Git 发布。
