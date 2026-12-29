# V2 最小源码修订

父包 `runtime_hia_colab_projection_release_v1`，source MF `cafb43d2872ae9c41ab439bbd0102eea63ddc15f1f8ead059ba981b9ff83a32b`，保持原字 HOLD；未执行模型/云实际。本版不追认旧包成功。

## CP-B01：R 来源 list/tuple 表示

`ep_readback.complete_readback` 产生 JSON metadata，其中 `capture_identities`、`projection_tape_references` 为 list。R admission 经直接 `Store.capture` 原类型保存；tape 经 `Calls.keep` 和原 `fresh_tensor_words.tensor_words` 将 list 投影为 tuple。解码器正确保留两种容器，故旧直接 dict 相等门会拒绝同一来源，且发生在九次 R 调用之后；它不是观察到的 VJP 数学失败。

V2 保留 admission 和 tape 两份完整 typed 原件、不改 capture/调用/返回。仅将 `origin_readback` 这份完整 JSON metadata 比较改为 canonical JSON 字节相等，显式允许既有 list→tuple 投影，任何字段、顺序、值、SHA 和 ACK 均不省略。bool/int 的 JSON 表示不同，非有限值拒绝。所有 tensor、参数、hidden、pool、F64/F32 seed 与 gradient 的原 `same`/原字类型门不变。

静态门将新比较 AST 换回旧比较后，要求整个 reader AST 与 V1 完全一致；没有运行 R 或 serializer fixture。该缺口也存在于继承的独立 library R reader，e7d1ac6b 原包保留，不能将其未修 R 路径称作实际通过。

## CP-B02：真实 NDU pins 进入闭包

`ep_boundary._actual_module` 读取 science 根目录 `NDU_BOUNDARY_SOURCE_PINS.json`。V1 将它移至 provenance，runtime/嵌包缺件。V2 将原 library 冻结的 **501 B / `b39f61f2a00a32f89071be1a7448901ef6a79cb1e6e8ea786efe91e83655f353`** 原字放回 science 根目录，并纳入 MF/ZIP/固定 entry；`seal_science.keep_docs` 明确保留。三原模块 pins：

| 模块 | bytes | SHA256 |
|---|---:|---|
| modal_execution | 18609 | c0cda20fe93d70e1de67cff2f9c37b9dfa440b99ca9ec9b8e3ddd3d94de5cd0a |
| natural400_input | 4190 | ced51b28683a7510bbb725cb944d7845c04cd1e3abe2d4807762acf5bb848cff |
| natural400_media | 4464 | 6502f99ab3550cf5741b5cce79f2a2ea2744d27285554356bc39fec592a0a8fe |

本版没有加载或替换 NDU 模块。调用方须先准入完整原 NDU source/normal/graph 并加载同字模块；新文件只是让准确字节门可用，不替代该义务，也不把 F/R 固定入口改成 NDU 执行器。

## CP-B03：实际父耗时成功门

旧新分支在 artifacts.json 的 I/O 之前检查 2340 秒，之后才记录实际 parent_elapsed_seconds；该 I/O 跨限时可能记录成功和超限 actual elapsed。旧消费者仅核声明上限。

V2 仅在新的 projection 分支中，于 artifact manifest 写入/fsync/全 hash 后采样 `parent_elapsed`，以 `0<=elapsed<=2340` 判限（也拒绝 NaN/Infinity/负值），并在 receipt 中保存同一采样值。新的 projection 消费门要求真实 `int/float`（排除 bool）及同一范围，才可 reconcile 成功。旧 owned runner AST 原字结构及旧 profile 成功条件不改。

这是成功准入与测量边界，不是共享 kernel 强杀：最终 status I/O 在采样后，未保证其延迟、网络观察或共享进程整体硬截止。原科学子进程自身 hard deadline 保留。静态构造门恢复新增采样/门及常量后，核新分支与原继承主干 AST 一致；没有执行 timer fixture 或 provider。

## 新身份及未执行范围

资源 profile `private-owned-projection-cpu2340-as16g-art128m-v1`、账号、资源/容量、原完整输入名、F 12 调用/44 frames、R 9 调用/29 frames均不变。该 profile 尚未部署；新 code 注册目录为 `owned-projection-29c21622-v2` 和 `owned-projection-control-29c21622-v2`。旧所有 profile/hashlock/UNKNOWN/SessionBusy 原门保留。

新 science MF/ZIP/entry SHA 驱动新协议固定 science hash，再驱动 phase/adapter/runner 源绑定；全部按新原字重建，不能沿用旧 hash。14 组纯 protocol qualification 未改变且尚未执行，不能代替真实 F/R。作者仅源码/原字/ZIP/SHA/AST/compile，0候选导入、模型、AD、H、部署或 ref 修改。根在完整 peer 后决定实际动作。
