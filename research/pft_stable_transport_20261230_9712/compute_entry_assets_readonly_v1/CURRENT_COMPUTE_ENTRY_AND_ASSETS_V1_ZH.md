# 当前 Colab / Kaggle 入口与既有资产：有界只读核查 V1

## 结论

本轮确认 ROG 上确实安装了 hepta-compute、hepta-colab-account、hepta-kaggle-account 三个正常入口；hepta-compute --help 已真实、独立、正常退出。当前会话没有专用 cloud/compute MCP 工具，插件目录检索也未找到对应插件，这两点不能再被当作正常 CLI 不存在的依据。

原成功 KL 比较任务的结果归档仍在。对同一原路径的新 file_info 返回的完整 SHA256 与原收取身份一致：31,448,929 B，5ccc579ee8c3f1600025108fe8cd1739d1971b5d7203a48047c1420b42f6ed2b。原索引记录其中包含 PARENT_NEW32、V3_NEW32、KL_NEW32 和 KL_PATCH。因此已有 hidden/logits/补丁的后续只读工作可以引用这份原归档，不必重新生成这些数组。本轮没有解码或重新审计它们。

成功 KL 任务中的 checkpoint 获取确实完成，且任务退出前又完成全文件身份核验：model.safetensors 为 28,143,920 B / 116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1。它与更早仍为 UNKNOWN 的 fetch 是两个不同请求。当前证据不能把此次已成功获取改写为 UNKNOWN；也不能由“当时获取成功”推出“现在已有可访问的 checkpoint 副本”。原结果明确不打包 checkpoint，云任务已停止，资源 release confirmed，目前尚没有经正常读取确认的保留模型文件位置。

## 1. 本轮实际做过什么

只启动了两个新的短时、只读入口发现进程：

| 操作 | 请求限额 | 新终态 |
|---|---|---|
| /usr/bin/which，三个已由仓库文档明确命名的入口 | 1 CPU quota、128 MiB MemoryMax、10 s timeout | exit 0；stdout 130 B；stderr 0；完整持久终态 |
| 已发现的 hepta-compute --help | 1 CPU quota、256 MiB MemoryMax、15 s timeout | exit 0；stdout 1,972 B；stderr 0；完整持久终态 |

每个操作均只有一次 process_start；各按原 job 身份读取一次 status 和日志。请求摘要、稳定 key、终态及精确日志身份见 CURRENT_OBSERVATIONS_V1.json。实际 CPU/RSS/全进程 wall 未被这些回执独立提供，均保留 null；不拿工具往返耗时充当进程成本，也不将申请的资源限额当作独立测量结果。

本轮新云 evaluate、plan、execute、collect、模型获取、模型加载、forward、NPZ 解码均为 0；旧 UNKNOWN 重放为 0；没有扫描 Library。另有一次读取 base 生命周期源码的 h.view 超时，已原样保留为未取得内容，没有反复重试，也没有从超时推出原任务或文件不存在。

原操作日志属于新读取的历史终态证据，而不是本轮新运行了历史科学任务。历史 provider 费用、物理网络流量、服务和文件哈希的完整 OS 成本没有因此变成已知。

## 2. 已部署入口与准确合同

三入口均先由 which 得到真实绝对路径，再经 file_info 绑定版本、binary_read 完整读取，并独立复算源码 SHA256。公开包仅给 basename 和身份，私有部署路径另交父代理。

| 对象 | 字节 | SHA256 |
|---|---:|---|
| hepta-compute | 470 | 26bb41693eac8fafa188d1eb737efb6bedc63b1a3b9e11af7e43ce4f95a73dd8 |
| hepta-colab-account | 1,025 | 0c8c88319c00947a5764a4055378e81257ec9c05462c4b335dac0540cee48f75 |
| hepta-kaggle-account | 1,309 | 514920509cb8a4f45a8871bf6abe1badbb6b20dd62d3127fa1c363a6d380c053 |
| compute bootstrap_fixed.py | 4,618 | da2aa3d65a4c3c34670bb8e4eb13b42923549e913d301e08a008f91e5eba27f0 |
| 当前 scoped_cpu600_dispatcher.py | 13,258 | f90a3ffc453eceda1a9d6b40d7b7e38e0a99a1263d48a9a31e3da68565a2a822 |

