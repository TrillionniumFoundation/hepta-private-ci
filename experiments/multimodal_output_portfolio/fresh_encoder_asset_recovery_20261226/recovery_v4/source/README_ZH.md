# 环境恢复 V4：原 V3 失败后的有限续接

本候选只开放 environment 角色，不启动模型下载、编码器、SMT或科学实验。正在执行的 V3 model 作业保持其原权威身份、4200 秒工作上限和全部原件；它的活动前缀没有进入此候选。旧 V1/V2/V3 源码与失败输出均不修改。保留的 restore_model.py 和 MODEL_NORMAL_TERMINAL.original.json 是历史原文，当前入口不可调用它们。

## 固定输入和已有费用

原 V3 environment 作业 1a2b2eb2b6c-d253-30846 在 1203.41829469 秒以 fixed work deadline 失败，未进入 venv、pip安装或检查。原33个完整 wheel共79,038,008字节，以及 torch 已返回148,963,328字节全部保留。固定39包总长289,775,794字节；尚缺61,774,458字节，其中torch47,290,349字节。不得把原失败改称成功。

准入逐字核原正常失败终态、六份控制、全部131控制成员、132成员ZIP/CRC/完整SHA、旧发布source与真实commit，以及33 whole wheel和torch前缀。HEAD原件固定强ETag，原77次torch实际返回须形成连续148,963,328字节，末前缀SHA与固定原字一致。新目录复制原字后从实际末偏移续取，旧文件保持不动。最终必须核完整固定SHA，前缀不冒充完整资产。

独立读回 r2 已在正常job1a2b3038b02-d253-30b9c完成；首次reader将source manifest数组误作dict的失败原件另留存。该读回只验证已有资产，不运行下载器或pip。当前源码自身尚未运行任何恢复角色。

## 不改变的科学与安装合同

同一正常官方HTTPS URL、精确39个版本/filename/SHA、24旧wheel原身份、10个transformers源文件和Python3.12.3解释器身份均不变。沿用2MiB逻辑窗、每窗最多3次、全environment最多16次已分类瞬态重试；HTTP错误、认证/协议/ETag变化、磁盘/保全错误、工作deadline立即失败。不重新运行resolver，不重下已完整wheel，不在系统Python安装。

新工作根内 venv --copies --without-pip；只用已核PyPI pip24.0原wheel，--isolated、--no-index、--no-deps、--require-hashes、binary-only及完整安装report。新增关闭实际配置缺口：每个安装/检查子进程环境固定 PIP_CONFIG_FILE=/dev/null；pip install及pip check明确 --require-virtualenv。原HEPTA_RUNTIME_JOB_ID保留并前后核验。

这是根据实际 PyPI pip24.0 wheel（SHA ba0d021a166865d2265246961bec0152ff124de910c5cc39f1156ce3fa7c69dc）中的configuration.py做的静态修正。其_load_config_files在os.devnull时跳过global/user/site配置，而--isolated本身并不替代该条件。实际源码14,006字节，SHA5e4022052d21a73b0cf8b17442ee61bcf58efc1b3aefea1029160506e31b112b。未把不同字节的系统pip当本wheel证据。

## 有限资源依据

原torch从HEAD入场至终止保全的有效速度约133972字节/秒，含3次socket超时和2次IncompleteRead的已授权重试。新计划使用65,536字节/秒作为更低的预算估计，61,774,458字节需943秒；分配1900秒网络余量、1200秒安装及完整清单核验、500秒复制/源核对/控制开销，共3600秒工作上限，3780秒正常外层。1CPU/nice15，2GiB内存、900CPU秒、单文件2GiB、输出8GiB、准入16GiB可用空间保持原值。

无重试的Range窗上界31（torch23、torchvision1、transformers7），最多3个小wheel普通GET，HEAD上界9，Range opener上界47；原目录若有完整固定wheel仅会减少网络工作。该预算来自已见前缀和固定剩余数据，不是任意网络条件下必然完成的证明。若仍失败，原返回与失败前缀照实保留，禁止自动重启角色。

## 实际调用和成功门

仅在根审阅、Git固定并写入schema hepta.encoder-recovery.authorization.v4的真实授权后，才运行唯一environment模板。source_only_template和do_not_launch_before_root_publication只属于模板，不是工具参数。根必须保全真实normal START/STATUS/两流；程序必须完整匹配39包/10源、保留安装原report与全venv文件清单、SOURCE未变、PROCESS/RECEIPT通过且无finalization错误。模型、编码器和科学调用始终0；环境成功不能代替后续编码器资格。
