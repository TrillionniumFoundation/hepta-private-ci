# 新 state profile 独立控制器：执行前冻结协议
## 1. 当前状态
本交付是 SOURCE_ONLY：只 AST、源字节核对及归档；0 profile capture、0物化、0 metadata、0编译、0 Native。
原 v4 core 已通过的构造器/109 continuation words 互操作事实，和 v4 state 因6GiB停止的事实都保留；本交付不改其任何字节。
root 独占 Git 与实际 AUTH。REQUESTS 四项均 authorized=false，源码完成本身不会启动阶段。

## 2. 两个根与源身份
可写新根固定为 /home/qian-qi/.cache/ndu-native-state-reduced-profile-282018167c22-v2/execution_v1。
控制器源码在独立 ndu-native-state-reduced-profile-controller-282018167c22-v2；profile 规则绑定父 revision_03 manifest 54582f3640f2fbe63105b975a7964a11d0854c3171bff6e1d25820cbab407ca8。
旧实际 metadata/锁/core 结果来自 v6 execution_v1 和其 build_readback_v4，仅读、按完整固定 H/result pin 逐项核对。
prerequisites.py 显式区分 META、OLD_CORE、ROOT，避免把新根的空目录冒充旧真实执行。
新根 SOURCE-only交付期间不创建。运行时只有 prepare_owned 可排他创建它；其余阶段必须消费其真实 H0 和 RESULT。
Native checkout 固定 ca4bf923d0be4ce3679f4a067134b1d0a81513c3。原 Native 源、harness Rust 源、feature 和原 Rust tests 不修改。

## 3. 已保存事实的精确复用
PREREQUISITES.json 保存三个原 metadata public receipt、原 core6 public receipt、两套 admitted manifests/locks/LOCK_ADMISSION 身份。
这些 receipt 必须与实际 AUTH 提供值完全相同，旧 RESULT 及全部命令流继续按原 SHA 核对。
旧 core6 是新 state 运行的已完成前提，不能给新 profile 继承编译成功或六案例成功。
原失败的 exit1、SAMPLED_STORAGE_STOP 和最后完成样本另列；它不是一项成功准入，也不被回填 native_after/locks_after。
历史样本不是当前全树测量；本控制器不遍历旧失败 target。

## 4. prepare_owned：只读来源、复制新根
复用已发表 v6 owned_copy、Guard、isolate 和来源核验模块，逐字校验其完整 manifest 后才导入。
原47份 harness 原件和固定2511份 cache输入按原合同复制；不复制 registry/src、Git checkouts、旧 core/state targets。
原 cache输入为411184266 bytes，manifest来自已固定v2副本；输入不足/变化直接失败，不改源、不下载。
原 manifest 的字节不改。两份新副本的 seed Cargo.lock 在新根内用旧 metadata 已准入锁原字节原子替换；只替换本次刚创建的副本。
LOCK_ADMISSION.json 原字节一起复制，记录替换前seed身份、源/目的读回和目录fsync；不在旧根改任何锁。
先在新harness上捕获 profile_before，再复制cache，之后核 profile_after、Native、锁、源和最后资源样本。
实际 profile capture 是有界只读检查，物化阶段无 Cargo/Git子进程、模型或Native调用。
失败保留新增部分目录、复制ledger、实际失败及已捕获私有来源；不删除，也不改key继续。

## 5. profile实际来源
复制的 profile_sources.py 与父revision_03逐字相同；原v1保留。
固定 DEBUG=0、DEV_INCREMENTAL=false、CARGO_INCREMENTAL=0；RUSTFLAGS和CARGO_ENCODED_RUSTFLAGS沿用已发表v6 helper的显式空值。
所有原继承的 profile/相关compiler flags值先进入私有snapshot，明确覆盖来源；公共投影不含未知继承值。
仅精确认可 cwd/.cargo/config.toml 的原634 B/SHA b8ae1cea…、且实际有效两个flags均为原固定空值的已知较低优先来源；配置原字节保留。
CARGO_BUILD_RUSTFLAGS、CARGO_TARGET_*_RUSTFLAGS等未冻结环境、其它[target] rustflags、所有[build] rustflags、相关[env]注入、非空profile或include仍拒绝。
capture 不是完整 Cargo解释器；include 仍不可准入，未知来源不是零影响。
私有snapshot以0600排他创建、fsync，然后写公共projection；只有 admitted=true 才可能继续。
实际Cargo必须使用同一snapshot给出的effective_overrides；紧邻物理启动核parent相关环境未变。
构建后再次捕获全部来源并逐项比较；新seal验证私有snapshot与RESULT所绑定的bytes/SHA。
没有声称读取旧环境，也没有声称观察到实际codegen-units；关闭incremental的伴随默认变化保留该边界。

## 6. build_state_id：同接口的新profile
真实前提是新 prepare H0/complete/durable/confirmed/双EOF、其RESULT成功、source/lock/profile读回成立。
仍 cargo build --locked --offline --manifest-path <新根的同字节state Cargo.toml> --bin hepta-native-state-id-readback-reference -j2。
不裁剪features；Agentd普通依赖未变。必须得到新的实际二进制，禁止复用旧失败target或旧core binary作为state成功。
Cargo前后保留原Git HEAD/clean检查、Native快照、两套锁；成功前还核全部controller/profile/借用模块manifest。
compiled pending receipt额外绑定profile manifest、before/after私有snapshot SHA与来源不变门；pending不是外层H完成证明。

## 7. seal与readback
seal只有root已独立读真实build H0及双EOF后才准入；SEAL_AUTH绑定新唯一key、实际可执行参数、RESULT pin和build H。
seal保留原30s/256MiB/CPU100外层预算，新增25s内部截止；记录实际sealing_usage，最后scan与stdout以后均核deadline。
readback AUTH还须包含本次真实seal H0及compile receipt同一pin，不能用原core seal替代。
仍固定原6个state输入。每case10s、每流128KiB，首错后后续not_run，全部原输出、命令及资源记录保留。
源码与原状态验证器均未替换；此轮成功才可声明新profile下state/action ID和真实Host初始构造器互操作。
full graph、Native F64误差、全局选择器、真实backend和一般recursive NDU仍为false，不因互操作成功改变。

## 8. 预算与终态
prepare H90/程序80/512MiB/CPU100；build H900/程序890/Cargo885/4GiB/CPU200；readback H120/程序90/512MiB/CPU100。
借用原88000文件/50000目录、6GiB采样停止/8GiB最终准入边界；Guard是采样，不是假称硬磁盘quota。
这只约束新ROOT。原失败根及其它历史根继续另外占磁盘，不能把累计占用说成没有增加。
固定deadline从控制器加载起计，包括前提源读取与收尾。每物理命令最终deadline、阶段最终scan返回后、RESULT fsync/stdout后都核验。
若最后stdout已写success但后置deadline失败，真实H必须非零；旧JSON不成为终态通过，后继都还要求实际H0。
OWNER锁覆盖phase收尾与RESULT写入；唯一新phase目录、唯一新key，失败/UNKNOWN不重放。
全程0旧Rust tests；prepare无metadata；没有自动链式触发H或Git。每一阶段都只运行其独立AUTH已经允许的固定请求。

## 9. 实际尚未闭合
本源未经capture、物化、构建或Native执行。新profile是否能在本次存储/时间/内存预算内完成未知。
未冻结祖先Cargo配置可能令prepare拒绝；那是需保留的来源缺口，不能静默删配置或降审查。
profile源和控制器都须根审阅、分组发布、完整远端回读后，才可由root对固定请求发一次授权。
