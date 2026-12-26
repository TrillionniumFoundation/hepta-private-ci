# MiniLM v3：固定失败前缀、四项获取、离线安装和 runtime 观察

本包是源码后继。旧 staged acquire 的 H1 保留；当前获取、安装、writer 和 observer 尚未运行，AUTH 中对应实际槽未填。Root 是唯一正常分支、宿主和 H 调度者。

## 固定来源及实际前件

旧获取实际提交为 `5d5b9f710dfe17ce27ea3bdb44dd91080b530950`。原 22 个 Owner 中，前 21 项完整，fetch_22 在第一次 302 的来源检查失败；该 ONNX 前缀为 0 B，不能复用。旧报告没有保存被拒目标，后来的观察不用于补猜旧目标。

Root 单次 metadata 观察提交为 `abc6801e88af4717a32e305a45afd9e8b93d56ea`。原 3,821 B OBSERVATION 的 SHA256 为 `7fe119b89b063a6e27feef721034b2fe06e0988c660fc196ac194f7d409e42aa`，本包将原字嵌入 source_v3。该次响应明确为 HTTPS、`us.aws.cdn.hf.co`、有效端口 443、无 userinfo/fragment。它只做了一个 GET 和头部观察，没有跟随、读取 body、写入、安装或 forward；原 `download_authorized=false` 保持。

