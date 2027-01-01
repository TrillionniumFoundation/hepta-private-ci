# Phase 新 OS 进程恢复：冻结 V2 的单任务 CI 协议

## 当前状态与发布范围

本目录是待执行候选，文件存在、静态语法检查或工作流发布本身均不构成通过。
唯一 Rust 科学候选为生产基线 `d10cb2a86fcf6ee10514ae9a62abb18f582a4bf9` 加两份冻结测试原件。
不修改 main 的生产 API、实际测试注册、Cargo 依赖、journal 格式或现有工作流。
第一阶段发布两份 fixtures 和 manifest，共 783 行；第二阶段发布 runner、本文与独立工作流。
不创建分支；只有该工作流自身路径在 main 的 push 会请求这项新任务。
已有 main postmerge/blocking 工作流按仓库原配置运行，可能同时启动；本方案不修改或绕过它们。

- [冻结原件与前像身份](FIXTURE_MANIFEST.json)
- [执行脚本](qualify_ci.py)
- [工作流](../../../../.github/workflows/phase-process-frozen-v2-20270101.yml)
- [生产基线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d10cb2a86fcf6ee10514ae9a62abb18f582a4bf9)

## 权限、机器与依赖

工作流仅一个 `ubuntu-24.04` CPU job，无矩阵、GPU、业务设备或 daemon 部署。
权限为 `contents: read`；只使用 GitHub 自动签发的短寿命同仓 checkout token，`persist-credentials: false`。
不读取或新增用户 secret，不申请新权限，不保存整个环境、凭据目录、Cargo 缓存或 checkout 的 `.git`。
官方 checkout 与 upload-artifact 固定完整 action SHA；checkout 分别锁定发布提交和 d10。
按发布 SHA 独立 concurrency group，`cancel-in-progress: false`，其他 main push 不取消本任务。
job 上限 150 分钟；工具安装 35、测试 80、fix/fmt 20、上传 10 分钟分别有上限。
失败时尝试上传已产生的完整证据；runner 丢失或 job 总超时可能阻止最后上传，不能把空缺写成成功。

Rust 固定 1.96.0，组件为 clippy/rustfmt/rust-src；公共 crates.io 安装 just 1.51.0 与 nextest 0.9.103，均 `--locked`。
这两项工具沿用基线既有 CI pin；实际可执行文件 SHA 与版本输出随本次 artifact 保存。
Linux x64 的 sha2-asm 需要 `cc`；runner 检查 C 编译器版本，不添加私有依赖。
完整 `codex-rs/` 保留 workspace 成员和 patch 路径；另保留根 justfile、scripts 与 `hia/tests/fixtures/`。
默认 neuron 特性不启用 HIA native，不需要 Hepta 编译器；默认 Rust 对照源码的 19 处 HIA include 仍须存在。
原 `.config/nextest.toml` 的 `threads-required` 超出原 wrapper 的 graph-free schema，故可能回退完整 metadata。
这可能下载与 neuron 无关的依赖；实际编译/测试选择仍为 `-p codex-hepta-neuron`，不启动全仓测试矩阵。
下载可用性、仓库 Actions 额度、托管机磁盘和工具安装耗时尚须真实 job 验证；没有已运行成绩可替代。

## 固定复制与命令顺序

runner 先核 d10 HEAD、干净工作树、旧注册文件前像、新文件缺席及原 17 F32 numeric fixture。
固定 manifest SHA 后再核两份源的 SHA/长度，按原字节复制到隔离 `base` checkout。
主 checkout 的 research fixture 不直接参与 Cargo；没有把研究副本冒充 main 生产注册。
Cargo target 位于 runner 临时目录；构建并行度 2，dev/test debug=0，incremental=0，全部记录。
未改变优化级别、overflow、算法、时间合同、nextest profile 或默认重试。

```sh
just test --locked -p codex-hepta-neuron -E 'test(phase_parent_and_shadow_children_recover_in_fresh_os_processes)' --success-output immediate
just test --locked -p codex-hepta-neuron --success-output immediate
just fix --locked -p codex-hepta-neuron
just fmt
```

先定向，再依原项目 gate 跑同 crate 回归，确认托管机上的现有 Temporal/Phase 兼容性。
同一 fresh-process case 因两条测试命令执行两遍，不能计为两个不同场景或新任务样本。
原 `local` profile 继承 retries=1 和 30 秒×2 watchdog；原 E64 ignored 测试不强行启用。
完整 stdout/stderr、JUnit、命令 argv/退出码/起止时间保留；发生重试必须在结果中如实说明。
新进程案例须出现恰好一个 binary marker、两个 worker IO 与两个完整 evidence，缺失或重复均不自动通过。
测试失败即停止采用与格式阶段；不悄改 V2 或用替代脚本伪造通过。
全部测试通过后才执行原 just fix/fmt；依仓规不在其后重跑测试。
tested/final 两份源码及各自 SHA 分开保存；发生差异则 final 不是原测试的直接字节身份，须独立审阅差分。
fix/fmt 只允许这两份 Rust 测试路径改变；不纳入 PFT/R19 历史 formatter 输入，不宣称 Ruff 覆盖 tools。

## 跨进程场景和信任边界

使用原两传感器、rate=1.25、17 F32 Phase profile；与三传感器 12,000 episode 任务面板无成绩继承。
producer 在真实父 owner 提交两步，凭当前 witnessed checkpoint 建立两子代 genesis，然后两子和父分别前进。
consumer 在不同 PID 启动；父已离开 clone 点，不需要也不能重新制造旧 source capability。
consumer 使用 host 保留的原 source/target 定义、identity/lineage 和两套原 journal/witness 文件。
它先调用生产父/子 reopen，之后才读取 producer 的预期完整 snapshot；预期不是恢复输入。
retained child 首帧与后续 recover 共同校验 genesis、日志和独立 witness；identity/digest 不是认证能力。
错误 genesis identity 拒绝；旧父 receipt 再 prepare 为 CommitConflict；三路旧操作四次去重不编码、不推理、不写盘。
随后左、右、父各提交新事件，并核其他完整状态不变；三路最终 sequence=4。
保存完整 snapshot、4 个 F64 bits、整数时间、完整 receipt、四文件摘要及两 worker 的 argv/stdin/stdout/stderr/PID/exit。
三路逻辑状态使用两套物理文件：父 journal/witness 与包含两子分区的 journal/witness。
Fixture 在检查完成后删除临时文件；artifact 保存过程 IO/JSON 和摘要，不包含原 journal/witness 二进制副本。
范围仅正常退出、同 executable/platform、可信原定义和独立 witness、fixture transport/时钟。
不覆盖断电、跨平台、宿主时钟认证、生产 loader 准入、daemon/设备调用、分化、父 fence/cutover 或通用 RSI。

## 结果判读

`PREPARED.json` 仅证明复制身份；`QUALIFICATION.json` 只在两条真实 just test 命令和过程证据检查通过后产生。
`COMPLETE.json` 还要求 fix/fmt 成功及改动范围检查；不能以 job 外壳绿色或 artifact 存在替代这些条件。
artifact 含基线/发布/工具身份、前像、tested/after-tests/final 源、完整日志、过程 JSON、JUnit 和格式差分。
命令被终止时 receipt 可能仍为 started；此时结论为未完成，保留原件，不补造 exit0。
上传保留 7 天；实际采用仍由可复核结果及源码差分决定，本方案不自动合并或推送。
