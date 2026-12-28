# x230：固定 a29 构建与实际 Agentd 生命周期

## 结果与范围

用户指定的 x230 主操作机已从固定 common commit `a29f43b78d28153f4a33b45578d19972d51ea17d`（tree `9568397c73955cf20ca47135b64f85bf74dab6dd`）完成四个 crate、五个目标 executable 的原生构建。随后实际 launcher 完成注册、Agentd 就绪和本次拥有进程的正常停止。全部源码在构建前后保持 clean。

这项资格没有请求教师、没有用户会话采样、没有拟合、没有发行 ModelUpdate 或 PoUW 信用。它证明本机真实可执行入口和明确的生命周期，不证明模型服务可用、吞吐或训练效果。Mac fallback 的后续本地教师接入属于另一套独立资格。

## 原始执行身份

| 阶段 | 原 job | 结果 |
|---|---|---|
| 首次构建启动 | 1a24cde49a2-e37d-14c7e | launch_unknown；保留，不改写为失败 |
| 只读实际状态协调 | 1a24cdfa024-e37d-14c90 | job 目录和新 task root 尚不存在，systemd unit not-found、MainPID=0 |
| 条件构建恢复 | 1a24ce22c3f-e37d-14cab | succeeded/0，输出持久完整 |
| 生命周期 01 | 1a24dd18f23-e37d-153b5 | failed/1：Agent ID 不是 canonical 36-byte UUID，未启动 Agentd |
| 生命周期 02 | 1a24dd6397d-e37d-153f2 | failed/1：输入安装安全检查拒绝，未启动 Agentd |
| 生命周期 03 | 1a24ddb1a12-e37d-1545d | succeeded/0：独立安装后 actual ready + owned_child_stopped |
| 本归档 | 1a24de593c8-e37d-1553b | succeeded/0；只打包固定白名单 |
| 默认本地 Ollama 元数据 | 1a24de5e658-e37d-15543 | 只读观察完成；127.0.0.1:11434 connection refused，零生成 |

条件恢复只在实际观察到原执行不存在后允许一次新启动；未修改的原 runner 以原子 create-only task mkdir 排除迟到的重复执行。原始 UNKNOWN 与条件恢复记录都在归档中。后来的 controller status 查询无法读取初始 unknown job，并不据此推定它失败；controller snapshot 保留该响应，不能替代原生协调证据。

## 构建与二进制

实际命令为锁定依赖的 `cargo build --locked`，选择 codex-cli、codex-hepta-agentd、codex-hepta-infer-worker-host 与 codex-hepta-supervisor 中的五个 binary。使用既有 Rust 1.96.0，单 Cargo job、禁用 incremental、dev debug=0；新 task 的 source/target 与旧资格目录独立。未执行额外 Rust 测试或训练。

| binary | 字节 | SHA256 |
|---|---:|---|
| hepta | 563534568 | e910c0d3808b2906ddbe84bf45245446a6114b4217a0b76223ce3b6d6d4c5b8a |
| codex-hepta-agentd | 494236936 | 8f072d32810b6abc223312ac49be3d4a913549e5d41239d928b26f4b4ea5398f |
| hepta-agent-launch | 48711088 | 04e9dd2a5030b849139ddf0064afcf6eabf17c91257ba46f108486c1a25905c6 |
| hepta-infer-worker | 94825048 | a0b79cedef58590c7543cd8d99624425496d8ce3fc108c7b20141691631d30d5 |
| hepta-operator-self-imitation | 110247704 | 72c3e6defb576385fe71dd0e490eb17b9e2b68d20e87cdfc3d684a592f474351 |

原 build wall 为 1107.764225 秒，child user/system 为 1017.663937 / 83.039004 秒，RUSAGE_CHILDREN 累计 child maximum RSS 为 3654672 KiB；该字段不是所有子进程内存总和。fetch 393.357067 秒、cache copy 34.034509 秒，外层总 wall 1545.018973 秒。源码 checkout、18 个步骤和原 stdout/stderr 全部保留。

CLI 检查只包括 hepta / worker 的 help 和 operator / launcher 的无参数拒绝；后两者 exit 1 是明确预期边界，不被记作成功运行批次。

## 两次前置拒绝与独立安装修复

生命周期 01 的原 stderr 为 `agent id must be a canonical 36-byte UUID`；第二次使用真实 canonical UUID 后，launcher 拒绝不安全的输入安装。实际元数据与第三次安装回执证明 Cargo 产物 nlink=2，而启动器要求独立单链接文件。

修复使用新目录中的 create-only 字节复制，将原 launcher 和 Agentd 各安装成 nlink=1、mode 0700 的普通文件；复制前后核对原文件身份、完整 SHA256 及目的文件完整 SHA256。原 binary、原 source/target、启动器安全检查均保持不变。两个安装结果与原构建 identity 相同，记录见 INSTALL.json。

第三次实际运行中，Agent ID 为 `d010411d-27e1-4414-bd20-6cf5f75ed144`，registry generation=2、spawn generation=1，真实 ready 回执带 process_system_id；退出回执确认 run_succeeded、owned_child_stopped，automatic_turn_retry=false。launcher 全程 60.571663 秒，包含准备、实际就绪、就绪后 3 秒生命周期和停止；外层 69.619920 秒。不能把 3 秒生命周期写成全部启动成本。

provider 只是明确标记的 readiness-only 未查询占位模型。回执中 model_identity_verified=false、final_answer_phase_verified=false；没有复制凭证，没有创建推理或学习 authority。

## 归档与独立复核

RESULTS.tar.gz：125889 字节，SHA256 `d282ec4e8df87146984d6bf610d6a164a314c9d29d5f38843b9fc3f58c793bdd`，Git blob `ed7a8d878ecb515d0c4dccc8e337e234df1bd5ef`。81 个 tar 成员，包括 manifest 和 80 个固定白名单原文件，总原文件 919160 字节。

原内容包括：构建各步骤、条件恢复、三个生命周期尝试、第三次独立安装、三份公开生命周期回执，以及六个冻结 runner/packer 源。没有递归导出 fleet/home、私钥、认证文件、二进制 payload 或用户会话。

根审查对归档全文 SHA256/Git SHA、80 个成员的字节/双 hash、6 个冻结源、18 个步骤关系、5 个二进制回执、两次原拒绝和第三次实际生命周期完成做了独立存储字节复核。审查脚本与结果同目录保存。它没有重新编译或重跑生命周期，也没有从导出 JSON 恢复运行 authority。

独立只读服务观察位于 LOCAL_OLLAMA_METADATA.json；它仅说明当次默认 loopback 端口拒绝连接，不声明 x230 上永远没有可用模型或其他服务。后续按已授权的 Mac fallback 继续接入。
