# c911 worker-host：独立 lint/fmt 后处理门 V1
状态：完整静态候选；ROOT 唯一发布新正常 push，尚无本门运行或后处理结果。

## 1. 来源与已发生事实
source=c911cf56783ae461e2ec4093f47adedd97829958；tree=586e42cf07337bc51c2e6673ab13a70e61a28ea2。
format-base=9d0250c8af9915117496c477f81f51f38988fd38，沿原 worker 门实际直接父；13 变化路径中恰 3 个 worker-host Rust。
原事件 ecec61a30f74bc34d64e4662b3aaa673f6f5ce48，run50479132867/job155757190587，整体失败保持不变。
原 CLI build exit0；whole worker-host JUnit150（141+4+1+4）、13 必要叶全部通过、0 failure/error/skip；原 fix600.0568926334381s 超时 exit143、group_absent=true，fmt 未启动。
这里的150来自原 XML；不把 nextest 的历史 retry attempt 一概说成成功，也不把其它 source 的691项通过用于验证c911。
原 ZIP094ae54abb385da1949b8e35f40484e015d3abc6、7,088,019B、SHA e13a3b8cc3765498d8ab66b6661714eaa67fbe65ab438807b1f1190271396fce 与全部失败原件保留；不重新下载或改报告。

## 2. 历史证据与同源关系
冻结7份原字：receipt、JUnit、workflow_context、workflow_steps、旧RUN、normal run/job响应，合996,215B；均为已收ZIP/ROOT正常Git原件。
helper硬绑定每份 bytes/SHA256/Git，RUN亦将其列入 engineering pins；正常运行先核工程树身份，再解析原字。
核原正常事件/attempt1/失败终态、成功设置和source身份、原commands、600秒超时与未启动fmt；新门不写回旧状态。
原328源码pins/5,106,012B与新门完全相同；四个旧快照 before_build/before_test/after_test/final 必须完整同328 before/after、干净、无patch/untracked。
核原 source-built CLI 前后身份相同，只使用已发生的构建证据；本门不再显式构建或运行codex CLI。
原XML独立重读，精确150、四个完整binary类别、13个完整模块函数名/全部attributes与receipt相同；本门不执行tests，不构造新JUnit。
selected_test_crates为空；保留REQUIRED和源定义表只为历史事实核验，new_tests_executed=false。

## 3. 本次唯一后处理
在实际固定checkout/完整328pins/祖先差分及历史证据通过后，clean before_fix → just fix -p codex-hepta-infer-worker-host → just fmt --base 9d0250c8...。
唯一命令预算变化：冷 just fix 从原600提升为本门1800秒，依据上述真实超时和ROOT明确授权。没有把旧失败改成成功或重试旧job。
不再发出codex CLI build或test命令；原just fix仍会编译/检查其正常依赖，不能把这部分工作称零成本。工具版本和普通just命令不改，nextest仅保原安装/版本观测，不执行测试。
后处理仍只允许该crate src/与tests/的tracked .rs；Cargo/lock、其它crate、工程文件、untracked变化均拒绝。保存所有实际日志、完整前后source快照及patch。
gate_passed只表示本次postprocessing门；combined_fixed_source_validation_complete还要求已核原测试、最终完整worktree干净和全部pins不变。
有内容变化可留下允许范围内的patch待审，但不能继承旧150测试到新字节，必须另审后测试。postprocessed_content_tested=false始终保留，不伪称新增测试。
即使最终同字，也仅是固定c911选定scope的证据组合，不是当前整仓、菜单新source或通用生产权限的成功证明。

## 4. 原资源与失败生命周期
90min job、79min gate、4500s绝对命令窗不变；fmt120/short30/cleanup2/finalcapture90不变。fix1800受同剩余窗减5秒准入。
保原独立进程组TERM/KILL和group_absent门；清理未确认不得派下条命令。timeout或普通失败保原prefix、终末观测和错误。
finally捕获窗及最后receipt/manifest出版仍靠原外层时间界；不承诺所有极端失败都完成出版，不补零成本。
短独占/tmp、CARGO_BUILD_JOBS/NEXTEST_TEST_THREADS/RUST_TEST_THREADS=1、8GiB剩余盘观测均保留；不声称硬物理内存或全进程树CPU总限额。
ubuntu24.04/CPython3.12.16/Rust1.96.0/just1.51.0/nextest0.9.143及Actions pins原字；source fetch128/engineering64、attempt1不变。
新workflow/concurrency/RUN/output目录独立；旧source和旧workflow/run都不改。

## 5. 捕获上限与接收
source仍328针；384路径上限、单文件8MiB、单快照64MiB不变。新增历史工程文件不冒作source快照路径。
当前source加四个未变snapshot正文为25,530,060B；工程source/RUN、7原件、receipt/manifest、日志与patch另计，不是总archive硬cap。
因此旧16MiB解压总门不可复用。接收必须按本次实际ZIP/成员/总字节独立准入；未预填压缩大小或case数。
normal运行每份历史文件先完整identity核，source完整前后git diff/status和同pins保留；报告所有old/new时序、用途和来源。

## 6. 可复核交付
helper422行/21唯一替换，workflow114行/7组精确替换，RUN16字段；均可双向恢复原ce011/6d603/08e9原字。
13个仍存在的辅助函数正文未变；新的historical verifier为68行，替代原当前JUnit读取，删除原binary构建/测试执行段。
新门只源码构造、Git read/create_blob和获授权的本地ZIP纯数据读取；没有AST、候选import/执行、测试、H、tree/commit/ref或workflow dispatch。
原byte读回/纯文本检查不是Rust或Python执行验收。应用前ROOT仍核工程实际路径/树，新事件实际结果和后像都待正常运行。
