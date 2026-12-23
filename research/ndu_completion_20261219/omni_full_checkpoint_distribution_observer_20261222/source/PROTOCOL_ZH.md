# Omni 完整 checkpoint：PyTorch-only + fixed NVIDIA v1

本文件保留父版本历史段落；当前新增范围与覆盖的字段由末节明确限定。

本轮以已发布完整 alias 源码 5e7da25bf652e25b83a618c0aa672dfd5a41c741 为父，保持 lijiang/Omni-Diffusion@2233ee1ae2aa2b63e00466197afdeea0ca9e0901、原四请求、模型输入和计算预算。沿用科学 worker 的 -I -S -B 启动合同，保留两个已验证的官方虚拟模块 owner 映射，增加已资格的失败 owner 与 HTTP 尝试记录；普通文件、包、设备、网络及官方完整 wheel/RECORD 准入保持。R7 的顶层 owner 修复、provider 自身 setuptools、原 Torch active setuptools>=77.0.3 及完整 official wheel/RECORD/native 门保留。新环境实际版本必须按原合同重新取得和验证；不重发独立 UNKNOWN 元数据任务。
原 4 shard 合计 16,075,690,238 B、1,260 参数键；逐张量暂存安装仍不可使用，全部原 shard SHA 通过才 READY，之后才运行原生成器。不得整 shard 落盘、重试、分片规避上限或重复下载模型第二份。

## 同一进程的明确顺序

固定 CPython3.13.18、原 research-3600s-128m-v1、一个 T4，所有实际软/硬资源约束保留。启动器和 worker 各自新空 pycache；不得导入旧 pyc 或热替换 Torch。科学 worker 增加 -S；provider bootstrap、launcher 和 pip 仍是原 site-enabled 的明确边界，不声称整个任务从未运行 sitecustomize。
原十个固定小wheel→新 worker 的 no-site flags/初始路径/预载模块门→setuptools既有模块路径的未验证观察及完整required-path metadata预检→完整官方 Torch wheel→只读原库/官方入口 overlay→所需native、声明包及实际provider setuptools的官方whole-wheel/完整RECORD→显式正常 import 已核 provider setuptools→原required_imports、三个RapidFuzz有限CPU调用和实际模型/helper import→完整已加载闭包→四个有限ABI→闭包复核→meta→完整checkpoint→READY→四个真实请求。
ABI 单列 8,216 Linear MAC、其他操作/同步/IO/检查及真实 wall；它不是 Omni forward 或模型质量证据。模型构造前所有实际加载来源必须已核；模型阶段禁止新增分发下载，迟加载只允许已核同分发文件。
沿用的 overlay/B 详细合同分别在 TORCH_OVERLAY_PROTOCOL_ZH.md、NATIVE_CLOSURE_PROTOCOL_ZH.md。OS/Python/driver 属显式 provider 信任边界，不宣称所有系统组件具有 PyPI 来源。
TensorInstaller.finish 之后再次 requires_grad_(False)、eval，并核所有参数。正常 frozen eval 才允许真实生成，训练更新仍为零。

## 既定输出与费用

四请求按原顺序 32/8/8/32 步，固定 seed、原 temperature0/entropy、32 新 token。相同原 generate、真实全 canvas、最多 80 backbone forward、逐 Linear shape/MAC；不把 token 变少等同于 backbone 成本减少。
保留 token、文本、未完成 MASK、原输出/失败与全部负成本比较；没有参考答案选择或质量调参。本轮只声称实际完成的文本闭环。真实图像/语音输出 codec、原生视频、四模态完成仍未建立。
CPU 当前 RSS、HWM/ru_maxrss 与 GPU peak 保留；原 CPU 8GiB / GPU reserved13GiB 门不变。初始化资格和模型推理的 peak 同属一个实际进程，不能删除前期峰值。

## 统一时钟与关闭

全部时间以官方 provider bootstrap 的同一 monotonic 起点计：小资产120s、launcher进入180s、private wheel安装360s、worker启动480s；来源核验/ABI/meta截止1200s、模型加载2880s、生成3400s、worker闭包复核3470s、owner实际等待3490s、外层身份3540s、归档3580s、官方总限3600s。
这些是阶段上限，不是额外顺延配额；最大网络/IO阻塞仍由同进程 alarm 和外层 Owner/官方监督收口。任何阶段失败立即保留原件，禁止自动重试、放宽阈值或改版本继续。
R1 的 posix_spawn 拒绝与 R2 的 RECORD 拒绝均保留；R2 实际一次 spawn 匹配/零 policy violation 只关闭相应接线。R3原failed/1与未确认release终态不改写；R4因原生版本误写精确门而failed/1、正常release0、实际nvjitlink版本未记录的原件不改；R5已实际failed/1（rapidfuzz缺失）并正常release/0，25项导入及native_preimport不能算ABI/model通过。R6的27例离线回归实际通过，provider却在元数据选择门failed/1并正常release/0；两项结论分开，模型请求/forward最终字段仍为null。本轮只有真实OS/H退出、完整清单/流、Owner ECHILD、四shard/四请求和新来源/ABI门全通过才能声明成功；release单独核验。
当前为源码候选；具体冻结源码发布并核对后执行。所有关键状态留 ROG，root 唯一发布 Git。

