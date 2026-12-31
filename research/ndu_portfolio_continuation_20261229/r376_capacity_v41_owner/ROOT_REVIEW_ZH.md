# Root 审阅：V4.1 fixture 准入与正常 helper 构建

## 原失败原件

原 TEST2 为 desktop/1a2cb1ea166-13a23-2761，H1、child100，正常 just test -p codex-core 的完成失败。原 RESULT10198 bytes / e8c15f2ef8bcf98073055c181ea6100d8a3af6356807c1d17d3721fb8a250044，前后13件候选源码与13件正常合同一致。原档365445 bytes、44成员，已由负责agent完整收回并核验；root读取全 RESULT、实际保存检查以及全摘要，未冒充自己重新运行该测试。

原摘要3831 tests run =3642 passed+174 failed+15 timed out，另9 skipped。新增14项为12 PASS、2失败；原件无JUNIT.xml。缺 helper 的 ENOENT、两个已定位fixture问题和剩余失败必须分别保留。

## Root 实际审阅

36件完整owner包818215 bytes /13205a0f51b464e835e85b945c0ff0927837216d5dd12ec772e2af42c4ae2883。Root对全包及每件UTF-8长度/哈希进行核对，并全文读取PREPARE365行、BUILD259行、NORMAL217行、请求binder、资源合同、lineage、README和两个正常/构建差分。另全文读取cargo_bin.rs及两个helper package清单，读取test_codex中完整相关host选择代码块。

cargo_bin会在未声明runfiles的Cargo环境中查找当前测试exe的deps父目录旁的目标；test_codex在启用CodeModeHost时采用可找到的host路径。固定两个package的正常cargo build可产生所需target/debug/codex和codex-code-mode-host；codex-cli package同时声明其他bin，不能把该命令说成只编译两个单独目标。

Root核对exact H_REQUEST：argv中的PREPARE源码、CONFIG.owner_source、stdin配置字节、配置SHA256完全相等；真实失败父为child100。三件fixture的新内容身份与已发表V4.1 freeze相等，完整源集合14件且另外11件继承，正常合同13件。

## 已接受的执行范围

准入可执行已封存唯一H请求 ndu-capacity-b336-fixture-admission-282018-v41。它对固定b336 HEAD/tree、现有完整源码准入、V3部署、真实失败TEST2、精确dirty set和14件前像先核对，再只替换三件fixture。新部署、全部后像、原日志和修改前像都会保存。原target目录身份保留，不改变Git ref/index。

准入真实成功且完整产物收取后，允许以其实际RESULT全字节绑定BUILD。固定命令为 cargo build -p codex-cli -p codex-code-mode-host，同checkout、target、lock、features。BUILD核对源码/合同前后相同、两个所需可执行文件实际存在及其身份，保留完整日志，未加入测试筛选或直接cargo test。

资源仍为准入H1800/CPU200/4GiB，BUILD H7200/CPU200/12GiB。BUILD的两个执行文件每次哈希上限各4GiB、前后最多16GiB逻辑读取，不复制到小型日志归档。正常输出cap保留，硬中断不得虚构complete。

## 后继NORMAL的审查要求

NORMAL已有固定前驱路径/成功要求、固定部署及14件source freeze绑定。Root另发现其记录sources_after后缺少针对test_core/test_all的显式前后相等断言；BUILD已经具有该断言。已要求最小修订并更新源码pin，在实际核心测试前再审。FIX/FMT允许预期源码格式修改，不适用这个测试期不变断言。

binder的frozen.plan应明确传RESOURCE_CONTRACT.json（含base_commit），不能误传不含该字段的REQUEST_PLAN.json。后者只是一份不可派发的pending-parent说明。

后继顺序依然是BUILD成功→just test -p codex-core成功→just test成功→just fix -p codex-core成功→just fmt。FIX/FMT之后不再测试。本次只接受前述可复核请求，不将未来的构建或测试提前标成通过。

## 留存与状态

OWNER_PACKET.original.json是准入前冻结的原36件包。其内SOURCE_ONLY及零后继执行字段描述封包时点；后续实际准入/构建/测试会以独立原件记录。

原H控制记录含启动身份，已由agent在授权desktop私有路径0600保存并全文读回，不混入普通源码包。当前本地执行器恢复故障不绕过；新增Library传输未声称完成。Git源文件与不可变原件按正常非强推和完整回读发布。
