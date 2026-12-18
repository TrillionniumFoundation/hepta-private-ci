# 固定 joint crate GitHub Actions 门：独立静态审查

结论：以下最终候选在所声明测试/格式范围内没有剩余静态阻断；本审查没有执行代码、Rust、H、测试或科学实验，也没有写tree/commit/ref。
工程事件checkout与真正被测试源码checkout分开；不能将未来event SHA、源码静审或旧format门通过写成新的Rust成功。

## 1. 最终绑定及覆盖

| 文件 | Git blob | bytes / lines |
| --- | --- | --- |
| run_joint_crate_ci.py | dbdee7b12fda83dd70fabfb3a97f2afad64d2a8d | 15742 / 228 |
| ndu-joint-crate-engineering.yml | 88478407e540589d95d50b15fcfbce2551a61d88 | 4498 / 113 |
| RUN_ACTIONS.json | 189b93361620644062c4af1a4ece5114c5fcd051 | 5629 / 43 |
| PROTOCOL.md | 981cab27bfaa4ad9706507bfb36b015791f9b6b4 | 6399 / 44 |
| MAC_FAILURE_HISTORY.md | 6ef81ab8de0e9f33edf169fffab4465477b6e56d | 1749 / 11 |

原helper226行、原YAML111行完整阅读，最终小差分逐字核验；最终YAML113行、RUN、协议和Mac历史说明均完整阅读。
两个helper逻辑修订逆回原68933147792de500be73c87b7f5eaee4200d2aaf；再加0.9.103→0.9.143的单版本替换，精确得到最终源码。
独立比较24个source pin的全部字段与既有RUN_FINAL_E873，逐项完全相同；5个changed Rust路径也完全相同。
最终RUN的helper/YAML bytes、SHA256、Git blob分别与实体原字节相同；没有遗漏或循环self-hash。

实际被测source固定e8732f21ade84a250128a8cf9a8cb3cf168d1da7，tree baf1251583cd220da0e597e4580f5a049231a74e；
format base固定b451a9adf7e1eebbb81626a421815dee7c0ad61d，要求真实祖先距离3，不自动加深。
两个checkout均depth64；helper核真实HEAD/tree、完整NUL tree/diff和5个Rust变化，另外拒绝遗漏的formatter owner。
cone包含完整codex-rs、scripts、根.cargo及根文件，保留原workspace manifests、third_party patches和Cargo.lock，不制造简化crate。

## 2. 独审发现并闭合的条件

1. 原helper只拒绝CARGO_BUILD_RUSTC等覆盖却遗漏RUSTC。最终先拒绝继承RUSTC，再将env RUSTC固定为实际which所得rustc，并记入回执。
   这使Cargo的编译器选择与独立rustc版本检查有明确连接；其余原工具链、Rust源与预算不变。
2. 原cleanup若被自定义SIGTERM异常打断，可能绕过unsafe_group赋值。最终将赋值移到finally；
   未确认group_absent=True就禁止后续helper命令，保留错误并跳过final Git观察。正常EPERM也保留为未知，而不是假称不存在。
3. 冻结nextest.toml有profile.local.inherits="default"。官方changelog说明inherits key从0.9.115开始支持；
   未执行的0.9.103候选现改为本轮Mac工具检查已实际见过的0.9.143，配置源本身不改。
   没有把未知key在旧版中的行为预言成实际测试失败；选择已支持该字段的固定版本消除这个兼容缺口。
