# 微批失败观察 whole worker-host 门：独立静态审阅

结论：固定包 dfd282f71c8e928879a05027a9ff90f1935a5e6b 在下列范围未见静态阻断，可由 ROOT 审核后发布独立正常 push 事件；尚无本门执行结果。
source c911cf56783ae461e2ec4093f47adedd97829958，tree 586e42cf07337bc51c2e6673ab13a70e61a28ea2，format-base 9d0250c8af9915117496c477f81f51f38988fd38。

## 固定稿与实际来源

完整读取 helper ce0116972c905e5f5dafeee7211509b30abd253d（408 行）、workflow6d60314357babbdc6102c17bc0433b272a0b6ab8（114）、protocol0df2cfa14014a374eca8fb88ef9a4152b1471ed0（55）。
RUN08e9abb9a1e9695fb3d1ccc6ad256b3e46e949bd 的全部非针字段与328精确tuple均核；资源66f36261b80a94e0fb08909fa0684472d1883727、来源3b5c4d772578213cd8a67098da06799a06921312全读。
18 helper＋9 workflow＋24 RUN 文本替换 ea646addc679bc03b5155ecf4217e0246bdf1065 正反原字恢复旧beba26/307761/3dcaa，15辅助函数独立原字相等。
正常 compare 原件 b8916d4bfe68e6ec323ccb33cd1c6ebf9efaba3c 完整13路径、ahead1/behind0、实际直接父与tree吻合。
旧8bb7至新source的正常compare bf75613b94093e82be65be112dfc285ea8a295f5 完整274路径，小于API300上限，产品codex-rs恰三份微批文件。
独立 fresh fetch_file 于c911重新取得主源8732ee3、观察a029928、测试112443，全部bytes/SHA/Git与已审产品后像及RUN同。
328针=325旧tuple原字继承＋两更新＋一新增，总5,106,012B；旧325沿此前独审及本次完整compare继承，不冒称本次重新全文读取325份产品源码。
作者1206个Git tree重哈希另有原件；本peer核正常compare/针表/实际新源，没有冒领重复执行该完整tree重构。

## Whole测试与真实CLI

唯一whole命令 just test --locked -p codex-hepta-infer-worker-host --success-output immediate；没有名称filter、新features、retry或ignored策略变更。
13必要叶=旧physical integration1＋旧microbatch9＋新增3。全部定义位置由当前fresh实际源核同；Unix故障叶在Ubuntu/Linux域内。
保守依赖针仍含其它三crate与完整worker-host43文件；这不表示本门测试其它三个crate，whole总数保持null。
实际 native_app_server_tests fdfed42f1a5f418e4a0a9dd8e6e4ce754b820715 的514–616行重读：明确优先HEPTA_COGNITIVE_TEST_CODEX_EXE，另路cargo_bin(codex)，真实physical fixture需要source-built CLI。
所以保留同source/target cargo build --locked -p codex-cli --bin codex、全字binary hash、实际--version、两个受控环境变量及最终重核，不能删build或替换测试harness。
另实际final_use_process8170b9ef6ad04c8107c483ea45a686a7f6447287调用test_final_use_issuer；既有Cargo明确登记该bin，仍由whole crate构建图覆盖。
JUnit按原完整classname及末段函数名唯一匹配，所有XML testcase不得failure/error/skipped；XML外nextest skip仍须按真实日志报告，未假定零skip。

## 顺序、范围和资源

原顺序CLI→whole test→just fix该crate→fmt直接父不变；before/after test source必须干净且pins相同。测试后patch不自动视为已测。
只允许worker-host src/tests中的tracked .rs后处理；Cargo/lock/其它crate/untracked拒绝。三changed Rust全部物化且全针；本diff archivedRust=0，非Rust formatter owner不得遗漏。
format-base只覆盖本次微批应用及该crate实际fix改动，不声称补完旧其它产品的全部格式历史。
原90min job／79min step／4500s共享命令窗、build1800/test1800/fix600/fmt120/short30、cleanup2/finalcapture90逐值保持。
原短独占/tmp、单构建/测试线程、真实工具版本、single push attempt1及独立concurrency/output路径保持，未改或重派旧四crate事件。
group_absent未确认后禁止新命令；失败日志、JUnit、源码快照与最终patch照旧保留。8GiB free disk只是观测，不是配额；不声明aggregate CPU/物理memory上限或冷编译必完成。
384路径上限保持，328针余56观察槽；8MiB单件／64MiB snapshot／成功JUnit8MiB均保持。失败finally XML保留不是这个验收上限的硬截断。
source＋六份未变snapshot仅正文35,742,084B，另有JSON/log/patch等；aggregate artifact cap仍null，旧16MiB解压器不能冒用，新实际归档须另核成员与体积。
postprocessed_content_tested=false、production_authority=false、wholecase及actual execution=null均保持。

## 独立核对和后续

117项纯文本/JSON/身份核4ca0c59147ae32f2ed59eaeedd02baed22afc1b5，包括三路正逆、15函数、全部针增量、正常compare、新源、13实际叶及CLI入口。
旧两次reader草稿错误和旧687/685/2及额外7skip历史未被覆盖；准备包不替代新的CI原件接收或失败解释。
微批观察仍只是进程内未验证返回/未确认metric，DENY_ALL；工程门成功也不赋予 durable cost、真实producer或新执行权限。
本peer没有AST、候选import、Rust编译/测试、H调用、模型/科学执行或ref修改。实际发布与执行仍只由ROOT处理。
