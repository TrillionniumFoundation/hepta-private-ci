# ICL 公开 Colab 文件上限：实际失败与正常接口只读核查

## 结论与范围

本次 ICL 回放在依赖准备阶段停止，原因链已具体定位：任务的实际 scoped profile 将 `max_artifact_bytes` 固定为 33,554,432 字节；已注册公开 runner 将同一值设成子进程的 `RLIMIT_FSIZE` 软、硬上限。它限制的是进程创建的普通文件，不仅是最终声明回收的 artifacts。该限制沿 worker 到 pip 子进程继承。因此 47.7 MB 的 PyArrow wheel 下载发生 `OSError: [Errno 27] File too large`，与该公开任务的 32 MiB 文件上限吻合。

这不是 private CPU 协议的 4 MiB 限制。原观察明确 `private_inputs=null`，原 `CLOUD_PROCESS.json` 明确 `private_cpu_profile_applied=false`。本次没有更改 guard、profile、manifest、已安装 release 或身份，也没有再次派发、安装依赖或调用模型。

下面把“实际原件直接说明的事实”和“绑定源码给出的限制机制”分开。没有保存本次子进程 `getrlimit` 的数值快照；因此不冒称新增过一次运行时测量。

## 一、实际原件已直接读回

同一次失败任务的以下保存文件通过正常只读文件接口全文读取；未重新连接云 runtime 或执行科学代码：

| 原件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| FAILURE.json | 1,266 | c913c6c29ddb2ed8d8f95bc16e5bf84857a215c6ceaff074f3efc863d5379181 |
| PIP_STDERR.bin | 80 | 04c8ad8d521e99e93492fa15eda0db3dff3717de2461d6c3138a8186a6faed4e |
| PIP_STDOUT.bin | 728 | b511efe7b6427441784ddb28bf422a6e8710ee381a9381ad32bcfd0b90dcf339 |
| INSTALL.json | 1,210 | fda2caa161113222cc6b3385af3a1cc19126488137e535cfaa8e2bbedff82546 |
| RUNTIME.json | 329 | c5c855f0e28c375bde6f770dee8a8ca7e46d4f1df495b1b414a576509adf07d2 |
| CLOUD_PROCESS.json | 1,893 | 1d4277267202d5780619d29f518f3c71a6b8d4d0f3272da3898bdee4046fa1f4 |
| COSTS.json | 966 | 7d6b71a7199472f7c254c32dfd3b76cc5b46a91bdaff97904d4355a147b240bf |

`FAILURE.json` 报 `public_sources_and_dependencies / declared_dependency_install_failed`。pip 实际返回 1，自动重试 0；stdout 最后是 PyArrow 22.0.0 的 cp313 manylinux wheel（47.7 MB），stderr 是文件过大错误。实际初始版本为 Python 3.13.18；运行前发行包元数据含 NumPy 2.4.6、Torch 2.14.1+cu130。这里只记录版本元数据，不据此声称已成功导入模型栈或执行 GPU 算术。

`COSTS.json` 的 model/tokenizer load、patch load/apply、generation、PPL、backward、optimizer、editor/search 均没有开始。模型/数据下载清单未产生，不等于 pip 没有下载活动。原外层 waited-child rusage 已包含 pip：user 1.741505、system 0.232958，共 1.974463 CPU 秒；不得再叠加 INSTALL 中 pip 的 1.817121 秒。外层自身 CPU 0.004377046 秒，whole wall 5.417111754 秒，均按保存结果口径。

根节点已完成正常 collect/release：31 artifacts 加 2 logs、missing 0、一次 release submit。完整原失败包 132,830 B，SHA-256 `d3595ad9db8359220ddbadbf36e1771a10f19de8d6fdaf50c605900b04a988c1`；本审没有重新生成该原归档。失败保留为基础设施/依赖准备失败，不能写成模型质量失败或成功回放。

## 二、实际 profile 与公开源码链

只读定位同一个已保存 runtime、kernel、session 的 scoped profile，完整原件为 531 B，SHA-256：

