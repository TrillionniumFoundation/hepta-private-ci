# PNPS/FENV 隔离外层独立增量审阅

## 结论与固定范围

对 DELIVERY_INDEX effc218c4c3975d6523a77e887285f329ede620b（22034 B，SHA256 f2e57a3815b8679309d66b0a063ed24e5fb88fae90a5bfdeb4c7360581cdd9dc）所指定的外层，未发现本次限定范围内新的确定正常路径阻断。不建议为本报告修改冻结源码。

本次是 Git 原件与源码审阅，未运行候选 Python/Rust、编译器、测试、模型或 H，未访问宿主、下载数据或写 ref。新 compile、FENV、八例与实际资源占用仍未验收。此前核心独审 bb7dde828cbf75017338d49328dadded0e9afd8e 只覆盖 PNPS/FENV 核心；本报告新增外层证据，二者范围分列。

本轮完整获取并首末核同 40 个不同 blob、3,621,528 B。新四个 Python 全文读过：pen_prepare.py、pen_readout_build.py、pen_readout_cases.py、run_pnps8.py；原 Reader、build_profile、Owner、worker_checks、pen_checks 的实际依赖函数亦全文读过。三父文件按精确补丁逐字重构。四 source bundle 和覆盖清单全部字节解码/哈希，不宣称其 192 个库文件都做了新的全文语义审阅。已审 Rust 核心只核完整嵌入身份保持。

## 原始前件与源码闭包

run_pnps8.py:47–113 只消费 c6011160c8454a64a9d65131624dc05f34cda8f5 的原 live8 RESULT、MANIFEST、两条 Owner receipt 及固定 Root review。独立重新获取四件共 941699 B，逐字段核了旧 20 source + 12 extra 到 source_after、31 原始输入、compiler/config/workspace 首末、两个完整 Owner receipt 和原始 H 的接合。纳秒整数通过保留原整数词法值的 JSON 投影核对，没有用 JS 浮点舍入掩盖 metadata 差异。旧 science H1、QUALITY=false 与 new_quality_gain=null 均保留。

pen_prepare.py:124–211 先核四 bundle 的全部 183 文件 / 1987197 B，再核 12 项覆盖源。独立重建的旧 live8 186 文件 / 2036676 B 与实际 RESULT.workspace_before/after 完全相等；本次最终 192 文件 / 2101739 B 与 overlay.workspace_after 完全相等。12 项文本逐字匹配其独立 Rust 源 pin。Cargo.lock 的 24 个 registry package 名/版本/checksum 全同原 archive 清单；新增 observer 只是本地第四 crate。没有新锁重解或网络安装。

三个 Python 精确差分正反均原字节一致：prepare 4 hunk +38/−3，build 7 hunk +26/−29，entry 5 hunk +106/−44；总 16 hunk +170/−76。新 cases parser 为独立新增 185 行。所有被比较父/子以 LF 结尾，本轮无需 EOF 规范化。

## 实际执行路径与保全

pen_readout_build.py:173–245 使用原 stdlib Reader、原当前 compiler profile、原离线目录源和原 Owner。固定命令为一次 Cargo test --no-run，原默认 features、ci-test、target、-j1；随后完整 list，再运行八个 exact。compile/list/cases 分别为 210/10/8×30 秒，命令上限之和 460 秒；所有准备和收尾仍共享 540/580 秒期限与 600 秒 H 上限，没有由此承诺实际足够。

编译选中的唯一 bin-test 必须具有正确 target kind/crate/src/manifest 和成功 build-finished。pen_readout_build.py:21–138 的局部链接门保持 single 或本次同 target 内实际观测的精确双名同 inode/stamp；首次与末次消费同一 names/stamp。不能从历史 Cargo JSON 假定第二名称。

首次完整原 ELF 读后 create-only 保存 execution_artifacts/wire_tests，完整读回并要求独立 inode、nlink=1、0755；list 和八例都使用这个副本。原 Cargo 名与独立副本各自末次全读，再在最终 MANIFEST 中重读副本。聚合保全帽 16 MiB。失败留下已写前缀，不覆盖、清空或自动重跑。

## 八例、FENV 与输出

