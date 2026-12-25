# Rust v4 个人缓存缺件：只读诊断与 v5 owned 快照合同

## 结论与状态

本次失败不要求重新取得 fiat-crypto 档案。已经物化的 owned 副本仍为 600542 B，完整 SHA256 为 `64cd1e32ddd350061ae6edb1b082d7c54915b5c672c389143b9a63403a109f24`，与原 CACHE_MANIFEST 的 pin 相等。两次原生 full-file SHA/metadata 观察相同。

v4 的确定直接依赖是 `owned_cache.check_original_copies()` 在核完 owned 文件后，仍调用 `read_file(row["source"], single=False)`。缺件来自这一额外的个人源回读；本次五个构建阶段全为 not_run。不能把该 FileNotFoundError 当作 Rust 语法、编译或八例测试失败。

建议 v5 将“依赖快照自身的字节与同运行稳定性”作为当前输入门，保留原物化时的个人来源与 metadata 为历史。必须完整核 1278 个 owned 原始文件，不能捕获 missing 后跳过该行，也不能只放行当前 fiat 一项。下面给出最小实现合同，尚未创建 v5 源、AUTH 或请求。

本轮证明的是显式 owner 调用链及正常 Cargo 依赖寻址的范围；原工具 profile 本就不声称整个 OS/任意第三方 build script 完全 hermetic。新的文档也不能把清理环境变量或 --offline 说成内核级文件访问隔离。若 Root 要求“任意子进程绝不打开个人目录”的更强命题，当前证据不足；那是另一个执行隔离合同，不能静默加入或冒称成立。

## 1. 实际失败身份与审阅范围

Root 已完整读回并发表 v4 RESULT：

- H `1a2ab243d8b-d253-228ae`，request digest `4d45d940a228074a4586cb6fc4463df6f0e9c02d11a2f80c98f68e75965e0018`。
- actual exit 1，complete/durable/terminal 均确认，stdout/stderr 双 EOF 413/0 B。
- RESULT 3653915 B，SHA256 `589e507fddaded699004b95ed5a55f26ddae5560c63a692c830d295170be6617`。
- 发表提交 `fb3fac11d788573a81a4dc669ab58d8f65df659c`，build_only_v4/actual_failure。
- 首遍 copied_checked=49、personal_sources_checked=48、owned_pairs=10。第 49 个 personal read 已尝试但未返回，pin/metadata 为 null；28 个历史 metadata drift 已保存。
- 末遍 0/0/0，在 `cache_first_pass_must_be_complete` 拒绝。不能把它误写成完整第二遍成功。
- 五个 phase 全 not_run；10453 个 source-tree 文件首末相同。
- 原 IO 为 1951025093 B / 44323 calls；IO_before_RESULT 为 1954678795 B / 44328 calls；wall_before_RESULT=4044405854 ns。这些真实费用继续保留。

以上终态和 RESULT 投影由 Root 的完整原件读取提供；本独审未重复下载 3.65 MB RESULT，也未新查询/启动 H。本轮独立读了原 484325 B CACHE_MANIFEST 的完整 8 块、15 个源/工程配置全文，并对 owned fiat 作两次原生完整 SHA 观察。详见 READ_IDENTITIES.json。15 件全文合计 110243 B 首末相同；原 manifest 的全文 SHA 与末次原生完整 SHA 相同。

精确个人路径的原生 file_info 调用返回 INVALID_ARGUMENT，没有提供当前 stat。该工具错误不独立证明 FileNotFound；FileNotFound 来自上述真实闭合 H。没有递归扫描个人缓存，也没有读取凭据或个人 Git 配置。

## 2. 原档案与 owned 副本

原 manifest：

`/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v2/materialization_v1/CACHE_MANIFEST.json`

484325 B，SHA256 `badd39e6d2199cc539717b8b41a2b90d2b5cbf563a6e81a8003add78a6aa8bb9`。

fiat 的 owned 路径：

`/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v2/execution_assets_v1/cargo_home/registry/cache/index.crates.io-1949cf8c6b5b557f/fiat-crypto-0.3.0.crate`

两次观察均为 uid/gid 1000、mode 0600、nlink 1，version `66306:33878444:600542:1798162345588141196:1798162345588141196`。归档正文没有执行、解包或替换。

原 manifest 中 source 指向个人 `/home/qian-qi/.cargo/registry/cache/index.crates.io-1949cf8c6b5b557f/fiat-crypto-0.3.0.crate`；物化时 inode=29545553、mtime_ns=ctime_ns=1798105086415782304。后两个整数按原十进制字符串保存，没有经 JS 浮点重序列化。它们是历史事实，不是 v5 本轮“再次观察”的值。

原快照恰有：

| 类别 | 文件数 |
|---|---:|
| Git db 原始文件 | 20 |
| registry/cache 档案 | 102 |
| registry/index 条目及 config.json | 1156 |
| 合计 | 1278 |

