# Affine-yz whole-NDU 工程门：独立静态审阅

结论：最终包 4bd4e9b8d29de8f215f9f4a1b10899dfffcd8ca0 在本次审阅范围内没有剩余静态阻断，可供 ROOT 按原流程发布一次新的正常工程事件。本结论没有编译、测试或执行结果，也没有触发权限。

## 固定对象与已读范围

- 产品源 4e336548538f5fce0751622efe953872c9a4bad2；正常 Git 原 commit 的 tree 为 37daa4a5fb3482e775fcee68203fe7c41572302b，唯一 parent 为 85399b21ad734277bd969a55d9e6491fc4c35b84；FORMAT_BASE 与 HISTORY_BASE 均绑定该实际父。
- helper ed5f09e7ac9a58a82b4eedb9b51ebbd540a6a5d4：完整 421 行；workflow c26a7a2b08536e6c923b34a522383b1f43180aac：完整 114 行；protocol 11cc800c059a77ce34e90c45c99cea0619fbf4ea：完整 61 行，均已读。
- RUN f0070620af9357c96756bc51ede44a0cfe7d6951、exact delta 503f9d0838969c36a349f2df460127ee14d0713a、binding f081107fdf20f24253a02f399afe7e697e183a45、resources edf6f5a286451c94faf8179fcec255b4211132e7 均已按本审阅所述字段核对；包内十件原字的 Git/SHA256/长度已独立核同。
- 旧 helper 9f99d29940395224e2d6dd4ce6b3af348c76cdd9、workflow a154cd34c808cae05ea297dad371f1435e93bfd4、RUN b248fe405c18052e767f52f89da66708664a00f2 为精确前像。22 个 helper 替换、8 组 workflow 替换、18 个 RUN 顶层字段均正向重建新原字、逆向恢复旧原字；15 个辅助函数正文逐字不变。

## 身份、归档及实际命令

- 独立正常 compare 再取父→源：ahead 1、behind 0、19 路径，完整列表与 RUN 相同；6 个 Rust 路径恰为 3 个产品源与 3 个 candidate 归档副本。归档副本不是第四个产品模块或写许可。
- 独立重建 binding 内 11 个 Git tree、456 个 entries 的规范 SHA，逐父链接到正常 commit 的实际根；74 个路径的 regular blob/mode/size/SHA 均闭合，完整 58 个 NDU Rust 路径全部在表。74 针合计 1,100,535 B。
- 相对旧 72 针：69 个四元组原样，更新 lib 及两份已应用 conditional CI 后像，新增 affine core/tests。这里的四元组为 path/bytes/SHA256/Git，不能用 JSON 键序代替身份。
- 本轮另从固定 ref 正常完整取回并核字节：5 个变化的产品源、NDU Cargo、根 justfile、实际 formatter，共 8 文件；3 份归档 Rust 也各自正常读取并核同。其余 69 旧身份元组沿原已审原件与本次完整 Merkle 映射继承；不冒称本轮重新语义全文阅读全部 58 Rust 或重新取回全部 74 文件正文。
- 唯一后处理写范围为 affine_yz_step_shadow.rs、affine_yz_step_shadow_tests.rs、lib.rs；Cargo/其它源仅为受控输入。helper 核完整 19 路径、全部 6 Rust blob、祖先距离，不能用前缀过滤漏掉归档。
- 每次快照先核 3 份归档既不存在也不是 symlink。正常 source cone 仅 .cargo/codex-rs/docs/scripts；实际 formatter 4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb 的 is_file 过滤与 skip_children=true 使未物化归档不进入 Rust formatter。没有新造 --files 参数。
- 原 scoped-fix 许可门通过后，正常 just fmt --base 85399b21ad734277bd969a55d9e6491fc4c35b84 只对已核实际父差分与许可内本地修改生效。归档存在时直接失败；失败可阻止该次 snapshot 完成，不保证异常后仍有完整五阶段快照。
- 旧 6a6e→4e336 compare 返回恰 300 路径，协议明确它不完整；它不是当前 source 的祖先/formatter/写权限依据。本次准入使用独立完整父→源 19 路径。

## Whole crate 与失败证据

- 测试仍为 just test --locked -p codex-hepta-ndu，不筛选 case；成功退出及完整工作树/74 针不变后，才解析 JUnit。旧 26 叶保留，新增 11 个实际 affine 定义各唯一，37 个 required 均绑定当前源码。
- 正常取回旧 JUnit 92f9c148a1bb6ac659180e8e7a8cd9ac0cb9ccdb，31,557 B；纯文本身份核见 165 个 testcase 开标签、无 failure/error/skipped 标签，旧 26 末级叶各唯一。该旧证据不覆盖两份 conditional 后像或新 affine；不能预填新 case 数为 176，也不从 XML 外推不存在其它 skip。
- Whole 测试后才运行 just fix -p codex-hepta-ndu，再运行实际父 base 的 fmt。所有 dirty/untracked、保护行、源身份和 final 观察保持门控；并未因 required 叶充足而替代 whole crate 成功。
- postprocessed_content_tested=false 保留。非空后处理 patch 必须独立审阅并按其变动决定后测；不能把修改前通过赋给修改后字节。
- process-group cleanup 未确认时不继续后续命令。finally 尝试保留原 JUnit 与错误；8 MiB 是成功解析界，失败 JUnit 完整保留路径不是硬 8 MiB 输出保证。

## 资源与结论限制

- job 45 min / gate 36 min，shared command 2040 s，test 1200 / fix 600 / fmt 120 / short 30 / cleanup 2 / final capture 90 s，单构建/单测试线程与固定工具/动作版本全部沿旧值。source 与 engineering fetch-depth 均 64，当前真实父距 1。
- 快照 160 路径、单件 8 MiB、单快照 64 MiB、成功 JUnit 8 MiB 不变。74 原源加 5 份未变快照为 6,603,210 B，仅是源基数；日志、receipt、manifest、失败原件另计，完整 artifact 大小未知，接收器不能机械套用旧 16 MiB 总界。
- 2040+90=2130 < 2160 s 外层门，但拷贝、哈希、调度和出版也消耗外层时间；不保证完成，不新增 CPU/RSS 硬界声明，不增 CLI 预构建或测试重试。
- 当前 Cargo 与旧实际 just 接线保持；依赖结论限本 crate 与已列源，不把作者有限入口词法扫描冒称全仓语义证明。本文未把有限 affine-yz 算子升级成一般连续 BSDE、真实 owner 授权或四模态部署完成。
- 独立纯文本/JSON/hash 检查共 298 项，通过记录为 03d30a53e3042399ec8b4631f3cbf250b7cde7fb。两条自有 reader 负记录保留：一次错误以对象键序比较源针，改为四元组；一次误请求 codex-rs/justfile，后按根 justfile 正常读取。均未修改候选。

本审阅仅正常 Git 读取/create_blob 与纯数据核；0 AST、0 候选 import/运行、0 Rust 编译/测试、0 H mutation、0 tree/commit/ref 更新。旧结果与当前未执行状态均保留。
