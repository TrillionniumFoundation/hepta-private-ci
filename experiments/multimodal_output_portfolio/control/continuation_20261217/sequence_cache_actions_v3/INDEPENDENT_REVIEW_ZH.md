# Cache 双 crate 工程门 V3：独立静态审阅

结论：PASS_STATIC_WITH_ACTUAL_EXECUTION_REQUIRED；本范围未见静态阻断。
本轮只有原文阅读、JSON解析、整数计数、SHA和双向文本重放；没有候选AST/import、build/test/fix/fmt、H或ref操作。

## 1. 精确绑定与阅读范围

| 对象 | Git blob | 本轮实际范围 |
|---|---|---|
| helper | 3bd0360699a07c6ea5667884767f73c92bc145bc | 全397行，28969B |
| workflow | 99f18358385a9116d0dc3b153de63776ff946b98 | 全114行，4672B |
| RUN | fce02f064d67d083cd3488a2fe72d0ff9c56935e | 全247行JSON及34条映射 |
| protocol | 54827b911d0eaa9b90ae9578581f58ec38449625 | 全75行 |
| exact delta | 82df1afd80c877bac984fca9320972a87f4e291b | 全263行及独立双向重放 |

旧helper039cdbde1174cbe6b87f0d8a8ab0936a8042dfd9、旧workflow934d84f25b273080d1e73588a737073c14b99517已实际取原字作对照。
另实际读取旧RUN blob52f2366c03c26bf3d6e786a0616b68493ef78d42；其固定source仍为f6c34307bdd884b577783bac6e5617779eaaaae9。
本次未重审全部产品Rust，也未重新下载/重算旧失败run的ZIP；协议中的旧失败事实沿既有原件审阅，未冒领本轮复验。

## 2. 独立原字与闭包核对

24条helper替换、8条workflow替换按各occurrences精确正向重放，所得全文等于候选；逆向亦逐字恢复两旧原件。
binary_identity/absent/cleanup/git/text五函数与已独审private V2 helper4465495754912bb02e97d955691465f0600c58b6逐字相同。
identity_file/run/retain_junit_original/retain_junit四函数与旧cache helper原字相同；比较是源码文本，不是调用这些函数。
34针唯一、合778174B；旧30条path/bytes/SHA/Git tuple全部保留，新增4条与此前实际读过的CLI Cargo/build、cargo-bin/build-identity同原blob。
RUN的helper/workflow两条size及SHA与本轮完整原字独立吻合；六个产品Rust针和旧六测试均保留，新增第七项正是原native失败fixture。
固定source/tree/base为f6c34307bdd884b577783bac6e5617779eaaaae9 / d0f02b1772c101b8aea870df5e1fe3b1b362dfce / c3955df63675bcfdb759974d914d585e21980731。
实际checkout/真实祖先距离5/工程event身份与ls-tree仍须由新门核，不把静态RUN表当已执行核验。

## 3. 环境与真实CLI

新/tmp/ht-*由正常mkdtemp创建，校本UID、私有权限、非symlink及路径≤24B；TMPDIR/TMP/TEMP同指。
不复用冲突共享目录，不删除未知目录；内容留在job生命周期，未列入artifact。短路径是环境修订，不是测试删减。
拒绝继承CARGO_BIN_EXE_codex、release identity、Bazel runfiles及原执行覆盖项；新target/cargo_home与固定source分开。
先cargo build --locked -p codex-cli --bin codex，成功后完整读取实际regular executable并核size/stat/SHA/Git，再真实运行该path --version。
仅以上成功后设置CARGO_BIN_EXE_codex；before_build与before_test都要求原source干净。
最终再次全字hash相同才允许通过。ordinary unbound内嵌身份未伪称发布签名；work/target ELF本体明确不归档。

## 4. 完整工程流程与失败范围

build→同两crate的完整just test→限定just fix→just fmt --base原c395；没有新增filter、改变原nextest retry或排除native失败fixture。
测试前拒绝旧JUnit；完整原JUnit保留并按唯一leaf核七项PASS，保name/classname原属性。just test本身必须exit0，不能仅靠七项通过放行。
after_test要求源码/所有pins未变；fix/fmt可改范围仅六个指定Rust且DENY_ALL/grants_any/cfg原行不变，untracked或其它owner变化均失败保patch。
postprocessed_content_tested仍false，后处理结果另待review，不能把格式化后内容冒充原测试source。
命令stdout/stderr直接存原文件，不裁剪成尾部摘要；异常尽力保原JUnit、partial/preparing、实际RC/phase和source快照。
源准入或owned group清理未确认时禁止后续命令；两秒TERM/KILL只针对本轮新session进程组。
最终发布/平台强杀/磁盘失败可能没有完整receipt，always上传不作无条件保证；旧queued/failed任务未被本源码取消或覆盖。

## 5. 有限预算与非主张

ROOT已授权的新合同为90分钟job、79分钟step；共享command窗口4500秒。
build/test分别最多1800秒，fix600/fmt120/short30；每次又受共享剩余减5秒约束，非四个可无限相加窗口。
90秒final capture与2秒cleanup保留；Python哈希/发布不冒称完整受4500秒硬限制，平台终态仍需观察。
单构建/测试线程变量不是硬CPU/RSS配额，原代码亦明确physical_memory_or_aggregate_cpu_limit_claimed=false；8GiB仅当前磁盘观察。
self与已reaped子CPU、各自RSS分别记录，峰值不相加；未回收后代和setup/upload不能由此被冒领完整计量。
这项修复有明确环境/时间失败依据，但本peer不预测新门必过，不代替两crate实际终态、完整原件与ROOT唯一触发。