`d26ff14911ab05dcd1cd1ef0b8aa859343e87b5bbfda31522a946c20f56a9746`。

其资源字段为 wall 600、artifact 33,554,432、stdout/stderr 8,388,608 字节。账号、runtime、私有路径等原字段仅留私有来源包，不发布在本文。

已安装来源链及全文或指定完整相关块的核查如下：

| 来源 | 完整文件字节数 | 完整 SHA-256 | 本次核查 |
| --- | ---: | --- | 
| release_dispatcher.py | 25,699 | e9b28803bd7a83dcbc9524fb98dbdc5c586c0d9c7f84a8ff9bffe1f3f471dbba | 全文，按原 runner 唯一身份选保留 release |
| account_launcher.py | 10,561 | 6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b | 全文，原 provision/profile 绑定与 private 标志分支 |
| hepta_colab.py | 59,339 | 0f6cd786bbe622fd3f45a9088cb5817cbaf098a6c19e296ebeebf31f65fb1417 | 原字全文留存，Profile、submit/run、payload、CLI 相关块静读 |
| remote_runner.py | 16,690 | 33fbb94bd16a5c652ccae44cc5494966f8fa5744efa5c1e8702de7ad77e89778 | 全文，公开 bootstrap 与 private 分支 |
| resource_profiles.py | 2,591 | f037d5b1b2bc9faeead014a19fd00d3c69d1183ebf270b6f9677331e4e7512f1 | 全文，封闭 profile 集合 |
| manage_colab.py（control） | 64,865 | ab43f4dd2beebaeb42a158558864f3645ada987405d1f269a4233e34ecb0b6c3 | create/bind/CLI 完整相关块；完整 hash 单独读取 |
| hepta_compute_base.py | 122,251 | c2c52489b929e8a516c6fd04880fa9ab2711ba8f218ebd020147a966716607ee | execute 分配/绑定/submit 与 parser 完整相关块；完整 hash 单独读取 |
| hepta_compute_adoption.py | 25,238 | 667d229d319ab168026c09f55ab1eb398005f0e74d061ac3f5e312d766a0d849 | 完整原字留存；正常 plan/parser、继承路由相关块静读 |

具体控制流：

1. `hepta_colab.Profile` 默认 artifact 32 MiB，并验证 artifact 不超过 128 MiB。`Engine.run` 将实际 profile 的 `max_artifact_bytes` 原样写入 payload。
2. 注册 `remote_runner._hepta_main` 的公开分支在 Popen 的 bootstrap 中调用 `resource.setrlimit(resource.RLIMIT_FSIZE, (cap, cap))`，然后 `runpy.run_path` 执行任务程序。
3. 只有 `private_inputs is not None` 才替换成 private `child_bootstrap`。这次没有该分支。
4. 本次任务程序另起 worker、worker 再启动一次 pip；继承的文件硬上限没有因子进程而消失。原程序没有扩大它。
5. `max_artifact_bytes` 还用于最终 artifact 大小、传输响应及下载验证；`collect --max-bytes` 只管回收总量，不能改变前面执行阶段的文件限制。

## 三、现有正常接口没有覆盖该冻结大模型文件

已安装 `resource_profiles.py` 的集合只有：

| 名称 | wall 上限 | 单文件/产物上限 | 输出流上限 |
| --- | ---: | ---: | ---: |
| legacy-600s-32m-v1 | 600 s | 32 MiB | 8 MiB |
| research-3600s-128m-v1 | 3,600 s | 128 MiB | 8 MiB |

管理入口有显式 `--resource-profile`，但 `hepta-compute` 的 plan/parser 没有此参数，当前 allocate 调用也没有传递，走默认 legacy。该事实不授权绕过 router 或手工改 profile。

即使另行按正常管理合同选择已存在的 research 档，128 MiB 仍小于本次冻结的单个 safetensors 文件 988,097,824 B。因此它不是当前固定回放的充分支持。改小依赖或只跳过 PyArrow 安装也不能解除后续模型文件这一独立阻塞。

