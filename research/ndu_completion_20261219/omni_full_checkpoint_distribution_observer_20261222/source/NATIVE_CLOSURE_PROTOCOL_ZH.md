# 官方来源与实际闭包：PyTorch-only + fixed NVIDIA v1

本文件保留父版本历史段落；当前新增范围与覆盖的字段由末节明确限定。

本组是 SOURCE ONLY 候选；以下R5/R6/R7修订节保留各父版本历史，新科学启动差异只由末节及主协议定义。具体冻结源码发布并核对后才运行；当前未下载完整 wheel、import 候选、调用 CUDA、执行模型或安装新环境。

## 版本与独立来源

在原十个固定小wheel安装后，worker在任何554.6 MB Torch整包或B原生wheel下载前，先持久保存17个CORE包和CUDA-bindings共18项真实版本/要求/来源根/未验证状态。缺失与不符也保存完整表后拒绝；不借再次分配去探测未知。随后A2验证固定Torch整wheel；B在Torch首次import前再次核全18项没有变化，才验证17个CUDA/Triton/pathfinder包及CUDA-bindings13.x（>=13.0.3，来自原Torch的依赖约束）。R2原封存_version.py实际为pathfinder1.10.0，不能把此前元数据调查的最低兼容1.1.0当作实际provider。
其他已声明基础包保持BASE_RUNTIME的精确版本；十个private target包与R6 WHEELS原字节相同。保留provider的setuptools，根据实际METADATA的精确name/version和完整WHEEL tag集合，沿原传递resolver向官方PyPI请求唯一完整wheel；其余实际加载传递包采用同一规则。torchaudio/torchvision使用官方PyTorch cu130索引。
该过程不把 provider 的 RECORD 当独立官方来源。必须恰有一个匹配 wheel，不试下一个候选、不安装或回退版本；完整官方 wheel SHA 通过后才接受其 RECORD。实际解析的 URL/version/SHA/tag 与 metadata SHA 进入新任务原件。这是预声明来源解析合同，不宣称所有传递 wheel 的 SHA 已在运行前写死。
每 wheel 完整 GET 一次，无 Range/redirect/retry；仅保留末尾 8 MiB 并在整 SHA 通过后提取 <=4 MiB 的 RECORD。若 RECORD/CD 不在固定尾部、ZIP64、来源含糊、长度/CRC/SHA 不符立即失败。最大单 wheel 1 GiB，B 全部 wire <=5 GiB、128 包/256 HTTP；wheel 只流式核验，不落盘或拆文件。
A2的554.6 MB、十个小包下载、B流量（含实际setuptools整wheel）及全部安装/检查均进入同一个provider3,600秒，不从模型成本中隐去。

## 真正加载路径和可信边界

对所需包的全部 Python/native 可执行成员及 METADATA/WHEEL，核官方 RECORD 的原字节；不只核 import 入口。Torch 的 overlay symlink 受 A2 全表门限制，其他 distribution 文件不允许链接。原 provider 文件始终只读。
closure 还核 sys.modules 所有有文件的模块以及 /proc/self/maps 所有具名映射；必须属于已验证官方分发、冻结任务源/输入，或明确的 provider OS/Python/driver 边界。site-packages/dist-packages 不能借系统边界放行。
OS/Python/driver 采用真实普通 root-owned 不可组/他人写文件的路径/stat/SHA 首末观察；它们不是 PyPI wheel 资格，不能冒称完整 OS 供应链证明。匿名映射/设备内核也不被伪造为 wheel 文件。
具名设备仅允许 /dev/nvidia0、/dev/nvidiactl、/dev/nvidia-uvm、/dev/nvidia-uvm-tools；以 lstat 确认普通路径上的字符设备、root UID、root/video/render GID、0600/0660/0666 权限及 /proc/devices 注册驱动的 major/minor（nvidia/nvidia-frontend=195；UVM 动态 major，minor=0/1）。保存实际 dev/inode/rdev/ctime 与映射区首末观察，不 open 或 hash 设备，不宣称设备内核内容证明；其他 /dev 映射拒绝。
每个加载的第三方路径必须落在独立官方 RECORD；同名版本只允许一个。fresh -I/-B/-X 空 pycache 首末门保持，任何已读 pyc 或 deleted native mapping 拒绝。
网络只在预声明 provenance 阶段开放给已审官方 HTTPS 调用；audit hook 不声称是 IP 网络沙箱。开始 checkpoint 下载前关闭依赖来源解析；此后新分发一律拒绝，已验证同分发的迟加载文件也须落在预核全表。每阶段记录加载闭包，结束重读所有已核文件原字节。

