# MiniLM13 split 的准备、传输与新身份接合

本包只提供可执行的准备源码；作者没有启动 H、Git 子进程、Cargo、模型或原 13 项资格。普通 ref 与全部实际调度由 Root 完成。原 tmpfs split 科学包 `f1e3580856d5645fa0786a67840d723d06bbb0cb` 完整保留。本独立 common-cache v2 对五个资格文件各改一次固定根（每件 +12 B），并给出逐字可逆差分；Owner、算法与原有资源帽不变。本包没有用准备成功替代 8 pure Rust、4 ORT forward、1 ignored Cell 的实际资格。

## P1：安装前原 Owner 的依赖加载修复

本后继保留原 INDEX `14f1547179929af6cba72893d378390300edeb43` 及其全部原件。独立静态审阅发现 PREP-P1-OWNER-IMPORT：可选 Git export 在安装资格 source 之前加载原 Owner；原 Owner 的 `from byte_inputs import check_time, require, write_json, write_new` 找不到准备目录中的独立模块。该结论是源码缺陷判断，未将原准备阶段或原 13 项资格运行成失败或通过。

修复只改变 `split_git_export.py` 的依赖加载，以及材料化器内两个级联 pin。它从现有、未改的 COMMON_FIXED_BUNDLE 全文读出原 `byte_inputs.py`：容器 2,288,240 B / SHA256 `7c37e3eb11ada95e56aa3f0a298cb15dff747549bafc8ddc61e229d2696b52fd`，成员 9,429 B / SHA256 `872986ecef8101845f2f89c5addfe64ad6cba5e8be9e1b4974a20c6b96b471f6`。schema、成员 encoding/content/pin、完整成员 SHA 全部通过后，才以原模块名建立 ModuleType。已有同名 helper 或 Owner 模块立即拒绝，不能覆盖。编译 origin 明确为 bundle 路径加 `!byte_inputs.py`，不是伪造独立宿主文件。

原 helper 与原 Owner 的准确 bytes 均先 compile，再顺序执行模块定义，最后验证四个 import 是同一可调用对象。原 Owner `f63107c6786ada223029e7ea0a572b5ed796f783` 一字不改；删除 spec.loader 的第二次不计量源码读取，使用已经完整校验、已经编译的 Owner bytes。原一个可选 Git Owner 调用、参数、子进程关闭条件、stdout/stderr 与失败前缀保持。模块定义执行会创建原 threading.Lock 等普通对象；不是 Owner.run、prctl、fork、编译或科学执行，也不称物理 IO/RAM 为零。

容器登记到 materials.inputs，最终原 unchanged_inputs 再完整读取并比较原 pin 与九字段 metadata。新增两遍容器 returned bytes 为 4,576,480 B；正常 1 MiB 分块和 EOF 探针为 4,576,482 requested bytes、8 read calls。它们消耗原 Git 辅助 2 GiB read 帽，没有扩大科学门。新增准备源码净 3,174 B，bundle 净 3,350 B；材料化仍 14 文件、8 Python compile-only，8 个新增准备文件合计 2,410 行。原 21 共有资格源、18 qualification compile、五文件根迁移、原 8+4+1、Owner/defaultfeatures/lock 与 12/8/20 GiB 门均不变。

`OWNER_IMPORT_REGRESSION_REQUEST.json` 是独立、尚未执行的一次最小定义加载检查。它携带新 loader 与三个原源的完整字节，从真实源码 AST 提取实际 loader 和原 need/pin；验证生产 export 确实调用它一次，随后只编译并执行原 helper/Owner 模块定义、核四个 import 对象身份。审计 hook 拒绝进程/网络/文件写，profile 拒绝 Owner.run 与原 helper 函数调用；模块注册项在收尾恢复。H60、工作45/收尾55秒、512 MiB、stdin上限128 KiB、stdout上限16 KiB，实际 H/结果为空。必须同时要求原 H0 与全部原输出，不能由 JSON complete 单独批准晚期失败。该检查不验证文件系统 bundle 读取、Git、Owner 子进程或任何科学资格。新的 request key 仅对应未执行的源后继；未知旧 H 不得换 key 重放。

## 固定拓扑与物料

