# 338 普通原生请求与文件片段只读核对

以下步骤重组并校验压缩包。原始说明附后。

~~~sh
sha256sum -c SHA256SUMS
cat part*.b64 | base64 -d > native338.zip
echo "03fe63d4121c181514e2bf15c98dc2540bdd36c87e39a6bd6500a3a10dd58615  native338.zip" | sha256sum -c -
~~~

# NativeRequest 类型与文件片段的离线对照

**[已验证]** 对同一份已冻结公开文件四段，使用私仓原生 Rust 请求构造器、序列化、持久日志重开和第 333 阶段只读旁路。每轮四条请求各有一次 Reserve 和一次 Stop。四条均在派发前停止，没有 turn、终态、外部 worker 调用或旁路投票。未提供签发者、令牌或模型，不授予任何运行或更新资格。

## 复算已保存记录

在解包目录使用 Python 3.10 以上标准库。无需 Rust、联网、控制端或账户。

```sh
sha256sum -c SHA256SUMS
python3 -IB verify.py | cmp - verified.json
python3 -IBO verify.py | cmp - verified.json
python3 -IBO test_verify.py
```

verify.py 复算两个 Git 树、五个直接依赖的 Cargo 标记关系、公开文件 Git blob、每个 payload_digest、NativeRequest 规范字段和 JSON 顺序、关联头、八个真实日志帧、每个调用前后的完整日志字节摘要、逐次重读和不投票边界。测试重新创建空旁路数据库，以已有记录核对十二次只读绑定，并检查错位读、终态标记与写入计数能被区分。

## 实测设计

- 私仓联合提交 e9c5d26a863018941701c161d5fa7fcc0c2043db，树 da27ee16361565c3c9fbd8b2e779e98729642679。选取该树 325 联合构建中与 CLI 同 inode 的可执行产物所对应的 Cargo 指纹；未运行该 CLI。只链接了一个本地探针，没有重建整个工作区。五项直接依赖和编译器身份见 build.json。精简 Git 目录对象能复核相关源码身份；已编译库与源码的对应仍依赖构建来源记录。
- 旁路提交 4ddacc521c4678088f6b48f871c26c658331e06d，树 5f409e2a0623e52e79f21adeeedfc953fab46bec。file_prefix.py 和发布增量是同一 blob。其余两文件只保留对象号，用于重建目录树。提交与树的对应来自发布回读，包内没有完整提交对象或私仓原始 Rust 库源码。
- 公仓 Trillionnium-Chain 的 878b8f9bbdd03b642ff9745283126232fa83210e 根目录 rust-toolchain.toml 共 86 个字节，原件另存 public338.txt。公开文本中指定的 1.95.0 只是输入内容。探针用私仓构建对应的 Rust 1.96.0。冻结的四个半开字节范围为 [0,11)、[12,30)、[31,50)、[51,85)，不含行尾。四行内容分别作为固定 prompt，不附加查询，超时参数与未使用的绝对 socket 名参与绑定。只用合成身份，无用户消息及凭据。
- 第一次运行以合成名字作 AgentId，被正式格式检查拒绝，退出 1，原生日志长度 0。initial 开头的记录保留了原配置、构建和失败。改为固定合成 UUID，单项 smoke.log 先通过，再用两个新空目录正式复跑。原始公开输入、切片与程序行为不变。修订后的 freeze.json、plan.json 均在各正式执行前固定。预留的整数演示字段完全未消费，拒绝从取消结果构造任何票。
- 原生入口位于 hepta-infer-worker-host/src/native_run_control.rs。run_bound 在 97–110 行构造并预留请求，206–238 行的 private helper 用 serde_json 序列编码并计算摘要。探针调用公开 AppServerModelDriver::run，使用事先已取消的令牌，只轮询一次。native_app_server.rs 在 509–512 行先同步返回取消，在这条路径不创建 AgentdClient。run_bound 在 190–198 行对尚处 Reserved 的请求追加 Stop。hepta-infer-core/src/native_control.rs 在 724–734 行将该记录置为 Released。错误字符串 cancelled before admission 在此表示派发前取消，本地 Reserve 已经存在。没有启动异步服务、接触真实地址、构造授权或推断业务完成。
- 4 次 admit 使用真实 NativeRequest 类型并逐一反序列化、再序列化。另 4 次 inspect 是全新进程通过原 API 重开读取。其打开模式允许追加，结果按字节检查未改变日志。最后 4 次 repeat 对相同预取消请求重进同一入口，从已保存的 Stop 提前返回，未增加任何日志帧。每一步均经独立只读 SQLite 连接核对文件、字节片段、请求的实际编码与关联摘要。只在场景开始时创建空计划，未调用 observe。四行后原生日志为 1,496 字节。
- 两轮分别通过 Python -IB 和 -IBO 驱动，共 24 次 Rust 探针进程启动，另有最初的格式失败和一次修订后冒烟。两轮 process.json 与 native338.testlog 逐字节一致，故相同原件只存一份，modes.json 为回读比对记录。四个不同片段，不能按进程数计为独立样本。外层探针 0 表示预期停止和关联正确，不表示调用成功。

## 复用既有构建

**[已实现]** 下列可选步骤仅适用于受控开发机，要求已有完全对应的联合构建目录和工具链，且有独立可写的全新目录。不能以任意缓存冒充此构建。ROOT 是包含 joint 和 artifacts 的父目录，TOOLS 是 1.96.0 直接二进制目录。build.py 校验对应源码和 Cargo 指纹后只执行一次 rustc 链接。run.py 只调用该探针并完全核对输入绑定。不执行 Cargo、发行程序、网络请求、模型或任何生产动作。重复构建可能改变二进制摘要，可针对请求和日志字节独立比对。

```sh
python3 -IB build.py "$ROOT" "$TOOLS" "$FRESH_BUILD"
python3 -IBO run.py "$FRESH_BUILD" "$FRESH_SESSION"
cmp native338.testlog "$FRESH_SESSION/native338.testlog"
```

**[理论可行]** 对这一路普通 v1 请求，若调用者独立持有真实约定的完整版本、同一原始字节、字节区间、request_id、超时、socket 名及原 prompt 规则，可在授权范围内重算请求摘要并校验本地文件关联。此包只证明固定映射。不同上下文、包装、版本或序号约定需要各自的编码和证据。

**[未解决 / 纯概念]** 实际用户或源拥有者授权、不可变文件的独立签收、真实预测与模型收益、外部接收与后续使用、撤销后的真实业务状态都没有由这个预取消场景证明。不把原生日志 Stop 当作被消费、完成、训练反馈或发布资格。保持 NO_UPDATE。