## 四项有限 ABI 与费用

在完成真实 required_imports 及其首次官方闭包核验后，单次执行：
1. CPU/CUDA 两个 2×3·3×2 F32 dot，整数可精确表示，均须恰等于 [[4,5],[10,11]]。
2. CUDA 64×64 F16 固定 linspace 权重的 NF4 压缩/解压，全部 QuantState Tensor 在 cuda:0，固定 max-abs<=0.25；一次真实 bnb.matmul_4bit 与解压 F16 dot 比较 max-abs<=0.125。
3. 1×1600 固定合成正弦的原 torchaudio.compliance.kaldi.fbank，形状必须 8×80 且有限；不替换为别的 backend。
4. 原 torchvision native NMS，两相同框保留索引 [0]；不能以版本相符替代实际执行。
合计可计 Linear MAC 为 8,216；NF4、fbank、NMS、转换、同步、IO、验证均另列，绝不混成零费用。资格拥有真实 wall（包含 CUDA sync）；它不是 Omni forward、真实语音质量、模型性能或多模态完成。
固定一个 T4，capability7.5，free>=12GiB/total>=14GiB；ABI 的存活 CUDA Tensor 增量<128MiB 只是采样门，不冒称全时峰值硬限。原 CPU HWM8GiB/GPU reserved13GiB模型门继续。
任何失败保留真实类型、完整日志和部分网络计数，禁止调整阈值/包版本后同轮重试。ABI 与完整闭包通过后才进入原模型 meta→四 shard 全 SHA→READY→四请求；四模态/视频/codec 未闭合范围保持。

B 的最后 EOF read、完成日志返回，以及 A2 完成日志返回均再次检查同一绝对 deadline；E 公共小资产在 EOF、flush/fsync、SHA 之后也检查 deadline。超时返回不能以最终字节正确为由放行。这些是返回门，阻塞抢占仍由既有 SIGALRM/Owner 负责。

## R5 的必要契约纠错与范围

固定 Torch 2.14.1+cu130 官方 METADATA 的 SHA 为 f50fae9c2fd1e1d1e22f52426296a598741c51378935d0905c2c60288671729a，要求 cuda-toolkit[相关extras]==13.0.3。官方 cuda_toolkit-13.0.3.0 wheel 为2512字节，整SHA d693caaa261214ddd7dbb60d68e71cbed884e68c2be7509778f3051da0b91c3f；其原METADATA为17687字节，SHA 3e28bf0013ae8db8cf863ae392897248f4a1ff6c946fe966547fd4b6c44c0057，nvjitlink要求明确为 >=13.0.88,<14，旧精确==13.0.88不是该官方合同。

R5仅把这一项改为上述区间。接受不含前导零的点分ASCII非负整数release（最多64字符），用整数元组比较并补足三段；预发布/开发/本地后缀拒绝，因此只是官方PEP 440区间的保守子集。其余16项精确门和CUDA-bindings原三段13.x门不变。版本表只是未验证metadata观察；每个实际分发仍须完整官方wheel、独立RECORD、全部code文件字节、实际loaded closure及ABI通过。没有因版本区间改正而允许缺失来源、任意native字节、热替换、provider写入或文件限额规避。

R4实际安装的nvjitlink版本没有保存，保持unknown；不得把这次合同纠错解释为R4该版本必然兼容。R5是新版本唯一执行，R1至R4失败/释放原件完整保留。版本表写入、事件日志或返回deadline任一失败都在大下载前退出；没有自动重试。

## R6：完整限定路径依赖预检

R5真实首错是FunASR 1.4.30的metrics.common导入rapidfuzz失败。固定官方FunASR wheel SHA fdf2ab3c6c0e63fead5def2f555894894e34576ba739e6292265f598d959f53f、METADATA SHA864db740fecd0af7d70e0824cfe9f6b97e6309a3b647e95d7e24d0242154f762明确Requires-Dist: rapidfuzz>=3.0.0；同一原模块还直接import six。R6增加RapidFuzz3.14.3(cp313 manylinux2.27/2.28 x86_64)、six1.17.0，另将原来相同packaging26.4的官方纯Pythonwheel放到owned target作为已验证解析器。三个整包分别为3156759/11050/140049字节，全部SHA、原RECORD、METADATA和WHEEL已在准备期只读取得，无安装/导入/ABI背书。

新dependency_preflight.py在任何Torch554MB或B大型wheel流之前：先核十个固定wheel整SHA与全部安装METADATA；对packaging包全部普通成员核官方RECORD/完整集合后才import其Requirement/SpecifierSet/Version。新空pycache及不写pyc保持。原36项必需导入、八个API blob、固定模型/helper、torchaudio fbank路径与所有原检查均不替换。

