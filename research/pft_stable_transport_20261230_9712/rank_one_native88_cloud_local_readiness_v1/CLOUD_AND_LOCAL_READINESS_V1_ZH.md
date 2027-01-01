# Rank-one native88：正常云路径与本地资源只读审阅 V1

## 已观察结论

正常 Kaggle 路由存在，但唯一一次正常 evaluate 得到 0/3 ready。三候选均 authenticated=false、HTTP 401 / API 401 / UNAUTHENTICATED，rpc_action=refresh，并保留 remote_effect_unknown=true。没有创建新 Kaggle plan、notebook 或科学任务，没有认证重试或账号/所有权/profile 修改。

前一 Colab 请求已明确在所有权门拒绝：COLAB_RUNTIME_NOT_TASK_OWNED、provider_terminal_state=not_dispatched；runtime/kernel submit 均 0。reservation 的 released_not_dispatched 不证明非本任务 runtime 已释放。原 execute 没有重放。

当前会话和这次限定的 ROG 任务目录范围内，均未发现已核的完整 12 资产；两个已观察解释器均不满足冻结软件锁。不能仅调整启动与归档方式就宣称本地可执行。

## 唯一正常 Kaggle 评估

精确 argv 为：

```text
hepta-compute evaluate --provider kaggle --accelerator cpu --timeout 600 --json
```

实际 operator 入口 470 B / SHA256 26bb41693eac8fafa188d1eb737efb6bedc63b1a3b9e11af7e43ce4f95a73dd8。正常 H 进程 exit 0；完整 stdout 1379 B / b7dd49c62858ddf0823728f48523523527f472796370e4e3d6a809e005451b3d，stderr 0，均已 EOF 与 durable。接口 ok=true 表示评估成功返回，不表示账号 ready。其 elapsed_seconds=4.079；不是整棵进程树 CPU/RSS，后二者未知。

正常 readiness 可能通过原 OAuth 路径 refresh，因此只宣称“无科学提交、无额外认证重试”，不宣称“无认证活动”。原字段 remote_effect_unknown 不删、不改为 false。账号、session、端点及完整工具回执另存私有 Library；本公开投影不包含这些值或其原回执引用。

## 已配置 create-only 路径

实际 shim 选择三份正常 account launcher；相对已完整读的 reference，三者仅 release 路径所在一行不同。三份 batch CLI 内容一致，三份 create-only 实现内容一致，已完整读代表源。

实现合同 SaveKernel.targetless-new-title.v1 使用新 96-bit nonce 标题，不传已有 kernel id/slug 目标。保存 intent 后再调用 SaveKernel，返回核对预期引用、版本 1 和有效 id；未知提交不自动重送。此实现明确不是 provider 原子的 create-only 保证。被委托的显式 session helper 未在本轮完整独立复核，不能从局部阅读扩大全局所有权结论。

source pins 与具体阅读覆盖见 SOURCE_IDENTITIES_V1.json。本轮没有调用任何 SaveKernel、改变 owner、使用特殊 adoption 路径或复用旧 science request。

## 不能直接把原 Colab entry 换成 Kaggle

| 实际源码边界 | 对本任务的影响 |
|---|---|
| resource_profiles.py c1ce1961… 的公共 600 秒配置明确要求 provider=colab | 未验证等同的 Kaggle profile，不改门、不套用名字 |
| 正常 Kaggle envelope 通过 runpy 执行源，返回后才生成 manifest | 当前 entry 未满足 -I/-B 时 os.execv 会替换 envelope，后处理可能不执行；provider 实际 flags 未观察 |
| 正常 envelope 遍历整个 cwd | 当前输入 assets 共 59,662,304 B，已大于 32 MiB；26 MiB 科学输出 ZIP 上限不能替代全目录边界 |
| Kaggle compute ERROR 的 collect 路径只保日志 | 不能继承 Colab 的失败 artifact 保留承诺 |
| Kaggle 实际解释器/包未进入科学镜像观察 | 不可声称已满足 CPython 3.13.18 / Torch 2.14.1+cpu 等固定身份 |

这些是运输与环境边界，不改变已经独立审过的 16 件 R1 科学源。特殊 adoption 源的不同账号、120 秒及 64 KiB 等限制也不适合当前 600 秒 / 多 MiB任务，不作为绕过正常配置的替代。

## 本地只读观察

当前 ChatGPT 会话解释器为 CPython 3.12.16、x86_64，numpy 2.3.5；Torch、Transformers、safetensors、tokenizers 无 installed metadata。PATH 中没有 hepta-compute。只在当前任务 workspace 查询固定资产文件名，没有匹配；不据此否定其他主机或其他解释器。

Root 随后明确授权一次 ROG 任务范围枚举：只进入名称含 pft971240 或 9712401570d1 的既有顶层目录，不跟随 symlink。实际检查 12 个顶层任务目录、15 个总目录、96 条 entry；0 固定资产文件名匹配、0 venv metadata、0 可读输入/cache manifest。限定范围遍历完整，未触发深度/数量/时间门，原 stdout 1617 B、stderr 0、exit 0，完整 EOF/durable。脚本报告主体墙钟约 0.011128 秒；不是全进程 CPU/RSS。

ROG 被观察的系统 Python 是 3.14.4，numpy 2.3.5，四个模型包同样无 installed metadata。只读 metadata 不导入 Torch/Transformers。冻结科学要求 Python 3.13.18、numpy 2.4.6、Torch 2.14.1+cpu、Transformers 5.24.1、safetensors 0.8.0、tokenizers 0.23.3。没有匹配资产，所以没有可列出的“已全 SHA 核验本地 checkpoint 路径”。未猜缓存目录、未全盘扫描、未下载或安装。

正常 hepta_compute_base.py（63ec061e…）第 35 行 PROVIDERS 以及 parser 的 choices 仅为 kaggle、colab；没有 --provider local。源码的 Colab --local/submit_local 属于该 provider 内部分支，不是 controller 本机科学 provider。

## 有界后续准备的准确前置条件

本轮不生成一个会绕过软件锁的可执行 wrapper。若后续拿到合法的准确 host/interpreter/12资产路径，可另冻结一个正常 H CPU 运输入口：create-only 新目录、全 bytes/SHA 验证、无下载，原 outer.main 恰一次、原科学 child Popen 恰一次；保留 child CPU 450/460 秒、wall 480 秒、AS 8 GiB，outer 原 550 秒及 cleanup、总 600 秒边界，完整成功/负面/partial 归档。资源容量与环境仍须先被真实观察，不能由本预算文字推得已可用。

该入口会是新的 local-host request，不是旧 Colab execute 的重试，也不是不存在的 local provider。目前的具体缺项是固定环境与 12 资产的已核位置，故没有本地科学 dispatch。账号 refresh 问题与本地缺项分别保留；不以改 guard、改变阈值或自动重试消除记录。

## 审阅范围

base router 144607 B 全字节 hash 已核，但只全文读 evaluate/plan/submit/envelope/collect/parser 等完整相关块，不宣称逐行读全文件。adoption 源只读相关块；三份正常 CLI/create-only 代表源全文已读，完整身份在清单。

本轮 0 模型、0 forward、0 NPZ/数组解码、0 数值求解、0 安装、0 新科学任务、0 Git ref 更新。所有完成判断仅限各自明确的只读范围。
