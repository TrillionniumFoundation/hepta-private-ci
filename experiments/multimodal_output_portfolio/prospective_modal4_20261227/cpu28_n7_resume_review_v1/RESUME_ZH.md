# CPU28 / N7 同键续接说明

本报告只读本地保存的原请求、源码与 metadata，没有调用 H、提交 START 或修改
旧证据。隧道恢复是 root 新观察；本报告没有据此推断旧远端作业已成功或从未运行。

## 1. 先恢复原 reconcile，不创建新 key

唯一需要恢复的是 `ndu-cpu28-env-samepath-reconcile-29c21622-v1`。历史交接明确
绑定 `NORMAL_RECONCILE_REQUEST_COMPACT.json`：230,701 B，SHA
`d00409fae56cbbed8299f328a578326e635a7b40169c8d11388770d361036dd6`。

同目录 `NORMAL_RECONCILE_REQUEST.json` 是 620,695 B 的不同请求草稿：key 相同，
但 argv 中的 Python 源和 stdin 都不同，不能互相替换。两者解压后的实际 10 文件
计划和待补 8/9 号原字相同，不意味着正常运行请求 digest 相同。原正常控制没有
返回 job ID/request_digest；文件 SHA 不冒充控制器 digest。详见 REQUEST_IDENTITIES.json。

root 的恢复顺序：

1. 优先只读取固定 ROG 目录下已有 `rog_transport_v1/INTENT.json`、`RECEIPT.json`
   或 `FAILURE.json`，若已有真实 normal_job，就据该 ID 读原正常终态与完整两流。
   无文件或读取失败本身都不能证明原操作从未发生。
2. 若仍无 job ID，只沿正式幂等入口恢复上述 **同一个 COMPACT 请求、同 key**。
   这由 root 执行；不替换 argv/stdin、不换 key、不删除目录、不扩大限额。
   若控制器返回 digest 冲突或任何失败，保存原返回并停在该事实。
3. 原 normal 若仍在途，继续读原 job。若 FAILED，保留已写前缀；不自动重启。
   若成功，取得完整 receipt、gzip 原件与正常请求/START/status/logs，再独立核下节
   的 10 个原件和全部正常日志。

固定镜像根是 ROG 上的原 desktop 绝对路径：

`/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-encoder-29c21622-v1`

这是 **metadata 原字镜像**，不改变 ROG 的科学 Python/NumPy，也不复制模型。
原 reconcile 只允许已有文件逐字核同，缺失时只可新建 index 8 的 SOURCE_BEFORE
与 index 9 的 LOCK。前 8 件如缺失即拒绝；已有字节不同即拒绝，绝不覆盖。
`rog_transport_v1` 使用 exclusive mkdir；不要以新 key 再调用来穿过已有输出。

## 2. 必须核的 10 件

完整绝对路径、bytes/SHA、原状态和本地来源在 TEN_FILE_CONTRACT.json；总计
**1,358,324 B**。顺序为四份 ENVIRONMENT_NORMAL 原件、五份 environment_actual
原件、最后 ENCODER_LOCK。第 9 件（index 8）原 binary_write 曾超时，其后
file_info 也超时；该历史继续 UNKNOWN。第 10 件未进入原逐项写循环，但可能由
原 reconcile 处理，不能据旧逐项循环的 NOT_SUBMITTED 推断当前一定不存在。

未来成功需要同时核：

- 原 normal `succeeded/exit0`、完整 durable 两流、job 一致、offset/EOF/hex 字节
  与 status.log_bytes 一致，无 timeout/truncation/log error。
- `RECEIPT.json` 与 stdout 原 returned report 原样一致；正常 job ID 与 INTENT/
  receipt/bundle 一致。
- `TEN_ORIGINALS.json.gz` 完整 size/SHA 与 gzip CRC/EOF；解压后的所有10条
  UTF-8 原件重编码后 bytes/SHA 与本合同逐件相同，原 absolute path 不重写。
- LOCK 的 environment_actual 引用仍是原4+5原件；旧 desktop 环境 normal
  `1a2b7ae7508-d253-3df0a` 不得被新的 ROG transport job 代替。
- `preparation_plan_identity=null` 保持；新 plan 之后单向绑定此完整 lock。
- 原 index 8 的 UNKNOWN 历史仍保留，只把当前文件状态另行确认。

`verify_saved_mirror.py` 是供 root 之后本地使用的只读验收器：只接受保存的原件，
没有 H、网络、subprocess、文件写入或模型依赖。本次只做 AST，未把它运行在
尚未取得的 ROG actual 上。它要求一份覆盖全流的正常 read 原件；若原控制是分段
收取，root 应先按真实 offset 保留并提供正式完整聚合，不能补造缺失段。

## 3. 镜像验收后，才安装 N7 源码

原安装请求未在旧交接中提交。唯一请求为：

- `runtime_hia_n7_cpu_source_preparation_v1/NORMAL_SOURCE_PREPARATION_REQUEST.json`
- 629,201 B，SHA `a3ccbd30d983ccf90e2f1a021434f30691e2f2315485c77e35b3b7cf55aad941`
- key `ndu-n7-cpu-source-only-29c21622-v1`，host `rog`。
- 180 s normal / 150 s body；CPU 90/100 s、100% quota、512 MiB、nice 15。
- 目标根 `/home/qian-qi/work/ndu-modal4-prospective-evaluator-29c21622-cpu-v1`。

安装器会在创建 N7 根之前，再完整读取上述10原件并核全部身份；然后 create-only
写167源码文件，121科学源+2执行器仅 AST/compile code object，不执行对象。
若目标根已经存在，不覆盖；先查固定 `source_preparation_v1/INTENT.json` 和原
正常身份，不把“旧本地交接未提交”当作新的现场事实。

成功读回应核 `STATIC_REPORT.json`、`PROCESS.json`、`SOURCE_AFTER.json`、
`SOURCE_READBACK.json.gz`、`FILE_MANIFEST.json`、`ARCHIVE_RECEIPT.json` 和完整
`SOURCE_PREPARATION.original.zip`。167源码逐字、123 AST、174 ZIP成员全部
SHA/CRC/EOF；完整输出177文件的静态计数不能与174 ZIP成员混淆。

固定 source MF 为 `d7047ebaa01349efbad659246ab19c67ad6830119765cb5173af2a6ec52c6b0a`；
executor MF 为 `1c156c943149982d9993ebcd9e45b5c04e21b593f470d634bdff9055d27d6505`。
本报告不改已发布 `bede995e…` 源码，不执行 prepare_public_plan。

## 4. 后续仍不能省略的 CPU31 门

源码安装成功后，由 root 按实际 CPU lock 构造并验收 preselection plan，再选择
窗口、生成公开 observed 与两份 manifest，然后才在 desktop 准备精确31文件目录：
`CPU_BINDING.json`、`GPU_INPUT_MANIFEST.json`、`SOURCE_PUBLIC_MANIFEST.json`、28份
observed 原字。旧 GPU 名称仅是公共观察 ABI，backend 仍必须明确 desktop-cpu-f32。

不能现在补成功占位：实际 plan identity、7窗口/28 observed 的原来源身份、两个
完整 manifest pin，以及 root 的一次 CPU 科学授权仍需真正产生。source descriptor
保持原样，staged name 另行指定；私有目标、模型、receipt 和临时文件不进入31文件
namespace。ROG N7 数学环境保持原版本。CPU28 和 N7 的科学 START 均由 root 管理。
