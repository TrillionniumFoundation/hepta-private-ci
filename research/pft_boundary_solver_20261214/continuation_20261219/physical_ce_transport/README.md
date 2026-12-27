# Physical CE transport v7 与一次连续管理链

状态：源码候选已冻结，只有本地准入/合成测试及 source ZIP 读回；尚未执行新 provider 或科学运行。旧 v6 完整顶层 17 文件保存在 version_history/v6，原 v3/v4/v5/v6 实际回执不改写。

## 本版闭合的接合点

science v4 只登记固定 cloud-v3 owner/key；五份科学 Python 与 v3 逐字相同。样本、64/32/16 子问题、rho/beta、Q 原门和至多五次同 Q 修正、CE、归一化、alpha/controller 均未改。历史 CPU-v2 准入从旧 v6 protocol 重新计算，与当前 CPU-v3 分开；新 v6 门固定 168 份输入、52 条事件、8 命令、原错误、queued0 观察和同身份 cancelled0 退役。完整 v4 49-event / v5 15-event 历史继续验证。

v7 来源登记分两阶段：申请前固定十个静态成员；一次 create/bind 后仅填 PROTOCOL.template.json 的八个 None 字段，即两份回执各自 bytes/SHA 和四个 profile/endpoint/kernel/client-session 字段。两 receipt 路径、key、run/output、资源合同、所有代码和历史均提前固定。finalizer 深比较其余字段不变，使用 xb/fsync 写最终 PROTOCOL.json、TRANSPORT_SOURCE_FREEZE.json 和 REGISTRATION.json，并读回。半写入不覆盖、不恢复；最终文件存在会拒绝再次执行。

同一个已验证 core 模块先为管理命令提供原 CommandRunner，再进入 main(argv, chain_clock)。没有另起一个会生成独立子进程组的嵌套 supervisor。原 WNOWAIT、leader 保留、进程组观察/清理、pending-signal 与 CommandRunner 六段 AST 保持 v6 原样。科学 clock 在 handoff 单独开始，deadline 同时受科学 1800 秒与全链 2100 秒限制，管理与科学分账。

## 新 key 缺席是实际检查，不是名字推定

固定 key 为 pft-ce-ray-53fa14228509-cloud-v3。外层按实际 account_launcher.py / Journal.path 的规则，从已核账户 state_dir 推导：

- bootstrap/provisioning/SHA256(key).json；
- profiles/SHA256(key).json。

preflight 与 create 紧前各检查一次。每个父目录必须归当前 UID、mode 0700、无符号链接；通过 O_DIRECTORY/O_NOFOLLOW 打开父 dirfd，再对精确 basename 执行不跟随链接的 stat。只有 ENOENT 才算缺席；既有文件、链接、EACCES 和其他错误均拒绝。回执保存两个精确路径、parent device/inode/UID/mode 和 ENOENT。

这是一项有明确时点的本地缺席观测，外层没有持有 bootstrap.lock，也不把它写成对所有其他进程的原子预留或全云 runtime 空清单证明。已固定的 Manager.create 自己在 bootstrap.lock 内查 journal：既有 key 只 reconcile、不再 allocate；确认缺席才先写 admission/唯一 allocation intent，随后调用 assign。返回 rc0 也必须进一步证明 owned_runtime=true、attempt1、runtime_ready、准确 CPU 合同，才允许唯一一次 bind。SDK 选择已有 assignment 得到非 owned 的结果会停在 bind 之前。绑定必须完成且与创建回执同身份，不能拿 server_session_id 代替 client_session_id。

没有适用于任意新 key 的额外原生纯 absence API被挪用；特殊 inspect-unstarted-absent 是另一组固定历史契约，本链不调用它。若原 key 已存在或结果未知，保留该身份和证据停止，不随机换 key，不自动 retry/reconcile/cancel/release。

## 申请前的实际 preflight

连续入口先验证全部十个静态成员，才编译 stdlib core/finalizer。随后完成历史、当前 science/owner、训练文件身份、固定账户与新 key 缺席、目标缺席、wrapper/interpreter/dispatcher、精确 release-map、十二个 control 源、五个 job 模块、三份实际 SDK 源，以及 create/bind 两个只读 dispatcher plan 的核验。还运行一个有界本地 NumPy/SciPy 导入/longdouble 精度检查；不加载训练数组或模型、不求 alpha。所有这些都在 create 前完成。

