# Exact-only F32 音频实现：正常执行入口与资源边界

状态：仅静态准备；未安装依赖、未导入模型、未运行候选、未触发 CI/H 或修改 ref。当前建议载体为独立一次 GitHub Actions；它与先前 desktop 的后端身份分开记。任何实际 cgroup、安装或 baseline 复现字段在正常执行前均为 null。

## 1. 最小可执行路线

在私有仓库的新普通 push workflow 使用 ubuntu-24.04 VM、contents:read、run_attempt=1。engineering checkout 绑定本次事件；data checkout 固定 fe66932432d7967e2e50e3b19487f3f2a215a502 的59/44原XZ及既存银行。共享残差原件已经由 ROOT 发布至830343dc02053f4ee25187e9c90a2169cab48595；只绑定同一次实际候选，不再搜索。

用已固定的 setup-python action 选择 CPython3.12.3，原 Torch2.14.1+cpu 及闭包 wheels 按完整SHA下载和离线安装。安装后的解释器完整SHA、包版本/wheel身份和Torch build configuration作为新环境事实记录；不声称逐一保存全部已加载动态库字节，也不能把 desktop 的 Python SHA 665275…移植为新环境身份。setup-python 的实际二进制尚未取得；该项留待执行记录。

科学命令只进入本次临时 VM 的一个 transient systemd service；不改全局daemon、slice配置或其它unit，不接触 H/SSH 或 desktop。显式 Type=exec、Restart=no、User/Group=当前非root runner、CPUQuota=100%、CPUQuotaPeriodSec=100ms、MemoryMax=1073741824、MemorySwapMax=0、KillMode=control-group、NoNewPrivileges=yes。部署者必须保存正常systemd-run返回/日志，不能只接受Python自己的success字段。

runner 在 import torch 前从自身 /proc/self/cgroup 定位 unified cgroup，完整记录并检查该组 memory.max、memory.swap.max、cpu.max。要求硬memory上限正且不超过1073741824，CPUquota正且不超过一个period，swap=0；缺项、max或不符立即拒绝。起止须同组、配置保持相同。另记录 memory.current/peak/events 与 cpu.stat。nice15、单CPU affinity、Torch intra/inter-op线程1、确定性开关及原RLIMIT_CPU是附加控制，不冒充组级限制。

当前公开文档支持这个配置方式；**尚未证明本次runner的服务管理器、controller和相关权限实际可用**。正常CI若缺少这些能力，则保留UNKNOWN/失败原件，不以仅RLIMIT_AS或仅线程数继续，也不修改daemon以迁就。

## 2. 科学时间与载体时间分账

科学 runner 保留 active wall576秒、CPU480/481秒、publication alarm590秒、96MiB输出及4MiB单文件界。精确查询在同一共享预算内至绝对START+480，CPU至400；没有每层新开完整预算。service配置为active595秒加最多配置的5秒stop grace，启动/停止管理事实另保UNIT_PROPERTIES及正常返回，不把安装/下载/上传时间写成科学运行耗时。

拟定单次job总时限25分钟：setup4分钟和stage8分钟；科学service595+5秒；正常数据收集2分钟。Git checkout、调度和上传也占这个总时限，不保证每步都能用满分配。该job边界不是新的科学资源配额。stage仅记录自身/子进程CPU与各自peakRSS，不冒称组级聚合峰值或整个setup action测量；科学组内内存仍为1GiB。实际OOM/期限退出保留prefix，不自动重试。

## 3. 新环境前门

1. 验当前完整677d checkpoint、layout、115词policy及原模型/codec/tree/helper/core源码。
2. 读取原95899/6d982的32固定底线，不重设为677d均值。
3. 在新后端实际构建8个当前训练树；全部608原始payload逐字比较，所有保存公共h、pre-innovation h/sigma、head输出摘要、反馈、policy、legal菜单、counts、73叶完整law、interval输入/结果与content完全相等。
4. 原件没有保存所有旧私有中间feature字节；不凭摘要还原它们，也不声称跨后端私有中间值均已验证。实际audio head输入是保存的公共h加sigma，原冻结head内部才施加innovation变换。
5. 完整baseline前门通过以后，才调用冻结 exact-only core24d78一次。若baseline不符，0 inverse query，保留失败/未知和原accepted bytes。
6. 全64个COEFFICIENTS原幅必须一起实现；不缩幅、不取passing subset。随后全部8candidate tree真实构建，核152audio完整残差与456非audio原字、反馈/state/law，接受仍用新current677d的严格CE和旧32floor。
7. 接受前后完整weights保存；任一不通过HOLD并保全部accepted checkpoint。R8只记录相对677d的精确F32位移平方，parameter_R8_enforced=false，不新增≤8门。
8. decision写入后才解开/读取44中的retained_dev和银行dev模型输入；8dev仅观察，不改候选或阈值。