原始复制字节总数为 159399464 B。原 manifest 仍明确列出四个未物化档案：r-efi-5.3.0、wasip2-1.0.2+wasi-0.2.9、windows-sys-0.59.0、wit-bindgen-0.51.0。不能从 owned fiat 存在推导完整 Cargo feature resolution 已通过；如原目标实际需要这些缺件，--locked --offline 必须真实失败，不能回退个人缓存或网络。

## 3. 当前调用链与依赖寻址

### 3.1 已由固定源码建立的事实

`run_stage.py` 只接受 build，加载当前 build 主函数；不调用 materialize。`build.py` 两处调用当前 `owned_cache.check_original_copies`，分别为 preflight 和 finalization。

`prepare_cache.py` 保留旧物化函数定义及旧个人回读函数，但 build-only 没有调用这两个函数。其 CACHE 常量指向 v2 的 owned cargo_home。v5 不需要修改旧物化算法、原 CACHE_PLAN 或原 CACHE_MANIFEST。

child env 是新建白名单字典，并通过 subprocess.Popen(env=env) 替换继承环境：

| 寻址项 | 固定当前值/行为 |
|---|---|
| CARGO_HOME | v2/execution_assets_v1/cargo_home |
| CARGO_TARGET_DIR | 本次独立 target_v4；v5 只改为独立 target_v5 |
| 依赖获取 | cargo test --locked --offline；CARGO_NET_OFFLINE=true |
| RUSTC / RUSTDOC | 固定 Rust 1.96.0 toolchain 的绝对路径 |
| Git 全局/系统配置 | GIT_CONFIG_GLOBAL 指向已核 0 B empty_git_config；GIT_CONFIG_NOSYSTEM=1 |
| Git 网络/认证交互 | GIT_NO_LAZY_FETCH=1；GIT_TERMINAL_PROMPT=0 |
| 继承用户变量 | 没有复制 os.environ；无 HOME、RUSTC_WRAPPER、RUSTFLAGS 或外部 CARGO_* 继承 |
| 源码 cwd | 原 owned checkout_v1/codex-rs |
| 系统工具依赖 | 固定 TOOL_PLAN，不从个人 .cargo/bin 取工具 |

完整 TOOL_PLAN 的直接路径只有固定 ~/.rustup 工具链和 /usr 系统工具；51 项冻结外部源没有把个人 ~/.cargo 文件列为直接运行输入。这里仍然需要原固定 Rust 安装，v5 不是“所有工具也搬入 Cargo 快照”。

### 3.2 本轮完整读到的项目配置

`checkout_v1/codex-rs/.cargo/config.toml` 634 B / `b8ae1cea341beb2d4a3c8fb81f97a96f4aee1fd53f769c57f140dfe949806a80`，只含 Windows target rustflags，没有 Linux source replacement 或个人缓存路径。

`codex-rs/Cargo.toml` 23519 B / `cb63197f0a3515da3b36c5ff5985b0ab6cea7a4ac3fa93f84082d3883354981d`，内部 path 与 patch 指向原 checkout 的相对目录；五个 Git 来源为原固定 URL/rev；本轮不修改这些定义。

`hepta-ndu/Cargo.toml` 470 B / `92a89006826453d77ba4fc2dde8629d25d2bd4adad7dff80aba8e86a0b8f6ee7`，两条路径依赖为 ../hepta-contracts、../hepta-types。两份对应 manifest 也已完整读回。读取 manifest 并不等于执行 Cargo resolve 或证明所有依赖 build script 的任意文件访问。

### 3.3 v5 必须保留/明确的闭包门

个人目录不再是依赖来源，必须从入口/dataflow 上消除，不是异常吞掉。正常 Cargo 路径按上述 owned CARGO_HOME 和原 lock 解析；缺件只能失败。

原 `no_ancestor_config`、原整树 before/after、固定 empty_git_config、原唯一 LICENSE、两名 hardlink inode 闭包继续保留。为使“owned 依赖路径”在源合同中完整，应在同一有界 preflight/末次检查里明确以下有限配置状态，不能假定不存在：

1. 所有适用项目 Cargo 配置要么在原整树清单内且等原字节，要么明确不存在；owned CARGO_HOME/config 与 config.toml 不得引入外部 source replacement。
2. 五个 owned Git db 的生成 config 只接受原 prepare_cache 构造的固定公共 URL 文本；不读个人原 config。
3. 五个 db 及对应五个 checkout 的 objects/info/alternates、http-alternates，和 checkout 的 commondir 不得将对象解析转到 owned 根外。最小合同可直接要求这些额外引用不存在；若实际存在，只能按真实内容另审，不能擅自删除。
4. owned checkout 的适用 Git config 若参与工具解析，应绑定其真实内容/身份，并拒绝外部 include/includeIf 或个人 path 引用。现有 Git 正常解析不以“曾经是新目录”作为永久内容证明。

本轮未读取这些 Git config 正文，也没有声称其当前全部 absence 已实测。上述有限门是 v5 源准入合同中应显式表达的剩余条件；不得把它们写成已经实际通过。原 CargoDisk 已禁止除 LICENSE 外的所有目录/文件 symlink，因而无需另造任意 symlink 放行器。配置内容与路径解析是不同于 inode 的一层，不能只用无 symlink 代替。