## 新科学启动合同与原失败隔离

NoSiteEntry先保存NO_SITE_ENTRY_BEFORE，要求CPython3.13.18、isolated/no_site/no_user_site/dont_write_bytecode为真、optimize为假；site及指定第三方包尚未预载，worker独立pycache为空。已验证源码目录之后的初始sys.path必须恰为/usr/lib/python313.zip、/usr/lib/python3.13、/usr/lib/python3.13/lib-dynload。这是待实际核验的资格条件，不是已观测的新进程事实；不符即失败，不添加候选路径。
只追加原/usr/local/lib/python3.13/dist-packages：该目录须普通、root-owned、不可组/世界写并保存首末节点身份。此操作不处理.pth，不调用site.main/addsitedir；包可搜索不等于获来源许可。NoSiteEntry hook仅拒绝sitecustomize/usercustomize正常import并永久锁存，不是任意Python执行的沙箱，也不证明父进程未留下OS或环境效应。
closure.preimport_native完整官方验证之后、Torch之前才显式正常import setuptools；要求SETUPTOOLS_USE_DISTUTILS缺省或为local，不改写环境。调用前setuptools/_distutils_hack/distutils/backports均不能预载，候选不删除它们。实际入口及_distutils_hack、distutils、distutils.core必须属于已核setuptools RECORD；官方import自身的vendor路径/导入副作用另行观察，不能称与R7完整导入时序等同。
NO_SITE_ENTRY_READY及进入原run收尾后NO_SITE_FINAL进入原归档；正常import被上游catch也不解除拒绝锁存。前置失败由main保留原异常，不保证一定产出final启动文件；写入/关闭/原Owner失败照常拒绝。
R7实际imports closure失败但路径未捕获，R8只定位自己的sitecustomize拒绝，R9只到/usr/bin/python3→/etc/alternatives/python3；均不由本轮倒填。父版本的诊断与普通 _loaded 文件门沿用；仅对 torch.ops 与 torch.classes 增加严格虚拟对象映射，见下节。V3元数据观察候选独立，不作为本轮通过证据。当前只有完整源码与身份准备，没有新科学、ABI或checkpoint执行。

## 两个官方虚拟模块与执行前依据

仅 torch.ops / torch.classes 两个精确 sys.modules 键适用。每次观察同时核 sys.modules 对象、torch 属性与真实 torch._ops / torch._classes owner 属性是同一实例；核精确 ModuleType 子类、类所属模块/qualname、实例 name 和类 file sentinel。真实 torch/__init__.py 与 owner 必须是绝对普通来源文件，继续经过原 _loaded、官方 RECORD 与固定三份字节 SHA；两 alias 不产生额外文件路径许可。重复观察不得替换实例。其他相对 filename、torch.ops.* 或未知 native 映射仍走原拒绝门，不创建 _ops.py 占位文件，不改 sys.modules 或 __file__。
18 项有限 guard fixture 已于 source publication 4b237c460ff943f1f0031ba7212bb396682cd915 单次实际通过，3 接受 / 15 拒绝，H1a2a2c10efc-d253-12c58 实际 0、双 EOF；公开结果 a6d9e140ff16a1bca18e60a4daa5c40cb1ae652a。SUMMARY SHA4236ec4286b5c1fb27664d87f0e20f23c33f59172a534ce6776335433254c0e2 与候选 559b801895818c3fbca25ec7da925753e31dad23580d04a9bec14852392eb793 绑定。该测试只提取 guard 方法并使用合成对象与披露的普通来源 fixture，不证明完整 LoadedClosure、真实 Torch、ABI 或模型已通过。
原 no-site provider 9d0cf1fa-4af5-44e0-bb90-1bd826a1db6c failed/1 与正常 release/0 保留。其首次 imports closure 把官方相对 sentinel _ops.py 当磁盘路径；原 actual_requests / actual_backbone_forwards=null 不补填。本轮须以新目录、完整正式 source freeze、真实 Git 回读及同一候选有限结果为执行前依据，首次失败保留，不自动重试。
worker 的既有结果 schema / scientific_startup_profile 字段字面 science-worker-nosite-v1 保持兼容；本轮身份由新 source publication、freeze、owned 工作根和本协议联合识别，不据旧字段字面混同两次执行。

## distribution-observer v1 的实际依据与新增范围

