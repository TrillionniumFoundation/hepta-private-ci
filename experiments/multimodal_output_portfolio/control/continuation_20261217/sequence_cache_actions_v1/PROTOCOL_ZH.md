# Sequence cache V4：独立两 crate 工程门

状态：候选源已静态准备；没有执行 helper、AST、导入、Rust、测试、fix 或 fmt。
只由 ROOT 发布并选择一次正常 push；本包不写 tree / commit / ref，不调用 H，不取消或重发旧 owner / Bellman job。

## 1. 已存在的真实源码身份

待测 commit 是 f6c34307bdd884b577783bac6e5617779eaaaae9，tree 是 d0f02b1772c101b8aea870df5e1fe3b1b362dfce。
format base 固定 c3955df63675bcfdb759974d914d585e21980731；本轮 API compare 实际 ahead=5、58 个文件，其中 Rust 恰为已发表的 6 个 cache 文件。
这不是占位 source。工程事件 HEAD 将是 ROOT 发布门后的 github.sha，运行时要求与上述待测 source 不同并分别核对真实 checkout。
RUN 保存 28 个选择性身份，共 683302 B：6 个 cache 源、两目标 Cargo、原接口、原 workspace / lock / 工具配置。
28 针不是伪造的 28 文件工作区；测试 checkout 保留完整原 codex-rs、.cargo、scripts 与 cone checkout 的根文件。
其余真实依赖仍由完整固定 source tree 和原 Cargo workspace 决定，不生成小 workspace，不替换 features、profile 或 metadata 脚本。
运行时保存完整 scope 的 NUL ls-tree 和完整 base..HEAD NUL diff；实际差异必须仍是这 6 个 Rust formatter owners。
两个 checkout 都 fetch-depth=64；真实 source 的 5 个祖先距离在此范围内，helper 再核 ancestor 与精确距离。
源六针绑定已发表 cache DELIVERY514eddca；旧 V3 API、owner、DENY_ALL、grants_any 与 cfg 边界没有在工程门中改写。

## 2. 唯一触发与正常 runner 依赖

新路径为 .github/workflows/ndu-sequence-cache-engineering.yml。
唯一触发文件为 experiments/multimodal_output_portfolio/control/continuation_20261217/sequence_cache_actions_v1/RUN_ACTIONS.json。
只接受 research/ndu-controlled-generation-20261213 的 push、指定 repository、run_attempt=1；没有 schedule、dispatch 或自动重跑。
新 concurrency group 是 ndu-sequence-cache-engineering-20261218-v1，cancel-in-progress=false；不占用旧 owner concurrency group。
本轮准备时读取旧 run50287439796 / job155108820359，观察到 queued；事件2cdf545726dc38f81e572c9be0cb5ba79e2f62af 的实际旧 YAML 是 ubuntu-24.04 / 45min。
可用回执没有提供排队原因。单 job 明细 URL 被连接器 URL allowlist 拒绝，未换凭据、探测私有管理接口或据此猜测 quota / billing。
新门同样依赖正常 GitHub hosted ubuntu-24.04；独立 concurrency 不保证绕过 repository / runner 的排队或容量约束。
这里的 queued 只是保存的准备期观察，不是对未来执行状态的断言；后续实际 run / runner image / 开始终止时间由 ROOT 收原件。
setup-python、安装 action、rustup、正常 Cargo dependency 获取仍依赖 Actions 与其通常下载源；不借用 H 主机或绕过 provider 限制。

## 3. 已核实的真实仓内 CLI

固定根 justfile a215a76cf407ace9715bca39c20497014e7dd4dc 已全文读取；codex-rs/justfile 实际不存在，just 从原目录发现根 recipe 并使用其工作目录配置。
test *args 经原 just-shell 和 run-nextest.py1ed63abe 原样传递多组 -p；后者逐包检查 selected workspace names，并仍让 Cargo 构建真实 targets / features。
fix *args 是原 cargo clippy --fix --tests --allow-dirty，同样接收两组 -p。
本门依次且各一次运行：

1. just test --locked -p codex-hepta-infer-core -p codex-hepta-infer-worker-host。
2. just fix -p codex-hepta-infer-core -p codex-hepta-infer-worker-host。
3. just fmt --base c3955df63675bcfdb759974d914d585e21980731。

cwd 均为固定 source/codex-rs。fix 只有一个真实命令，同时选择两个 package，仍共用原 600 秒上限。
测试失败或超时不进入 fix / fmt；fix 非零且清理、范围正常时仍执行一次 fmt，最终门失败并保留两个真实返回码。
不因 fix / fmt 再跑测试；postprocessed_content_tested 始终 false。原 f6c343 的测试结果不能改挂到后处理新字节。
原 formatter4daa7e47 已完整读：base 与本地 edits 联合选取，六个 Rust 源按原 owning manifest / edition、skip_children=true 执行 rustfmt。
实验目录中的 Python / JSON 不是该次 Rust formatter 输入；helper 的完整 owner 检查会拒绝新增其它 formatter 域。

## 4. 六个必要 fixture 的真实 JUnit 门

原 nextest local profile 继承 default，retries=1；保持全部原配置，不跳过测试、不取消仓内既有重试。
测试前拒绝 source/codex-rs/target/nextest/local/junit.xml 已存在；JUnit 位置取原 workspace store，不随 CARGO_TARGET_DIR 改变。
这六个源内函数名必须分别匹配唯一 testcase，且该 testcase 无 failure / error / skipped：

