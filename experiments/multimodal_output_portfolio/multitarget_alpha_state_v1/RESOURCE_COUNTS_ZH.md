# 固定资源与实际成本责任

这是新独立资格，不使用原 native 200M 私有账户，也不继承旧科学通过状态。作者只做保存文本、AST、hash 和固定循环计数，实际 solver/reference/model 入口均为 0。

| 项目 | 固定成功次数或硬上界 |
|---|---:|
| cases | 15 |
| 原 AFW solve | 17 |
| 原 direct full | 2 |
| 独立 reference full value | 53 |
| 独立 Brent root attempts | <=265 |
| 独立 residual calls | <=26,500（每 root <=100） |
| 独立 629 顶点枚举 | 19，共 11,951 个 vertex scores |
| augmentation attempts | 28 |
| 预期成功 / 明确拒绝 | 22 / 6 |
| 每次 augmentation 新 coefficient expm1 | <=4，总 <=112 |
| 每次 augmentation 新曲线 alpha 偏导 | <=20，总 <=560 |
| augmentation 内新增 full/root/solve/model F/B | 全部 0 |
| 新 learned encoder F/B、训练、物理生成 | 全部 0 |
| SLSQP / 原资格入口重放 | 全部 0 |
| source files | 15（11 原字 + 4 新模块） |
| 正常成功 JSON 输出 | 37 固定 allowlist |

原 AFW 单次最多 1+256*(40+2)=10,753 次 reduced 评价。本次全部候选 full/reduced 评价上界为 17*10,753+2=182,803；每次五层 root，所以 root calls <=914,015，每 root 最多 65 次 residual 观察给 <=59,410,975。原 water/threshold/line 循环与每个 Work 计量保留，源未改。这个最坏次数不是预期耗时，也不保证固定 256 outer 能接纳；达到时间/次数/数值门必须失败并保留前缀。

每次 saved-point 绑定还要验证 20 个控制坐标、20 个绝对状态、20 对 h/h_s、8 个原子与 law/权重、5 个 root；作 Fraction 可行性、有限代数 joins、规范 JSON hash 和深复制。点绑定正文硬 cap 32 KiB。以上不能记为零物理成本，且不转记任何原生账户。本接口的 zero-F/B 只描述没有调用模型/控制求解器，不描述零 Python 工作。

单个 JSON cap 16 MiB，全部输出实际写入 cap 96 MiB；非最终输出保留 1 MiB 收口空间，最终 RESULT 仍受总帽和单文件帽。每个文件先记请求量、实际短写量、open/fsync/close 结果；错误保存首因和 cleanup。输入 source freeze <=32 KiB，每 source <=64 KiB，开始/结束最多两轮 15 文件读取；由逐字 freeze 给出实际总量。

科学截止从 main 的 started 计 480 秒；函数前的模块导入属于未来外层总时间责任。建议 Root 后续沿已资格 ROG 环境一次 -I -B fresh child，H600 / CPU100 / 2GiB，不安装依赖，不临时调菜单。内存由上述有限 trace/JSON 大小及监督硬帽约束；本包不冒称已测峰值或精确 Python 对象内存证明。

输入只为公开合成 profile，没有自然媒体或私有训练数据。资格完成后才能让共享 encoder owner 绑定本接口的实际资格；其 136 次 augmentation 责任另在训练账单列，不能把本包的新 17 次求解免费继承到训练里。
