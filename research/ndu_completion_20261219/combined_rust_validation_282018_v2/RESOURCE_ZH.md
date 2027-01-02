# Combined CI 资源与生命周期：V3 启动修复

状态：V2 run 53312068853 因 systemd-run 拒绝 MemoryOOMGroup=no 而失败，owner/TEST/FIX/FMT 均未进入；完整原件保留。V3 将该属性换为 systemd v255 支持的 OOMPolicy=continue，原 memory.oom.group==0 的实际读取断言仍执行。此修复写入时 V3 尚未派发，原 run 不重派或改判。

## 固定目标

测试源码保持327f19471198b397e19b570641631da5f84334bd、tree920e857d961965f8370e0632006b6edd30bd968f。
保留 TEST_APP_SERVER→TEST_CORE→TEST_CLI→TEST_PROTOCOL→TEST_EXEC_SERVER→TEST_FULL→FIX→FMT；原命令、锁、默认features、profile、filters/retries、真实fixture和五个binary、格式base及全部源码guard不变。
FIX/FMT后像与此前TEST字节分别记录，不自动继承TEST。此包不含MCP continuation或再次MCP TEST请求。

## 虚拟地址与物理记账

| 项目 | 合同 | 实际核验 |
| --- | --- | --- |
| Owner及普通子命令RLIMIT_AS | soft=hard=4,398,046,511,104 B（4TiB） | owner保存getrlimit；原child_setup逐命令设置 |
| Scope记账内存 | memory.max=8,589,934,592 B（8GiB） | owner逐次实读 |
| Scope swap | memory.swap.max=0 | 同上 |
| OOM group | memory.oom.group=0 | 同上，不假设owner一定存活 |
| Scope外监督者 | soft AS256MiB，hard AS4TiB | 外层设置，子命令可提高到声明虚拟额度 |

memory.max是cgroup v2记账限制机制，内核可能短暂超过；不是任意时刻RSS的精确等式。虚拟no-access reservation不等于同量物理RAM。
默认V8 sandbox最终映射1376GiB，对齐时临时请求<1380GiB，另有Smi保护区/普通映射。4TiB给该路径留空间，不证明任意数量sandbox并发必能装入。不改sandbox开关。
Owner和继承子孙共享scope；本合同不证明有管理权限的恶意进程不能逃逸。被测正常代码须遵守此信任前件。

## 唯一scope和前置拒绝

名字为ndu-combined-rust-final327-v3-<run>-1.scope，只接attempt1；先核unit和cgroup均不存在。正常StartTransientUnit使用fail语义。
外层核完整config/wrapper/owner/helpers。要求原用户非root、无NDU_MEMORY_*或SUDO_*预置；保存原UID/GID/补充组及完整exported环境的键集合和SHA（仅排除shell "_"），不保存环境值。
sudo仅用于正常scope建立。setpriv恢复相同real/effective/saved UID/GID和补充组；env恢复正常身份/PATH和原INVOCATION_ID状态。owner再次实读实际身份、原环境摘要、精确/proc/self/cgroup membership、目录ancestry及实际内存限额。
任一不符，在任何git/build/TEST验证命令前拒绝。此前仍会源码读取、Python定义加载、scope创建尝试和证据目录写入；“0验证命令”不表示“0 OS调用”。
OWNER_ENTRY成功后，先独占写MEMORY_BOUNDARY_ENTRY.json，包含PID/PPID、membership、memory.events及所有原读取；随后才创建Cargo target和执行验证命令。ENTRY写失败不继续。

## 时间和资源

原工作时钟从workflow第一正常步骤开始，19800秒，不重新起算。原各phase timeout、子命令CPU、nice15、PDEATHSIG、双管道和组清理不改。
scope命令至同一work_end+60秒原留存窗口，RuntimeMaxSec不超过该剩余窗口。新增管理清理只用原5秒，并裁至work_end+60+5；不增加科学工作。
原Controller自身drain/reap仍有其原cleanup窗口；不将它们改称一个新精确总CPU界。GitHub360分钟为最外层有限owner。
原16GiB磁盘地板、192工作命令、192MiB流、16MiB final reserve不改。
证据合计仍512MiB：worker511MiB+scope外1MiB。外层streams768KiB、final reserve128KiB。
外层管理响应每流返回后留存上限16KiB，超过保prefix和完整pin并失败；capture_output不是分配前16KiB硬帽，受外层256MiB AS及共同清理时间限制。实际被测命令仍是原逐块有限sink。
单个proc/cgroup观察成功上限65536B；最多再读1B发现超帽。失败留真实prefix hex/长度/SHA、首错和close次错。worker RESULT保存完整观察；外层只复制最后一项及count，同时绑定完整RESULT pin。

## 完成与失败

仅标准owner exit0、完整成功RESULT、双EOF/原进程组缺席、最后内存验证、scope释放同时成立才为OWNER_AND_SCOPE_COMPLETED。缺RESULT或未知终态不是零启动，也不重发。
外层结束时独立尝试：读取现存scope计数；必要时kill全部；stop+有限show确认cgroup不存在及unit inactive/failed/not-found。读取失败不跳过后两段；原first优先，后续为secondary。
Scope尚有PID时即使owner返回也失败。unit自动回收导致末尾计数不可读，明确present=false；不复原退出后计数。成功owner的最后实读仍在RESULT。owner来不及最终写入时只保真正已落盘ENTRY及外层原件。
Scope未确认释放则失败；原RuntimeMaxSec/停止动作和GitHub仍是后续正常owner，不能声称未知物理停止已经完成。
源码after-pin独立尝试；外层stdout失败另写MEMORY_SCOPE_EXIT_FAILURE，若再失败尽力stderr，不能升为PASS。继承原file-fsync，不新增目录fsync承诺。

## 历史边界

Combined原四项V8 reserve失败保留。MCP原30/30 TEST通过、missing-JUnit controller失败及FIX/FMT未进入也保留。
新JUnit路径仅用于后继，不倒填旧XML。本次没有实际cgroup/CI接受结论；root须最终审阅并独立绑定唯一source parent/marker。

## V3 修复依据

systemd v255 src/shared/bus-unit-util.c 的 scope property parser 显式支持 OOMPolicy，src/core/dbus-scope.c 的 transient setter 接受它。scope 手册说明 continue 保持该 unit 运行并记录单进程 OOM。此处不依赖未校验的默认策略：owner 在任何验证命令前实读 memory.max=8589934592、memory.swap.max=0、memory.oom.group=0；不满足即保留失败。运行身份、各阶段命令、工具版本、8GiB cgroup 与 4TiB 虚拟地址上限均未修改。

该配置用于新的唯一 operation/marker/scope/Cargo target；schema.v2 和既有 source_directory/workflow_path 是协议及文件路径，不表示复用原运行。V2 完整九成员 artifact 已存 Library，未将它替换为 V3 结果。
