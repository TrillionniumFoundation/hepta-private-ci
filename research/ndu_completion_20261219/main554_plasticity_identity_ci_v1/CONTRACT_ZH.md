# main554 生产身份补丁：单次正常 Rust 门
状态 SOURCE_ONLY；控制源码、配置、workflow、marker 模板与 checkpoint f476456176d35922368fd3d9b61c78499a5e6503 全字不变。本包仅补契约、精确发布请求和最终静态实际。未启动 Rust、CI、H 或模型，未写普通 ref。

## 固定对象与两阶段启动
生产分支 research/ndu-production-binding-282018-r399-v1，root 已发布修复 9bb3e080c296f4b9e1697cf430e31b6420c5485a，父为 main 的固定 554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1。两个 postimage 来自原 090141bb04f3d45867300d3ab6dec351013e180a（333 changed lines）。
先发布三个控制源、配置、workflow、契约和 LAUNCH.template.json；不得包含真实 LAUNCH_282018_v1.json。root 审阅、完整回读 source stage 后，才将实际 stage SHA 填入模板 source_commit，以唯一 marker-only 提交启动。控制器核 exact branch/path、push、run_attempt=1、marker 原先缺失、唯一父、event.before、control HEAD 和 source/config/workflow pins。不允许 rerun 或改 marker 充作新一次。

control checkout 只提供精确来源；validation checkout 是完整、clean 的固定 main554。O_EXCL 临时写/fsync/身份复查后替换两 postimage，只 git add 两路径。因此 original just fmt 看到真实 dirty/staged Rust 改动，不把已提交 clean tree 当覆盖。BASE/STAGED/每阶段 BEFORE/AFTER 保存原 HEAD/tree、index、status、cached/unstaged/HEAD binary diff、24 构建输入和两源原字。index 按内容去重，BASE/STAGED 另留完整 index rows。

## 原正常命令
在 validation/codex-rs 唯一依次运行：
1. just test --locked -p codex-hepta-learning-artifacts
2. just fix --locked -p codex-hepta-learning-artifacts
3. just fmt

保留原 nextest local 的 retries=1；不改锁文件、不加 --all、不代换 wrapper、不做整命令重试。TEST 失败停止后继。FIX/FMT 后不自动再测试；TEST 字节和最终格式化字节分开报告。scope 仅 main554 默认 feature 加两个补丁，不覆盖旧研究、新模型、HIA 或后续源码。
formatter 的明确 no-changed-files 输出会拒绝覆盖声明。分组来自冻结 formatter 和两条实际 .rs 路径，不冒称额外结构化接口。完整原 outer CLI 双流和生成的 JUnit 留存；原 wrapper 隐藏的内部成功子进程日志不能声称保全。

## 原工具与界限
固定 Rust1.96.0、just1.51.0、nextest0.9.103；actions 使用原 main CI 已核 commit，详见 config/workflow。只有 contents:read；checkout 不持久化凭据，无新账号/token。未来正常 setup 会下载安装依赖，非纯只读；本包尚未执行。
工作 admission 时钟 2400s 从 job 首步骤开始，含 checkout/setup；TEST/FIX/FMT 上限1800/480/120s，命令取剩余预算。文件IO/创建/finally不是硬实时，外层 step42min/job45min仍是终止界。失败后30s只读诊断不进入新候选。每进程AS8GiB，不声称 aggregate RSS；初始及每阶段磁盘16GiB门保持。128命令、outer流32MiB、证据64MiB（其中RESULT预留2MiB）；写前按允许余量保 prefix，超限失败。

spawn前存INTENT；独立进程组、PDEATHSIG与实际父PID校验。接受须原return0、两pipe EOF、group absent及留证成功。失败kill/reap原组；未知保未知。不能据此证明任意逃逸session已停止；GitHub是外层owner。证据写/fsync/close latch 阻断下一命令；首错/cleanup分别保存，错误UTF8全长/hash/截断明确。来源after观测在比较前入报告。早内层RESULT不等于外层成功。

创建evidence前失败可只有job日志；复制临时写失败或外层硬终止不保证所有物理原件入artifact。失败JUnit观察只有文件EOF，不推出生产者完成。always上传失败也不伪造成功。不自动发布FIX/FMT diff或回滚用户目录。

## 本地事实与静态实际
两次完整只读环境回执确认旧checkout不适合此main554门：缺Rust/just/nextest工具，旧工作树有已有dirty或bad HEAD，磁盘未达16GiB；未覆盖旧目录、安装工具、clone大仓。后续恢复仅用于小型静态保存。
最终三源在 /home/agent/ndu-main554-ci-final-static-v1 经AST、JSON、YAML BaseLoader及exact helper/marker/source前后联结通过，原exec75a643 exit0。没有import候选、Rust或CI。历史V5和机械拆分均保留。正式门仍待root发布source并批准唯一marker，依赖/编译/测试结果只能由该次原actual证明。
