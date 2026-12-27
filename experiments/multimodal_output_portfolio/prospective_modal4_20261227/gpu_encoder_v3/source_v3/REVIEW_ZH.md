# 既有 FREE T4 的独立 GPU 编码器候选

## 已实现与尚未实际成立的部分

本包是源代码候选，未安装、未下载模型、未加载模型、未运行编码器。全部候选 Python 仅做 AST / compile 检查。旧 CPU 编码器及已部署的 release/profile/hashlock 原字保留。

实际已有 qiqian FREE T4 的专用 provision key、endpoint、kernel 和原 profile fingerprint。`63c872ab-21f3-4adf-9469-4df99c05f9e7` 元数据作业仍 UNKNOWN。独立只读 inspect-key normal `1a2b7525b14-d253-3d635` 和原事件读取 normal `1a2b754be1d-d253-3d65f` 均完整成功；它们不代表云作业成功。六原事件明确首派发异常为 HTTPError，随后状态读取为 FileNotFoundError；原实现未保存 HTTP 响应码或正文，不能补猜。原 IOPUB 第一次读取的 SSH mux 255 与后续固定路径 FileNotFoundError 都保留。未重发 run、未取消、未清空 ledger，也未再申请 runtime。现有 Ledger 的同 endpoint/kernel ACTIVE 门确实包含 unknown；此包不削弱该门。

环境仍缺十份 GPU Transformers 源码的实际完整 SHA 和全部分发元数据。`environment_probe.py` 提供下一次唯一、零模型环境资格的源码。必须先按原 job 正规消除未知状态，再由 root 批准一次探针；探针只产生 observation，root 读原件后另冻结环境锁。当前模板的未知字段为 null，执行批准为 false。选择七窗口前须绑定完整 encoder source identity 与实际环境锁；不能用 CPU pin 或版本字符串替代。

## 实际执行路径

`install_release.py` 将新 22 模块 job closure 和 27 模块 control closure 放到两个独立目录，保留全部 15 个旧 registry 项，再原子发布新增的第 16 项。原 dispatcher、账户配置、profile、ledger 和凭据文件不改。新 map 必须与实际旧 map 的全字 SHA 比较；若有并发修改就拒绝。恢复仅允许从本包的 exact 新 map 回到完整旧原字，不能覆盖其它后来版本。

五个 adapter overlay 只增加明确的新协议分支。`account_launcher` 把新 task 绑定到已经拥有的专用 provision key；旧 task 继续要求原 hc-derived key。新 resource contract 绑定原 endpoint/kernel/client-session/profile。`owned_gpu_cli.py` 通过原正常 scoped `hepta-colab-account qiqian --provision-key ... run` 调用 submit/run/status/fetch，不调用 create/bind/release/restart。独立独占 INTENT 早于 submit；响应未知时 collect 只恢复原 key/job，不再次 run。

旧 manage stage-inspect 的兼容适配只扩展新 control 读取旧已注册 job 的准确 source pair。新 GPU job 显式拒绝该旧 stage-inspect ABI，使用自身正常 run status/fetch。原 unknown 元数据 job 仍由其原 runner 路由；新源不替它形成终态。

`prepare_public_inputs.py` 仅消费 root 已验收的七窗公开产物，把原 28 observed 字节、两个公开 manifest、GPU binding 和源码包构成 32 个固定文件。原 manifest 逐字保留，平铺传输映射单列。无 private target 路径或正文；`observation_source_identity` 是 payload 集合 SHA，不冒充 Memory.packet.identity。

## 新资产门与实际资源含义

旧工作文件 128 MiB 不够放 `model.safetensors`。新合同公开声明模型输入单文件 2 GiB，15 个固定 revision 资产共 1,525,810,627 B，其中权重文件 1,488,915,288 B / `197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79`。这是新增资产能力，不拆分、不隐藏、不改旧门；模型本身不作为结果 artifact 导出。

只从原固定 Hugging Face revision URL 取得整文件，最多 15 次初始 GET、每源五跳已声明 HTTPS redirect，共不超过 90 HTTP 请求，零重试。每块实际返回先保留，整文件 SHA 与源长一致后才准入；失败前缀保留在本任务新 owned model 目录。无 token 获取、无其它账户、无替代镜像。访问权限或速率不足就是保留的实际失败，不能预称可下载。

