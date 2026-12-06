# Operator Stage02：三轮原生失败与独立输入预检

**本归档不是整套 native operator 通过报告。三轮 Linux attempt 均失败；原授权的 8 输入纯预检独立通过。没有真实用户训练、自动采用或 PoUW。**

## 精确源码与运行身份

产品基于 stage1 4898e02771ede026100366370cebffc6999f9b78（其后 5d2dbbb122a9c834beaff6936aa2b4659439086f 仅补资产登记和证据），叠加已发布的 CurrentCut 精确三源及本次 operator 24 路径。最新 24 路径清单 Git blob 为 3b9a3ceda7b645592a1060db944d8306a10889b1；其中有组合核对所需的相同字节，不能把 24 当成 24 个全新改动。四个 neuron ColdRoute 文件继承自 stage1，未被省略或退休。

三轮均使用原 shared Rust lock、固定 Rust 1.96.0、原 target cache、一个测试线程、零 retries。实际 just test 命令和 source before/after、CPU/墙钟、stderr 全部留在归档。每轮 source_changes_during_run 与 unexpected_changed_paths 均为空。未运行到 scoped fix/fmt，也没有在 fix/fmt 后重复测试。

| 原 attempt / job | 实际结果 | 合成 provider HTTP 请求 | 解释 |
|---|---|---:|---|
| attempt01 / 1a24bcd4247-e37d-14077 | 编译失败；没有运行测试 | 0 | 存在旧 neuron shared-target artifact，同时 fixture 错用 Sha256Digest 的 parse 构造。 |
| attempt02 / 1a24bdbc13f-e37d-140bf | 真实重编后运行 2 个测试，0 pass / 2 fail / 0 skip | 12 | binary 第一 success 子场景通过完整本地路径；后续 wrong-endpoint 子场景在 authority bootstrap 提前拒绝；另一 test 创建目录缺少父路径。 |
| attempt03 / 1a24bf041a2-e37d-141c5 | 真实编译完成，2 个测试，0 pass / 2 fail / 0 skip | 0 | 两个用例均在等待 Agentd AppServer socket 时超时，未进入本轮 teacher/Memory 路径。 |

attempt01 的 cargo metadata 与 just bazel-lock-update 分别成功，后者 27.563 秒且没有锁文件差异；test 命令在编译阶段以 101 退出，400.385 秒。attempt02 的 test 命令共 593.159 秒；Nextest b7f917c9-2531-4381-810e-04ea40a919b1 的测试体 52.445 秒。attempt03 的 test 命令共 400.945 秒，Nextest 7ee36e1c-8d11-435e-ae9a-66c928f1c6f9 的测试体 84.466 秒。原外层开始/结束、快照 I/O 和子进程用时各自保留，不能只报测试体而省去构建成本。

## 缓存缺陷：有源码，不代表使用了该源码的 artifact

attempt01 的四个 ColdRoute 源文件与已发布 stage1 的 blob 完全相同，neuron lib 的 export 也存在。旧 target 的 production neuron dep-info 却没有 route，日志没有本次 Compiling neuron。独立 copy 保留较早 mtime，而共享 target 中另一 checkout 的旧 rlib 较新，造成 Cargo 复用错误输入。

修复在持有原 lock 的私有 checkout 中刷新所有已核验 regular repository source/build-input mtime，不跟随 symlink 到外部，不删共享 target；完整前后内容 SHA/mode 相同。attempt02 日志实际出现当前私有路径的 Compiling codex-hepta-neuron。归档后再次在原锁下记录现存 artifact/dep-info：production d2d4ff0f40205993 的新 .d 包含 route，其 rlib SHA-256 为 c245742b202e33c2a86010697b23ad860585befcee976085a37abeb6743f7be6。其他旧 .d 仍有不含 route 的版本，全部区分保留，没有删除后伪造干净缓存。

POST_RUN_ARTIFACT_BINDING 是运行后的观察，不能替代没有在启动时记录的可执行身份。每次原 runner 已单独记录实际 Codex helper 的启动前 SHA；独立纯预检也对 operator binary 做了前后相同 hash 检查。

## attempt02 第一 success 子场景确实做了什么

该子场景的原 stdout 记载 attempted=6、paired=6、training=5、retention=1，正式同用户 FinalUse=true；Memory/ModelUpdate 原 consumer 实际运行并生成 candidate，strict journal 只读回查相等，Memory 在同进程关闭后以保留 CurrentCut 新开 generation 成功。测试随后实际核对签名、nonce、payload 关联，并拒绝原 --config 重放而没有新增 provider 请求。