预检根集合是所有固定base和十个private包。除FunASR项目级广义入口外，每个active Requires-Dist均递归追踪，包括requested extras、环境marker、Requires-Python和后续依赖；exact base/private版本不变。FunASR冻结路径明确要求scipy/threadpoolctl/librosa/soundfile/numpy/PyYAML/tqdm/requests/regex/omegaconf/huggingface-hub/safetensors/transformers/sentencepiece/kaldiio/rapidfuzz十六项，six另作为精确根。所读METADATA、各要求与全部缺项/冲突先写完整DEPENDENCY_REQUIREMENTS_PLAN.json并fsync，再决定拒绝；任何异常或未完成计划均不能通过。表界为128 distributions、256(name,extras)上下文、4096要求/4MiB，不穷举provider全部数据。

FunASR原__init__会尝试导入其他家族并保存异常；原required_imports对本任务所需模块仍逐项真实import。非选中项目级Requires-Dist（例如modelscope/hydra/oss2等）全部观察并记录，不被错误称为官方optional，也不据未满足项声称整个FunASR安装健康。torch_complex只在原complex转换分支内部导入；warpctc/NPU/其他fbank后端等未选分支不安装或替换。本声明只覆盖固定eval文本/原meta音频构造和已声明必需导入路径，不能外推任意FunASR调用。

metadata表只是早期观察，未验证native字节；原全官方wheel/RECORD/loaded closure随后必须通过。大型流后、首次Torch import前，按已保存表identity再次核metadata文件及实际版本未变。RapidFuzz还须真实C++backend三次确定Levenshtein调用得到0/1/3；保存每个attempt/return和实际模块RECORD，另计3个CPU native调用、0 Linear MAC，不是模型forward或Torch ABI替代。原四项ABI的8216 Linear MAC及全部非Linear成本不改。

R6源码21件、原输入30件；任何表、日志、deadline、原生/模型/Owner/正常release失败全部保留。preflight、三调用、小wheel安装和所有检查仍用同一个3600s起点及1200s setup截止；不重置时钟、不降低来源门、不增加账户或无条件重试。R6实际失败原件不重写。

## R7 V2：所属顶层元数据、provider原版本与完整vendor字节

R6保存的359176字节DEPENDENCY_REQUIREMENTS_PLAN.json（SHA256 3eb71d0ee269601508fc9e9435531c8376aaf758afeabcae28675d2b1f6e23ea）包含setuptools的one_distribution_metadata异常、version=null。它证明选择门拒绝，不证明未安装或版本低于要求。V2保留provider原版本，不安装private setuptools；原Torch active要求>=77.0.3及其全部active传递依赖仍由完整metadata表先保存后检查，不满足时在大型wheel流前拒绝。实际版本、官方唯一wheel能否解析、原字节与ABI结果均尚未知。

只以两段顶层路径选择唯一owner，并核路径distribution/version与实际METADATA的Name/Version匹配；嵌套包不是额外安装分发，不能争夺owner，也不能因此被略过。preimport_native明确加入setuptools：在受控Torch首次import前，沿原resolver取得其实际精确版本的唯一完整官方wheel，全部SHA通过后核安装树全部有hash成员，包括vendor RECORD、METADATA、.pth、Python及其他文件，并在close重读原字节。成员数取该实际官方RECORD，不硬编码513；官方记录自身唯一空项仍须满足完整计数。其他分发保留原code/METADATA/WHEEL范围与完整official whole-wheel门。

已保存setuptools77.0.3官方wheel仅用作16例有限回归的固定fixture，不是provider版本断言或部署安装。其1255678字节SHA67122e78221da5cf550ddd04cf8742c8fe12094483749a792d56cd669d6cf58c；514普通成员与外层RECORD集合相等，513 hashed+自身空项，17组METADATA/RECORD中16组在vendor。其Requires-Python>=3.9及51条Requires-Dist在无extra上下文下均inactive，只说明该固定fixture。METADATA原6599字节SHA54342aa45b0922c745d1da3ede6f1b02a9a453bb95594b25aa5b44c7eb4ba757；外层RECORD原50977字节SHA348acf7de9f44ad8f6215922f7893bff07502847d3b47c5e568131466b2f7d18。

