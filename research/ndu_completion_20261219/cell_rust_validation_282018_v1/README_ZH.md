# Cell 独立正常 Rust 验证源码

状态：SOURCE_ONLY，尚未启动 Rust、H 或 GitHub Actions；本代理不更新普通 ref。
本包验证范围由根代理指定，完整被测源固定 c2949bfc4bf52982f81baca45081f8dd10e5c835，tree 9e5548604484cc498fe235561b63515e915182c0。
生产 Cell 与五条新增回归已在该完整提交；39 处参数注释修订的测试文件为 13074 B / 9ad5bd1ff04ebe3ccbd73fc078791ab539ba053eca543346ba9cfb14522a3be8。

## 原正常顺序

1. `just test --locked -p codex-hepta-neuron`，上限 3600 秒。
2. 前门成功后 `just fix --locked -p codex-hepta-neuron`，上限 2400 秒。
3. 前门成功后 `just fmt --base 69317ce83676eb6a5377a8f8c921bfd1822fbcae`，上限 600 秒。

不增加 all-features、filter、retry、忽略测试或安全环境覆盖。保留 nextest local 的既有默认策略，包括默认一次 retry；最终报告必须区分首遍成功与原 flakyFailure。
FIX/FMT 后不重测。后像不能借用之前 TEST 的通过结论。
本次不运行另一个 full workspace；Cell 的实际默认路径未修改 common/core/protocol。

## 完整 source 与格式化范围

validation checkout 包含完整 c2949bfc 工作树；control checkout 独立且仅包含冻结控制源和新 marker。
原始 Git compare 给出从 format base 到 source 的五个线性提交；fetch-depth=6 包含完整所需祖先和全部被测文件。
owner 再核 exact base/tree、祖先关系、完整 25 路径有序差集、十二条 Rust 路径；不改 HEAD/index 制造 formatter 输入。
其中十条 Rust 是 Cell，另两条是已发布 MCP 格式化结果。它们只进入正常 FMT 的既有范围，不变成本轮 MCP 测试或 binary 前置。
十三条 research Markdown/JSON 在当前 formatter 的语言选择器之外；保留完整范围，未手工删除它们。
FIX 的新变化仅容许 hepta-neuron/ 内已跟踪 Rust。原有额外文件/字节帽和原对象保存机制不变。

## 默认依赖与原 fixtures

已全文核 neuron、infer-core、cognitive-types、types 四份 Cargo manifest。默认无 core/V8 或外部 daemon/runtime binary 依赖。
types 在 Linux x86_64 GNU 为 sha2 开启 asm，保留正常 C 编译工具；不是“全纯 Rust 无工具”声明。
原 justfile→just-shell→run-nextest 源保持不变。当前 nextest 配置含 threads-required，因此包装器可能保守走完整 metadata；不强制 scoped metadata。
原 metadata 下载仍可能涉及更大 workspace 的可选解析依赖，不能从无 V8 编译推成绝无 metadata 下载。
完整阅读六份 integration test 与三个 example/readback 文件：它们使用原 checked-in 数据、临时文件、FIFO/thread 或进程内数值函数；不添加 Python/Torch 运行、重新训练、下载或新 helper 构建。
既有 frozen trained-prediction 测试会执行其原 Rust forward 循环，这是原正常测试内容，不是新增训练或重新选择 checkpoint。
这九件不是全 crate 所有测试的穷尽审阅；普通默认 TEST 的真实执行与退出仍是唯一正常门证据。

381 个不可变 build_inputs 通过继承的 exact_read 在 BASE、每个 phase 前后及可留存失败快照逐字核验，总共 7142811 B。
其中 36 个 crate fixture 共 3015631 B 已全文取得并逐 Git OID/SHA256 检查；22 个跨目录直接 fixture 也已完整取得。
temporal-trace 的 303 个原件 SHA 来自完整冻结 manifest，已逐件接合 Git tree 的路径/OID/mode/size，未另下载这 303 个内容；actual 会独立读取并核对其 SHA。另九份已全文读的 test/example Rust 源进入 21 个 targets 的逐门完整快照：BASE/TEST 按固定字节，FIX/FMT 按原允许范围完整保后像；它们不再列成禁止合法 FIX 修改的永久 build_inputs。
这些是 fixture 前件身份检查，没有生成、修复或替换 fixture。完整 Git index/status 同时保留。
固定 TEST 新回归名称保存在 SOURCE_CHAIN.json，不额外筛选或重排它们。

## 控制复用

原始 MCP 控制包 0c65449402bd403b313f4b2cae261468d6a48efb 提供 IO/process 与正常 TEST owner 前像。
validation_io.py、validation_process.py 与该包 after 原字一致。
RUN_VALIDATION 只移除 MCP runtime binary/动态 fixture 生产与相关 observation，改为本次命名、单包 scope；保留原 TEST/JUnit/失败/最终 source-after 路径。
effects 只改 package/prefix/范围文案，正常 FIX/FMT 发现和原始字节保存逻辑不变。
suite 使用 Combined ab7b14ccadae9596f89e5fcffd109387864ed826 的 after 原字，正确 JUnit 路径为 validation/codex-rs/target/nextest/local/junit.xml。
不沿用 postprocess-only 包的旧错误 target-directory JUnit 路径；不继承 MCP30/AuthBus 或其它历史成绩。

## 一次启动与失败

只有根代理在所有 stage 文件 whole-readback 后生成新 marker-only commit；唯一未预知字段是该 stage commit SHA。
LAUNCH_TEMPLATE 的 source_commit 占位必须用根实际已核 stage SHA 替换，除此不改字段。模板本身不可直接触发。
push event.before、marker sole parent、仅一个新增 marker 路径、run_attempt=1 均在 owner 内核验。
成功、非零、timeout、quota、输入漂移、缺失 JUnit、控制源变化都按原首错/次错与 stream prefix 保留；失败不进入后门。
unknown 只对账原 GitHub run/attempt，禁止重新推 marker 或重跑 job。
完整源码、原 before/diff、来源回包、fixture 证据与资源合同为可审交付；0 新 canonical 审计信用。