## 4. 最小 v5 行为合同

### 4.1 同一 owned 快照，两次稳定检查

保持函数职责，名称可改为 check_owned_snapshot：

- 输入必须是原成功物化 RESULT 绑定的同一 1278 项 CACHE_MANIFEST；不改 expected bytes/SHA，也不增减清单。
- 每项 owned 路径在读之前保存 attempt、relative、原 pin；使用原 read_file 的无 symlink、regular、单次前后 fd/path metadata、完整 EOF、真实 IO 预约与 close 保首错。
- 普通项要求 nlink=1；将原 file_identity 改成同一次 read_file 返回 pin+metadata，不能另加重复正文读取。
- 原十对 pack/idx 保留两个 owned 名称、同 inode、nlink=2、uid/gid/mode、原 pin、完整两份路径读与末次稳定门。不得把任何其它 hardlink 作为已准入。
- 返回 pin/metadata 要在 require 比较前存进观察；失败当前项不能只保留 null 或把已读工作记零。
- 第一遍全部 1278 项、十对都完成后才建立本次 owned metadata baseline。第二遍逐项原 SHA 不变且 metadata 等于这份 baseline，绝不重设。
- 第一遍未完成时，第二遍仍报 first-pass-incomplete，保留首错和部分观察；不建立“剩余未读项默认为通过”的 baseline。
- 每项原 source 路径及 source_metadata 原样作为历史引用保留。新字段明确 personal_read_attempted=false、personal_observation=null、reason=owned_snapshot_current_input；不得把旧 stamp 填入当前观察，也不虚构个人文件 drift。

这改变的是当前运行输入生命周期。原 materialization 的个人源/复制证据与 v2/v3/v4 失败均保留，不改变过去是否执行成功。

### 4.2 固定链接与磁盘

原十对 hardlink 和 LICENSE 关系保持；metadata/内容准入并不变宽。许可证仍是唯一 raw ../LICENSE、目标原完整 pin、固定 nucleo commit 二路径 mode/blob。

旧 target、target_v3、target_v4 与新 target_v5 全部保留在原 ASSETS 内。原 CargoDisk 对整个 ASSETS 采样和末次 strict scan 的 2 GiB 限制包括它们及缓存；不能改为只统计新 target。不清理旧失败 target，不借用个人 Cargo 缓存。

### 4.3 费用、终态与历史

原每遍 1278 个 owned 主路径加十个 alias 共 1288 次完整文件读取，固定正文 236710254 B；两遍 473420508 B。这是该 owned 正文子账，不包括源树、工具、日志、metadata、stat 与其它检查。

取消的是每遍 1278 次个人原件正文回读、159399464 B 声明正文需求。不得把这笔预期减少倒写成 v4 已节约费用；v4 的实际 1.95 GB+ 读取和各次历史失败仍按原结果保留。必要的有限配置门也要单列真实开销，全部仍在原 8 GiB / 200000 read calls、1 GiB writes 内，不升帽。

原 H600 s、程序工作540 s/最终580 s、内存4 GiB、CPU200、整个 ASSETS2 GiB、真实 crate/lock/Cargo flags/原八例名不变。result 与 PRE_RESULT 的完整回读、stdout flush 后时间门、late failure 非零、原 process-group owner 和双 EOF 不变。

## 5. 受影响的最小文件与 Root 确认边界

| 文件/数据 | 最小变化 |
|---|---|
| owned_cache.py | 去除当前 personal body read；1278 owned 两遍 metadata baseline、完整观察、历史来源字段；原 pair 核保留 |
| build.py | 调用新 owned 检查；新 output/target_v5；把旧个人计数字段改成诚实的 owned/historical 字段；原构建/八例不变 |
| resume_admission.py | 消费真实 v4 H1/RESULT 与原谱系；不要求 v4 有 compiler/test receipt；原 v2/v3 的已保存失败和 probe 仍绑定 |
| byte_inputs.py / run_stage.py | 仅新 source/output/key/schema 对应；不改读/写/关闭或时间帽 |
| 冻结 metadata / AUTH 模板 / protocol | 当前输入为 owned 快照；原 source_metadata 为历史；实际尚未执行，未知字段为 null |
| 有限配置闭包 | 优先放现有 owned_cache/build preflight；只核明确 owned 路径，拒绝外部指向，不另建 owner |

在 Root 确认以上当前输入合同和有限配置范围前，本独审不创建实现。确认后可做新的 create-only v5，严格保留 v4 源/RESULT/failed target。固定 build-only 后继无需重做网络 materialize、档案复制或安装；若 owned 快照本身以后缺失/变化，必须直接失败，不能再去个人源补齐。

## 6. 明确未完成事项

没有运行 Cargo、rustc、八例、模型、H、Git、安装或候选 Python；未改任何源码、原缓存、目标树或权限。没有把 40 个 Python fixture 结果迁移为 Rust 通过。没有证明全工作区特性解析、任意 build script 文件访问、完整 OS hermetic 或真实 MAC/decoder producer 闭合。此次工作只定位真实缺件来源并给出可审阅的最小后继合同。