compute 仍委托已观察的 v24-cpu600-current-contract-282018-v2 发布。当前 adoption 和 base 的完整文件哈希分别仍为 577806530f4428a47b3fd2e6349cbfc2584a4951ec94e4228d194c260e15de2d 和 63ec061e19a68196d5fa691f6f81b85565a27551aaf1a5bf987bacc4e8da902f。它们与此前已审的对应字节一致；本轮仅再读 parser/main 的明确段，不宣称又完整审阅了 144 KB base。bootstrap 完整源码会先校验固定的 26 文件 roster；真实 --help 成功与这条正常入口控制流相符。

当前 Colab wrapper 加了一条精确 scope 的维护分派，其余参数委托保留的正常 dispatcher。此处没有执行该维护分支、没有读取该 scope 的账户配置，也没有安装或激活任何新发布。不能从这份 dispatcher 源推断当前账户有容量。

已完整读取的当前 adoption parser 333–377 和 main 380–418 明确规定：

- evaluate 接受 --provider、--account、--accelerator cpu/T4、--timeout 和 --json。
- plan 另需 --request-id、--source；明确冻结 artifact、私有输入及命名资源 profile。
- execute、inspect、collect 都使用原 request-id；collect 的 max-bytes 是其收取预算。
- JSON 正常结果与异常 code 分支由当前入口输出。
- evaluate 对应实时 provider 观察；历史 job 行不替代当前资格。
- 只因帮助中列出了命令，并不能宣称认证、容量、目标 profile 或 SDK 请求当前一定成功。

实际帮助原文见 CLI_HELP_V1.txt。公开源码参照为 hepta-runtime 固定 e8ae5b5fd2dbf8ced7c7a443581cf4556198efed 下 tools/cloud-compute 及 router 文档。那些文档表明代码发布与部署激活有区别；本轮以真实已部署入口证据补上了这一缺口。

## 3. 原成功任务与模型保留问题

本轮读取并独立核验了原 OPERATOR_RESULT.json 全 37,824 B 和原 router-receipt.json 全 12,983 B；后者私有原文不加入公开包。原 router receipt 同时保留：

1. provider 为 Colab，原正常 profile 为 public-ml-600s-work1g-art32m-v1；
2. 唯一 provider submit_attempts=1，科学 source SHA256 为 3b987362a191bdf6d7a9b6d41798177592d376f9d192eff8d5e487ba2cfc0097；
3. observation/run 都为 succeeded、cloud_execution_stopped=true；
4. release phase=released，状态 COLLECTED；
5. 收取的文件 roster 只有 OPERATOR_RESULT.json、RESULTS_ARCHIVE.zip 和正常 stdout/stderr。

正常任务完整 source.py 当前仍为 156,157 B / 同一 3b987362…；本轮完整读其 main 范围。445–446 行把工作目录定义为 Path.cwd()/TASK_DIRECTORY，并将原模型放在该目录下 cache；549–552 行对 cache 中各资产做最终完整身份核验。整个 main 中没有把 checkpoint 放入结果归档的步骤，receipt 的 checkpoint_in_result_archive=false 与完整 artifact roster 一致。

因此存在两个不同的问题：

- **已确定的历史事实：**该成功任务当时获取并使用了完整固定 checkpoint，结束前再次通过原 SHA。
- **当前仍缺的事实：**释放后原云工作目录是否可通过正常原身份接口读取，以及是否有已持久化的另一个 checkpoint 副本。