父 science 915840fb-9b7a-4cc9-a2a6-b11800dabeb7 已实际 failed/1；google/__init__.py 在 imports 闭包触发 HTTP 404。原记录没有失败 owner、version 或 URL，不能从模块名、其他成功分发或版本表猜补。原两 alias 已通过，不代表 imports 闭包、ABI 或模型通过。独立 metadata 1bc9ddf9-69d6-447e-8692-7e0da9171c33 仍为 UNKNOWN；cancel 请求不等于终止，release 实际 2/blocked 不等于释放。
新 official_wheels.py 与 loaded_closure.py 逐字采用 observer source 972306a4ff3166433c8c30ba1cdc56ed3a4446ee 的已实测文件；torch_overlay.py 不变。H1a2a31b4d95-d253-1353a 实际 0，6 个有限合成例、4 次 fake opener、0 网络/provider/model。它覆盖 404/连接异常/headers 拒绝、原 256 尝试上限、成功 body 与 namespace 多 owner；不证明本次环境兼容或完整模型成功。
每次已准入 URL 的 open 前登记 attempted，异常保存原 URL、HTTP status（可得时）、error type 和最多 2048 字符信息，原异常继续抛出。失败尝试也计入原 256 上限；不增加域名、redirect、retry、wheel 或 body 配额。模块拒绝记录保存有序 distribution_owners 与当前 active_distribution_owner；这些是安装元数据观察，不是官方来源已验证结论。
worker 仅新增在原 closure.close 前把该 HTTP 尝试表复制到 RESULT 的 official_wheel_http_attempts_before_close 字段；随后仍执行全部原文件/设备首末核验，失败仍失败。该新赋值只经静态审查，不冒充六例已执行的 worker 测试。诊断/日志写失败、早期 bootstrap 失败或强制终止仍可能只留下部分产物，最终以真实 provider OS 终态和所有可得原件为准。
原 21 源槽位、30 输入、十个固定 wheel、真实四请求、全部来源/ABI/runtime/预算门和 Owner 均保留。旧 RESULT schema 及 repair_revision 历史字面保持；新身份由 source freeze、publication 与独立工作根绑定。此候选没有启动新的 provider、导入候选或运行模型。

## PyTorch-only + fixed NVIDIA v1：本次新增合同

本节描述父 a10a55064b6d37ef92f18e2956ec3f0d1670b9f1 的新独立 profile；以上各 R 版/observer 字面保留历史范围。科学 RESULT.scientific_startup_profile 新值为 science-worker-nosite-pytorch-only-v2；NoSiteEntry 自身仍记录相同 no-site 基础合同 v1。
旧 provider 17a00658-82b6-4da5-8026-fe33a81af239 已 failed/1、stopped=true；bootstrap 和 fixed google namespace 已通过，首错为 nx-cugraph-cu13==26.6.0 的唯一 wheel 选择。原模型请求/forward 的 null 不补为零；未知 H1508a 不重放。
worker 在首次 Transformers/FunASR/第三方神经包 import 之前固定官方五键 USE_TORCH=1、USE_TF=0、USE_FLAX=0、FORCE_TF_AVAILABLE=0、USE_TORCH_XLA=0；键已继承且不同则拒绝，不清理预载模块、不猴补官方模块。父 launcher/pip 的环境不被该设置重写。
required imports、模型源码 import 之后与最终清理分别保存实际 flag/模块表；五键必须稳定，Transformers 的四个布尔可用性应为 true/false/false/false，TF/JAX/Keras/Flax/XLA 家族实际在场则拒绝。失败很早、尚无 Transformers 时只在最终清理允许缺席，不把缺席当实际模型通过。
官方 Transformers4.51.3 的 modeling_utils→loss_utils→loss_for_object_detection→image_transforms 链会按可用性导入 TF/JAX；本更改使用官方环境选择入口。FunASR1.4.30 包级 import_submodules 保持原样；原36必需 imports 及所有实际载入模块/native maps仍须来源闭包，不因选择 PyTorch 就忽略余下分发。
仅 nx-cugraph-cu13==26.6.0 且实际 WHEEL Tag 集合恰为 py3-none-any 增加一条固定 NVIDIA 官方 URL；全 wheel 153298B/SHA9c54b70dc34ed4c75a9cf9565c64e227d18aa69a28c32334e13524b8d7e108ef 后才解析所属 RECORD。不是任意 NVIDIA 主机、版本、RAPIDS 包或 trial fallback。
该 wheel 的 PyPI sdist 是官方 wheel-stub，pyproject 明列 pypi.nvidia.com；固定 NVIDIA index SHA 是本次保存的审阅快照，不伪称运行时重复 GET。未知实际 installed tags 仍由真实运行门核验。
40 项离线资格只有固定官方 AST/完整 wheel 字节与假环境；结果尚需唯一实测。完整云执行的外部门消费其实际 RESULT/终态/冻结身份；原 launch.py 不自动消费该 fixture 结果，不把 fixture 通过当现场闭包通过。
原全部输入30、1260参数键、四个文本请求/80 forwards、ABI/meta/checkpoint/设备/完整费用和绝对时限不改。完整来源仍可能因其他真实分发或预算失败；本版本不承诺128 owners或5GiB必然足够。
