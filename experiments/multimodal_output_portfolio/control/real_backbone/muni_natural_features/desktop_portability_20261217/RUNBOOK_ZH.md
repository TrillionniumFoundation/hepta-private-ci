# 原 36-plan 自然图像试验迁移到普通 desktop CPU

状态：仅 Git 源码与字节闭包审计；尚未 stage、安装、下载、admission 或模型执行。本准备不触碰旧 Colab step-projection 请求或其缺失的 19 个载体。新目录只是已冻结自然试验的首次执行位置候选，不能据本文件声明完成。

## 1. 结论和当前真实阻断

可以保持原科学代码、cohort、参数、阈值和计费迁移到 Linux desktop。实际 run/admit/组件执行链没有调用 `hepta-compute`；普通账号找不到该 CLI 不会阻止原 `cpu_reference` 路线。无需复制 provider 配置、凭据或切换账号。

Root 提供的实际只读资源 job `1a28632e13e-774e-34f6` 已 exit0：home `/home/qian-qi`、Python3.12.3、当时可用磁盘58,170,519,552 B；普通 H 进程实际 cgroup `memory.max=4294967296`、`cpu.max=100000 100000`。这证明该次正常监督的资源设置可落地，不证明未来 admission 或模型内存已经通过。该次 affinity 为0..47，正式入口还须锁一核。

同次目标主机仅观察到 Pillow10.2.0、NumPy1.26.4，Torch/ftfy/regex 未找到。完整五依赖的实际导入和大权重缓存尚未准入。因此应先在该账号独立任务 venv 中完成冻结依赖和资产准备，再执行原120秒 admission；不能把旧 ROG 的包记录或成功先决实验冒充 desktop 准入。

本文件中的 desktop 新观察来自 Root 已完成的原进程，不是本代理再次 H 检测。详细原始回执 SHA 应随 Root 归档加入执行 manifest。

## 2. 精确执行闭包

原19源：Git closure `e88cda304471862ef4fbf70d0c6b12cf3df0b7bc`，142,649 B。全部原字节已独立 JavaScript SHA256/Git blob 核对，包含最终 run `cd8c8fd0e6c9705c3bda62476b7cb953a37ecd40`、admit `d65f4da0313e9fc0fdf241923ed7e4c2cc5001d4` 和 precision `a922cbaa49f378fe6b356014df1ff012eab676c6`。

还必须保留以下22件原外部源码/原库存记录，共452,232 B：

| 目标相对目录 | 文件数 | 用途 |
| --- | ---: | --- |
| components/ | 11 | 原 pretrained_components.py、WEIGHT_MAP.json 与9件 upstream 源/配置/许可证 |
| cursor/upstream/ | 4 | 原 flow.py、core.py、ops.py、LICENSE |
| inventory/ | 7 | 已完成 actual_v2 的 manifest、checkpoint receipt、summary、完整 tensor_inventory 与3件模型条款 |

以上41件总594,881 B，逐项路径/字节/SHA256/Git blob见 `portable_source_and_asset_manifest.json`，blob `d310f9f97328a2966270d38cffe7ffbf065721a9`。原 inventory 的6个成员与其 manifest 的字节/SHA链也已核对；它是历史逻辑 tensor 库存，不是新 host 的完整权重检查。不要重跑原 inventory forward/先决实验，也不要重写其原 host 路径。

原53行 Linux 隔离入口 `9bdc72851d5a4ee9dd6dd9efcf7e75fdd163d1e0`（2222 B）完全不改。加该入口后的42件原字节合597,103 B。机械 JSON 包 `source_bundle.json` blob `7656c55247a48b6fb431dcf5d9de0e50c11bfbca` 为649,031 B，SHA256 `cdc11c7b1f4ce20079bfa623b5601c346a4e8caf2c31414d8b30ed0f713f56c3`；只含源码/历史小数据，没有包、模型权重或凭据。

正常 create-only staging 后逐件复核 exact set/bytes/SHA/Git，并单独保存实际 stage receipt。不得以“包已上传”代替目标端字节检查。

## 3. 真实依赖；不扩大模型栈

实际直接依赖为 Torch、torchvision、NumPy、Pillow、einops。CPU admission 强制 `torch==2.14.1+cpu`；其余四库必须是真实兼容库，实际版本和模块路径在首次质量输出前冻结，并在 science 再次核对。协议没有把 Python3.14.4 固定为算法参数；desktop 的3.12.3可以作为另一实际环境记录，但不能宣称不同环境逐位等价。

