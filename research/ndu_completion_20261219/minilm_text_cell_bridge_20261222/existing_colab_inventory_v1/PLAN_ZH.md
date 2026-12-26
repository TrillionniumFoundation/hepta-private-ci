# Colab 既有账号 inventory：原13资源路线的有限查询

状态：source-only。只交两份 Root 可审请求；本 agent 未运行 H、CLI、网络、认证、分配或模型。

## 为什么选 inventory

已保存历史三账号 qiqian/sunfo/tomas 的 manage readiness 都返回 ready，但原 manage_colab.py 的 Manager.readiness() L701–706 仅在 Backend 认证后返回固定布尔与 resource_profiles。它不查询 allocation 或容量。S07 Backend.inventory() 则读取 consumption、assignment 列表、subscription、runtimeSpecs。当前 host_list 缺云 SSH alias 不排除此原 provider 通道。

后来的 qiqian Colab AUTH_KEYRING_LOCKED 和 Kaggle refresh HTTP401/UNAUTHENTICATED 都保留；Kaggle remote_effect_unknown=true 的请求不重放。本包仅用已观察为配置别名的 sunfo、tomas，各一次新 inventory，不替换或重放旧科学请求。

## 精确边界

REQUESTS.json 给出两个独立 H300/512MiB/CPU100/nice10 的原 launcher argv。原 wrapper 校验 dispatcher 和 Python，dispatcher 按当前 release-map 的 manage control 完整源码闭包验证后执行；没有 guessed help、任意 Python 导入或替换 provider。H300 是外部整个进程上界；原 tokeninfo 20 秒、REST 连接/读 10/25 秒及 SDK 45 秒不是总耗时保证，不能据此推断成功。

S08 launcher 可能创建本账号既有 state 目录；S07 Backend 通过 S09 authorize 使用正常缓存凭据，可能按原 SDK 刷新并持久化。因而这里的“只读”只指远端资源/会话 inventory，不保证宿主零写。无交互 authorize、无浏览器、无 keyring 解锁、无 credential/config/route 替换；agent 不读或输出 secret 值。若 keyring 或缓存认证拒绝，保留原失败，不重试、不换 credentials。

S07 对输出已有安全投影：assignment 只含 endpoint/variant/accelerator/shape，无 runtime token；日志/异常输出被捕获。合法 account_email/expiry/scopes 可能出现在原 account 部分，Root保留原输出，不将其当 secret token。没有理由另调用 quota/refresh 或查 unrelated account。

## Root 的判读

完整保留原 H 状态、stdout/stderr 与双 EOF。检查顶层 observed、account authorized、assignments/consumption/eligibility/subscription 各自状态；其中一项 unavailable 不被另一项成功掩盖。assignment 非空只证明当前账号可见资源，并不授权采用别人 kernel，也不证明该资源为本任务已绑定。若已有本任务 journal/profile 对应 endpoint，仍须按原 Owner 与任务 identity 核接。若只有 eligible 或 balance>0，只说明候选资格，不是已分配 RAM/磁盘。

若有当前合法已绑定会话可用，优先按原 profile 继续核原13的编译时间/内存/存储、传输上限和原源码/toolchain/runtime身份；不把 private-owned-encoder cpu1560 名称等同原 H1800 的资源合同。若没有，继续 desktop tmpfs build→ROG integration 路线，不降低原 12GiB floor、8GiB H 内存或 8+4+1 科学操作。

本包没有改变原科学源/Owner/账户/路径，没有执行新操作，没有普通 ref 写入。所有 actual=null。
