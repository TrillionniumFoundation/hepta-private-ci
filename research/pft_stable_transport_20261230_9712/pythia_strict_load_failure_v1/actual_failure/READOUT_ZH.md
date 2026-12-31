# Pythia-14m 唯一实际：已回收的严格加载失败

## 实际结论

正常 Colab 公共资源路线完成了 plan、execute 和 collect，执行已终止，所属 kernel/runtime 已正常释放。科学子进程在 load_public_checkpoint 阶段失败，未进入任何 forward、特征提取、候选构造或质量判断。本次不是成功的 greedy replay。

固定公开 checkpoint 已独立获取一次，实际最终响应应用层读取 28,143,920 字节；完整 SHA256 为 116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1，写入与独立重哈希一致。HTTP 打开 2 次，其中 1 次为正常重定向；无自动重试、resume 或 range 请求。TLS、报头、DNS、传输缓冲字节和实际货币费用没有测量，不能写成零。

配置构造、官方模型实例化、CPU/F32 转换与 safetensors.load_file 均为 attempted=1、completed=1；load_state_dict(strict=True) 为 attempted=1、completed=0。严格加载抛出异常前，匹配的张量可能已部分复制进模型，因此不能声称零权重读取或零权重装入。所有 forward 计数、token positions、candidate constructions、autograd 和 optimizer updates 均为零。

## 原始诊断记录缺口

原 RESULTS 只保存 RuntimeError 类型和 see_private_controller_log 占位文本。已完整回收的 science stderr 为零字节，science stdout 只有状态及计数摘要；外层 stdout 与 OPERATOR_RESULT 原字节完全相同，外层 stderr 也为空。具体异常字符串和 traceback 未被原程序保存，不能事后补造，也不能仅根据当前现象宣布根因。

归档只有 11 个 JSON/文本成员和 ARCHIVE_CONTENTS，共 12 个成员；没有输出数组、候选权重或 checkpoint。checkpoint 按原冻结协议不在收集产物中；不能据此宣称目前本地有可复用 checkpoint。

## 实际成本

| 范围 | wall 秒 | CPU 秒 | 峰值 RSS KiB |
|---|---:|---:|---:|
| 一次公开获取完整子进程 | 0.868307106 | 0.410170 | 26,384 |
| 一次科学加载完整子进程 | 19.399756367 | 14.801436 | 484,416 |
| 外层程序自身，写最终 receipt 前 | 20.458692515 | 0.262316429 | 112,652 |

外层 wall 包含等待子进程，与两条子进程 wall 不能重复相加。外层 self CPU 与各 owned child CPU 分列；科学内部 main 计时覆盖范围更窄，不能取代完整子进程成本。控制器完整 CPU/RSS、云计费时长和货币费用未知。565 秒是 phase admission deadline，最终 hash/packing 没有独立的 565 秒硬中断；正常声明 profile 的总上限仍为 600 秒。

原历史 fetch 的 UNKNOWN 身份没有被本次新公开获取关闭；潜在重复获取成本明确保留。新任务仅执行一次，没有为补日志重放。

## 来源与公开边界

生产源为 80,464 字节，SHA256 84bda1bc85edef9e28e92a3000f5037c258d09299d087fcca4d78d3b06004029。执行协议 SHA256 为 5a857efefd97ea5e2a84b31222766288771214f80004f1899d51715e0137fb8a；原请求冻结 SHA256 为 0b1f1a0761b8729f6f25877425218c6b2debf9dbc48e021522b67368fb3dec7b。24 个源/输入成员的运行前后身份一致，并与冻结本地字节逐一核对。

normal public-ml-600s-work1g-art32m-v1 合约 SHA256 为 ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc；无指定账户、无安装、无私有输入伪装。完整原始远端回执保留在私有 Library 包中；公开 NORMAL_ROUTE_PUBLIC_RECEIPTS_V1.json 是字段白名单投影，移除了账户、主机、job/request、endpoint/session 和远端路径，保留原始控制器 stdout/stderr 的字节数与 SHA。原始 content.text 保留，超出 JavaScript 安全整数的值以原始文本为准。

标记 original 的 10 个文件是已检查无上述私有标识的原文字节拷贝，没有重写成“成功”状态。POSTRUN_AUDIT_V1.json 的 156/156 检查只证明本次来源、状态、回收、成本及成员身份相互一致；不证明模型加载成功。该只读整理没有读取 checkpoint、解码数组或执行模型。

前置 8 组、93 个断言的有限 stub 资格原成功记录继续保留；它们没有覆盖真实 checkpoint 与官方模型的完整 schema，不能用来抹掉本次实际失败。后续修改须新版本审阅；不得用 strict=False 绕过严格 schema，也不得改动本轮原记录。