pen_readout_cases.py:150–185 要求实际完整清单恰为旧 wire8 + 新 PNPS8 共 16 名，没有空过滤器。每例原 Owner 完整关闭后，还须实际 1 passed、0 failed/ignored、15 filtered；旧八例只列名，不重跑。

cases.py:69–120 将实际 JSON 的 MXCSR 重新按掩码计算，核 before/after 的正 TID 相同、FE_TONEAREST、RNE、FTZ/DAZ、exception masks；sticky 独立记录。每例先后各一次，共 16 组观察。17 个 word 行 / 192 对逐字比较，其中 60 对原 paid logits 由同一次资格中的真实 reference 路径对照，其余 132 对有固定整数预期。总 native JSON 33 行；重复 JSON key、非有限 JSON 常量、超行/字节帽拒绝。首个失败保留原 stdout/部分 JSON，后续例不再开始。

同线程端点观察并不证明区间内绝无瞬时环境变更。原 paid Emit 与新 F64 算序/费用分列；fixture 头不等于训练权重。正常 StopReadout 入口现在需要完整五条记录和 after，而本 outer 只编译/运行测试 artifact，未运行真实 HEADS/RISK 的普通 bin 路径。

## 回执、失败收尾与 MANIFEST

原 worker_checks.py:45–110 全读持久 receipt/双流，完整核原 returncode、wait、ECHILD、group absent、双 EOF、首错与 cleanup，再核当次返回值与原持久字节相等。OBSERVED.receipt 来自 json.loads(receipt_raw)，不是 Owner 返回的 live report。

因此旧 pen_checks.py:87–91 仍返回 live samples 的事实不在本链重现已知的晚期 receipt alias：后续 meter.sample 不会改动 OBSERVED 中重新解析的字典。此结论只限当前消费路径，不宣称已修复原 Meter 通用接口。

build:253–315 与 entry:179–244 保留 visited 输入、源/AUTH、compiler、workspace/vendor/config、原 artifact、副本、最终 strict disk 的首末核；所有 cleanup 会使结果失败。正常输出为十命令×五件，加 RESULT 与 retained ELF，共 52 件，另加 MANIFEST 为 53。十个 stdin 均须空；全部 stdout/stderr/receipt pin 与命令记录接合；副本 metadata/pin 与 finalization 接合。没有将工作区/vendor/target 整树归档为这些 53 件，完整树身份仍在 RESULT。

RESULT 可先于后续写/close/读回失败落盘；Root 必须同时看最终 H、MANIFEST、双流和 late_error。源准入在创建 output 之前失败时，只能保留 H stdout 的失败信息，不能声称已有完整 RESULT/MANIFEST。新结果通过槽均为空。

## 预算与权限接合

独立重算父读量加 Owner stdout 预约为 1781326271 B，低于原 8589934592 B；其中命令项 126959616 B 包含两轮双流/回执、一次失败 stdout 以及一次 MANIFEST argv pass（81920 B）。不是全部内核 syscall/动态加载/Cargo I/O 的计量上界。普通 read_block 20000 是保守正常前缀推导，实际硬帽仍 200000。

父输出完整各项上界合计 86130688 B，低于 96 MiB 证据帽；还受原 1 GiB 写帽、新根 2 GiB 逻辑磁盘和实际全扫描约束。每次扫描 20000 目录/60000 文件，最多 96 次；10 秒是完成后阈值，不是连续采样或最大间隔承诺。所列墙钟/内存是拟议上限，未声称本次实际足够。

17 payload + SOURCE_FREEZE 共 18 个 native source、2446888 B，map/freeze/PLAN/AUTH/request 的路径与全 pin 相接。AUTH.approved=false、source_publication=null；request 未派。当前 ROG 原始输入/编译器/运行库仍须实际重新核验，历史可读不等于当前存在。

## 明确排除与下一步

未重新执行旧 live8、PEN science、八个 wire、MiniLM 或已冻结训练；未改变255325。没有新质量、泛化、物理价格或 HIA 原生 F64 结论。当前拟议 CI fallback 不在本索引或本审范围；必须独立固定 CI 源、依赖与实际数值 epoch，不能继承 ROG 当前身份。

Root 可以据本限定无新增源码阻断结论继续其既定准入/审批；本报告不替代真实编译、八例、最终 H 与产物完整收件。