V1的29件源码/冻结与原失败资料完整保留。V2恢复原十包，不引入第二个setuptools版本，不删除或热替换任何预载模块，也不改变worker原-I/-B与provider site启动行为。新增SETUPTOOLS_PRELOAD_OBSERVATION只记录已存在的setuptools/pkg_resources/_distutils_hack/distutils模块路径，official_sources_verified=false；它不反向证明启动前已执行.pth或模块的来源。实际77.0.3入口具有vendor路径及distutils修改等副作用，不能视作无效应版本查询。预检不主动import setuptools；后续所有实际加载路径仍须官方字节与闭包门，close首末复核，不写provider包或放宽政策。原R1至R6失败、正常/未知release边界不变。

## no-site v1：新科学进程与原来源门

相对R7的科学启动改变为-I/-S/-B/-X新空pycache；只显式追加已声明provider搜索目录，不执行.pth，不放行/etc。默认site、usercustomize及指定包预载会拒绝；父bootstrap/launcher/pip仍沿原边界。R7末段“不改变site启动行为”仅描述R7，不描述本新版本。
preimport_native的setuptools完整official wheel/全部非self RECORD门不变；新worker在该门后正常import实际provider setuptools，再核入口及_distutils_hack/distutils/core文件归属。无需private setuptools，不卸载预载包，不降低Requires-Dist。R7保存84.2.1只属旧观察，不当新环境白名单或兼容证明。
父 no-site 版本的 loaded_closure 来自 f16e86955fd1c8f355ce3796a2f23cfd3638a774；本 alias-aware 版本仅加入主协议所列两个官方虚拟模块 owner 映射，普通 _loaded、distribution、native maps 与 device 门保持原字节。modules snapshot与拒绝记录共用原每记录8MiB/总32MiB；保留module名、原filename、resolve路径、stage、snapshot身份，原普通路径 admission 不变；虚拟对象须经真实绝对 owner 路径与固定官方字节，不能凭 sentinel 直接放行。dict/getattr或模块数量检查等snapshot前置异常不在完整诊断承诺内；拒绝记录失败不替换原异常，诊断IO错误永久保留。
原R7四有限ABI、8216 Linear MAC、RapidFuzz三调用及真实资源/时间收口不变。新no-site导入兼容、ABI和完整backbone尚未运行；必须实际逐阶段通过，不能用静态AST或搜索路径存在代替。

## distribution-observer v1：失败观察，不改变准入

上述 alias-aware 段为父版本历史。本轮精确保留其两个虚拟模块 guard，并采用已实际 6 例通过的 observer 字节。HTTP open 前保存尝试；open/headers 错误保留 URL/status/type/message 并原样失败，成功仅在完整 body/EOF/deadline 后标 body_complete。第三方模块拒绝保存全部候选 owner 及当前检查中的 owner/name/version；不以安装元数据推定 wheel 已存在或来源可靠。
父 google 404 缺失的三项仍 unknown，不能追认。本轮若再失败，只报告实际记录；前置元数据、快照、磁盘、收尾核验或外部终止可能使原件不完整。worker 先把尝试账本附到 RESULT，再执行原 close；原来源、RECORD、版本、网络、设备、闭包、时钟及实际退出门均未削弱。

## 本次固定 NVIDIA 来源与 PyTorch-only 差分

以上为各父版本历史；本次 resolver 的唯一新例外是 normalized name=nx-cugraph-cu13、version=26.6.0、installed tags={py3-none-any}。唯一允许 URL 为 https://pypi.nvidia.com/nx-cugraph-cu13/nx_cugraph_cu13-26.6.0-py3-none-any.whl；URL 本身精确匹配，不将 NVIDIA 全主机加入 HOSTS。
固定整包153298B/SHA9c54b70dc34ed4c75a9cf9565c64e227d18aa69a28c32334e13524b8d7e108ef；保存 index SHA db6612b6996e77d452fa2008a27d24e6ea8e18509b910b1d08273c1feb2bb39f 仅作来源审阅依据。实际整包、唯一顶层 RECORD、SHA/尺寸/CRC/尾范围、所有被消费的安装成员、收尾首末门均继续原实现。
所有其余版本/名称仍走原 PyPI 或两 PyTorch cu130 入口；缺失/含糊继续失败，不试候选、改安装或放宽版本。128分发、5GiB总body、256 HTTP、单包1GiB、32MiB retained RECORD不变，固定 wheel也计费。
新worker五键和实际观察只选择官方支持的 PyTorch 后端分支；不改依赖预检 declared/required 路线，不改 FunASR 广义递归导入，不排除已加载模块或 native maps。没有给实际尚未验证的 owner 填造官方来源。
旧 imports snapshot10027条已逐条保留；保存 RECORD 覆盖仅能证明其中2312个模块条目。剩余路径不等于来源错误，已失败处之后的未保存 owner/tag/完整wheel-size保持未知，不能据 root 名单证明下一轮128/5GiB必过。
