# 固定公开模型只读输入：当前边界、最小上游变更与候选验收

状态：STATIC_PREPARATION_NOT_DEPLOYED。已有完整资产观察器候选；当前 Colab 模型输入仍未准入，未下载/读权重、运行模型或改变安装环境。
本包保存于 publication_queue/model_input_admission_v1；源码没有修改任何已安装 release、路由、profile、credential、DB、quota 或旧 request。
普通 hepta-compute 是已有部署的正式入口；本仓内的科学 worker、guard、原 runtime 源归档是研究/来源文件，不能当成已安装功能。
本次默认分支 code search 的 model_refs/hepta-compute/hepta_compute_adoption 未命中，不据此断言全仓或其它 release 不存在相关源码；生产 owning repository 尚未由已读原件确定。

## 1. 实际普通入口已经支持什么

正式入口 /home/qian-qi/.local/bin/hepta-compute（468 B，SHA9657640df4b870bbecf9973f9d1c314ae1fe61b131ac0f718e8fbb61d2d1c26a）固定转入 v13-colab-collection-decoupled-7201/bootstrap_fixed.py。
bootstrap 完整审读后确认：固定解释器、-I -B、固定 release 及 runtime-files.json 完整哈希门；不能通过本地 PYTHONPATH、工作目录或复制脚本替换这个入口。
实际 base 是该 release/hepta_compute_base.py，115383 B，Git7b440647992d6a19747b72552a3be602a9542584，SHA bd9096289d9e1a8612488f96fb0c91c984e504fef07c0a77d5e7c3050c5ee5e9。
本次重读 input_references、read_private_manifest/private_input_guard、kaggle_submit_args、validate_provider_intent、plan 与 parser/main；不是对115383字节进行新的全文语义审计。
普通 plan 正式参数是 --dataset-source、--kernel-source、--model-source、--competition-source；没有叫 --model-refs 或 --input-refs 的已证 CLI 参数。
每类至多50项、每引用≤512 UTF8字节、限定字符、拒 URL 和重复；引用进入 immutable intent，改变引用会改变 digest 并触发同 ID intent conflict。
Kaggle: intent.kaggle_model_sources → kaggle_submit_args → 已装 ordinary account launcher → actual hepta_kaggle.py → CreateOnlyKaggleAdapter.submit → SaveKernel 的 model_data_sources。
这条实际普通链已在 encoder_resource_routes_v1/SOURCE_SCOPE.json 固化；本次重读 actual CreateOnly.submit 及 CLI/transport 引用点，并未改用 v13 的另一份70039字节 jobs 冒充真正 ordinary backing66760字节。
官方 Kaggle kernel metadata 文档指定五段 model_sources；固定 Kagglehub README 说明 Kaggle notebook 的 Input 资源由共享资源缓存提供，外部执行则会下载到本地缓存。
这些来源证明普通输入声明机制，不能证明本账号、本 Version1 的资产、只读挂载、依赖和空间已经实际可用。

## 2. Colab 的真实缺口及32MiB的准确作用域

当前 base.validate_provider_intent 对 Colab 任何 input refs、明确 internet 或 private input manifest 都拒绝：COLAB_EXPLICIT_NETWORK_OR_INPUT_REFS_UNSUPPORTED。
实际 adoption wrapper 仍调用该门；其另一种 signed completed-target 路线也拒绝扩展 inputs，不能用于绕过普通门。
私有输入 manifest 是另一种现有功能：文件/总量都≤64MiB，≤32个文件，需合法 private owner/manifest/readiness。1.49GB模型不能塞入此预算，不能分片绕过。
Colab 已读 adapter hepta_colab.py（48719B，SHAdf65c50a3e34100c4b24225c2687c656a953ff2752da5a1cf4de3508e93d2a2e）的 submit/run payload 只有代码、artifacts、wall、输出限额与现有身份。
其 OfficialSDKProvider.read_bytes/write_bytes 不是正式 immutable model-input mapping API；本审不把底层文件传输方法当成可跳过 router 的准入授权。
原 remote_runner.py（SHAe5c1ab1259a466772f91254f4ca2d87323083fab54ade944a795fe4eba73d9a7）在 child 内设置 RLIMIT_FSIZE=max_artifact_bytes。
legacy profile =600s/32MiB单文件/8MiB每log；research =3600s/128MiB/8MiB，但普通 router 当前限定≤600且没有本任务可改的 profile 参数。
因此32MiB也约束 child 新建或扩大的下载/缓存/权重文件；不能说它只检查返回 artifact。已存在只读文件的读取不增长文件，不受该文件增长限制。
这一区分来自实际 runner + Linux getrlimit 文档，不表示 Colab 已具备合法预挂载。当前没有完整模型 mount receipt、可用只读 root 或正式 input budget。
结论：当前不能派发固定模型首跑；也不能把缓存路径搜索、外层下载、chmod0444、分片或修改 profile 当作解决方法。

