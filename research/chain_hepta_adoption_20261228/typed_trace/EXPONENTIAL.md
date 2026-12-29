# 指数时间核的 Rust 单测验收

本试验在同目录已核对的 Hepta 投影上增量编译。原版为 `39a992754acf646c66c76aba0215ec368e2a2b29`，沿用原包 329 个单元键和 P367 的 3 个键，添加 3 个具名正向测试。预登记共 335 项，执行选区固定为以下三项，其余 332 项不运行。

- `temporal_trace_exponential::tests::spectrum_151_exact`
- `temporal_trace_exponential::tests::signed_resume_and_advance`
- `temporal_trace_exponential::tests::owner_reopens_and_replays`

## 输入与分母

使用 P367 的 `temporal_trace_v2`、数值系数模块 `coefficient` 和 `temporal_trace_exponential`，不挂载 packed 或 coordinates。原始 `coefficient.rs` 为 1,949 B。只在隔离临时副本中提取 `fn main` 之前 1,426 B 的完整数值函数前缀。原控制台读取器不参与本轮测试。原文件与投影前缀均单独核对摘要。其余两个文件逐字挂载，库根仅追加三个模块声明。

在执行前以原库目录条目、固定清单和各实物重新计算 Git 树、库根文件标识和完整排序测试清单摘要。预计排序后的清单为 30,429 字节，SHA-256 为 `af845ef51ba348599e0e9f671122332da60c5158993c559f71513405087c6284`。库单测源输入预计为 108 加 3，共 111 项。检查完成后只执行上述三项。计数独立，不能相加为原包总覆盖。

## 离线复算

在持有先前已发布的 `typed_trace` 同级文件以及本次三个源文件、`exponential.py`、`exponential_plan.json` 和原生回执的目录中运行。命令只读文件，不运行 Rust 或访问服务。

```sh
python3 -ISBO exponential.py --verify exponential.json | cmp - exponential_output.json
```

复算器检查原始三个源文件及实际编译投影的摘要、原版收据和本轮回执的依赖一致性、编译输入计数、完整登记摘要、白名单、终态和过滤计数。仅凭收据无法独立证明机器状态，重建需要以下环境。

## 持有原输入时重放

已授权环境需先准备前一阶段的 `pre.py`、`plan.json`、`driver.py`、`extend.py`、同一原始离线增量与 P321 只读依赖。准备阶段可用 `freeze.py` 在持有已核验元数据及私有源的审计目录再生成计划。将三个候选文件放在驱动同级，运行时的临时模块和库根仅写入本次 tmpfs。原树、原锁和已有驱动保持不变。

```sh
python3 -ISBO exponential.py "$P196" "$P321/target321" --exponential >exponential.json
```

本轮覆盖已冻结的正向功能，不能替代工作区 CI、性能基准、盲测、生产资格或跨节点演化验收。

## 本次执行结果

[已验证] 3 项实际运行均通过，另 332 项被筛除。接入真实 owner 调用路径，编码器及模型控制器由开发夹具实现。三组独立阶跃向量共 453 个内部状态和同数投影，分别经有理数核对。未改变生产配置或授予执行权限。极慢小步的数值限制仍存在，拟以不同版本单独对照。

```sh
python3 -ISBO check_exponential.py | cmp - precision.json
```