官方 [模型下载文档](https://huggingface.co/docs/hub/en/models-downloading) 和 [Hub metadata](https://huggingface.co/.well-known/meta.json) 均列出此确切 CDN 主机，Root 已独立打开核对。v3 只为 **fetch_22** 增加此 HTTPS/443 来源；其余三文件保留原来源集合，不允许任意 `.hf.co` 子域、非 HTTPS、userinfo 或 fragment。

原 English MiniLM revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`、20 个 wheel、6 个模型成员、原 METADATA/RECORD/CRC/依赖图均不变。ONNX 仍为 23,046,789 B / `b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21`。未来响应是否支持所需 206 尚未验证。

## 获取阶段

获取根仍是原 v2 task root，新增 `source_v3`、`transport_v3`、`acquire_v3`、`wheelhouse_v2`、`model_v2`。原目录及失败记录全部只读保留。18 个 native 源文件为 180,333 B；materialization map 固定所有 blob、路径、字节及 SHA，要求普通文件 mode0600、目录0700、只创建新项。获取输出目录不得由材料化提前创建。

新入口先完整读取原失败 MF 的全部 134 成员，并核 22 条原 receipt/argv/stdin/stdout/stderr/JOB 的相互对应。随后完整读取并核对 21 个已完成对象和已完成 ORT 的原内容及 metadata。总共 **22 文件 / 49,701,002 B**，全部通过准入后才复制到新目录，每份复制再次读取原件并完整回读新件。旧空 ONNX 只保留并检查，绝不作为已完成对象或有效续传前缀。

新网络阶段严格只有 `fetch_22` 至 `fetch_25` 四个 Owner：

|索引|文件|原完整字节|主 GET|文件检查时限|Owner 时限|
|---|---|---:|---:|---:|---:|
|22|onnx/model_quint8_avx2.onnx|23,046,789|44|1,186 s|1,216 s|
|23|special_tokens_map.json|112|1|61 s|91 s|
|24|tokenizer.json|466,247|1|83 s|113 s|
|25|tokenizer_config.json|350|1|61 s|91 s|

ONNX 每段 512 KiB，最后一段 502,405 B。44 段都从同一原固定 revision URL 开始，逐跳保留同一 Range，要求精确 206/Content-Range/长度；不接受大文件的 200 fallback。三个小文件要求完整 200。总 47 个主 GET，最多 188 次显式重定向跟随、235 次 HTTP open；新 body 共 23,513,498 B，47 个 EOF 探针，最多 2,048 次 body read。没有隐式或自动 retry。

60 s 段 deadline 和 socket 10 s 是程序中的检查，不证明整个 DNS、urllib.open 或 HTTPResponse.read 至多多阻塞 10 s。原 Owner/H 提供独立的进程关闭边界。H/work/final 保持 5,400/5,160/5,320 s；1 GiB、CPU100、8 GiB parent read、1 GiB write、2 GiB sampled owned disk、2 GiB free reserve 原值不变。磁盘/free 检查仍是抽样，不能声称独占空间或连续每秒采样。

成功时额外写入原 source.json，得到完整 27 件 / 73,216,651 B。任意失败保留首错、当前部分文件、已完成复制和已执行命令，后续四项立即停止，不删除、回滚或自动续跑。

## 安装授权与离线安装

旧 25-Owner 成功 schema 不再使用。未来 install AUTH 必须绑定本次 **4-Owner continued acquire H0**、完整终态 summary、RESULT、MF、ACQUIRED_INPUTS 和 Root review；旧 22-attempt H1 单列保留。不能只因 RESULT 内写了 passed 就接受：后续输出或 close 出错仍使终态失败。

最小 writer 只新建 `transport_v3/AUTH.install.json` 和 `MATERIALIZATION_INSTALL_AUTH_v2.json`，不执行安装。它先核完整 stdin 长度/SHA、duplicate JSON、原完整模板及 18 件源；旧获取 AUTH 也是只读输入。新 AUTH 采用 O_EXCL/O_NOFOLLOW，完成两次全回读后核 19 个旧输入首末完全相同，保留旧 root/transport 项，最终 receipt/close/summary/H 联合判定。

Writer 的新源单件帽为 128 KiB，以覆盖 67,447 B 主入口；总显式读取帽仍 1 MiB，正常最大配置/AUTH/receipt 投影为 950,532 B。Root 后填正常 source publication、approval publication、已有 acquire AUTH pin 和批准的新 install AUTH 原文。publication 是 Root 在 pin-bound config 中提供的来源引用，writer 不访问 Git，也不自造 H 状态。

实际安装仍是原四个离线 Owner：private venv、--no-index/--require-hashes 安装、pip check、installed inventory。仅 find-links 改至新 wheelhouse_v2，`venv_v1` 必须不存在；20 wheel 与实际 bootstrap pip 的完整检查不变。安装 H/work/final 保持 900/780/860 s，4 Owner 上限 120/120/20/30 s。无网络、无 ORT 导入、无模型 forward。

## Runtime observer 接合

Observer 使用独立新根 `ndu-minilm-runtime-observation-282018167c22-v3`。17 件 native 源为 158,572 B。它读取新 install_v3 的五个完整证据输入，并明确区分 old ORT H0、旧 staged H1、new four acquire H0、metadata-only 302 H0 和当前四 Owner install H0。

数值工作沿原 12,386 B observe_numeric.py，不改原 MiniLM constructor、Owner7 或 Epoch：一个 Owner，一个 English MiniLMEncoder 构造，Tokenizer.from_str 和 ORT session load 各一次；没有 encode、session.run、Q24、Cell 或原 13 项科学资格重放。构造可能包含模型解析及图优化，额外实际时间和加载文件会记录；内部 MAC、物理价格仍未知。H300/work240/final280、4 GiB/CPU100 和原读取/输出帽保持。

当前 catalog 是实际加载文件的候选观察，不是已批准 numerical epoch。Root 必须在实际 H 与完整输出后审核；后续 forward 才触发的未知 lazy module/dynamic library 仍受原 Epoch 门约束，安装清单不能代替加载清单。

## 源级验证与范围

相对三个精确父包，本包 Python 源差分为：producer 26 hunks +458/−82；observer 9 hunks +61/−20；authority writer 9 hunks +30/−24。所有差分已经纯 JS 正反零模糊重构；原 Owner、wheel verification、bootstrap selection、模型和数值 constructor 原字保留。新根、原实际 H1/302 与所有 freeze/AUTH/map 已联动。

作者全读了旧 RESULT、MF、fetch22 stdout 和 Root review；Root 已独立收齐并发布全 134 件。本文没有把作者未逐件阅读的其他 132 个旧日志称作独立完成。新 candidate 在运行时仍会逐件读取全部 134 件。

本包只保存不可变源码和支持资料：0 H、0宿主、0下载、0安装、0模型、0 normal ref。所有未来实际槽为 null，批准位为 false。Root 可先审核并发表，再材料化 source 和 approved acquire AUTH；完成真实获取后再批准 writer/安装；最后才是独立 runtime observer。
