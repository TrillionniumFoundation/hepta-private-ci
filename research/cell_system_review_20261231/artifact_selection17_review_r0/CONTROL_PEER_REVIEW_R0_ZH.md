# Artifact Selection17 控制独立静态审阅 R0

## 结论与范围

对冻结四源控制未发现必须先修改的阻断。本文只覆盖当前 artifact-selection17 源码、控制与固定 dcf 树输入，不能替代实际 Rust、fmt、Clippy、17 项测试或 GitHub 终态。

完整读过 29,783 B 控制差分、15,360 B 协议、四份 Python 控制、完整 workflow 和 17 项清单。四件 Rust 候选与先前独立源码审阅的逐文件字节一致；两个完整父像与固定 dcf5832b31b24b0d8463a5d5b29901f5515d0f44 树精确相符，两新增路径在该树缺席。没有修改被审源码，没有导入或执行被审控制，没有 Rust/native/model/dispatch/ref 操作。

本次控制 manifest SHA256 为 c52afa5a16478f5bb60f35414a6952ea6e555b35e217bad69e34db53c12edba7，协议为 cad585bf7e79a1f99ab24d321e4f8168858e0a794573c002a662d3fa980d40de，source capsule 为 99894aa3f65fc03195846d524d1f85bf862421cb79e4eb6f1fd67890e46c23e4。原生产接面源码审阅另见 Git blob 3ba3b41bf78d103110da320f96bd4cedc77d4047。

## 实际注册与 17 项名单

逐一追读固定 Git 原件中的模块声明，并按四份测试文件的完整内容、SHA/Git blob 和 test 名核对：

| 组 | 真实 Rust 模块 | 数量 |
| --- | --- | ---: |
| 新 typed artifact join | self_evolution_selection::artifact_binding::tests | 5 |
| 原 selector | self_evolution_selection::tests | 3 |
| 原 artifact provider | product_runner::tests::artifact_tests | 5 |
| 原时间单位回归 | closure::tests::longitudinal_time_tests::self_evolution_time_tests | 4 |

其中 product_runner.rs 经 product_runner_tests.rs 注册 artifact_tests；closure.rs 经 closure_tests.rs、longitudinal_time_tests.rs 注册 self_evolution_time_tests。协议的两个 exact filter 与独立名单逐字对应，17 个 (binary_id, name) 互不重复。最终仍须实际 nextest listing/JUnit 判定这些身份存在并执行一次，不能由文本发现称测试通过。

## 控制复用与本次范围

完整 delta 已从原 qualified19 文件和当前四控制/YAML独立重建，逐字等于冻结 patch。原 13 个命令的集合、各自时限、工具版本及所有资源字段保持；命令参数仅替换目标 package 和精确测试 filter。固定源码 HEAD/codex tree、source capsule 全文身份、two-parent/two-absent 检查均在执行前。

qualify_ci.py 有 26 个顶层函数逐字未变，包括 held-leader / waitid(WNOWAIT) / 原 PGID 验证 / cleanup / run / collect_tests / source_check / 产品身份检查。改变的五函数仅涉及四源数量、目标库/测试身份、归档成员名称和结果范围。source_guard.py 的 11 个通用函数与 launch 的 bind_command_path 也逐字未变。该比较说明复用了原算法，不声称原执行资格自动授予新封套。

workflow 对 push 要求唯一 [ARTIFACT-SELECTION17-R0-ONCE] 标记，且 attempt 必须为 1；manual 路由仍须匹配显式 expected control SHA。新独立资源目录、CPU 2 / MemoryMax 12 GiB、7185 秒触发与 7200/7240 外层边界、0 retry、原 PATH 工具绑定保持。运行、失败、上传三者仍需各自真实终态；仅 RESULT 文件不构成完整 PASS。

## 格式、产物与失败保管

初次 fmt、scoped fix 和最终 fmt 都在命令返回后先完整捕获四件源码和全部 diff，再判断命令成功。其它跟踪/未忽略源、Cargo 与模块锁不允许改变，因此无需预先猜测最终格式字节。完整库 build 与随后实际 test ELF 分阶段记账；旧库 metadata 允许成为自己的已记录阶段，不能拿它代替被消费的测试产物。

唯一 test ELF 在测试前完整流式写 ZIP，完整读回 CRC/SHA/长度并再次校验原文件身份；执行后同一产品和归档保持。listing 显式分开 selected/ignored/filter；JUnit、PASS 行数、Summary、命令 exit 共同验收。部分执行、错误或末尾 custody/source 拒绝仍保留原件，不改写成成功。

## 固定树容量与 mode

独立读取固定 dcf 全树 431 个非截断分片并重算 9,662 个 tree 对象，完整根为 847949d1b1242a374ba4ef707adc2629b7770a42。58,632 文件合计 1,525,117,952 B；最大文件 22,313,323 B，满足原 64 MiB / 3 GiB / 250,000 门。58,527 个 100644、104 个 100755、1 个 120000，无 160000。

唯一链接 codex-rs/vendor/bubblewrap/LICENSE 的原 Git 内容是七字节 COPYING，blob d24842f3cdcf2e447f9a7a26fa387ad63f5c4b91。当前 source_guard 对该链接使用 readlink 字节，未 follow 或静默排除。完整 ls-tree -r -z 为 9,098,862 B；原 git() 无 ACT 那条 4 MiB 截断门。本报告不把元数据容量核对当成未来 checkout 的逐字 SHA 核验，后者仍须原 runtime source guard 实测。

## 资格边界

5 个新测试使用合成 private Prepared fixture 与原 selector 签名/重核流程；12 个旧回归覆盖 provider、selector、单位边界。这些检查不会证明真实 longitudinal/holdout 输出、Gaussian 采用权、迁移时钟 issuer 或下一真实任务收益。Bazel/Cargo/feature/依赖没有源变更，现有 Rust glob 已覆盖两新增源；仍保留正式 scoped build/lint/test 门，而非用静态依赖盘点替代编译。
