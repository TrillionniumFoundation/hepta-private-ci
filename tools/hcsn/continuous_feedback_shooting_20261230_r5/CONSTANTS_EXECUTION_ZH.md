# 三常值场资格：独立静审与执行包装合同

## 固定源与静审结论

本包装消费科学源提交 `22d8988d0e3186328a0d6f5919c100c4e7e69e35`；
core 与理论来自 `4881eeaceb3f0e005b526cd348b41f744e76892a`，未修改。
本次完成的检查是全文静审、AST、源码字节与构建物检查；**尚未执行三常场资格**。
唯一外层请求预定为 `hcsn-shooting-constants-20261230-v1`。
不得以金融场首跑的通过结果代替本常场资格。

只读复核未发现以下接线的数学阻断：

- 反向坐标 t=L-x 给出 R'=S、S'=(25/8)R+(5/16)G S，符号与常场解析式一致。
- 49阶 R 是48阶 S 的精确有理积分；子步端点精确拼接使同一保存前向为 C1。
- 残差包含0…68的全部69项；归一化局部时间的 Duhamel 递推包含正确宽度因子。
- 小指数的正 Taylor 余项比率界、向上 dyadic 舍入与末端归一化误差界接线正确。
- 三个常场依次共享一个预算，128×3=384步；12个解析参考、14个有效query和6个非法尝试按源代码分开记录。
- closed reference 中 alpha=5c/32，查询是0、1/2、17/20、16的精确 Fraction；独立参考不是对同一多项式的复算。
- 有效/非法query和参考调用前都有落盘记录；失败例和部分步骤已经预挂载。

这些是源码与证明限定结论，不是本资格的数值运行结果。
数学核心的 `|g_ideal|≤1` 前提由本面板的三常数直接满足；
真实金融消费者仍需独立绑定完整 FIELD 身份与统一误差。
半轴状态导数的附加强化使用上出口函数及强 Markov 分解，不能只从值尾界直接重命名获得。

## 两进程结构和实际资源门

`build_constants_payload.py` 只输出可审阅的明文 FILES 字典和包装入口，
没有下载、压缩隐藏源码、自动安装依赖或科学调用。默认 payload 只作 inspect。
实际 execute 必须另获根代理对本固定包装的准入。

payload 在当前进程加载 `run_constants_isolated.py`，它只启动一个全新的 Linux Python child，
不把 qualifier 放入已装载数值库的 Jupyter 主进程。
进入科学模块之前，包装器对所有现存 parent/child 线程设置同一个实际逻辑 CPU，
逐线程回读，并为 child 实际施加：

| 限制 | child 硬软值 |
|---|---|
| RLIMIT_AS | 512 MiB / 512 MiB |
| RLIMIT_CPU | 200秒软 / 210秒硬 |
| RLIMIT_FSIZE | 64 MiB / 64 MiB |

worker gate 前只读取 mpmath 分发元数据，要求版本1.3.0；
**不 import mpmath**，并明确拒绝 mpmath 已在 child sys.modules 的情况。
qualifier 自己仍按冻结入口再次设置限制，再导入 mpmath 与核对实际舍入模式。
工作前资源握手同时保存 PID、PGID、start_ticks、CPU masks、RLIMIT 与内存快照。

parent 地址空间上限为
`B=max(256MiB,ceil(VmSize/64MiB)*64MiB+64MiB)`，超过4GiB就拒绝。
fork/exec child 后将 parent 硬软上限锁为 B；child 独立锁512MiB。
因此两进程合计上限为 **B+512MiB**，B=256MiB时为768MiB，最大4.5GiB。
不宣称固定总内存为1GiB。平台服务和ROG控制平面不包含在这个两进程和中；
profile 的 work1g 是工作文件额度，不能当RAM。

## 身份、时限、失败保留

固定源码清单的完整 SHA256 是 builder 与 runner 的必需输入。
gate前与收到gate后各核一次完整源；旧金融wrapper和金融模型不在本payload中。
所有文件从固定来源按原字节保留，包括 core、qualifier、理论与协议；
本包装不改原SOURCE_MANIFEST或原STATUS中的“尚未执行”历史状态。

外层请求ID与 qualifier 内部生成的 UUID 是不同身份：
wrapper记录唯一请求，保留原科学UUID，并核对SUMMARY、FINAL_RECEIPT的UUID和source_commit一致。
不向冻结 qualifier 偷加它未声明的 execution-id 参数，也不篡改原结果身份。

内部科学 Budget 保持180秒；从唯一管道gate G发出起，包装器对整个 child 监督240秒，
包含科学入口、最终文件与摘要写入。准备就绪另限30秒。
超时仅在 PID、PGID、start_ticks 全部匹配时清理本请求新进程组：
SIGTERM后等3秒，仍存活则SIGKILL并等10秒。
不使用按名称全局清理，不删除其它请求，不盲目重试未知提交。
parent死亡信号设置为SIGTERM，child还核对父身份。
正常平台请求拟360秒，使用现有 public-ml-600s-work1g-art32m-v1；
这是准备、240秒child外限和归档的最终兜底，不放宽child科学限额。

三例完整多项式可能使 RESULTS 大于8MiB。因此终态验证读取有8MiB上限的 SUMMARY
及1MiB上限的 FINAL_RECEIPT，用固定源码摘要和内部UUID绑定；完整RESULTS不装入parent内存。
FINAL_RECEIPT必须覆盖所有原始科学文件，单文件仍受64MiB门约束。
parent以64KiB块流式校验全部原件的字节数和SHA256，包括RESULTS、RUN_PROGRESS和STEPS。
成功还要求 child exit=0、SUMMARY accepted/status一致且五个总检查全部通过。

原stdout/stderr、资源握手、命令、启动与终态、全部部分文件均保留。
不存在FINAL_RECEIPT或强杀导致不完整时，不补造完整结果；包装状态失败但仍尝试归档现有原件。
目的目录或ZIP已存在时拒绝覆盖/重放。ZIP超过32MiB则保留原件并报告额度拒绝，
不会删减失败或重压数据以冒充原始文件。
宿主消失、外部SIGKILL或磁盘错误不能保证最终归档；应恢复原请求，不复制执行。

原始归档预定为 `SHOOTING_CONSTANTS_R5_V1.zip`。
云端 lease 的释放不能由包装器自行宣称，必须从正式 collect 的 released 回执确认。

## 构建、状态与范围

`build_constants_payload.py --root <固定根> --manifest-sha256 <发布摘要> --output <新payload>`
默认只生成 inspect；明确添加 `--action execute` 才构建科学入口。
builder本身仍仅物化字符串并做AST，不会启动常场求解。
传给runner的清单为 `CONSTANTS_EXECUTION_MANIFEST.json`。

当前未计划或分配云端槽位，尤其不占用其它请求正在使用的账号。
后续按根代理准入重新发现可用性，选择空闲槽位，再plan/execute/collect；
未知是否已提交时只恢复同一身份。

本次通过后的范围仍只会是三个常漂移的有限域 U 和同一理想前向的状态导数。
不读取金融FIELD，不调用金融oracle，不资格reset或半轴，也不执行训练、路径模拟、
参数梯度或性能基准。
