# Phase 父与影子子代：实际新 OS 进程 CI 证据

## 结论和绑定范围

固定 d10 基线加本轮冻结 V2，已在 GitHub-hosted Linux CPU 上完成真实测试。
定向为 1 passed / 507 skipped；完整 neuron crate 为 507 passed / 1 skipped，均跨 8 个 binaries。
同一新增案例执行两次，不是 508 个独立案例；原始日志没有 FAIL、RETRY、FLAKY 或 TIMEOUT 状态。
随后原 just fix 与 just fmt 均 exit 0。格式后源码没有重测，来源身份分开保留。
这是一项正常退出后新进程恢复资格，不表示通用 foundation model、生产 daemon 或 RSI 已完成。

- [实际成功运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53121079421)：job 164496271149，attempt 1。
- [固定生产基线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d10cb2a86fcf6ee10514ae9a62abb18f582a4bf9)：d10cb2a86fcf6ee10514ae9a62abb18f582a4bf9。
- [工作流发布身份](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/65034801a8272cc693b9fe8046a85ed397252dda)：65034801a8272cc693b9fe8046a85ed397252dda。
- [结构化结果](SUMMARY.json)、[原 artifact 成员身份](SOURCE_MANIFEST.json)、[外层原始回执归档](ARCHIVE_MANIFEST.json)。

## 四次 workflow 尝试分别入账

| run | head | 实际状态 | 科学执行 |
|---|---|---|---|
| 53120728114 | ec11301e | 配置验证失败；0 job、0 artifact | 0 |
| 53120770065 | 64f8d973 | failure；实际核实 0 job、0 artifact | 0 |
| 53120842159 | 6e093a56 | failure；实际核实 0 job、0 artifact | 0 |
| 53121079421 | 65034801 | 1 job success、1 artifact | 定向＋同 crate |

首轮页面精确报错为 job.env 两处 runner.temp 不在可用 expression context 中。
原失败、API 回执、浏览器实际可见注释及静态审阅漏检保留，没有以成功覆盖历史。
最小 workflow 修复仅 +3/-2：初始化 step 用 RUNNER_TEMP 设置路径，再写 GITHUB_ENV。
权限、预算、固定 baseline、两份 V2、driver 和数值模型均未改变；未操作或取消其他 CI。

## 实际命令与执行证据

| 命令阶段 | receipt 与原始日志 |
|---|---|
| 原 just test，过滤本案例 | exit 0；1 passed / 507 skipped。 |
| 原 just test -p codex-hepta-neuron | exit 0；507 passed / 1 skipped；含 27 项原 Temporal split 测试。 |
| 原 just fix -p codex-hepta-neuron | exit 0；没有 Fixed 项，原 lint warnings 保留。 |
| 原 just fmt | exit 0；只涉及已登记的两份 Rust 测试路径。 |

完整 argv、cwd、开始／结束时间与退出码均在原 artifact receipts 中；未直接运行 cargo test。
实际版本：Linux x86_64、Rust/Cargo 1.96.0、just 1.51.0、cargo-nextest 0.9.103。
唯一 skip 与固定基线 E64 私有 ZIP 测试的 ignore 相符；没有把它记为通过。
两次日志都保留 profile.local.inherits 未知键警告；0.9.103 原配置说明 custom profiles 自动叠加 default。

每次 producer 创建真实父历史与子 genesis，随后父和两子继续前进；consumer 启动时父已离开 clone 点。
定向 worker PID 为 10797/10799；全 crate 为 11013/11021；四个 worker 各正常退出，stdin=null。
每轮 producer.after 与 consumer.before 完整相等：三路 snapshot、4 个 F64 bits、整数时间、genesis receipt 和四文件摘要。
四个旧操作重放得到原完整 receipt，且不编码、不推理、不改盘；旧父 receipt 再 prepare 返回 CommitConflict。
之后左、右、父各正常提交，其他完整状态保持不变；三路最终 sequence 都为 4。
producer/consumer 的 encoder/model 调用数分别为 5/5 与 3/3。
两轮报告同一 17,816,752 字节测试 binary，其 SHA 为 f3d5013f76a7676a015dbee0caddf2d91da1b9cd4edbb7d33261bb69bd64aef1。
ELF 本体不在 artifact 中；这里是 runner 计算的运行身份，不能声称在本地重算了 ELF。