既有 CPU wheel lock `289f1d16a94510d97255b08926dca12d01303c1f` 可提供11个已核包的来源身份：其中 Torch 是 cp312 / Linux x86_64 / manylinux2.28 的2.14.1+cpu，NumPy2.4.6。先确认目标实际架构、glibc、CPython ABI 再复用这些字节。该文件原标签为工程 fixture，不是完整自然依赖锁；它没有 torchvision、Pillow、einops，不能仅安装11项便宣称本试验 ready。

若需要准备依赖，应生成本自然任务独立的完整 wheel/版本/hash 清单，在独立 venv 正常安装，保留依赖解析、下载、安装和真实 import/pip-check 原件；不允许依赖解析升级或替换固定 Torch。torchvision 的实际 METADATA 要与2.14.1+cpu兼容，版本与 wheel SHA 必须先固定，不在这里猜版本。其他包/transitive requirements 同样正常解析和锁定。

不需要新装 Gemma/transformers/diffusers、完整 timm、CLIP tokenizer、ftfy 或 regex：组件使用已核原定义，CLIP loader 只提取两个原预处理函数的 AST，未执行其完整 tokenizer/download 模块。此结论不等于一般 MUNI 所有模态无这些依赖。

旧 ROG 原件 `0daebe87b83fa6fc19c45b3d9f81da9437167a8b` 显示其 plain venv 的 torchvision/einops metadata 未找到，历史安装在私有 vendor。新 `-I` 不接受 PYTHONPATH 隐式注入；这些包必须在实际 venv 可导入或有另行审阅的显式正常路径。原 dependency_receipt 不得直接搬来充当新 host 成功证据。

## 4. 原资产：固定 URL 与完整字节

| 对象 | 完整字节 | SHA256 |
| --- | ---: | --- |
| MUNI muni_poe.pth | 1,315,848,919 | 067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523 |
| 官方 CLIP ViT-L-14.pt | 932,768,134 | b8cca3fd41ae0c99ba7e8951adf17d267cdb84cd88be6f7c2e0eca1737a03836 |
| unclip_img_mean.pt | 4297 | c527e28857926ac5e46ea28aa7362600d582685d10dafcf58d1fb45b9b2ab357 |
| unclip_img_std.pt | 4292 | e02f59a07ebd5df04425f0243e48283375bda00aeba33e62987f108d46a49763 |

MUNI 固定地址：
https://huggingface.co/32V/MUNI/resolve/052aabbb6f07673a671edae187280a4196fb5917/muni_poe.pth

CLIP 固定地址：
https://openaipublic.azureedge.net/clip/models/b8cca3fd41ae0c99ba7e8951adf17d267cdb84cd88be6f7c2e0eca1737a03836/ViT-L-14.pt

两 stats 使用官方 MUNI commit `581bcab7921f2046342c294dc4559c806d5e301c` 下 `assets/image_text_audio/stats/` 原文件。8张原图仍是 source 的 `image_assets.json` 固定 GitLab revision `5c090b56df3988d988ff97928e2ef2d2cbe38e1b`、原顺序与8个完整 SHA。完整12项 URL/身份都在迁移 manifest；每图8MiB、全图32MiB上限不变。

先只查本账号明确相关的现成缓存；若缺失，另记一次正常 bounded asset transport，从这些固定公开地址取完整文件，保留所有失败/partial和总成本。这里未检查 URL 当前可达性，也没有新的下载授权/运行回执。ROG 已完整恢复的资产证明固定 SHA，不证明 desktop 已有它们。不得将 ROG v6 的特定 prefix/续传身份套到新空目录；不得把 checkpoint 切分来绕 Colab/Kaggle input/profile 限制。

两个权重合2,248,617,053 B；全部固定源/入口、两 stats 与32MiB图片上限合2,282,777,177 B，另需依赖、临时下载及输出空间。58GB快照给出容量可行性，仍不是磁盘保留或速率保证。模型条款保持 inventory/released_model_terms 原件；其 README 声明 Gemma 条款，不能误写成统一 Apache 许可。

## 5. 原资源与科学合同

目标必须为 Linux：原脚本读取 /proc/meminfo，入口记录 /proc/self/cgroup，使用 sched_setaffinity 和 SIGALRM。普通 Mac 不满足此原源码；不以平台兼容修改悄悄更换协议。

