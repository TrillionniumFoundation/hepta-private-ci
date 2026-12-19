# Euler adapter 工程验收协议（候选，未执行）

## 冻结范围和来源

这是一次 CPU/F32 执行接线验收；不下载、不初始化 MUNI/CLIP/EmbeddingGemma，不生成自然样本、不训练。其结果不能替代原 FINISH hazard gate，后者保持独立 run 身份。

| 文件 | 固定 Git blob | SHA256 |
|---|---|---|
| muni_euler_field.py | 88bef75c7ab8212c34de31d0f51cf3405f484c68 | 7cda8daf4133abce3d1647fade31ca39b62e9b35c5ba223ed28ba73212d0ffd7 |
| muni_finish_execution.py | 2e380e522a828b3a3d104eae350a8a2fe69c3ff2 | 0e1189f3e94a4cb82cdcff6cbfa2350f976d551dc24c54a08985229fc6679cf6 |
| verify_muni_euler_adapter.py | c4ce51cd9055e1d44a549a50a71e8af62f8d344b | 14d2cf567f99e3ac83ac355a8111191638c5e2e33b7d252df6f3b3edb4af3b0a |
| 冻结 finish_budget.py | a98a8f811ffd4295b7ae9dc4b674e40a09a74356 | 8822cce0c99507795834d2114ac0e7cf5dcc8067136a142ffbff543c489c1c1e |
| 上游 flow.py | 1a159225ca2c8322f024a24d00e5d55afc52e662 | c23cabb631d4b4a108e1953a61f9dc80f38645897d750a66b936c7db08ef8823 |

真实已完成的检查只有 Python 3.12.16 标准库 AST/字节身份 preflight，修订 receipt blob `bfc73ec04f7e9feb738d48ea66edc57e34af26a5`（原候选 receipt `56b36346425018f22aa180813193607f209e4a10` 保留）；没有 import Torch 或运行上述 case。合同 `EULER_ADAPTER_CONTRACT_ZH.md` 另由最终 manifest 绑定，不把文档改字冒充算法重跑。

## 依赖闭包与运行方式

复用已经验证的 CPU wheel hash lock：Python3.12.16、Torch2.14.1+cpu、NumPy2.4.6 及该锁固定的传递依赖；**不新增依赖**。此 verifier 自身仅导入标准库和 Torch，生产 digest 使用 Torch→NumPy 字节视图。

oracle 按完整 flow.py Git SHA 核对原件后，从 AST 只编译未改写的 JiTFlowScheduler、FlowSampler、make_timestep_schedule 三个定义。只提供这三个定义所需的 torch、torch.nn、math，以及明确仅实现 `B -> B 1 1` 的 shape shim。该 shim 断言输入维度/模式并返回 reshape，不需要 einops；不加载 MUNI 的 core/ops/timm/transformers 或完整模块。测试只调用指定 direct-v/Euler 方法，不调用 scheduler 的随机 timestep/noise 方法。它是固定方法的受限独立对照，不声称重建完整上游软件环境。

计划命令结构：

```text
python -I -B verify_muni_euler_adapter.py \
  --flow-source <按上表固定原件路径> \
  --output <全新 run_01/verification.json>
```

三个本地模块在同一目录，通过显式私有 package 的 __path__ 加载；不依赖当前工作目录隐式加入 sys.path。verifier 在独立进程中明确设置最高 matmul 精度并记录 CPU MKLDNN 的有效 ieee 配置；adapter 自身不代用户设置。拒绝 Python optimization 非0、非 little-endian、已有输出文件或源码 SHA 不符。CI 的外层 source gate 还须固定 verifier 自身和 supervisor，不以其自报身份替代外部锚。

## 唯一一次资源合同

- 单 CPU、CPU-only；CUDA_VISIBLE_DEVICES 为空并使用 CPU wheel。OMP/MKL/OpenBLAS 线程设1，Torch intra/inter-op 各1。
- 进程 memory cap 4 GiB；CPU soft/hard 90/100秒；外层 wall cap 120秒，nice15。
- 如需安装，沿用精确 hash lock，独立安装上限240秒、零自动重试；安装失败不调用 verifier，也不记 test failure/pass。
- 全新固定 run_01，一次执行；不因失败改变输入、容差、资源或源后自动重跑。修复必须保留原 attempt 并另做显式授权。
- 外层 supervisor 记录 exit/signal/完整 stdout/stderr、实际 wall/CPU/peak RSS、source前后身份和资源限制。成功同时要求 verifier exit0/status=passed、全部5组完成、资源界内、源未改；超时、OOM、任一不满足均保留失败/partial。
- 验收保存完整 verification.json 与失败 partial 张量的 JSON 表示；非有限数用显式标签表示，不变成合法分数。它不读写 pickle 模型，不产生科学成功标记。
- 实际 just fmt 和仓库必要 CI 是独立门，AST通过不能替代。

## 五组固定 cohort

1. **Paid field**：S4/B2 两种 context layout 的连续4步；S64/B1 的k63近终点；S1/B64合法批量上界。每项 next/finish 与固定 upstream 方法做 F32 逐元素严格相等，另与 F64 affine 解析式比较绝对误差≤2e−6；独立探针调用数与报告相符。重复缓存零额外代数/NFE；末段两目的合并；u=1零查询。
2. **Bank与online**：7个预声明整数拓扑，分别隔离 last、budget、minimum、single、两guard同时、零固定费用和离线成本超online cap。每个合法 terminal 都独立 replay，比对同一 world bank 输出，核 policy/field/output、sample NFE、费用、remaining 与 forced 无policy。另给每个 K>0 profile 的非退化 p=.25 全 CONTINUE→forced 概率。
3. **固定完整 baseline**：S1、S7、S25 的独立完整网格，各自与 upstream 全链严格相等；policy调用/费用0，实际 field次数与网格一致。
4. **失败留档**：unconditional抛错、输入持久修改、非有限field、模型修改、observation修改、非法概率；再核固定计划费用拒绝不改session、构造后开启CPU autocast时预付field前拒绝。固定阈值和预期 started/returned/completed 分别保留。
5. **域与精度guard**：8个构造域拒绝、online B2/offline B65拒绝，CPU high/medium与MKLDNN独立BF16混用3项拒绝，以及纯CPU进程内对CUDA配置的两项guard检查，共15项。后5项只临时改变并恢复有效配置、调用校验函数，不分配CUDA tensor、不执行CUDA网络，也不声称MKLDNN数值benchmark。恢复以完整 highest API 最后写入，避免 legacy allow_tf32 把旧 medium 改成 high；前后配置精确比较。

Probe 具有768维相同输入接口但只是冻结 affine engineering 模块；其4个系数与输入是显式dyadic数，无 RNG。没有将其结果称为自然 MUNI 速度、质量或训练收益。

## 实际自然接线还需单列验收

真实 MUNI 的 B1 online 与 B>1 bank GEMM、CPU与CUDA可能有不同 F32舍入；本 affine probe 的严格相等不能替代实际 batch/device 误差验收。bank与部署必须固定 world law、precision、feature、score/fee与对应错误预算，必要时分别验证或选同一 batch profile。

真实 mean/std、caption text route、自然图像/字幕 split、target-only scorer、外部模型 admission、feature可见性与实际资源计量仍由自然协议逐项准入。本 gate 不改变它们的 pending 状态。