- revoked_borrow_and_owned_clone_keep_capacity_until_payloads_drop
- expiry_replacement_charges_old_borrow_and_preserves_expected_hash
- empty_cache_fences_persist_and_never_roll_back_or_admit_future_generation
- fence_capacity_seals_reuse_and_keeps_outstanding_loan_charge
- a_separately_borrowed_mask_keeps_the_retired_entry_charged
- cached_sequence_read_revalidates_epoch_and_preserves_the_whole_observation

RUN 同时保存期望 Rust module path；校验沿原门的唯一 leaf 匹配，并保留实际 name、classname、全部属性及子标签。
不把尚未实读确认的 nextest XML full-name 编排当作既成事实；成功重试的额外 XML 原文也不丢弃。
全 JUnit 先按原 bytes 复制到 .preparing，核 source/copy 两个完整身份后原子发布，再作 ≤8MiB 的解析准入。
复制只尝试一次；复制失败的 .preparing、异常与原日志保留，不能把部分文件标作完整原件。超解析上限也保留已复制全原件并拒绝门通过。
测试失败时仍尝试保留实际原 XML；原件不存在时不生成虚拟报告，不用 stdout 的“成功”字样代替 fixture 证据。
此前 loaded harness 的修复保留在真实源码历史，本门不修改它；本次两 package 的结果也不代替仍独立运行的 Bellman 门。

## 5. 修改范围与全部失败原件

before_test、after_test、after_fix、after_fmt、final 保存 NUL status、原文件 / 当前文件身份、完整 full-index binary patch。
任何实际 dirty / untracked 路径先进入证据收集；允许通过的改动只能是上述六个指定 Rust 文件，且它们不能消失。
既有 cfg / cfg_attr 行与 DENY_ALL / grants_any 行使用保守逐行保留检查；若格式重排也触发拒绝，仍保留真实 patch 供 ROOT 读，不自动豁免。
这项文字检查不冒充一般语义等价证明；最终修改内容仍由 ROOT 独立审阅，旧 owner 路径不在允许修改集。
dirty 本身不是失败：六文件内的真实 fix/fmt 改动可形成待审 patch；范围外、文件缺失、不完整快照或保护行改变则不能通过。
每个进程保留 argv、cwd、实际 timeout、returncode、timeout / 清理状态以及完整 stdout/stderr；不截断失败日志来制造成功。
日志与原件用流式 SHA256 / Git blob 计算身份，避免把大日志整体读入内存；测试没有因此改变调用、次数或结果。
未确认 owned group 消失时不启动后续命令。硬终止 / IO 错误仍可能只留下实际前缀；报告与 always artifact 不保证凭空恢复缺失原件。
原 source、工程 helper/workflow/RUN、三阶段日志、JUnit、阶段源码、patch、receipt、manifest 均纳入上传；Cargo home / build / tmp 不上传。
外层 setup stdout/stderr、workflow steps/context 与平台完整 job logs 分账保留；setup action 的内部日志不能伪写成 helper 原日志。

## 6. 完全继承的有限资源合同

| 项目 | 固定值 |
|---|---|
| runner / Python | ubuntu-24.04、Linux x86_64、CPython3.12.16、python3 -I -B、禁止 optimize |
| Rust / just / nextest | Rust1.96.0；just1.51.0；cargo-nextest0.9.143；正常 rustfmt / clippy |
| Actions pins | checkout de0fac2e4500dabe0009e67214ff5f5447ce83dd；setup-python a309ff8b426b58ec0e2a45f0f869d46889d02405 |
| 安装 / 上传 pins | install44c6d64aa62cd779e873306675c7a58e86d6d532；upload ea165f8d65b6e75b540449e92b4886f43607fa02 |
| 命令窗口 | helper 起算2040秒；test≤1200、两crate合计fix≤600、fmt≤120、短命令≤30 |
| 清理 / 最终取证 | 每个 owned group≤2秒；最后只读取证另90秒命令窗口 |
| 外层 | Rust安装step≤5min、helper step≤36min、job≤45min；没有放宽 |
| 并行 / 磁盘 | build jobs、nextest threads、Rust test threads均1；观察free≥8GiB，非预留 |
| 原件快照 | 每阶段≤160文件，每文件≤8MiB，总≤64MiB；超界失败并保留已获得前缀 |
| 隔离 / artifact | 独立 Cargo home / target / tmp；artifact30天、不覆盖、包含hidden、排除work目录 |

2040秒是命令准入 / 等待窗口，不是覆盖 Python 哈希、文件发布的严格 whole-time；外层实际终态才是最终时间依据。
没有新增 cgroup、物理内存硬限或 aggregate CPU quota；单线程 env 不是物理 quota。两 crate 若超原预算应记录失败，不能暗中延长或重发。
CPU 与各自 RSS 在发布前取真实快照，RSS 不相加；正常安装内部下载不冒称零重试。当前没有实际运行时间、测试数量或成功结论。

## 7. 适用指令与完成范围

根 AGENTS.md faa57cc0db48123e1011f1eb47692cd3bbbcfc3a 已核同针；本轮在 f6c343 对新 .github / experiments 路径的七个祖先 AGENTS 查询均正常404。
沿用真实 scoped just test → fix → fmt 且不后测；没有改沙箱分支、cfg、owner 授权或 scientific source。
此包仅准备可由 ROOT 选择的真实两 crate 工程门。只有实际原件通过全部源身份、六 fixture、阶段返回码、范围与回收检查后，才能给出本门通过结论。
即使将来通过，也不证明 owner 全面迁移、全模态 encoder/decoder、NDU critic、自然任务控制收益或后处理源码已重测。