保持 admission120秒；source science300秒；监督360秒；MemoryMax4GiB；cpu.max对应100%；实际一核 affinity；Torch intra/inter-op各1线程；nice15。原入口不设置 RLIMIT_AS，不能把4GiB虚拟地址空间冒充4GiB内存控制。实际启动时再次保存 cgroup/启动请求的真实监督证据。

环境仍为 OMP/MKL/OPENBLAS/NUMEXPR threads=1，CUDA_VISIBLE_DEVICES 为空，CUBLAS_WORKSPACE_CONFIG=:4096:8。CPU CLIP 仍为官方 native build 后 .float()；MUNI float32；highest、CPU MKLDNN matmul/conv ieee、TF32/autocast关闭；不能在精度 API 不匹配时静默降级。

固定8图、seeds1011101/1011102/1011103、posterior offset10000、mean/sample、matched/cyclic_shift_1、1/7/25完整 Euler+CFG4，共36 batch trajectories、288生成行、40 baseline行。一次8图 CLIP、一次8图 MUNI encoder、792 batch NFE/6336 sample NFE，全计数公式仍为1,083,095,433,216 dense MAC（含 gallery）。预处理、点算子、RNG、拷贝和序列化继续另计时，不说免费。约1.083e12 MAC 在单核300秒内能否完成尚无测量；不要追加模型 benchmark 或放宽时间来保证成功。超时保留原 partial，全36计划未完即不成功。

## 6. 迁移配置与唯一执行顺序

拟新目录：`/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1`。Root须先确认它未被使用。配置草案 `config_draft.json` blob `f656697c399a6e19e6a3d3028ed68b38b04a0a93` 只迁移 source/asset/receipt/output 路径；route仍cpu_reference。stage SHA/bytes 当前为null，明确尚未准入。原 admit 并不解释这个附加 source_stage 字段，因此 Root/外层必须核真实stage并填入，不得把null当成内层会自动拒绝的安全机制。

顺序如下：

1. 目标账号新task内准备独立 venv、42源字节和12资产，获取真实包导入回执；保持旧 ROG source-stage、未知历史和所有失败不改。
2. 保存新的 route_evidence：quality_output_observed=false、selected_route=cpu_reference、normal_cloud_exact_asset_admitted=false，引用真实 cloud/host 可用性观察；不用结果选择设备。冻结完整 config、stage、包/资产身份和唯一 admission key。
3. 用原入口执行一次 admission，正常 H 监督120秒/4GiB/100%CPU/nice15。所有路径均用实际绝对路径。入口先锁最小 allowed CPU，再进入原 admit。必须取回终态、首行资源记录、完整 admission 及最后 publication summary。
4. 只有真实 admission成功且旧科学请求没有未知重复风险时，冻结唯一 science key和新 output；同样原入口，监督360秒，原科学300秒。等待原key终态；任何断线只对账该key，不另身份重启。

可复核的 argv 模式（以下是Root完成安装后生成的绝对路径，不是本代理执行）：

```text
/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python
-I -B -u
/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/isolated_entry.py
/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/sources
admit_quality.py --config .../config.json --output .../admission.json
```

第二步科学 argv 仅把目标改为 `run_quality.py --admission .../admission.json --output .../science`；Root提交前将省略号展开为完整绝对路径。不能直接无监督 shell 执行。

内层 admission 绑定16个操作/文档源；原19完整集合和额外22件必须由外层 stage核对。输入库存原件不重写；当前权重仍由本机完整SHA与逻辑tensor检查验证。所有最终NPZ、binding、image metadata、ledger、result、manifest及 stdout/stderr按原协议保留。原12项 publication工程门已真实通过，不再重跑它。

## 7. 解释范围

这是原自然图像 identity-copy ceiling / self-reconstruction / gallery retrieval描述性pilot。输出是768维图像特征，没有像素decoder，也无text/audio/video输出；8图不作独立heldout/OOD总体优势，不作NDU策略学习或训练方法已收敛的证明。缺失的旧Colab18cell/19载体任务与此试验完全独立，本迁移不声称回收或重跑它。

本准备实际只做 Git 读取、JavaScript字节/hash与manifest构造、未引用blob保存；没有 H、AST/import、安装、下载、模型forward、新provider或ref操作。