管理命令仅允许提前注册的两个完整 argv。各有 120 秒 wall/CPU 与 2 GiB 地址空间、1 线程，使用原 owned-process runner。source drift、非零退出、partial phase、unknown 或信号都停止并保存原 key/结果。进入 science 后沿用 owner 120 秒/1 GiB/1 线程。这里没有声称 hard aggregate cgroup 或保证 Colab 分配成功。

## root 的唯一执行顺序

先完成源码审阅、发布和上传，之后才启动连续链；不在新资源已经申请后等待 Git。

1. 上传固定 source ZIP 至任务 ROOT/physical_continuous_v7_sources.zip，核完整 SHA。
2. 使用 UNPACK_ARGV_TEMPLATE.json 的精确 argv 解包。它先核整 ZIP 和 18 个成员，两个目标目录与输出 receipt 必须不存在，全部创建后逐字读回。它不导入 ZIP 成员或操作 provider。不要复用未知解包输出。
3. 使用 LAUNCH_ARGV_TEMPLATE.json 的精确 argv 一次启动。它先 SHA 核 continuous_chain.py。可追加 root 已取得的实际部署 receipt/path SHA 对，不能填猜测值。
4. 连续代码完成 preflight，唯一 create → 唯一 bind → 精确 finalization → 立即同进程进入 v7 supervisor。不要在 bind 与 handoff 间插入外部编辑、Git 等待、额外资源选择或人工重发。

新科学 run=pft-phys-twoowners-53fa-v7；输出 ROOT/physical_ce_transport_run_v7；管理输出 ROOT/physical_continuous_chain_run_v1。任何已有 STARTED/输出/final registration 都拒绝。ROG 旧 owner0 response 只留历史，不复用。

## 本地证据

13 项 transport 检查实际通过，0.346 秒（外层 0.726608102 秒）：实际嵌套历史准入、非零派发反例、8字段、client session、partial/reused/wrong-key/account、半写入、source drift、unknown 不 bind、不 handoff、preflight 拒绝零管理命令、同进程 clock 与 main 参数接合、六段生命周期 AST 等价、严格 ENOENT 与 EACCES/既有 key 反例。管理/科学完成分支均使用标明的 synthetic fixture，不是云执行结果。

science v4 的 3 项实际 coordinator init 使用合成 metadata，通过 0.859 秒：新 owner 接受，旧 v3 拒绝新 owner，新 v4 拒绝旧/未知 origin；没有 worker/cache/model 执行。

source ZIP 另在本地临时目录完整解包，18 成员逐字相等，十静态成员全准入后才编译 stdlib 两模块；重复解包与源漂移都被拒绝。LOCAL_BUNDLE_VALIDATION.json 明确不是 ROG 部署。

旧 5937… 草案只做过本地检查、从未部署执行；在添加严格 ENOENT 后归档于 version_history/v7_registration_draft1，当前最终 freeze 以本页以下身份及 LOCAL_VALIDATION 为准。没有沿用旧 v6 的 43 项记录当成新版本通过。

## 固定身份

- science v4 SOURCE_FREEZE: `9461236022f28011553490237d133b4f1e342e062c7bc1176f2687f175e95a63`
- transport static: `b274f34f223f8629f0e569b286ec055e823abd6646f6323e696a8832cde9726e`
- ZIP: `89532` bytes, `eafb1a2a349c4b935f4db14171ee32e40b222634547a1b0aa9e32852747328f8`
- ZIP path: `/tmp/pft_53fa14228509_physical_v7_deployment_v1/physical_continuous_v7_sources.zip`

最终 transport PROTOCOL/manifest 的 SHA 只有真实管理回执产生后才确定；源码包没有伪造这些值。SOURCE_FREEZE.json 是 science v4 的固定身份，TRANSPORT_STATIC_FREEZE.json 是管理前静态身份，最终动态 manifest 是本轮真实登记后的身份，三者不可混称。

## 结果解释

只有两 owner 的 fresh response 都经当前 request/round/alpha/source/problem 准入，并实际推动 controller，才可报告两节点驱动了求解。create/bind 成功、本地排队或仅 ROG owner0 成功都不等于双节点完成。仍是单独注册的缩减 CE 问题，不宣称全模型解、隐私证明、全局训练加速或泛化收益。

所有失败、原键、源码、packet、command、receipt、provider 状态与成本分账保留。链总 wall/self/children CPU 与各命令、科学 session 是不同嵌套范围，不能相加。初始部署/PTY/网络未完整测量的范围明确保留。