没有提出在用户程序内解除 rlimit、改 installed guard、伪装 artifact、分片规避、偷偷换模型、复用旧 key 或使用直连 SDK 的方案。

## 四、最新 hepta-runtime 主分支复核

本次只读取得的固定 main 为：

`7771c16975141de0769036582182255dce990163`。

已读取正式 cloud-compute 文档、Colab runner、Profile/CLI 和 router 文档；搜索结果只用于定位，结论以固定提交的源码为准：

- [cloud-compute README](https://github.com/TrillionniumFoundation/hepta-runtime/blob/7771c16975141de0769036582182255dce990163/tools/cloud-compute/README.md)
- [Colab README](https://github.com/TrillionniumFoundation/hepta-runtime/blob/7771c16975141de0769036582182255dce990163/tools/cloud-compute/colab/README.md)
- [Colab remote_runner.py](https://github.com/TrillionniumFoundation/hepta-runtime/blob/7771c16975141de0769036582182255dce990163/tools/cloud-compute/colab/remote_runner.py)，Git blob `4915c3752977871e0d400ec5b15cc653eb65f2ab`
- [Colab hepta_colab.py](https://github.com/TrillionniumFoundation/hepta-runtime/blob/7771c16975141de0769036582182255dce990163/tools/cloud-compute/colab/hepta_colab.py)，Git blob `cecd2673c5976f816f334afce68f6f603a80bd19`
- [router README](https://github.com/TrillionniumFoundation/hepta-runtime/blob/7771c16975141de0769036582182255dce990163/tools/cloud-compute/router/README.md)

该公开快照是文档标示的 router 0.1.1 / Colab scoped profiles v5；不能把它当作当前 ROG 较新安装目录的逐字副本。公开 runner 同样把 `max_artifact_bytes` 同时用于 `RLIMIT_FSIZE` 与回收门；公开 Profile 仍以 134,217,728 为上界。固定目录内未发现单独的 workspace-file / 大型模型文件 profile 或把工作文件容量与 artifacts 容量分开的正式实现。仓库的升级文档要求新目录、新 runner 身份、保留所有旧 release 和历史账本映射；这是正式升级规则，并不等于已实现或已部署更大文件合同。

结论限于上述固定 main 和实际已安装接口；未声称所有分支、未来版本或 Google 平台本身都不支持大文件。

## 五、Kaggle 是正常候选入口，当前观察不能执行

正常统一入口已提供 `--provider kaggle --accelerator T4 --timeout 600`，若任务需要公开依赖/模型下载，plan 中须显式冻结 `--internet`。这些是已有 API 字段；本审没有创建该 plan。

根节点提供的新正常 evaluate 原件身份为 `1a29afe4f31-d253-68f7`，观察时刻 2026-12-21 23:44:49 UTC：三个已配置账号均 `HTTP_ERROR / ready=false`。本审引用这次保存观察，没有重复 evaluate，也不把 HTTP_ERROR 解释成凭据撤销或永久不可用。

Kaggle 的 artifacts 下载预算与 Colab 的执行进程文件限制不是同一合同。候选平台的 provider 版本、网络、文件容量、资源和实际完整回放仍须经新问题的正常 plan/执行证据确认；不能从源码有该入口推出当前可用或结果等价。

## 六、状态

- 原 ICL V1：一次科学 submit，依赖准备失败；完整 collect/release，所有负结果保留。
- 当前核查：只读保存文件、源码、已绑定 profile 与固定 Git 提交；0 新模型、0 forward、0 pip、0 云 execute。
- 新大模型回放：尚无足够的已实现正常 Colab 文件容量合同；Kaggle 最新观察也未 ready。
- 后继若要新增正式资源 profile，须独立源/接口/预算审查与正常发布，保留旧失败和原身份。本次没有实施该变更。

本文及原字来源保存在新的独立文件；不覆盖原失败包、原主报告或原准备源。
