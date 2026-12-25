# 原 MNIST 三个缺失 q52 批次的保存数组定位协议

## 固定范围与时间顺序

这是已完成导出的事后诊断。原 source publication 为 `1bd6cd40ac4b806d381322673e2866a484a55ec1`，原导出 H 作业为 `1a2a2813231-d253-124aa`，其真实退出 0 已独立观察。原 q52 缺失及评价结果不修改。

本次只处理 seed 7103、edited c=-10、零基批次 135/240/290，分别对应 start 4320/7680/9280。先冻结本源码、20 项精确输入身份和检查规则；再由原 NumPy 运行时进行一次有界保存数组诊断。任何失败原样保存，不改阈值自动重跑。

## 源码确定的索引关系

1. 原 `model.tree` 的初始 token i 是 `[B,10]` 第二轴，精修 token j 是 `[B,10,10]` 最后一轴。
2. `xt` 是 `[B,i,j,96]`，原 actor 的 post-T 概率是 `[B,10,10,3]`。
3. 原 `quantize` 调用 `reshape(-1,3)`；PathFailure 保存的是当时的扁平 p/CDF。失败不经过成功结果的 reshape-back。
4. 因此 r=100b+10i+j；每批 B=32，3200 行是 32 个输入的 100 个公开前缀，各行 3 个动作。
5. 前缀为初始 token i → 根动作 T（index 1）→ 精修 token j；当前动作顺序为 STOP / T(非法) / I，legal mask 为 [true,false,true]。
6. 每次同时核保存的原四维概率和失败扁平概率的 C-order 字节完全一致。ID 由原 NPZ 取得并核固定的 2000000+start+b 序列。

## 严格限定的数值操作

三个 NPZ 各只调用一次 `np.load(BytesIO(...), allow_pickle=False)`，只解码预先列出的 12 个数组；原二进制文件读取用于首末 SHA 校验，不是重复解码。不开图像、目标、checkpoint 或终端 law 数组。

只用已经保存的 CDF 形成 lower/width，并独立核原 guard 的四个合取条件：CDF 全有限、末值为 1、每个 p>0 槽 width>0、每个 p=0 槽 width=0。另列合法槽 p=0、正槽 width=0/负数的诊断计数；这些附加计数不扩大原失败定义。

对全部 9600 个 actor1 节点记录布尔 mask。所有实际坏节点均保留原 p/CDF/lower/width 的 binary64 hex、十进制展示及相关精确二进制有理数，不截断、抽样或只选有利前缀。mask 不用于删除原数据。

对应 baseline 的保存 p/CDF 同样验证原 guard。保存原物理 p0、pt 和根 actor0 的 p/已生成 q52 counts，可报告坏节点的前缀是否有正支持。既有 q52 前缀计数的乘积只表示原保存的三段前缀，不补造失败 actor1 的 counts。

不重新进行 cumsum、softmax、模型 forward、叶评分、随机抽样或任何旧/新 midpoint compiler。尤其本次不执行 reserve-one 等新 profile，不计算替代 q52 质量。

## 输出与范围

- 三个 `BATCH_*.saved_diagnostic_arrays.npz`：所读 12 数组和完整派生 masks/lower/width，带各数组字节身份。
- `ALL_NODE_MASKS.csv.gz`：全部 9600 节点；`PER_INPUT_SCOPE.csv.gz`：全部 96 个批次缺失输入。
- `BAD_NODES.jsonl`：全部触发节点，含 ID、i/j 前缀和原数值。
- `SUMMARY.json`、`CHECKS.json`、首末 `INPUT_IDENTITIES.json` 和全成员 manifest。
- 失败时 `FIRST_FAILURE.json` 与已有 partial 不覆盖；真实 H 状态、完整 stdout/stderr、双 EOF 另存。

96 条 edited q52 缺失是原逐 arm 整批处理的结果，不意味着每个输入、每个前缀都触发 guard。具体触发数仅由本次读取确定，不预填。其他 310 批和其他 seed 未逐数组检查，原 P 分数与有效 baseline q52 不变。

## 运行合同

使用已观察的 ROG 原 NumPy venv Python 3.14.4 / NumPy 2.3.5，固定解释器及 NumPy 入口 SHA；`-I -B`、no-O、little-endian、独立 fresh pycache，执行后缓存须为空。直接 H 管理唯一 Python 进程：60 秒、512 MiB、CPU 100%、nice 10；无子进程、网络或新环境安装。

所有20项输入首末 size/SHA 同一；诊断源码、pins、解释器和 NumPy 入口首末同一。内部 complete 不替代真实 OS 退出；只有 H confirmed exit0 且完整双 EOF 后才报告本次完成。此协议不声称全环境 RECORD 复核、全概率树新资格、实际抽样通过或部署收益。