| 部分 | 固定限制 | 限定 |
|---|---:|---|
| 原绑定父 profile | 3600 s / 128 MiB artifact / 8 MiB 每流 | 原字不变 |
| 新一次父任务 | 1560 s | preparation 900 + science 600 + publication 60；不是成功保证 |
| 资产准备子进程 | 240/250 CPU s，1 GiB AS，2 GiB FSIZE，64 fd，1 CPU，nice 15 | 0 model loads；初始实际 free >=8 GiB |
| GPU 科学子进程 | 550/560 CPU s，600 s wall，128 MiB FSIZE，128 fd，1 CPU，nice 15 | CUDA 虚拟地址空间不设错误的低 AS 门，保留实际继承 AS |
| GPU/RSS | Torch allocator fraction .75；leader RSS 8 GiB 每 0.1 s 观察 | 非 cgroup、非全进程族瞬时上界，非硬 GPU 内存限额 |
| 完整保存 | raw CAS 88 MiB + graph metadata 8 MiB；science ZIP <=100 MiB | 总 artifacts（包括两流）仍 <=128 MiB；每流 <=8 MiB |

每调用在进入算子前预留本角色完整返回容量；返回值先完整保存、readback，再检查接受域。若实际返回或全 28 次超出声明容量，则停止并保留前缀，不能自动扩容或删隐藏状态。源码没有已测吞吐/峰值保证。

## 编码语义及 GPU 差异

原架构 EmbeddingGemma2Model / 744,371,488 parameters 和固定 15 资产不变。保留 TIAV 顺序、原 Text/Image/Audio/Video processor 参数、attention-mask mean pooling 和 L2 normalization。新环境候选 Python 3.13.18 / Torch 2.14.1+cu130 / torchvision 0.29.1+cu130 / Transformers 5.24.1 / NumPy 2.4.6，与旧 CPU 3.12.3 / 2.14.1+cpu / 0.29.2+cpu / 5.19.0 不同。新环境实际文件锁待取得；不主张 CPU/GPU 逐字相同。

GPU F32 / eager attention / autocast false / TF32 false / deterministic algorithms；明确保存 28 次 CPU→CUDA 传输。四个角色各 28 attempted/returned/retained：processor、input_to_cuda、model_forward、pooling。28 fresh forward，实际 towers 应为 language 28、vision 14、audio 7。输出 28 对，每对 768 raw +768 unit F32 little-endian，6144 B，分别保留两半 SHA。完整返回应有 372 typed records。实际 model loading diagnostics、processor/hidden/mask/pool tensor 全词、所有输入请求及实际返回均保留。

GPU 不做七窗口的解码，因而不需要新增 PyAV/ffmpeg；原桌面 producer 使用其独立 PyAV 环境。禁止在 GPU 侧再次读取 CSV、媒体或目标。依赖安装当前为零，版本不符先修独立合同，不偷偷 pip 升降级。

## V3 的三项独立修订

V2 全部原件与 `9523c767…` manifest 保持。V3 的 GET 前门分别绑定真实 `sys.executable=/usr/bin/python3` 与 resolved `/usr/bin/python3.13` 的完整 6,536,120 B / SHA，以及 Python 版本。零模型环境 probe 返回这五项真实字段；准备与科学准入都核同一个实际环境锁。preparation 原返回保存入口别名和完整 resolved identity；ROG 后验只比对原件与固定合同，不在 ROG 上解析 GPU 路径。

ReturnStore 创建 root 时先同步 root 与祖先目录；每个新子目录同步自身及其父目录，每个文件在写入、file fsync、完整读回后同步父目录。只有以上全部返回才发布内容条目或 `durable=True/namespace_synced=True`。目录同步失败不返回 ACK，失败前缀保留。close 已写字节但目录同步失败时保留 best-effort CLOSE_FAILURE；实际消费者始终还要求 normal 与 PROCESS 成功，不能仅凭 CLOSE 文件存在推断关闭成功。

本地 observer 是新的明确预算，不修改云计算额度：execute 的两次 CLI 请求上限为 90 + 1740 s，总工作门 1920 s、normal 1980 s；collect 最多 inspect-key 90 + status 90 + 九份原件各 180 s，总请求上限 1800 s、工作门 2100 s、normal 2160 s。每次调用按实际剩余额度再缩短，另留 15 s 本地终止/回收与 30 s 原件收尾；本地 normal 外再留 60 s。出现本地观察超时仍不推断云端已停，不重放 run。fsync 或 OS 卡顿可使收尾失败，预算不保证成功。

纯资格改为 13 组：原十组未执行，新加 G11 capture 父目录 fsync 故障、G12 close 目录 fsync 故障、G13 invocation/resolved 五字段独立拒绝。它们仍只是待 root 发布执行的候选，0 fixture/model/SDK 运行。实际科学仍是原 28 forward、112 角色调用、372 typed captures；目录同步与新增小元数据另计，不伪称零 I/O 成本。