这不是“相同版本即数值相同”。即使fresh baseline复现，也只准入当前有限输入的这一次实际查询，不建立全域跨后端误差界。

## 4. 已读正常云入口为什么不能直接宣称满足

### Colab

固定public commit1bd1d0081553d5a8df5c8459750f21e41ca2daf3的 remote_runner.py blob4915c375…全文246行；实际历史部署副本c0f712d…全文259行。已读实现约束FSIZE、wall轮询、stdout/stderr及进程组终止，没有memory.max/cpu.max控制。profile0f1244b…全文71行只有wall/artifact/output，research profile为3600/128MiB/8MiB；把artifact或wall字段当内存/CPU承诺不成立。

public adapter cecd267…本轮完整字节取得，语义补读Profile、submit和Engine.run相关块；submit发送code与三个资源字段，无本任务固定private-input参数。不能从旧release-map或private-inputs版本名字推当前正常入口能力，也未进行新的账户/session探测。

### Kaggle

固定同public commit：tool_contract94a390…全文73行、CLI dd6701…全文114行；kaggle_jobs f72ccd…只全文相关85–129和371–470块，未冒称850行全审。当前接口有private notebook和既存dataset/kernel/model/competition引用、wall timeout、CPU accelerator标签；所读SaveKernel路径没有本任务1CPU/1GiB组限字段，也没有已经提供的这些私有原件dataset绑定。CPU标签不是一个CPU配额证明。

因此二者不是被判“平台一定无法限制”，而是这些已读正常工具版本没有交付本任务所需的可核资源和输入合同。没有绕过工具准入补装私有通道。

## 5. 安装来源的已知与未知

旧完整wheel计划358477faba9bb725d0b38d639e3ab2ef65e094e2已正常Git全字取得。torch条目是196253677B / SHA256 5a6363570c753812540a05eb82380e329469cbe668643e88111414c12627711f，文件torch-2.14.1+cpu-cp312-cp312-manylinux_2_28_x86_64.whl。官方CPU wheel index本轮也确实列出这个版本/ABI；没有从版本记忆虚构可安装性。计划还含其无extra依赖闭包，选用旧NumPy对应wheel以缩小环境差异；所有wheel须实际完整SHA通过后离线安装。

官方actions/python-versions manifest blobda5c27b…列出3.12.3及linux24.04-x64资产，release资产API记录121683532B、digest=null。当前只确认元数据，未下载Python归档/验证其字节；hashes.sha256的web读取不可达、正常Git通路返回404，作为读取负记录保留，不推断整个版本不存在。固定setup-python代码加新实际解释器/库身份记录与baseline硬门，不等于预先证明二进制相同。

## 6. 公开一手依据

- GitHub容器选项（备选载体，未采用时不声称实际）：https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/run-jobs-in-a-container
- GitHub-hosted VM及passwordless sudo：https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- systemd255 transient service、Type=exec、uid/gid/pipe/wait：https://www.freedesktop.org/software/systemd/man/255/systemd-run.html
- systemd255 CPUQuota/MemoryMax/MemorySwapMax与cgroup属性：https://www.freedesktop.org/software/systemd/man/255/systemd.resource-control.html
- service RuntimeMaxSec/Restart/timeout语义：https://www.freedesktop.org/software/systemd/man/255/systemd.service.html
- Linux unified cpu.max/memory.max：https://docs.kernel.org/admin-guide/cgroup-v2.html
- 官方Torch CPU wheel index：https://download.pytorch.org/whl/cpu/torch/
- PyTorch2.14再现性边界：https://docs.pytorch.org/docs/2.14/notes/randomness.html
- Python3.12.3官方action资产：https://github.com/actions/python-versions/releases/tag/3.12.3-11057844995

源码证据、normal读取错误和官方查询记录均另外绑定；本文件不是执行回执。
