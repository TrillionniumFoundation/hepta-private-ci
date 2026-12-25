# Omni distribution observer 完整后继候选：只读核查与交付

## 结论

旧 404 原件不足以确定失败 distribution owner、精确版本或 URL。这三项继续为 unknown。已准备一个独立、完整的 SOURCE ONLY 后继版本：21 个科学源槽位和 30 个输入不变，使用已实际通过六例观察资格的两个文件，保留原完整模型目标。没有启动 provider、查询旧作业、导入候选、安装依赖或运行模型。

候选根为本文件所在目录；`source/` 是封闭科学目录，`execution/` 是字节 staging/builder/bootstrap，`plans/REQUEST_TEMPLATE.json` 给出所有结构化 H argv。原 alias 全部 21 源及 freeze 留在 `history/alias_source_v1/`，本轮不修改原失败包或旧 metadata 任务。

## 1. 原失败能证明什么

原 science UUID `915840fb-9b7a-4cc9-a2a6-b11800dabeb7` 是真实 failed / exit 1；其控制 H 退出 0 不能替代 science 结果。原 imports 记录明确指向 `google/__init__.py` 的普通第三方来源查询，异常为 HTTP 404。原 `source_publication` 为 `5e7da25bf652e25b83a618c0aa672dfd5a41c741`，freeze 为 `63de3f40c7decf482a29156e34769c468366bb71e6c197b7a4f4926def5fa348`；已机械核本地原 21 源和实际 science 首末身份相同。

原 `_loaded` 未把 `owners` 和当前 `dist` 写入 rejection；原 `_open` 在成功取得/检查响应后才登记，因此失败的 404 不在 116 次成功 HTTP 账本内。traceback 没有局部 URL/name/version。其他成功分发、requirements 行或 `google` 模块名不能唯一补回失败 owner，不能猜成 protobuf、google-colab 或任何版本。原摘要请求数/forward 数仍为 null，不补 0 或“模型成功”。

完整原 archive 是 3,467,932 B / SHA `43701904826917d098cd5c665a822ba5eae2ed5b50c73737c2383f23c3db9c06`，232 个成员的验证说明、实际状态投影、原拒绝和费用范围副本在 `evidence/alias_failure/`；本轮没有重新拷贝大模型或重解整 archive。旧三次 RapidFuzz CPU 调用以及 2,554,082,265 B 已登记 HTTP body 保留，不能把 404 未读 body 当成全部网络开销精确值。

独立 metadata UUID `1bc9ddf9-69d6-447e-8692-7e0da9171c33` 最后保存为 UNKNOWN / FileNotFound、stopped=false。cancel exit 0 只证明请求已提交；release exit 2 / FIXED_RUNTIME_NOT_FOUND 是 blocked，不证明释放。候选没有引用该 UUID 作为新请求，没有改 key 重投、配置、权限、路由或状态。

## 2. 继承的真实有限资格

observer source `972306a4ff3166433c8c30ba1cdc56ed3a4446ee` 的六例已实际执行，H `1a2a31b4d95-d253-1353a` succeeded / exit 0、完整 durable terminal、78 B stdout / 0 B stderr 双 EOF；固定工作是 6 cases、4 fake opener、2 namespace owner 调用，0 网络/provider/model。完整 RESULT 与 terminal 副本在 `evidence/observer/`。这不是本轮完整 worker、真实环境、ABI 或模型通过证据。

本候选逐字采用该资格绑定的 `loaded_closure.py`（99daa274…）、`official_wheels.py`（5d3a4294…）及原样 `torch_overlay.py`（de35313e…）。资格覆盖：404 和连接异常的失败尝试保存、原 256 尝试上限、headers 拒绝并关闭响应、完整成功 body，以及多个 namespace owner 中当前失败 owner 的保存。

原 alias guard 的 18 项资格仍是其历史范围。此次纯 AST 比较确认 `_virtual_torch_source`、`distribution`、`preimport_native` 和其他未改方法相同；`LoadedClosure` 只有 `_loaded` 与 `observe` 增加 context 字段。不能把旧 whole-file 559b… 当作新 whole-file 99daa274… 身份。

## 3. 精确改动与未扩张的准入

21 件中 15 件逐字不变。两个观察文件来自上述实际资格，另仅给 `worker.py` 的原 finally 增加一行：在 `closure.close()` 之前保存 `list(closure.wheels.requests)` 到 `RESULT.official_wheel_http_attempts_before_close`。原 close、文件/设备首末检查、异常传播和失败判定随后照常执行。该独立赋值只经过静态核查；六例不被描述为测试了完整 worker。

这一行防止 close 自身失败遮住已经记录的请求；它不使失败变成功，也不保证强制终止或磁盘故障后必然有完整 RESULT。模块 rejection 的写盘错误仍有永久锁存，早期或末期 IO 故障以外部真实终态和可得 partial 为准。