## 3. 固定资产和本次可独立完成的代码

固定 HF 模型 google/embeddinggemma-2，revision f9972ac22e696a105c482202646979e33e4b5a1e。
model_api.original.json 是既有6684B原件（Git666e56891299a6b1e8bda3674c1d46bca97e3237，SHA b3b4a48986789f62fd96c7318e324c26409473c512776d7c19dc0624a2c5378b）。
由该原件机械导出全部15项、1525810627B；最大单文件 model.safetensors=1488915288B，LFS SHA197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79。
LFS pointer Git blob 与真实大文件 SHA256 分开记录；另外12个普通 Git 对象按 blob header +原字节校验；实际读取后同时记录 SHA256。
MODEL_ASSET_MANIFEST.derived.json 只证明固定 metadata 声明与完整清单，不冒充本地权重哈希；Kaggle Version1 也不能因此被宣布等于该 HF revision。
verify_fixed_model_input.py 是可独立审的真实 Linux stdlib 观察器：它只打开已由普通 provider 合法提供的明确 model root，不扫描 home/cache 或猜挂载路径。
先核6684B metadata固定身份，再核严格15文件/2子目录完整树；拒链接、特殊文件、额外文件、缺件、非规范路径，逐级 fd-relative O_NOFOLLOW。
要求 root、子目录和每文件的实际 fstatvfs ST_RDONLY；只改权限位的可写文件系统不会通过。某些只读实现若不报告该位会保守拒绝，不能改成无证据放行。
每文件1MiB流式读，核前后 dev/inode/size/mtime/ctime、精确长度及 SHA/Git 对象；前后 inventory/root身份一致，单次读门≤120秒检查。
此120秒是检查点/IO预算，阻塞文件系统调用可能不能即时中断；真实外层deadline仍必须覆盖它。没有新 cgroup/CPU/内存硬限或权限提升。
成功也只返回 asset_bytes_verified=true；provider_authorization_verified/model_input_admitted/model_loaded/encoder_accepted 一律false。
before/after 的字节与只读观测不是整个推理期间不可变的证明；该性质仍须 provider 固定租约/不可变对象/只读映射合同给出。
源代码没有网络、权重复制、模型 import/execute、mount/chmod/setrlimit 或调用其它任务；本轮也没有导入或运行这份候选。
已准备的大模型 worker e4f4766a380c80c39fdd317f40d4b58c1d5171d2 仍独立待准入；此观察器后续可替换它当前 assets 核验边界，但本包未暗改 worker、既有 guard 或 controller。

## 4. 最小可行的上游功能变更（建议，非已实现/授权）

优先现有 Kaggle model_sources 路线，前提是账号通过正常重新认证、固定 Version1 manifest 实读且能与15项逐 byte对齐；目前实际 refresh401 尚阻塞，不轮换账号或重试 quota。
若必须使用 Colab，至少需要下面一个正式新输入能力。仅移除 unsupported guard 不足以实现它。