4. 作者两处YAML修订也已核：job env用固定NDU_OUT_NAME，在step shell中解析RUNNER_TEMP；artifact明确排除gate/work/**。
   stdout、stderr、pin原件与JUnit仍保留，不上传独立Cargo/target缓存。

第3项原始来源：[cargo-nextest changelog 0.9.115](https://nexte.st/changelog/#09115---2025-12-14)，实际读取该版本正文的inherits说明。
checkout/setup-python/install/upload四个action SHA分别为de0fac2e4500dabe0009e67214ff5f5447ce83dd、
a309ff8b426b58ec0e2a45f0f869d46889d02405、44c6d64aa62cd779e873306675c7a58e86d6d532、ea165f8d65b6e75b540449e92b4886f43607fa02；
与已全文读取的原format/TT工作流一致。这个一致性不继承那些工作流没有执行过的Rust测试。

## 3. 真入口、AGENTS和验证范围

根AGENTS固定faa57cc0db48123e1011f1eb47692cd3bbbcfc3a，既有全文审阅后本轮重读命令约定。
在e873只读核对.github、.github/workflows及experiments→multimodal_output_portfolio→control→continuation_20261217六个祖先AGENTS路径，均返回404；没有据目录枚举宣称额外语义审计。
实际命令为source/codex-rs下的just test --locked -p codex-hepta-bellman-operator，成功且source干净后才just fmt --base b451...。
使用原just-shell、run-nextest和format.py，不直接cargo test、不筛掉旧crate测试、不扩大workspace/all-features、不在fmt后重测。
bare just fmt在干净已提交checkout可能选空集合；固定真实base避免用空format门冒充5个改动Rust文件已格式化。
本轮重新全文读原nextest配置和两个Cargo配置；local继承default的原retries=1保留，不能写成所有单测均首次成功或没有内部retry。
这是整个受影响crate测试加真实格式门，不是Bazel、workspace全测、Clippy/just fix或科学结果验收；后者不在本次成功声明范围。

## 4. 生命周期、资源和原件

30分钟是整个workflow job上限，24分钟是helper step上限；setup也占用job预算。
1380秒只约束helper的命令准入/等待；test≤1200秒、fmt≤120秒、普通观察≤30秒、owned-group cleanup≤2秒。
哈希和最终发布没有被伪称单独严格1380秒内完成；job先耗尽或硬取消仍可能使发布不完整。
仅观察/清理本helper新建的PGID。信号、timeout、EPERM与清理未知保留；没有向旧Mac进程发信号、升级权限或接管其进程。
CARGO_BUILD_JOBS/NEXTEST_TEST_THREADS/RUST_TEST_THREADS各为1是工具并发约束，不是单核绑定或aggregate CPU限制。
原协议明确没有cgroup、物理内存、地址空间、文件大小硬上限；8GiB free是即时观察，不是配额。
target、Cargo home和TMPDIR在本次新目录隔离；正常locked Cargo依赖下载仍可能失败，不是已证明离线可编译。
Linux ru_maxrss以KiB换算bytes；self/reaped-child CPU与各自峰值分开，峰值不相加，也不冒称覆盖checkout/setup整个job。

每条命令有原argv/cwd、PID/PGID、流式stdout/stderr、exit/timeout/cleanup和身份；保存raw NUL tree/status/diff。
final diff/status只在上一组确认消失时启动，源文件原件、可用JUnit、回执与manifest独立保留。
普通失败走always保留；setup action日志仍在GitHub原job log，rustup另有raw文件，外层workflow outcomes/event单独落盘。
artifact manifest明确不涵盖自身、外层metadata和build缓存；存储/硬终止/上传失败不能被转换为accepted。
最终accepted同时要求测试退出0、格式退出0、clean status、diff退出0，以及没有helper/cleanup/final-observation错误。

## 5. 历史和真正未完成项

Mac失败史说明将事实归因于ROOT的原H回执，本审查没有再次读远端日志。
v1在工具路径绑定处失败；v2在checkout180秒超时后出现cleanup EPERM；两次均未进入just test或just fmt。
之后只读观察未找到旧进程属于另一个时点，不能改写原cleanup为成功。
这份Actions候选是独立执行身份；截至本审查没有实际Actions run/job/exit或crate结果。
ROOT须读取真实workflow与artifact原件，才能登记编译、crate测试和格式结果；静态通过不能关闭全局NDU、自然收益或owner接线缺口。
