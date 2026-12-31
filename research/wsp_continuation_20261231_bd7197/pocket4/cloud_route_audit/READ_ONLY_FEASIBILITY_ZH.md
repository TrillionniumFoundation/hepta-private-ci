# Pocket4 冻结父子评价迁移 Colab：只读可行性检查

日期：2026-12-31。范围是当前已安装 HeptaRuntime 正常 CLI/owner 合同；没有上传 base、adapter、行情或标签，没有创建云 plan/任务，没有模型调用或修改 profile。

## 结论

**当前已安装路线不支持把这份 643,835,514 字节的私有 Laya base 按正常 owner 输入合同送往 Colab。** 这是输入传输合同与执行器兼容性的具体缺口，不能靠把 base 塞入源码、拆成多个任务、借另一个 owner/已收集 runtime、私建下载服务或修改既有上限来“完成”。

本次检查至此停止。Pocket4 原 `actual_once`、资源 guard、封存 cohort 与失败准入收据保持原状。没有把此结论说成云上模型执行失败：云任务与 forward 均为零。

## 1. 已核查的实际入口

ROG `/home/qian-qi/.local/bin/hepta-compute` 当前 SHA 为
`26bb41693eac8fafa188d1eb737efb6bedc63b1a3b9e11af7e43ce4f95a73dd8`，
固定进入 `v24-cpu600-current-contract-282018-v2/bootstrap_fixed.py`。
bootstrap 在隔离解释器下验证精确文件清单和哈希，不能以调用方 PYTHONPATH 或替换模块扩展权限。
源码版本为 `0.1.11-private-owned-encoder-v1`。

实际执行了 CLI `--help`，exit 0；另用标准库静态解析已安装源码，未执行其科学函数，也未读取凭据文件或请求模型执行。CLI 暴露 `--private-input-manifest`、版本化 Colab private-input flags、closed resource profiles、Kaggle dataset/model 等 references；它们不代表任意大文件上传已被准入。

完整源码哈希、函数原文与只读 job 身份见 `READ_ONLY_EVIDENCE.json`。公开笔记不包含 launch nonce 或凭据。

## 2. 各条已支持路线的真实边界

| 路线 | 当前合同 | 对本任务的判断 |
|---|---|---|
| 通用 private manifest / Kaggle 私有输入 | 1–32 文件；单文件及总量均≤64 MiB；task owner、私有标记、license_name、字节数和 SHA 固定 | 643,835,514 字节 base 超过单文件及总量上限 |
| Colab private-inputs-v1 | 最多16文件；每文件≤4 MiB，总量≤8 MiB，ZIP≤9 MiB；CPU/60秒 | 无法承载完整 base |
| Colab private CPU600 | 同样4/8/9 MiB输入界；CPU/600秒、AS 16 GiB、科学子进程文件写入限4 MiB | 更长运行时间不增加输入容量 |
| Colab owned-encoder 1560 | 同样私有输入界；另有固定900秒公共准备阶段与600秒科学阶段 | 专属 recipe 与 science SHA，不是通用私有模型入口 |
| Colab public-ML | 工作文件上限1 GiB，但显式拒绝 private manifest/private protocol | 工作文件容量不是私有输入上传授权 |
| Kaggle dataset/model/kernel/competition reference | 冻结 provider reference，非任意 URL；Colab 路线显式拒绝这些 references | 不提供把 Pocket4 私有文件送到 Colab 的路径 |
| 已完成 Kaggle target 的签名 adoption | 原账户/目标/来源/签名绑定，拒绝显式网络或外部输入 refs | 不是绕开输入限制的备用目标 |

`hepta_compute_base.py::read_private_manifest` 在云规划前就检查 64 MiB 总量。Colab 的 `plan_contract` 再应用 4/8 MiB 限制；远端检查 ZIP 展开量、逐文件字节/SHA，并在科学子进程后复查未变。因此本任务不用上传试错，就已能判断现有合同不适用。

通用源码上限为 **2 MiB**，Colab 还有 **262,144 字节（256 KiB）** 的独立上限。输出 artifact/收集容量也不等于输入传输容量，不能用较大的输出限额倒推出输入可用。

## 3. 为什么不能借 owned-encoder 的大模型能力

当前专属 recipe 确实能下载一个约1.49 GB的公共 model.safetensors：
`google/embeddinggemma-2`，固定 revision
`f9972ac22e696a105c482202646979e33e4b5a1e`，模型 SHA
`197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79`。
它只下载固定公共字节，不把私有 dataset 发送给下载主机。

但 `validate_provider_intent` 同时要求：

- scientific source 必须等于固定 `SCIENCE_SOURCE_SHA256`；
- preparation contract 必须完全相同；
- 输入名必须恰好是 SCIENCE_SOURCES.json、CURRENT.f32、BANK_ORIGINALS.tar.gz、QUALIFIED_COHORT.json、ROOT_QUALIFICATION.json、ENCODER_REQUEST.json；
- request/profile/provider/账户/资源/输入摘要和原任务 owner 绑定。

所以“已支持下载大模型”不等于“已支持任意私有 Laya 上传”。本次未替换 recipe、源码、input names，也没有冒称该公共模型与冻结 Laya base 相同。

## 4. 即使补输入通道，原 evaluator 仍不能原样搬迁

当前 Pocket4 worker 明确验证原 controller PID、cgroup、heavy lease FD/inode、原 HIP 配置及库目录，要求 Torch `2.13.0+rocm7.14.0`、HIP `7.14.60850` 和 `require_pocket4_gpu()`。Colab 的 CPU/T4 路线不是这份原执行器合同。

新路线需要另立独立评价合同，冻结相同 base、两 adapter、tokenizer/config、代码、85封存行及样本用途，资格新的运行时/loader/最终 dtype/完整前向与 parent ACT 恢复；新结果只能叫云端独立评价，不能把 Pocket4 原失败 owner 改成成功。不能删除上述检查后仍声称原合同保持。

本次仅阅读这些规则与公开身份，没有读取封存行的 target 值，没有据标签选模型或编辑，没有读取643 MB base本体。两个 adapter 文件约9.6/10.0 KB并不能消除 base 的阻塞。

## 5. 具体缺口及停止位置

需要的能力是：**已正式支持并获当前 owner 准入的、足够容量的私有输入 artifact 通道**，绑定原始路径/owner、完整 SHA、封存用途、账户、任务身份、远端逐字节核验、隔离生命周期和失败恢复；还需要对应的独立 Laya 云 evaluator 资格。当前 fixed release 没有这条完整路线。

若已有其他正式的大文件入口，下一次检查需先取得其可核验的合同/源码/owner 资格与精确 artifact identity；仅有底层 Jupyter Contents、下载 API、workfile 额度或另一个任务的已分配 runtime 不足以证明授权。本次不新建隧道、不公开数据、不修改环境或增加 profile 来补洞。

CLI 的 `--help` 和两次静态源码索引均为 ROG 本地只读进程，未发出 cloud plan/allocate/execute。此次未重复查询 provider availability；此前 busy/401 是历史观察，未当作当前重新验证的状态。