3 份协议只更新版本、已知失败、六例范围与执行前身份；bootstrap 仅改独立工作根为 `ndu_full_checkpoint_text_distribution_observer_v1`。`build_payload.py`、`stage_bytes.py`、科学 `launch.py`、真实 Owner 输入、30 输入 pins、十个 wheel、官方 HTTPS/whole-wheel/RECORD、native/ABI、no-site、T4、Python、模型/生成器与全部 deadline 原样保持。`review/FULL_PROFILE.patch` 与 `review/AST_DELTA.json` 给出精确差分。

新增观察中的 `distribution_owners` 和 `active_distribution_owner` 是已安装元数据观察，不能称该分发已获官方认可。URL 在 open 前登记；原 exception 原样抛出，失败请求也消耗原 256 次上限。没有新增来源域、允许目录、redirect、retry、第三方版本例外或宽限时间。

## 4. 输入、来源和资源计划

新 freeze 是 6,070 B / SHA `7bb27eb2030950ae3135bc8bf91f9e78bc7b8f34c499d372df0e4bc74baab7a8`。全部 30 输入与旧 science 首末身份相同；已对 ROG 原 `model_code/config.json` 做本轮普通文件观察，952 B / 871168e3… 相同。其余 29 项当前存在性不凭旧记录推断，后续原 byte stage 必须逐个实际读取并核 SHA；`INPUT_LOCATIONS.json` 明示该边界。

正常旧完整任务的五份真实请求证明账号是 `sunfo`，不是由其他轮次猜出的账号。新计划沿用 `/home/qian-qi/.local/bin/hepta-colab-account`；本轮只读该入口、dispatcher 源、资源合同和旧 argv，四个只读 H 均实际 0。未读 accounts/credential/release-map 内容，没有调用 SDK、manage、run 或 provider API。原 dispatcher 的正规已登记 release/ledger/身份检查保持。

资源仍为一个 T4 的 `research-3600s-128m-v1`，128 MiB 单文件、8 MiB 输出、同起点 3,600 s。科学 Python 固定 3.13.18 及原 executable SHA；CPU/GPU 的原容量/峰值门不改。H 控制进程的 512 MiB 限额不是 GPU worker 的内存预算。阶段上限为 120/180/360/480/1200/2880/3400/3470/3490/3540/3580/3600 s，不能逐段相加扩额。

所有原大型流和成本继续显式记录：独立 Torch 554,620,639 B、B 官方 wheel body 至多 5 GiB/256 attempts、四 shard 共 16,075,690,238 B，以及小 wheel、8 个公共资产和所有预检/IO。必须四 shard SHA、1,260 键和完整 READY 后才执行原四请求，最多 80 backbone forward、0 optimizer update；不声称 codec 或四模态完成。

Kaggle 没有已核的同一完整环境/资源合同证据，当前不提供可自动运行的 Kaggle 替代请求。正常 provider 准入若拒绝或现场任何原门不匹配，应保留 blocked/failed；不修改该 profile 或服务以适配。旧 UNKNOWN metadata 不被假定释放，资源可用性须由正常新准入返回事实决定。

## 5. 精确执行顺序与尚待真实值

`plans/REQUEST_TEMPLATE.json` 已固定独立根、provision key、job key、H argv、预算、8 URL/45 capsule/53 角色及三 artifact。顺序是字节 stage→核新 freeze/51成员→根真实出版收据→原 builder→核 payload→正常 select/create/bind→核 resource contract→一次 submit/run→原新 UUID status/read/fetch→单独 release。

唯一无法提前填入的量是实际 source publication、其 receipt SHA，以及未来唯一 submit 返回的 UUID；模板保持 `${…}` 与 ready=false，不能编造成功回执。这不是新的用户许可要求。根完成已授权的出版/源码回读和运行时准入后，按原字段实例化请求即可。原 builder/launcher 已严格消费完整发布 receipt；外部六例结果须由派发者绑定，不能冒称 launcher 自动读过有限资格。

stdout/stderr 用正规 `run read`，分别保留 next_offset/verified EOF；只有三份声明 artifact 用 `run fetch --destination`。不得再把非 manifest 的 stdout/stderr 当 artifact 抓取。control H 0、provider OS 0、子进程 Owner wait/ECHILD、归档 SHA、release 各自保存，不能相互替代。

## 6. 本轮实际边界

本轮只做普通文件读取、JSON 解码、字节复制/散列、AST 比较和文稿/请求准备。没有重新跑六例、任何 wheel/body 下载、候选 import、CUDA、checkpoint 或模型。原失败证据、metadata UNKNOWN 和科学准入全部保留。`review/CANDIDATE_MANIFEST.json` 与逐文件交付清单供根统一审阅和发布；语义差分很小，新目录整文件分组在 `review/PUBLICATION_GROUPS.json`，每组少于 500 行。