## 测试、格式化和并发整合分别绑定

本轮被测 process 源为 308 行、SHA 1f06c75230632a13ec04124a6c12eba2be26dbbe7c97bdac7e98650708767350。
格式后为 539 行、SHA 830dcbd4836cdd8e9a24f75480436ba8807ee7c7acf72f0a545a64e342db9b9b。
独立文本检查只发现空白和闭括号前可选尾逗号；这不是再次编译或新的语义等价证明。
原 COMPLETE.json 明确 final_bytes_tested=false，不能把被测字节悄悄替换为格式后字节。

并发主线 6407ddd7b4b4c14ba13c5f41ea4362b70e20f415 另有 449 行 process 实现和其独立 507 资格。
该实现覆盖双子代恢复、不中断 control、变参重放冲突和错 frontier/权重/identity；本轮补充父链与三路恢复。
两套 507 分属各自候选；本包验证本轮 d10＋V2，不把另一套报告相加或当作本轮重复证明。
[de845c21320132b58fed382c9ef890489e3ec69b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/de845c21320132b58fed382c9ef890489e3ec69b) 已互补保留两者。
现有 449 行文件未改，本轮 539 行原字节改存 cell_phase_belief_parent_process_tests.rs，登记 module process_tests。
模块名和限定测试名保持不变；这次登记适配的整合 main 没有据本轮再次编译／测试，不能报告 508 已通过。

## 归档与已知收集限制

[phase_process_v2_run53121079421.zip](phase_process_v2_run53121079421.zip) 是 GitHub artifact 18394701141 的原始 ZIP：110,927 字节、42 个普通成员。
SHA256 为 f2f68d5758824fcabed63826d832850f81eea29ef806d82277d6676d091e1c6c，与 API 和上传日志一致。
42 个成员逐一校验长度、哈希与展开内容；包含完整命令日志、worker IO/JSON、前像及 tested/after-tests/final 源。
[raw_execution_receipts.tar.gz](raw_execution_receipts.tar.gz) 保留 API、四 run 账本、完整 GitHub job 日志、原失败、修复差分和独立审阅。
原始 job log 解码文本的 SHA 为 eda4d31d304da05581c47e20cb55a686f8a2ee7bc6e0feb1471f8f16c02d3086。
本包没有 JUnit XML：collector 错查 CARGO_TARGET_DIR，而 pinned nextest 的 store.dir 相对 workspace root。
实际应读取 base/codex-rs/target/nextest/local/junit.xml；没有为补 XML 重跑，也没有重构或伪造 XML。
依据为 [实际 nextest commit 的默认配置](https://github.com/nextest-rs/nextest/blob/d2e7b879fb79975e8b47a8e3ce569b651e6381c0/nextest-runner/default-config.toml)。
未来 collector +2/-2 修正作为未应用 patch 留存，需另行审核；本次实际 driver 身份仍为 5d242f884d85905da8f336677cba016f07e1db5acffd7bbc694f594d92ba35b7。

Fixture 检查后删除原 journal/witness；归档保存状态和文件摘要，没有原 journal 二进制。
可信原 definitions、identity/lineage 和独立 witness 是前提；digest 本身不是认证能力。
仅覆盖同 executable/platform 的正常退出后新 OS 进程重开，不是 OS 重启、断电、跨平台或宿主时钟认证。
使用原两传感器、rate=1.25、17 F32 模型；不继承三传感器任务成绩，不是不同权重分化。
daemon admission、HIA 生产消费、父 fence/cutover、不同参数分化和自主 RSI 仍不在此次资格内。
