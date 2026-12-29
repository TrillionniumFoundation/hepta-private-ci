# B04　与 Fleet 三库同一公开修订的本机接收端

[已验证] 这套开发环境把本机接收程序及其空库助手固定到公开修订 `878b8f9bbdd03b642ff9745283126232fa83210e`，树 `e8c27b7b1dc739044b3caece4ee346994e826513`。此前第 87 阶段的 Fleet 三库锁定到这个修订，当时实际调用的节点在旧版本。现有材料中的旧版导出来源 `660e56ddb933c9a30740599d86ea932d07dc6f5e` 原样保留。要证明某一次新的 Hepta 调用同版，还需核实那次私仓的实际锁、构建与运行回执。

[已验证] `runs/cli_only_97` 是一次真实的独立命令行标定。空库助手初始化高度 0，接纳数 0。四次初始化操作含一次前缀提交。七次任务操作含一次任务提交和五次提交后的读取。末尾分别读取前缀和任务，深度为 1 和 0。空库助手及 13 次开发版节点命令逐一记录退出 0。13 条节点结果总长 23659 字节，在原机与第 83 阶段 `native83group` 相同公开输入的对应结果逐项相等。两版复测共用同一个任务包。

## 离线复核

从本目录用 Python 3.11 或更高版本执行。以下命令无需模型、账户、网络或数据库。

```sh
sha256sum --check SHA256SUMS
python3 -IB test97.py
python3 -IBO test97.py
python3 -IBO verify97.py runs/cli_only_97 | cmp - calibrated97.json
python3 -IBO check_build97.py | cmp - build-verified97.json
```

`verify97.py` 对照已钉住的构建摘要、逐项命令回执和实际 JSON 字节，核对开发模式、源版本、动作顺序、接纳、冷读、权限和深度。`check_build97.py` 的默认模式核对投影的一致性。原机完整模式另从新源码树、原始 Cargo 输出、二进制、库和旧 CLI 文件复算，需要保留既有工作区。

```sh
python3 -IBO check_build97.py --full | cmp - build-verified97.json
python3 -IBO adapt97.py ../../step83/exchange --check
```

## 构建与中断记录

[已验证] 原公开工作区有变动。构建只取本地 Git 对象，在单独目录创建干净检出并执行原项目预检。Cargo.lock 固定为 `86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e`。在独立缓存中逐件核对 162 个 crate。Rust、Cargo 均为 1.95.0，三个编译任务，开发和测试调试信息关闭，增量关闭。

```sh
bash scripts/project-preflight.sh
cargo build --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --features pq-native-openssl --bin trnm-pon-node --message-format=json-render-diagnostics
```

[已验证] 首次构建期间主机失联。最初的 150 条 Cargo 记录缺少终态，未出现二进制。运行器只读到 finalizing，没有据此推断退出状态。连接恢复后确认文件锁空闲、原索引和工作文件未改动，保留原文件，再以相同命令和独立日志完成续建。续建 153 条记录以 build-finished 成功结束。三个依赖库复用第一次已构建的结果，节点库与命令行二进制重新构建。`launcher97.json` 只记录可核实的运行状态。完整构建材料留在原机。

- 节点长 44897912 字节，SHA-256 为 `fe3c5633cab000cc0cda4d37d4d28621edd8b27b1aa70e297d3faa65aa759fa9`。
- 空库助手长 25087032 字节，SHA-256 为 `449aeb76f5ffd9c8bff55c14ebf6d9b4cab6bc78be7ba6bf1f4b07ac31c2a748`。助手仅创建新接收库和解码既有前缀。
- `build97.py` 是原机固定布局的构建脚本，使用新的同级临时目录、指定的本地对象库与缓存。需要预先放入原助手源码、manifest.sha256 和受控的四项开发测试材料。`resume97.py` 严格限于原始中断记录，不能用于正常的全新构建。不同构建路径可能改变程序摘要，需要单独核定。

## 测试对端接入

[已验证] `adapter97.patch` 用于第 83 阶段脚本的独立临时副本，仅四个改名文件。原始 prime14.py 保持原样。在含 open83.rs、relay83.py、verify83.py、exchange83.py 和 prime14.py 的全新临时副本执行下列命令，已实测生成的五件均与本目录一致。请保留旧目录。

```sh
git apply --check "$PATCH"
git apply "$PATCH"
```

[已实现] `adapt97.py` 提供独立的严格源和产物检查。实际对端使用 `exchange97.py` 的 prepare(private_tmp, new_run_id)、relay(session, alive) 和 after(session)。前者要求全新、属主私有的临时目录与未使用过的运行名。测试自身创建请求标记。只有在真实调用方完成并且成功退出后，运行器才应调用 after。验收用 `python3 -IBO verify97.py --linked "runs/$RUN_NAME"`，同时要独立核实 Hepta 调用方的调度记录、退出和相同选择器的测试输出。会话目录新增 process 子目录，记录空库助手和每次命令的程序身份、输入输出摘要及退出码。第五条沿用已读出的本机 H2，不能再次提交。

[未解决 / 纯概念] 本目录没有启动生产工作流、发送付款、访问外部主体或启动普通调用者。标定材料无真实采用、授权扩大、信用、模型收益或全网共识终局性结论。新私仓联测单独计证。没有携带原数据库、可执行文件、用户资料、权重、凭据、签名私钥或完整任务包。
