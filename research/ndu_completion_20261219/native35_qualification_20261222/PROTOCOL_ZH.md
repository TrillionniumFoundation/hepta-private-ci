# Native35 独立两阶段合同

这是原 Native21、continuation8 和 opt-in6 的合并验证入口，源码尚未执行。原始 40 项由 v16 的 6 项、独立 C01 的 1 项、remaining33 的 33 项三个 H 覆盖；v16 自身仍为失败，不能把三次结果改写为一个成功的 40 项运行。

## 固定来源与安装

原 v16 的完整 RESULT（4740814 B / e8c7ec7d…）和 10461 文件树（1782434 B / 9722fa94…）、独立 C01 RESULT（16384 B / 9b658423…）、remaining33 RESULT（80837 B / 806ca746…）均是实际已保存输入。入口完整读取这些文件，核原编译闭合、分阶段失败/成功、4 个已执行产物与同一 compiler epoch。第一次 current profile 和收尾 profile 都完整保存并逐结构比较；97 对象原边界不删。

SOURCE_TARGET_MAP 的 65 个 Rust 目标及 SOURCE_CANDIDATES 的完整文本逐项匹配。先在宿主按原 byte_inputs.tree_identities 核完整旧树，然后备份 4 个旧产物（546527462 B）和 21 个被替换源文件。仅 54 次源码写入：33 新建、21 替换，其中 worker lib 是保留原 audio 三行的明确合流。11 个目标原字不动。预计后树 10494 文件 / 110737394 B；这是运行时必须实际重读的目标，当前不是实测。安装失败保留备份、临时文件、已写成员、active 字段及 IO，不自行回滚或重放。

实际静态输入共 16 个，另有 source/authority。original v5 的 6025693 B RESULT 仅为已有 CargoDisk 的 license target metadata 提供原来源；不重新运行旧 owner 或历史资格。作者从固定正常 ref 的 12 段完整重建并核整 SHA，确认该字段实际存在。运行记录只提取必要父事实，不重复嵌入整个历史 RESULT。

## unit29

只调用一次原 Owner 的 Cargo：
cargo test --locked --offline -p codex-hepta-infer-core -p codex-hepta-infer-worker-host -p codex-hepta-ndu --lib --no-run --profile ci-test --target x86_64-unknown-linux-gnu -j 1 --message-format=json

锁、默认 features、原 ci-test 与工具链保持。复用当前 v6 checkout/cache/target，既不构建 CLI，也不复制全部依赖。从唯一成功的 build-finished 和真实 Cargo JSON 选出三个不同 lib-test executable，逐项核 package manifest、src/lib.rs、kind、profile.test、target 路径和完整文件哈希。每个产物 ≤512 MiB，三件总和新增显式 ≤1 GiB 读预约，防止三件各顶单件上限导致总读取预算失实；超帽保留失败，不能缩减测试。

四组 4＋8＋13＋4 =29 项，各先 list 再 run。原 CLI6 的确切名称显式 skip，只说明它们不属于此阶段，不给跳过信用。每个 list 的完整名称集合/数量和每个 run 的成功名称/零 ignored 摘要都必须相等。9 次原 Owner 命令（1 compile＋8 list/run）。每组独立结果与完整流保留。

## cli6

这是后续独立 H。AUTH.unit29.result/tree/H 三槽必须来自真实 unit29 完整成功；模板保持 null，不能预填。入口再次完整核 unit29 RESULT、TREE、前后 compiler 文件以及本次 full tree/current cache/current profile，使用同一三件新 lib-test 产物，不调用 Cargo、不再次安装源码。把 unit29 的精确 H unit 加入原当前进程观察，仍不把未知 cwd 或历史 group_absent=false 改成不存在。

现成 CLI：
/home/qian-qi/.npm-global/lib/node_modules/@openai/codex/node_modules/@openai/codex-linux-x64/vendor/x86_64-unknown-linux-musl/bin/codex

286754152 B / 1748767b230ebfc3d4ab7e4e254920d0c0ad9691fd8c11f190e7d44511a4a92e。
Root 已实际验证 codex-cli 0.159.2。入口前后全文件哈希并固定 HEPTA_COGNITIVE_TEST_CODEX_EXE，两个真实 AppServer 组各3项、各 list/run，共4个原 Owner 命令。兼容性只由这6项的真实输出决定，未知或失败不会记完成；不把 lib-test 当 CLI，不把 --version 当 AppServer 成功。

## 预算与留痕

unit29 的 H/work/final=1800/1680/1760 秒、cli6=600/540/580 秒；8 GiB、CPU200。compile1500秒、list10秒、单位组60秒、CLI组180秒均再受共享剩余期限限制，不相加保证完成。原 8 GiB 实际读取、200000 read calls、1 GiB 写入、累计8 MiB metadata、20 GiB aggregate /12 GiB active、12 GiB 当前 free 门保持；新增根明确计入21根（old assets1、retained18、active2）。全根原完成时刻10秒 cadence、原 wait/ECHILD/kill/EOF/receipt 字节门保持。旧进程失败、两个 OOM 和 cwd incomplete 范围不重分类。

正常单位阶段已固定的主要读取项合计 7514112655 B；余 1075821937 B 给工具 manifests、源 parsing、命令流、metadata、其它已计费收尾。三新 artifact 总量≤1 GiB；旧四产物读入/备份回读/末库存三遍已全部计入。该分项并不是外部变更或错误路径必能完成的承诺，所有实际返回与失败仍受原共享计数器硬帽。

所有阶段在独立 create-only 输出目录保存完整 argv/streams/receipt、部分测试观察、source before/after、cache 两遍、完整 compiler 两端、安装/进程/磁盘状态以及 RESULT/MANIFEST。RESULT 先冻结 JSON-compatible snapshot，字节与结构双重回读。源码末读改用原已计费 byte reader，避免把912001 B源 bundle 再塞进原2 MiB bootstrap帽。无模型、AD、权重、GET 或新增运行 Owner。

## 执行边界

本包为 source-only。旧40、Native35、真实神经模型输出和全模态能力是分列结果。运行这35项也不证明 NumericProvider 的语义 encoder 最优性或完整递归效用 producer；保留此前报告中的科学边界。两阶段任一失败，Root 先核原件及当前实际树，不能盲重放同输出或把下一阶段当回滚手段。
