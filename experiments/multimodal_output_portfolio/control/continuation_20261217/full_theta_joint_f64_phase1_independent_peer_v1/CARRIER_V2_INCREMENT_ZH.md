# Fresh F64 Phase I direct-H carrier v2：独立静态增量审阅

## 结论

对下列两份实际正常 Git 全文以及上一版 bootstrap 的逐字段、逐行对照，未发现阻断本次新载体准备的静态问题。该结论只涉及 carrier v2；原科学源码、INPUT、数学菜单与工作/出版预算继续由先前完整 peer 覆盖。本次没有 H 调用、shell、Python 执行、模型、LP、工程测试或 Git ref 更新。

- 新 bootstrap：2bdd1f296b34ee6d750c6a05a2c3d8caa8a7e60e，4162 B，SHA256 5e411e1164a2fce913eb0f04eaa5557add7a83784fc0843a0692844b68639645。
- 新 amendment：a24f4433e231dd239ec0daad5d1954332e445f7e，2031 B，SHA256 a5795cce325be55a49476b56cffb61c58cf742c5a8641f97bc641ba27bad6519。
- 旧 bootstrap 425dc505c6067afc4feb8feb441bfd3ea85aa5b3 与 amendment 5047bf7dc9cd062342a4dd4a1d93d258393b2e95 保留。
- 原完整科学 peer DEL：c6ed887c611814e278d19c441c243bb923f124a2。

## 实际历史与本审阅边界

ROOT 报告首载体 job 1a29872bd8a-d253-357f 已有正常确定 exit1，错误在同时设置 MemorySwapMax 与 RuntimeMaxSec 的 systemctl 返回值检查；科学入口尚未发生，tmp、ROOT_BOOTSTRAP 与 actual_one 均未创建。随后独立载体诊断 job 1a298738196-d253-3586 的原错误为 Cannot set property RuntimeMaxUSec, or unknown property.，该次观察的 swap 前后均为 max。本 peer 引用 ROOT 的运行记录，不冒充我独立观察或重新认证原终态；已知入口失败与历史其他 UNKNOWN 分别保留。

新源码第11–12行要求完整固定496 B旧 exit.json SHA256及 job/exit1/output_complete/output_durable/未取消/未超时，再以第13行要求三个目标均不存在。它不重放原 job，不改变原终态；新执行身份仍由 ROOT 正式请求提供。

## 精确变更与资源语义

1. 第20行仅对 /proc/self/cgroup 确认的当前 hepta-runtime-job-*.service 调用一次 systemctl --user set-property --runtime MemorySwapMax=0，删除不受支持的 RuntimeMaxSec 参数。没有创建第二个科学 systemd 服务，没有修改旧 unit。
2. 第21–24行保留有限返回文本检查，并在非零返回时输出 carrier_setup_failure 的原 returncode/stdout/stderr 后 exit1；不伪造科学失败报告。解码或其它准入错误仍保持失败退出。
3. 第26–28行在 exec 前重新读实际 cgroup memory.max=1073741824、memory.swap.max=0、cpu.max=100000 100000，核 CPU5 单核 affinity 与 nice15。仅 setter 返回0不足以通过。
4. H supervisor timeout 由270收紧为255；amendment 与 bootstrap record 显式说明 systemd RuntimeMaxSec 没有设置。它是外层 H 请求必须落实的参数，源码不声称能自行证明 H 的终止行为。必须以 ROOT 对新正式 H request 的 timeout_seconds=255 准入及后续正常终态为运行证据。
5. source work180 CPU/240wall、publication189CPU/250wall、RLIMIT_CPU189/190 全不变。bootstrap 与 LP 子进程仍在同一H cgroup，并纳入原科学 whole-group CPU账。外层255包含bootstrap时间，因此未承诺科学入口总能获得完整250秒出版时间；这只是更紧的整体上限，不是扩大科学预算。
6. 第29–37行 tmp排他创建、后端环境清理、单线程环境、解释器路径、cwd与最终 execv argv 与旧版一致；没有覆盖 HOME、home 或 CODEX_HOME。ROOT_BOOTSTRAP 仅在实际资源准入通过后排他写入。
7. 全部 source pins 继续逐个固定字节核对；科学 coordinator d6e2e208ac4546c4e54ae36804c974d55c843891、INPUT00248b393cd6de4e708762f16011c72934ed8c88与PROCESS bce5b578a62048b0930114550556750ff26cdaaa不变。48VJP、2304矩阵、一次LP、三个端点、原96κ、θ0半径与四保护块没有载体变更。

## 静态核对

两新件都由正常 immutable Git fetch 得到全文，并独立计算UTF-8字节数、SHA256和Git blob。另有13个纯文本/JSON metadata检查：旧pin、新bootstrap三针、原科学三身份、一次bootstrap子进程与一次exec、原argv相等、source/INPUT准入相等、全source循环相等、唯一setter准确参数、删除RuntimeMaxSec参数、255/swap0、六原内部预算数值、没有HOME覆盖、解释器路径相等。它们不属于科学测试。

新载体必须仍经 ROOT 实际新请求执行并读取原终态；本审阅没有声明已运行、已设置远端swap、已通过科学门、已有θF，亦未删除首载体失败。