candidate 的 generation=2；实际训练 receipt 记录 elapsed_micros=2023、executed_steps=8100、peak_working_bytes=529616。candidate_adopted=false、pouw=false、independent_usefulness=false。

这些是成功的子场景证据，不能转写为整个 native_operator_binary test 通过。Memory close/open 时 registry、clock 和 frontier 对象仍在同一个宿主进程中，也不能称为整机断电或联合回滚恢复证明。

## 未解决的真实拒绝

wrong-endpoint 子场景原 result.json 的实际错误为 “cognitive recovery access denied: current-cut Memory authority rejected: Unavailable”，attempted=0、paired=0。它没有到达预期 typed endpoint issuer gate，因而没有 issuance-after-00.json。原 fixture 的 ENOENT 后来改成保留这一原始拒绝上下文；没有把更早拒绝当作 endpoint gate 通过。

只读 postmortem 保留了原 registry lease/revision、clock floor 帧和 Memory CurrentCut：Memory external Current(seq2) 已实际成立，错误出现在 initialize_absent 最后的 open_current。原 registry grant 当时是一小时寿命，而不是明显过期。现有信息仍不能唯一分辨 registry poison、clock sampling、floor CAS/I/O 或 clock finish 的具体拒绝分支；原进程已退出，不能补造其内部状态。

没有为“诊断”再次调用 now_unix_ms，没有重新创建旧 custody，没有降低 2 秒 skew 门槛，也没有重发原 owner scope。后续 Mac 新 scope 即使成功，也不会解释这条原错误。

另一 test 的 ENOENT 则已精确定位为 nonrecursive private_directory 缺少 memory 与 memory/agents 父目录，修正只补这两级 0700 私有目录。attempt03 在更早的 AppServer startup 处失败，所以没有验证到这项后续流程。

## 宿主压力与范围

attempt03 保留的独立资源快照观察到 cargo 在 D-state、wchan=folio_wait_bit_common，I/O pressure 明显，而该时刻磁盘空间、inode 和可用内存充足。这是宿主环境的真实证据，但不是 attempt02 某个 clock 分支的因果证明，也不能排除其他 startup 原因。

原 attempt03 以其原 job ID 得到 failed/exit1/output_durable+complete；随后原 lock 释放。没有杀掉或换 ID 重发其测试。Mac 资格使用新 common source、独立平台 cache 和新 runtime scope，结果单独归档。

## 独立完成的 8 输入纯预检

同目录的 linux_pure_input_preflight 证据来自 job 1a24c02a4eb-e37d-142a7，child=0，0.706655 秒。使用原预冻结 input b44c2807a0f3686d378530981730b5ef720aef3a 的原 SHA-256 10bdc262dccf61e1df3707565b2a726adf815a993249d42ec3657ef4822b7735，只替换六个公共任务字段；runtime 元数据来自 synthetic fixture，socket 明确不存在。

实际 --validate-config 返回 planned_tasks=8、distinct_q24_inputs=8，并通过整批 issuance frontier 容量预检。运行前后 run_root/custody_root 均不存在；provider_calls=0、authority_created=false、live_endpoint_verified=false。实际 binary SHA-256 8c29966be2225be0bd9c490aac45f9fac5f092fc1d235adf01c1d2b2a2bff0df 前后相同，24 源 SHA 全部匹配。

它只证明该批输入和容量的纯预检，不取消 native integration 失败，也不证明实际 endpoint、真实 teacher、训练或采用。

## 归档与私密材料

native-qualification.tar.xz 共 3,314,380 B，SHA-256：

899241be1c9df5ebb949ae4b0b05dfd8de0a9d84c0430a3d84cc12191b700b66

Git blob：

c7c9a0e5b652e837080611f8ff511ee28c782d69

原只读归档 job 1a24c01693b-e37d-14296 成功退出 0，258 个 regular members，包含三轮失败、缓存调查、完整 source before/after、原 stdout/stderr、原 postmortem、最终 30 份源/锁文件与所有原 runner。导出明确排除两个 32 B issuer-secret.key 的内容及一个 FIFO，只保留密钥文件权限、hash 与公开验证所需材料。archive 逐成员读回核对原 observed SHA，无重复成员、key 或 auth.json。

本机 signing key 没有上传到 Git。该归档只含合成 provider 资格；真实 Mac 的原 request/terminal/output/capture/evidence 与 custody 应始终留在原机，只导出明确安全的摘要和 hash。

本归档超过现有 512,000 B blob policy，应登记这个精确资产路径与理由；不能改阈值、删失败或把队列中的 CI 称为通过。