原 receipt 记录了 provider UUID 和 remote_dir，但本轮没有把 remote_dir 自动当成已验证的科学 CWD，也没有尝试用 SSH 猜测访问 Colab 文件系统。既有 source 只直接证明“科学 CWD 下 task/cache”的关系。release confirmed 不足以证明文件一定被删，也不足以保证它仍可读。

若正常原身份 inspect 能进一步提供仍可访问的保留文件入口，才可在原文件版本和完整 SHA 再核验后复用 checkpoint。现有 archive 的既定 roster 不含 checkpoint，不能冒称从该 ZIP 可以取出模型，不能通过修改旧请求的 artifact 清单来伪装一次原收取。若没有这样的保留入口，则后续新 88-forward 协议应独立冻结所需模型获取及费用；它不是重放已完成的 152-forward，也不是替换早期 UNKNOWN key。本轮未派发其中任何步骤。

## 4. 已确认可恢复的结果资产

下表成员身份继承原 OP 和已封存原 ZIP 索引，当前新的整包 SHA 读回证明该同一归档仍在；本轮未对单个 NPZ 重新解码。

| 原归档成员 | 字节 | SHA256 |
|---|---:|---|
| science/science/PARENT_NEW32.npz | 6,456,106 | 1d771654b9207b8e17618354ee55a37243167324dc8c0dd7f64f20110da6e112 |
| science/science/V3_NEW32.npz | 6,456,106 | 639e9a118c3bc0e0003c86f0287b5281a2dcfd6a30be65fc6708c31746ac4643 |
| science/science/KL_NEW32.npz | 6,456,106 | e63562948940b22828bf18c915b38cb5b84689fd6b00bbbe9a53848cf4d5d511 |
| science/science/KL_PATCH.npz | 3,658 | 26d7738be009f7c03672f08719ff049cebaf081bb384620871ed09f8db40d94b |

这些是已经暴露过的原 32 点。恢复文件不会使它们重新成为独立测试集，也不新增泛化证据。

## 5. 最短的正常推进路径

现有数据分析的最短路径是直接在已确认的 ROG 原归档上，使用已审且有界的新只读程序；若确需复制，使用正常 pinned binary_read/原文件接口，不重新生成 hidden 或 logits。新的模型级检验可先使用本轮发现的正常 hepta-compute 入口执行：

    evaluate --provider colab --accelerator cpu --timeout 600 --json

这是一份尚未执行的 argv 建议。先保留真实完整 evaluate 结果，再按结果选择一个新冻结请求；不从旧 COLLECTED 状态推断当前 ready。若 Colab 无适合资格，Kaggle 的同一正常 evaluate provider 参数为 kaggle。不得以新 key 重放不明旧请求、绕过 ownership/private-notebook 拒绝或自动轮换账户。

已有当前工具 h_weight_linear_forward 的合同确实支持完整 SHA 固定的 safetensors 单层顺序 F32 点积。但本轮没有找到属于本任务且处于 controller workspace 的现成三行 safetensors 或 native artifact-id，没有调用它。即使今后接通，它也只核对应的固定 head kernel，不能替代 88 次完整模型检验，不能把 Rust 累加次序当作 Torch 的同一数值合同。

## 6. 保全与阅读边界

READ_IDENTITIES_V1.json 精确区分完整源码、完整 JSON、哈希元数据和局部源码阅读。CURRENT_OBSERVATIONS_V1.json 保留原资产身份、新只读 job 终态、未取得的成本及唯一源码读取超时。没有把目录枚举或文件名存在称作完整审计。

本包仅公开有限元数据与报告；私有部署绝对路径、账户别名、provider endpoint/session、原 router receipt 和完整 H 响应不进入公开 Git。原私有回执仍在已配置 host 的正常 durable job/files，以及本代理 store；离线期间不虚构已保存 Library。公开文件作为既有 Git 项目研究记录存入未引用 tree，由父代理审阅后统一提交，本文自身不改 branch/ref。