两机使用同一绝对根 `/home/qian-qi/.cache/ndu-mm384-split-282018-v2`。旧 `/dev/shm` 版本保持 parked；不采用 `/data`、软链或 bind mount。desktop 仅准备、编译和 8 pure Rust；ROG 继续使用原 CPython 3.14、English MiniLM/ORT/runtime 和原 Cell 路径。新的 desktop compiler/Owner 身份必须是本机实际观察值；原 ROG inode/mtime 不能复制成 desktop 身份。

完整 workspace 为 10,505 文件、110,829,486 B；desktop 另外需要 2,268 个固定 cache 文件、343,508,292 B。新 MATERIALS 把原 TREE 的每个 Git blob 和原 CACHE 的每个完整 SHA 合并为一份固定表。原 CACHE 中 985 个 null 长度只由已接受 PREPARATION 的对应原件补齐；本包只修改 CACHE_PLAN 的固定目的根，不改 2,268 行依赖或其原 null 长度，也不重新解析、生成或“等价重建”原 Git pack。

17 个已有源 delta 先用原 bundle；其余文件优先取明确固定的本地副本。可选 Git 阶段仅接受 Root 明确给出的既存本地 Git directory，不扫描 home 寻找仓库。一个原 Owner 调用 `git --no-pager --no-replace-objects --no-lazy-fetch --git-dir=... -c credential.helper= -c core.fsmonitor=false cat-file --batch`，按固定顺序请求 10,505 个 SHA；全部原输出、缺失对象行、stderr、argv、stdin 和回执保留。显式 --no-lazy-fetch 依据 Git 官方文档；旧 Git 不支持此选项时直接失败，不能悄悄退成网络取件。没有现成目录时省略该可选阶段，继续固定路径 locate/缺失字节运输；本包没有猜测当前目录或 Git 登录状态。

Cargo cache 只读取表中明确的相对路径，不读取 ~/.cargo/credentials、用户授权配置、令牌或账号状态。表内五个 Git cache config 是既有固定依赖对象，不等于读取个人 credential store。缺字节必须保留为 missing，不用一次新 fetch 冒作原 pack 的同字身份。候选根中的错误长度、非普通文件或超出固定 link 合同的文件只记为该候选不可用；它们不会进入复制。已有选中源在后续阶段发生同样变化则硬失败。

## 可直接衔接的执行次序

1. Root 把 SOURCE_BUNDLE 原字通过现有 binary_upload 放到两机固定新平面路径；核总长/SHA，保留上传回执。材料化器先两次全读 bundle、逐文件核 pin、8 Python compile-only，随后要求新 common-cache 根仍不存在，才 create-only 创建 14 个准备源文件（含 freeze）与三个空输入/接收目录。它不创建科学 AUTH、target、build_run 或 integration_run。
2. 若 Root 已知确切 desktop Git directory 且本机 15 Owner/97 compiler 观察已接受，可执行唯一 Git export。随后 desktop 和 ROG 各一次 locate；其完整 stdout 就是 LOCATE.<host>.json 原件，必须复制原字，不经 JS Number 重序列化纳秒 metadata。
3. desktop locate 的精确 missing 集合作为 ROG pack 唯一输入。所有待打包固定字节通过完整预读后才创建输出；分成每段原始至多 32 MiB 的 gzip，保留跨段文件 offset、原件 pin/metadata、每段原始/压缩 SHA、CRC。源在选择与打包阶段多次全读，pack 自身另有三次完整源比较。Root 只搬缺失字节，不能删除、替换或扩选目录。
4. 若 ROG locate 也缺工作区字节，desktop 在完整 install 被 Root 接受后，可独立运行一次 workspace pack，只从新 checkout 读取 ROG 的精确 missing source 集合；全部源仍逐 Git blob/完整 SHA 校验。该路径只回传工作区，不搬 cache 或 target。ROG 没有缺件时省略，不能假设旧部分材料化必然完整。

