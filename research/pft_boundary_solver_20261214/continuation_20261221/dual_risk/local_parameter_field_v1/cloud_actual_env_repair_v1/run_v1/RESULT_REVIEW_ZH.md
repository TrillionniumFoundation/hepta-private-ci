# 标准 Colab 环境修复运行的终态

请求 pft-local-field-actual-env-repair-95e8-v1 使用事前发布的环境修复 wrapper（SHA256 4614907777f79eb2fd96736d5f942bd03c9d6443780aba360d0818650486a3ac，提交 84e84897ff07e34a054eca4422214dbc0302b0b6）。科学源仍为 fb041a61b1796128090b1babcad745d95bdfdc00；候选、模型、阈值和面板均未改。

此次 Colab Python 3.13.18 的 --without-pip venv、固定官方 pip 25.3 引导和隔离检查通过。预检报告 launcher 无 ensurepip；这仅属于本次实例，不能倒推上一次实例所有内部状态。随后 torch CPU wheel 下载阶段报 OSError 27: File too large，安装中断。科学进程启动和第三语料下载均为 0，completed=false、all_scientific_checks=false。平台 succeeded 只表示 wrapper 正常保留了失败材料。

原始日志、失败说明、TASK 及 4318 字节原 ZIP 全部保留，ZIP SHA256 89c4b81c8c59d6d578a0b5323deaf0191f2296912e76623cd0f53e002a141c0a。公开文本只用 [OWNED_COLAB_JOB] 替换拥有的云作业绝对路径；原日志私存。原字节 TASK SHA256 797b0efda8ab2a54c88d4e6053f04dccb9a23c917b54fe7792f44c57afe90d48。

## 资源合同定位边界

直接可确定的是下载写入报 EFBIG。约 33.6 MB 的进度是舍入显示，不是精确 limit 测量。只读源码检查在已安装历史配置与 runner 中见过 32 MiB artifact 默认及 RLIMIT_FSIZE 设置，但当前请求回执没有足够 profile 身份和最终 limit 值，不能精确绑定为此次配置。因此不声称已测出本次内核的 32 MiB 文件上限。没有修改限制、自动重试或循环新身份绕过错误。

## 成本与资源终态

| 记录范围 | 墙时 |
|---|---:|
| readiness/evaluate CLI | 19.2130938158 秒 |
| plan CLI | 16.0885747471 秒 |
| execute CLI | 80.4088277600 秒 |
| wrapper 内部 | 10.4454686120 秒 |
| collect CLI | 19.3659197770 秒 |
| 科学模型执行 | 0 秒，0 次 |

身份核对通过的输入、源码与 pip zipapp 为 17 文件、2039131 字节；部分 wheel 下载没有精确独立字节回执。CLI 与 wrapper 时间范围不同，不相加冒充计算计费；货币费用和 billed compute units 未提供。

最终 router=COLLECTED、phase=released。独占 runtime/kernel 的提交和释放各一次，释放确认；其他作业未动。后来另行冻结授权的 ROG 执行沿用科学候选，ROG 成功不覆盖本次 Colab 失败。独立失败审阅见上一级 INDEPENDENT_FAILURE_REVIEW_ZH.md。
