# 377 只读核对五次采用历史的测试层构建

以下步骤重组并校验压缩包。原始说明附后。

~~~sh
sha256sum -c SHA256SUMS
cat part*.b64 | base64 -d > receipts377.zip
echo "81303c476e7cb7e55480bf2dcdb041aae0be10094f774a932150f7d7d35d6231  receipts377.zip" | sha256sum -c -
~~~

# 本机普通请求的接收版本对照与五条历史记录复核

## 证据范围

[已验证] 在私仓 604bf9533914a5105f2316c4b2e32305a36a52ff 上，#366 与 #370 运行相同的 ordinary_turn_reopens_completed_checkpoint_after_dispatch_hold。接收程序分别来自 00c9be7e1f92415f6c8d7b52ccc6c1e1252b4f5c 和 b5e33203c90f14a7af3d73fd6325162eb82d607d。两次会话都使用夹具 878b8f9bbdd03b642ff9745283126232fa83210e。它们是同一脚本的两次本机复验，不提供两个独立请求方或两条新盲题。

pair377.py 对照原始接收侧记录、控件状态、任务回读及原生退出信息，从测试源码提取双方引用和回读常量。两次各 13 个 CLI 返回跨版本逐字节相等。初始化另列，只有 source 字段不同。新轮校准与正式配对的 14 份原件一致，只有正式配对记录验证了中继绑定。66 个调用方标记只在第 51 项剩余毫秒数不同。原生运行时间 306.15 与 306.44 秒均包含测试的本机冷却时间，不作性能比较。

|证据边|核对条件|剩余边界|
|---|---|---|
|初次成功与本地投递|b04_pon_stage_tests.rs 88–104 从成功的原 NativeRunRecord 计算 run ID。276–350 核对已重开记录、独立测试许可、两次效果调用的同一收据以及恰好一次本地投递|该引用是预先给定的 474 字节，本机接收器不接收完整的推理记录。保留摘要只能证明当前投递内容与夹具相同|
|随后使用|将源码 WIRE、REF_SHA、REFERENCE 和 report.reference_sha256 对齐。逐件核对 57,412 字节任务包、配置、清单、块与输入摘要。与 Rust 固定的 PRE、SUBMIT、COLD 比较，校验每轮三个会话绑定|首次和下一请求的物理记录均无 native capture。原应用源码确保后缀进入下一请求，无法据此收集外来使用者的任务意图|
|持久读取与撤销|核对 provider 请求保持 5 条，第 4 和第 5 条被拒时已有终态保留。任务深度 0，前缀深度 1。每轮两个 submit 的五个 authenticated 状态计数均为 0|每轮 11 份 packet-status 都无 accepted_task，且没有授予执行、确认或最终性。主机本地的独立读取子进程不构成外部运营域|

[未解决 / 纯概念] 合法的 RetainedModelNextUse 需由 LearningIteration 接纳。学习记录须满足共同原主体、Agent 与 Cell、不同 run、前一选择、一致保留模型、检查点、已提交步骤及任务所有者发布。这里的固定引用、轮次本机许可、CLI 存储结果或测试标记均不能代替该发布。第 4 条只有派发前缀时仍保持未决，成功的读取来自另一份已有终态的检查点。

## 可选增量

本包中 candidate.json 是格式化和应用补丁后的原始快照，built 与 ran 描述生成补丁当时的状态。后续编译结果独立保存。local-use.patch 仅针对上述私仓父树中的 codex-rs/hepta-agentd/tests/b04_ordinary.rs，候选树 779b01c738e557331902d1449fa17dca54457012，单文件 Git blob 7d311d45dac9c0aa6d00470dda583d23074bd60c。补丁在现有 Checkpoint 路径中额外要求 HEPTA_B04_LOCAL_RECHECK=v1，默认不执行。它只在撤销后由原所有者已有的只读 owner_view 逐一核对五项原记录、请求与派发见证、线程与轮次、原生终态关联以及各自代次，保留原有断言和权限。检查在来源被拒后进行，不将旧回复交还被撤销的调用方。唯一新增标记是第 63 项 B04_LOCAL_RECHECK，禁止将原本 66 项的记录改写成新轮。

[已实现] 依据 374 的同树源码核对器及五个直接依赖文件离线复算。复核命令假定工作目录即证据目录，Python 3.11+。

```sh
sha256sum -c SHA256SUMS
python3 -IBO pair377.py
python3 -IBO test377.py
python3 -IBO checkbuild.py
python3 -IBO pair377.py --sources "$JOINT357" --evidence "$VERIFY370"
```

最后一条需要已授权且未变更的原暂存树与 #370 封包。没有原件仍可用前面三条独立复核脱敏记录和 Git 目录关系。原联测返回正文不随本包分发。pair377.py --require-external 始终保留外部采纳未证状态，预期退出 3。on67.py 单独验收未来的真实 67 行记录，不使用上述两次历史记录补写新断言。

```sh
python3 -IBO on67.py --record "$RECORD" --job "$OUTER" --build "$BUILD_RECORD"
```

这里的 OUTER 是外层原始运行收据，要求 state、exit 和 output 里的程序摘要及调用方退出均一致。BUILD_RECORD 是成功编译回执。只有实际取得对应原件才可增加新能力结论。此工具不给予业务权限。

## 单项测试程序构建

[已验证] 独立暂存树核对 24,499 项，初次物化 10,923 项，随后按 includes.json 补齐编译输入。沿用 Rust 1.96.0 和父树 Cargo.lock，采用受控环境的离线 Cargo 缓存，解析出 1,403 包，三项 Chain 依赖仍锁定 878b8f9b。命令 just fmt --base HEAD 及追加 --check 均通过。前一轮默认离线缓存缺少 decancer 3.3.3，metadata 返回 101，切换到原联合树使用的缓存后通过。仅创建独立目标目录，未在原工作树或原测试目录编译。

首轮使用复制后的构建缓存，CMakeCache 仍关联旧目录，aws-lc-sys 失败。只把新副本的旧 CMake 输出暂存后重试，遇到内存盘用户配额 122。将本任务中间文件移至独立持久目录后续建，第三次发现稀疏副本漏掉 hepta-fleet 编译时包含的 docs/modules/MODULES.json。按原始 Git 对象物化并复核后继续。过程见 build0.json 起的每轮记录、volume.json 和 includes.json。各轮的主返回、工件数与编译输出摘要分别保留，原有宿主及提交树未修改。

构建阶段只编译测试。使用与原树一致的离线缓存，另传独立 CARGO_TARGET_DIR、CARGO_INCREMENTAL=0、CARGO_PROFILE_DEV_DEBUG=0、CARGO_PROFILE_TEST_DEBUG=0。候选文件安装后，从 codex-rs 运行以下命令。

```sh
cargo +1.96.0 build --profile test --locked --offline -j 2 -p codex-hepta-agentd --test b04_ordinary --message-format=json-render-diagnostics
```

checkbuild.py 核对上述回执与可执行文件摘要。原机测试二进制没有随证据包分发。构建回执不能替代选择器执行。既有正式 worker、Agentd、codex 和 population 程序继续来自 #357，候选仅增加集成测试，二进制来源应分列。

[已验证] 构建返回依次为 101、101、101、0。roster.json 显示命令 --list --format terse 成功，共 30 项，与历史名单摘要一致，目标选择器在列。此列表仅包含测试名。正式调用是否成功须以另外取得的运行记录为准。
