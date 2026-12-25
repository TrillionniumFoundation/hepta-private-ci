# Worker-host v3：权限诊断边界与真实 lib 内存测试

## 原件与唯一副本
保留所有 v1/v2 冻结源码、两次失败和已成功2268缓存原件。
v2 H 1a2ac34f445-d253-24746 完整退出1，admission因 /proc/2433/cwd PermissionError 停止；
原码已经按UID1000筛选。copy/Cargo/borrow/runtime/profile均未运行，不把这次失败说成编译失败。
原 RESULT 2387061B/5c84ff5f4c263c86adeefa94fade375a83a1edf0143d6577ef50162a59268d48 与120B manifest首末核；
闭合H投影由Root实际回执填入固定authority，和published ROOT_REVIEW相接，不由文件SHA推断H。
v1 compile receipt的历史 process_group_absent=false 始终保留。
新根 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v3；source、checkout、target、cache、transport、output均独立，不覆盖或删除旧根。

## 进程观察的实际含义
保持同一bounded /proc scanner，copy前与首条Cargo前各一次，最多10秒且计入总540秒。
两精确旧unit的cgroup组件一旦出现立即拒绝；枚举/每PID cgroup的权限、格式、容量和身份未决继续拒绝。
同UID cwd只有PermissionError可转诊断unknown；保存PID/errno/null返回字节、一次尝试零返回及cwd_coverage_complete=false。
64个unknown记录帽、4096 PID/8192目录项、16384B cgroup、8192B cwd帽保持明确；不提权、不读env/cmdline、不kill。
可读cwd若指向任一保留根仍拒绝；正常消失单列。每个PID前后目录身份核对仍执行。
两次采样不原子，也不证明无持FD写者；cwd在别处从来不能证明旧根无人写。
安全复制依据另列：Root不并发更改旧根，逐文件实际完整SHA/稳定身份、旧树与缓存首末核对及独立新文件副本。
如这些固定内容门不成立则拒绝；本修订不把unknown当不存在，不修改原owner的组清理门。

## 树与离线依赖
同一实际built v5的10453件源树首末完整核，原两wrapper差分/一个新模块及五profile overlay照旧。
另只加入已独审的model_worker.rs与model_worker_tests.rs完整候选/两literal patch；
复制时先核各原父pin、候选pin及exact_patch逐字相等。新树10454件/110242354B。
Cargo.toml/lock/default features、编译器、原owned_command及2268缓存计划不变；零GET/安装。
从原v1 closed cache单独复制343508292B，384MiB输入帽；原剩余额度修复不变。
新旧缓存、工具、两树、authority、source和实际选中的四artifact均首末完整核。

## 四根磁盘与时间
每次meter包括original execution_assets_v1、retained_failed_v1、retained_failed_v2、new_v3。
旧assets 2GiB、新根6GiB、全部四根8GiB；复制前520MiB预留及开始8GiB可用空间不变。
两个保留根各自固定strict元数据序列；不删除旧失败来获得余量。计量按路径大小，非原子OS磁盘配额。
540秒工作/580秒最终stdout后/600秒H、4GiB内存/CPU200不变。
两条Cargo合用一个450秒窗口；borrow四条各10秒、原四路径30秒、新三lib测试30秒均取同绝对剩余时间。
额外lib构建可能在原预算内失败；此合同不承诺足够，不延时、不中途重试、不删默认feature。

## 八命令与十七项
1. 原codex-hepta-ndu --lib的六个explicit_profile_实际测试。
2. 同一Cargo --no-run同时选worker-host --test generation_execution与--lib。
   必须分别核integration test和lib-test manifest/src_path/kind/profile.test，以及两原非test rlib。
   lib-test须唯一非空可执行路径、完整pin且位于新target；不得使用integration binary代替。
3–6. 四条原rustc借用检查，仍消费同一次实际rlib，并核指定诊断及第6行。
7. 原integration binary的四条observed_path_tests。
8. 真实worker lib-test binary过滤model_worker::tests::ordinary_，实际名称必须恰三固定名称，无多项/少项/零项。
三个lib测试共有六个内部边界迭代；passed_cases按17个测试/编译案例计，不把内部迭代再计三项。
任何command原receipt非闭合或日志不完整均拒绝；真实stdout/stderr保留，owner ECHILD/无group门不改。
未返回完整memory测试结果时test_result_observed=false/status=incomplete；不把未知已通过数补造。
这只验证实际worker生命周期/借用和driver报告内存合计，不证明physical MAC、decoder完成、神经后端或完整policy law。

## 来源与收尾
45 payload加SOURCE_FREEZE共46件；bootstrap仍4MiB/64调用，每件≤1MiB，原外部17 pin再加v2 freeze/result/manifest。
原Python读8GiB/200000次、写1GiB；累计metadata8MiB、output256件/1GiB不增。
两Cargo各双流16MiB，其他六命令各双流1MiB；新lib artifact完整哈希费用入原读帽。
JSON snapshot finish逐字保留实测五例修复；原主错和cleanup分开，actual H/17项仍待Root。
新的六例权限fixture是独立真实文件回归，不冒充本build的完整实际/proc检查。
作者仅源码/不可变blobs全文回读；0AST/import/Cargo/H/Native/模型/host/ref。
