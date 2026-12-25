# Build-only v3：固定执行合同

## 输入和唯一行动

新源根为 /home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v3/source_v1。
旧 v2/source_v1、materialization_v1、checkout_v1 和 build_run_v1 保持原件。
run_stage.py 只接受 build，拒绝 materialize；不加载 blob_sink/materialize，不重新获取 Git 源或复制 Cargo cache。
SOURCE_FREEZE 明确 current source、retained v2 root、原 candidate、原 parent 和外部文件 pin。
bootstrap 核全部当前平面文件后执行已核 bytes，不重新隐式读取 helper；旧 owned_command 完整原字节也先核。

Root 的新 BUILD_AUTH 必须绑定当前 freeze、原成功 materialization AUTH/H0/RESULT、
原失败 build H1/RESULT/compile receipt 和真实 metadata inspection H0。
H 必须是实际整数 exit、complete/durable/terminal/both EOF；已知 job/digest/request 精确核。
原失败 H 的 digest 和完整原 probe stdout 由 Root 正常原件填写；null/替代字符串均拒绝。
probe stdout 作为原 UTF-8 字符串嵌入 AUTH，先核原 3,376 B/SHA，后用 Python json 解析整数；
不能把 ns 数字先经 JS Number 改写。AUTH 的真实 bytes/SHA 通过 argv 固定。
现有旧 materialization AUTH 原件不修改；原 build H1 与两错误不翻为成功。

## 最小源码变化

四件父代码在 BUILD_ONLY_DELTA.patch 中逐字正反向重构：
byte_inputs 只改 SOURCE 与说明，ROOT 保持 v2；run_stage 改为只 build；
build 接入旧成功材料、新输出/target、两项明确链接准入；
owned_command 只增加显式 disk_measure 参数/选择及描述性 receipt 字段。
原 owned_bytes 默认拒绝链接的函数逐字保留，现有 supervisor 的启动、杀组、wait/ECHILD、EOF 和 cleanup 路径不改。
prepare_cache、build_profile、CACHE_PLAN、TOOL_PLAN 与 v2 原字节相同。
三个新小模块分别处理严格元数据计量、十组 owned pack 闭包及历史事实准入。没有第二个进程 owner。

## LICENSE 来源与采样边界

原 probe 唯一链接和固定 nucleo commit 必须匹配；目标全文 bytes/SHA、nlink=1、Git blob 再核。
编译前一条本地 git ls-tree 只消费 owned 缓存，返回两个完整 NUL 记录，精确 mode/blob/path 必须相同。
它沿原 owner 保存 argv/stdin/stdout/stderr/receipt；预算 64 KiB 双流，原总时间内收费。
无 lazy fetch、无网络、无新 profile 或认证变化。记录尚未运行的 tree gate，不冒充已有成功事实。

CargoDisk 通过目录 fd、O_DIRECTORY|O_NOFOLLOW 从固定根逐层打开，不跟随任何 symlink。
只对上述完整 relative 读取 raw link；raw 内容、整个自然 lstat metadata、固定普通 target metadata 都要相同。
每次完整样本恰一项；其他文件/目录链接、特殊类型、超界或元数据异常立即失败。
closed preflight/final scan 要求普通目录/文件 metadata 稳定；live scan 只容许正常构建中的消失项并如实计数。
live 不能称原子库存：只说明每个已观察路径的自然 lstat 大小和受限范围；整体 2 GiB 是原采样/末门。
已返回计数及失败前缀保留；close 错单列，已有 primary 不被替换。
每样本最多 100,000 entries、30,000 dirs、深度64、30,016 opens、name255/relative4096 B；
最多600样本，全部仍在原540/580秒门内。metadata syscalls 与 Python payload IO 分账。
目标计量根是整个旧 execution_assets_v1，包含原 cargo_home、旧失败 target 和新 target_v3。
普通硬链接按每个名称重复计大小；唯一 LICENSE link 计10 B，不读取链接目标数据以“省掉”计量。

## 十组 owned pack 与个人缓存

CACHE_LINK_PAIRS 精确列出五固定 Git rev 的二十名称；不能由调用者添加任意路径。
每组 canonical 普通文件、uid/gid1000、0600、同 dev/ino/完整stamp、nlink=2，且十组 inode 互异。
两不同 owned 名称与 nlink=2 完全相等，所以该 inode 的全部名称都在这两个已列路径中。
两名称都完整 hash 并与原 CACHE_MANIFEST pin 相等，前后 lstat 一致；
完整 pre/post 两次十组记录也相同。只这一分支显式 read_file(single=False)。
所有其他 copied 角色仍用原 single=True；原 personal cache 每项仍要求原 SHA 和全部 source_metadata，
不重写原记录、不将原个人高链接数投射为 owned topology、不开放 config/credentials/alternates。
每次额外读取第二 owned 名称77,310,790 B，两次新增154,621,580 B，计入原8GiB/200000读取帽。

## 真实 crate 与八测试

保留原10453件 checkout 和实际物化 source/result 身份、原工具链完整 profile 首末。
版本命令仍固定已装 rustc/cargo1.96.0；native CC/AR/linker、原空 Git global config、ancestor Cargo config 缺省门不变。
CARGO_HOME 仍是原 owned 复制；只新增 create-only target_v3 和 v3/build_run_v1/{commands,tmp}。
cargo test --locked --offline -p codex-hepta-ndu --lib --no-run --profile ci-test
--target x86_64-unknown-linux-gnu -j 2 --message-format=json 与 v2 一致。
不得换 mock crate、修改 Cargo/BUILD/lock、安装或下载依赖；缓存缺项原样失败。
只接受真实 lib.rs/lib/test 的唯一测试二进制，完整 SHA 后执行同过滤器八例。
CASE_PLAN 的全部八名字和唯一8 passed终态原样核；不得用旧Python40例或静态8例冒Rust实际通过。

完整 source、原10453树、compiler profile、cache原输入/副本、AUTH、物化RESULT和实际binary末核。
source输入默认单链接门没有放宽。原先 source tree 的 Git symlink 仍走原固定tree合同。
先通过本次全部门且 finish 完成再要求外层H0；任何phase failure/not_run/晚期失败均非成功。
原失败目标保留，本次不存在自动 replay、删除旧输出或把旧实际 forward 计到本轮的动作。

## 原预算及保存

固定H600s、主体540s、最终580s、4GiB、CPU200%；cache+旧target+新target合计2GiB。
bootstrap≤64读/4MiB；Python payload读≤8GiB/200000calls、写≤1GiB，单metadata≤32MiB、全source tree≤128MiB/12000件。
新local tree命令双流各64KiB，两个version各64KiB；Cargo各16MiB；八例各4MiB。
已有builder/编译器内部IO不是本Python read_block账，明确保持原scope；磁盘metadata单独累计。
原profile上限2GiB每遍、copy/source约159.4MB每端、额外aliases约77.3MB每遍、source tree每遍110.2MB；
这些完整读取留在既有8GiB帽内；任何实际超界仍立即拒绝，不增加帽或省略末次输入读。

PRE_RESULT 与 RESULT 均完整保存、fsync、读回；stdout flush 后继续查最终deadline。
若已写RESULT之后失败，另保留FINALIZATION_FAILED并返回1；旧passed字段不能覆盖真实外H非零。
source/bootstrap准入失败可在业务RESULT之前退出，由真实H/双流保存，不伪造完成输出。
本source包和AUTH模板本身不是运行资格；Root仅在源审/正常发表/填真实AUTH后派一次新key。
