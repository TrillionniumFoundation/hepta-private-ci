# 三样本 Laya 完整 CPU 前向：云通道只读预检

## 当前结论

**尚无同时满足现有合同与实际 readiness 的云执行路线。没有分配 runtime/notebook、传输模型或私有样本、运行 encoder 或训练。** 原始计数与源码 SHA 见 [EVIDENCE.public.json](EVIDENCE.public.json)，原始工具回执保留在仓库外私有目录。公开文件去除了账户别名、身份摘要及会话敏感字段。

Colab 账户可用，但现有通用私有 CPU600 合同的工作文件/FSIZE 仍为 4 MiB，不能直接准备通常的 Laya 大文件。另一 owned-encoder 路由固定不同的科学源码、输入名及准备配方，不能替换成 Laya。普通 Kaggle 私有 notebook 支持显式公开下载与小 private manifest，是合同允许的候选组合；但最新全部已配置账户预检均为 `ready=false / HTTP_ERROR`。该错误不证明具体鉴权原因或永久不可用。

不能把 Colab 限额误写成所有云路线永久不可行，也不能因为公开模型存在就声称云依赖、资源与执行已闭合。

## 1. 实际只读回执

| 步骤 | 原 job | 结果 |
| --- | --- | --- |
| 部署源、账户配置投影 | `1a2c4fbb28e-49c7-1c95e` | exit 0；6 个实际源码 SHA 与部署 manifest 相符；Colab/Kaggle 各配置 3 个账户 |
| 公开模型固定 revision 元数据 | `1a2c4fc7f2b-49c7-1c973` | exit 0；HTTP 200，只读取 3,313 B JSON；权重下载 0 B |
| 原成功账户的 Colab CPU readiness | `1a2c4fcbdd5-49c7-1c97a` | exit 0；authenticated/eligible/ready=true，active runtime=0，blockers 为空 |
| 同一账户的 Kaggle CPU readiness | `1a2c4ffb909-49c7-1c9ec` | exit 0；provider ready=false，`HTTP_ERROR` |
| 全部配置内 Kaggle 账户 | `1a2c5017730-49c7-1ca27` | exit 0；3/3 provider ready=false，均 `HTTP_ERROR`；无任务绑定或执行 |

读取的 CLI 中 `evaluate` 只调用 inventory/readiness/quota，没有 allocation/execute。元数据读取使用稳定唯一 idempotency key，未重放未知效果。Colab 观察完成于用户时区 America/New_York 的 2026-12-29 22:27:25；全部 Kaggle 观察完成于同日 22:32:21。失败 probe 的 `authenticated=false` 不是具体凭据失效原因的证明。

Colab 的 eligible 判定要求提供方公开规格存在 `variant=DEFAULT / accelerator=NONE / shape=STANDARD`。没有分配实例，因此物理 RAM、磁盘、CPU 数与实例依赖未测。readiness 和 quota 都不是分配保证。

**费用与配额：** 本轮无云计算分配；Kaggle quota 不可得，Colab readiness 不提供本任务价格或账单信息，不能声明剩余额度充足、运行价格为零或必然免费。

## 2. 原公开模型来源已核实

原部署固定模型 `convaiinnovations/laya-multilingual`，revision `e4e9ddf21a7b1903b7acffd8814ad4307bf63a67`。一次无鉴权、有界 API GET 返回 `private=false / gated=false`，revision 和两份 LFS 身份与 pocket4 pins 完全匹配。

| 文件 | 字节 | SHA-256 |
| --- | ---: | --- |
| `model.safetensors` | 643,835,514 | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| `tokenizer/tokenizer.json` | 34,363,188 | `609d8f4c067cd3950f88594c5a802616cea245823836ef5848ee4fc40aab5b6f` |
| `tokenizer/tokenizer_config.json` | 502 | 本地 pin `424b69444bf7b5809dc2cd2e36d0bd71b8055124dd24274d6db3c655d38205e7`；本次 API 只给其大小和 Git blob，不冒充全文 SHA 重算 |