| 变更位置 | 最小行为 | 不变边界 |
|---|---|---|
| 正常 router 的新版本 parser/plan | 可声明固定 public-model manifest；freeze metadata/manifest/逐文件身份到 intent；旧无input意图字节与digest不变 | 不把 Kaggle --model-source 强改含义；旧 Colab 不支持门仍对未有能力的 provider拒绝 |
| provider evaluate/plan 准入 | 返回普通可信 capability identity、明确模型输入字节/文件/时间预算及可用空间；最低须容纳这15件1525810627B | 这是新上游输入合同，当前profile没有授予；caller不能自行填写ready或override限额 |
| 正常 provider input resolver | 仅解析固定模型/commit/资产清单，由有权限的 provider提供独立只读映射；原始单文件不拆分，不借task输出目录或隐藏hostcache | 不改变child32MiB FSIZE、代码上传上限、旧profile/hash或凭据/路由 |
| request与runtime绑定 | 输入租约绑定request/provider/account/intent、endpoint/kernel/session、manifest/runner身份；不接受工作负载自报root作为授权 | 状态在副作用前持久化；unknown只普通inspect/reconcile，不新ID重发 |
| runner与loader | 普通可信receipt给出确切root；运行前全量核bytes；只读映射生命周期由provider保持；原modelworker local_files_only、不导出权重 | 加载/推理/前后校验与生成文件仍在已准入预算内；输入并非返回artifact |
| collect/release | 两小输出立即collect并核完整本地字节；输入租约/模型映射与原runtime按正常生命周期释放 | compute terminal不等于COLLECTED；不能提前释放后宣称完整收件 |

一个小 upstream patch 不能凭空创造 Colab SDK 当前未证的只读 volume 能力。若正常 provider 无法提供该语义，应持续返回明确 unsupported；本包没有 mount 命令或旁路下载实现。
可能需要发布新的 backend/source-manifest/正常入口版本；必须由上游拥有者完成资格审查与正常部署，不能替换当前固定 v13 文件来让哈希门失效。
资源合同须把输入准备与端到端期限明确纳入。建议最小新能力把新input请求的准备+校验+加载+推理共用600秒绝对窗口，固定profile不增；旧无input请求行为不改。
若 provider input准备天然发生在科学子进程前，则额外阶段必须有正式已审期限/字节/空间记账，不能把它藏到现有600秒之外。未得到此合同前不执行。
1.53GB只读输入不代表1.53GB RAM足够；FP32参数本体为2977486048B（744371512×4的推导），还需框架/激活/媒体/设备空间，实际峰值与依赖资格仍未知。
既有大模型 worker 的固定依赖lock、8GiB观察门、T4身份和四输入数值验收继续独立；controller的1GiB限额不等于云端模型内存额度。

## 5. 必要验收与可先做的下一步

ACCEPTANCE_CONTRACT.json 给出需测试的正常接口/故障契约；不是已跑测试。不得用mock的正向结果给真实provider准入。
先由 runtime拥有者确定可发布的源码仓与正常输入接口/能力版本；若有官方 model mount 的只读schema/help可提供，则按其确切字段绑定，不凭空发明已支持的命令。
已知正式 plan 的 --model-source 仅可作为未来 Kaggle 普通任务参数，当前401期间不执行。Colab没有可直接执行的本功能新命令。
本候选自身只读 CLI 是 --model-api ABS --declaration-only，或 --model-api ABS --model-root OBSERVED_AUTHORIZED_ROOT --max-seconds 120；后者须已有独立正常映射授权。
这些是新候选的接口，不是 hepta-compute 已安装命令；本轮两种都未运行，也未用模型资产读测试消耗云端预算。
根 AGENTS.md faa57cc0db48123e1011f1eb47692cd3bbbcfc3a 已全文重读；新 Python 候选尚未执行测试/just fmt，由 ROOT 纳入后续真实 source gate，旧fmt结果不能覆盖它。
全模型输入、依赖、实际encoder与端到端生成接受状态全部保持false；新tiny四模态合成门是独立实验，不当作大模型准入的替代证明。

## 6. 可核对的公开主来源

- Kaggle/kaggle-cli@f411c226afcb8864fbf9a813b21f011ffffb0d4d，docs/kernels_metadata.md，Git704b4e72d683f9c76c27b2bafcf69fb0c3c7dd28。
- Kaggle/kagglehub@03c1f544fb5e87019f5d77e4fc129455aa573278，README.md，Git15c006846c9e92c9f5e84cfffe41d94ebd1d9bf7；仅共享cache/本地下载区别用于上述推论。
- Linux man-pages getrlimit(2)，https://man7.org/linux/man-pages/man2/getrlimit.2.html，RLIMIT_FSIZE 的文件增长与继承语义。
- 固定官方 model metadata 原件及 SOURCE_CLOSURE.json 中的已安装源原始身份；本次未新发 H 读取，也未把静态源码当现场运行证明。