5. install 先对所有本地选择与全部收到的 parts 进行完整验收，然后验证 21 个固定共有源与 3 个真实 host descriptor，核共有 freeze，并对 14 个 flat Python 和 4 个 numeric Python 共 18 文件仅 compile。上述全部完成后才复制目的 workspace/cache/source。每文件独立 O_EXCL/NOFOLLOW，读回、fsync、完整末读。原 LICENSE 唯一允许的 symlink 仍只能为 COPYING；原 cache 只有明确十个双链接 pair 可在源端通过，目的普通文件一律新 inode/nlink1。
6. Root 后续单独批准并执行原 desktop 11 命令。只有 H0、全部原件、8 exact、完整 RESULT/MF/ELF 被 Root 接受后，才能运行 pack_build。
7. pack_build 保留整个原 MF 的所有成员，包括所有 stderr warnings、argv、stdin、stdout、回执、RESULT 和 retained ELF，并加入原 MF 本身。target 继续由原磁盘守卫计量，却不当成 immutable evidence 来搬。ROG receiver 全部 archive 预验后，创建独立 received_build_v1、完整复制/读回/fsync。source metadata 原样作为来源证据；ROG destination metadata 必须真实重新产生。
8. receiver 只写 TRANSFER_RECEIPT.observed.json，accepted_by_Root=false。Root 接受新 receiver 原 H0 和全部输出后，另以 create-only 写最终 TRANSFER_RECEIPT.json 并批准 integration AUTH。原 integration consumer 要求该 true 字段、同一 source freeze、原 build H、同 ELF 字节及新 ROG 身份。本包不能自行把未来 H 或接受状态写为成功。

COMMON_FIXED_BUNDLE 已含本后继 21 个固定源全文；Root 无需再次逐件拼接这些源。COMMON_INSTALL 只补三份实际 descriptor、完整原始 compiler profile 文本、同源 freeze，以及 ROG 的准确 numeric binding。请保留 profile 的原始 JSON 字符串，不能把纳秒整数经 JS Number 改字。ROG numeric binding 仍沿原 4 个 actual 字段与两条明确 root relocation；准备器不产生新的 ORT epoch。

## 有限预算与传输成本

完整物料全缺时，raw=454,337,778 B，至多 14 段；不假设压缩率，含每段最多 65,536 B 膨胀后压缩字节至多 455,255,282 B。PACK/RESULT/MF 另留 16/32/8 MiB，因此 pack 写上界 513,975,538 B，小于 512 MiB。可选 desktop→ROG workspace raw 至多 110,829,486 B、4 段，含全部 metadata 后写上界 169,811,886 B；它是一个独立有界阶段。desktop install 写上界 499,720,844 B；ROG workspace install 写上界 157,261,128 B，均在各自 512 MiB 帽内。

pack 的两个候选根最坏会多一次完整不匹配读取；五个源读轮次、十个固定 alias、两次压缩输出读回及 160 MiB metadata 余量合计 3,736,525,564 B。它使用明确的新辅助 4 GiB returned-read 帽；早稿 3 GiB 不足以覆盖这个保守路径，原科学 8 GiB reader 门没有改变。

原 output_inventory 的 256 件/1 GiB 是写 RESULT **之前** 的门。完整构建 MF 可以再含至多 16 MiB RESULT；运输再加至多 1 MiB MANIFEST。所以本包接受至多 258 件（含 MF 本身）、raw 上界 1,091,567,616 B、至多 33 个 32 MiB parts。pack_build 写上界 1,152,450,560 B，receive_build 写上界 1,133,576,192 B，分别使用明确的辅助 1,280 MiB 写帽和 6 GiB read 帽。不能把这些连同工作区隐藏在一个 512 MiB 准备阶段里。

H 上限：locate/pack/local Git 900 s，install/build transport 1,200 s；工作/收尾分别 810/870 或 1110/1170 s。材料化独立 H120、work90/final110、512 MiB RAM、64 MiB read、16 MiB write。详见 BUDGET 与逐项 request。CPU/RAM/write/时间是选择的有限上限，不是已证明实际足够。所有申请仍须 fresh statvfs/cgroup/RAM 观察；每个新文件创建前观察原 12 GiB free floor 加剩余写上界，不声称 reservation。