来源：[固定 revision](https://huggingface.co/convaiinnovations/laya-multilingual/tree/e4e9ddf21a7b1903b7acffd8814ad4307bf63a67)。web open 未能访问 API；已有 ROG 上的 stdlib HTTPS 元数据 GET 成功，原回执保留。没有下载大文件，也没有确认云端缓存或下载速度。

因此无需把基座和 tokenizer 当作私有大文件上传。私有包只应包含必要原样本、adapter、准确 ACT 权重/状态、所需固定实现与身份清单，不能用随机 ACT、替代 encoder 或缩小模型顶替原任务。

## 3. 实际部署合同

版本为 `v23-readiness-diagnostics-29c21622-v2`。`hepta_compute_base.py`、`hepta_compute_adoption.py`、`resource_profiles.py`、三个 Colab private 模块均已逐文件重算 SHA，与部署 manifest 匹配，完整身份保存在 evidence。account CLI 另通过固定且哈希校验的 dispatcher 路由；未修改 release-map、账户策略、profile 或解释器。

| 现有路线 | 输入和资源合同 | 本任务判断 |
| --- | --- | --- |
| Colab private60 | 最多 16 文件；单文件 4 MiB，总 8 MiB，bundle 9 MiB；wall 60 s，CPU 45/46 s，AS 1 GiB，FSIZE 4 MiB | 完整模型不适用 |
| Colab `private-ml-cpu600-as16g-art96m-v1` | 相同私有输入限额；wall 600 s，CPU 550/560 s，AS 16 GiB，FSIZE/work-file 4 MiB；单 affinity、nice 15；不声称 aggregate cgroup 限额 | 内存合同变大不等于文件合同变大；通常 tokenizer/模型落盘超门，无通用准备阶段 |
| Colab `public-ml-600s-work1g-art32m-v1` | work-file 1 GiB；明确拒绝 private manifest/协议组合 | 不可把私有输入藏入源码伪装公开任务 |
| Colab `private-owned-encoder-cpu1560-as16g-art96m-v1` | 准备 900 s、科学 600 s、总 1560 s；仍为单私有文件 4 MiB/总 8 MiB；固定配方、六个输入名和 science SHA | science SHA 固定 `7cbb6e016b0294cb69d280ef90cc17c74405490ecd051b7b7acd6b3c4ace8db5`；不允许替换成 Laya |
| 普通 Kaggle private notebook | 有 `--internet` 和 `--private-input-manifest`；私有单文件及总量≤64 MiB；源码及包装源受 2 MiB 门；显式 CPU/timeout | 小私有包加固定公开模型下载是已有候选组合；当前无 ready 账户 |

Colab 私有协议通过 authenticated Contents 传输并绑定任务、源码、输入与前后 attestation。h 的普通文件上传能力不能扩大该云合同。没有尝试父 kernel 下载、tmpfs、分片、内存下载或换路径绕过文件门。

普通 Kaggle 不提供上述 Colab AS/FSIZE profile 选择器。不能把 Colab 的 16 GiB AS 写成 Kaggle 已有物理内存，也不能仅凭 `--timeout` 宣称 per-process cgroup 限额已验证。当前无法取得该实例 CPU/RAM/disk、剩余额度或依赖观测。

## 4. 原模型依赖和三行输入

原 Laya 为 `0.3.28`，code commit `a4a8921afebfd852bba0000475cfb6ab737a124c`；`common.py` blob `45b5e2a43d437cb50e4ac41320c4c18181749cda`，SHA `09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f`。原 Python `3.14.4`。刚完成的原 tokenizer 重建实际导入 Transformers `5.20.2`、Tokenizers `0.23.1`、Torch `2.13.0+rocm7.14.0`；它们不是云端可安装/导入的证明。此前公开 Colab 小任务只记录了 Python `3.13.18`、NumPy `2.4.6`。

`../tokenizer_binding/RESULT.public.json` SHA 为 `cba590143d5688210bc7b2ae488cfa65c29760a0e79804ff21d1f2d669bdb646`。32/32 当前 pin 重建通过，模型 forward=0，历史 GPU token/marker 字节仍不可比。索引 0/15/31 的序列长度为 381/842/844，head=150，markers=`[49,60,76,91,106,121,137]`，无 option/instruction/state 截断。

该 tokenizer-only 的 cgroup peak 恰好到 1 GiB，`memory.events.max=1481`、OOM=0，RSS=944,152,576 B；通过原门不代表有内存余裕。完整 FP32 权重约 1.29 GB 下界还不含框架、反序列化和激活，不能沿用头部或 tokenizer 的内存结论。

## 5. 已冻结诊断设计及执行缺口

[THREE_SAMPLE_PROTOCOL.declared.public.json](THREE_SAMPLE_PROTOCOL.declared.public.json) 固定索引 0/15/31，均为已见 TRAIN。每行仅做原顺序和固定左移 `[1,2,3,4,5,6,0]`，最多 6 次完整 encoder 前向与 6 次 fresh pooled→ACT；无拟合、晋级或新观察。反事实重建原 criterion 的插入顺序，保留 key、文本、state、instruction 和目标语义，再 tokenize/计算 markers/运行 encoder，不能只排列既有 logits。输出逆置换回原语义类别后派生 ACT 标量，不复用不同 PRICE/顺序的 ACT cache。

设计状态为 `DESIGN_FROZEN_EXECUTION_BLOCKED`，没有冒充可执行脚本已冻结。runner SHA、完整私有 manifest、ACT 权重/标量构造身份、云依赖与实际资源还须补齐；当前未创建 plan。三样本只能测位置敏感与接线，不能证明历史 token 一致、class-0 唯一原因、泛化或 NDU 收益。

已有普通 Kaggle CLI 的形状如下，尚未执行：

```text
hepta-compute plan --request-id <frozen-id> --source <absolute-source>
  --provider kaggle --account <configured-ready-account> --accelerator cpu
  --timeout 600 --internet --private-input-manifest <absolute-manifest>
  --artifact laya_three_sample_report.json --artifact laya_three_sample_evidence.zip --json
hepta-compute execute --request-id <same-id>
hepta-compute inspect --request-id <same-id>
hepta-compute collect --request-id <same-id> --max-bytes 2097152
```

未来若原合同恢复可用，应复用单一 request，未知效果 inspect 原 ID，保留失败且只释放本任务拥有的资源。当前三个 Kaggle 账户均未 ready；不能改变限额、fixed-source 门或账户策略补齐。后续若评估已有 Linux CPU host，应另记该主机的合同与观测，不能覆盖本次云预检。