现有受控工具只有 versioned binary_read（每次至多 64 KiB）与 binary_upload 的 chunk/whole-size/SHA commit；没有从工具清单观察到直接 operator-to-operator copy。跨机中继必须保留每段版本/chunk SHA/总 SHA 和上传回执。工具说明不承诺排除不合作的并发 writer；Root 只使用新私有接收路径和同一 upload_id，不触旧文件。科学目的文件仍由本包再次 O_EXCL 建立，不能拿上传成功代替接收验证。准备源、原 PACK/RESULT/MF、已收压缩 parts 和回传 evidence 全部保留在原拥有根的磁盘/聚合计量中，不假设运行前可以清理。每份压缩 bytes 在两机的存储、Root relay 和 binary tool 内部读写另记，不能把扫描次数当作物理 I/O。

## 失败与范围

所有已创建文件和部分写入保留，首错不被 cleanup 覆盖；不可重新清空旧根、删除失败或重发未知 H。close/fsync/末次 pin/时间失败都不得 H0。RESULT 可能先于晚期 MANIFEST/close 错误写完，因此总验收必须同时看原 H0、完整 MF 与最后 summary。

本包不改变原 Owner7、defaultfeatures、lock、原 8+4+1 操作、12 GiB/8 GiB 科学资源门；不做新训练，不加载模型，不执行 ELF，不查询云凭据。最多一个可选 local Git Owner 是准备开销，与原 13 个 scientific Owner commands 分开。新科学成功、跨 host ELF ABI、当前可用 RAM、实际压缩率均仍未知。

所有未知实际槽留 null。源码完整可执行不等于对缺失真实身份的默认批准；必要输入包括本机观察原 H/raw descriptors、locate/pack/install 原 H0、原 build H0/完整 MF/ELF、receiver H0，以及 Root 最终接受回执。

## 当前固定根与来源边界

Root 已完整发布 desktop 原 observer 于 `85da016ff903017c8c109b4f09833c754162d5c8`，接受的 identity epoch 于 `a00611df3d098b0849e5a2eac3a7151f5c39a9e7`。97 个 compiler 路径、15 个 Owner 角色与三个原始 descriptor 全部接合；这些是本机身份观测，不是空间或科学执行批准。本作者因串行 Git 窗口未再取回这些新原件，包内准确标为 Root 已报告的普通 ref，不伪称二次全文独审。

双方容量证据普通 ref `bbb92c82a9aea88f94b160703ffbcb886f79bbfc`：desktop 的 `/home/qian-qi/.cache` 可用 18,629,439,488 B，ROG 为 40,268,005,376 B，均可写且在观察时超过原 12 GiB floor。desktop `/dev/shm` 仍低于门；desktop `/data` 可用但 ROG 不存在，因此本后继只固定共同 cache 路径。新根在报告时未创建；材料化器要求实际仍不存在，并逐创建步骤复查容量。构建入口仍执行原 fresh free/disk/memory 门。

statvfs、MemAvailable 和无父 cgroup 上限均不是 reservation；不据观察把 8 GiB 编译 peak 记为已证明足够。原单根 12 GiB、两根聚合 20 GiB、每阶段内存 8 GiB 和可用空间 12 GiB 均不降低。所有准备日志、压缩 parts 与回传证据保留并计入根占用。实际工作可能因并发占用或真实峰值失败；保留前缀，不自动改路径、扩帽或清理其他项目。

## 精确迁移与后续填写

`QUALIFICATION_RELOCATION.patch.json` 使用明确 UTF-8 byte offset 的可逆 splice，完整父/子 SHA 逐项约束；巨大单行 TREE/CACHE 不展开成数 MB 的假精简 unified diff。五个完整新源在本包单独提供。完整七份资格 metadata 模板保存在 `QUALIFICATION_MIGRATION.json`，批准和未来执行槽仍为 false/null。prep 自身的新增八个 Python 原文及 create-only diff 单独提供，ROOT 来源与 science freeze 不混用。

Root 先把三个已接受 desktop descriptor 的完整 raw JSON 原字填入共享 source 与 compiler profile；原 ns metadata 不经过 JavaScript Number 重编码。ROG 仍使用既有实际原 runtime epoch，后继不安装新数值库、不造新模型。每机实际 locate/install/H、共享 source freeze、跨机 ELF 新身份与最终 transfer 接受回执必须来自随后对应阶段；本包不提前填写。
