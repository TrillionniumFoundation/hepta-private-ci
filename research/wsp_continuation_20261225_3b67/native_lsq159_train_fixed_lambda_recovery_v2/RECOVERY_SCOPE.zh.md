# Owned TRAIN fixed-lambda v2：继承 CPU 上限兼容修复

本目录为独立准备版本，尚未授权执行。原 v1 source、协议、faulted 终态、SQL、buffer 与关闭记录原样保留。

原 coordinator 实测 RLIMIT_CPU=(45,50)，原 context native wall=60000 ms；未改 runner 将后者向上取整为 child CPU=(60,60)。child 继承父 hard50，普通进程不能把 hard 提升到60，因此这个入口组合存在调用前必拒绝路径。实际保存外层为 faulted 且 termination_confirmed=true；workspace 和 output 全 SHA 等于初始 sentinel。普通 owned service 没保存 child returncode/stderr，所以本诊断不虚构实际 traceback 或唯一异常位置，也不把 numeric checker 的 UNKNOWN 改写成未确认外层终止。

v2 唯一资源改动是父 CPU hard50→65，soft45不变，允许原 child 自行设为60/60。原 context、native image/Core/source、G/b、lambda、数学门、75秒外限、60秒 alarm、512MiB H内存、1GiB AS、8MiB单文件、64MiB总输出、1CPU/nice19均不变。hard65是进程上限兼容设置，不声称把父与子CPU之和限定为65秒。

RUN.py 与 numeric_receipt.py 以及原27输入全部逐字相同。新协议只另定目录/owner/slot/session/key、记录恢复事实及追加只读证据。原 OWNED_ROUTE_DESIGN 文档保留为历史设计；本次实际资源以新 PROTOCOL.resources 为准。旧q1不重开、不续跑；未来若批准，只从原已关闭 symbolic qualification 的68文件 archive 创建全新 service 副本，进行一个同固定lambda owned调用。不是重新fit、选lambda、调ridge、放松sphere门、选择新候选或测试集调参。

所有 _child_setup 的 setrlimit 已逐项检查：AS等于继承hard1GiB、FSIZE等于继承hard8MiB、CORE只降低为0，CPU60≤新继承hard65；prctl/父PID/进程组/超时约束原字不变。普通native runner本身的其他故障仍可能发生，本修复没有预先宣称成功。

故障可观测性缺口独立记录：qualified hia_agent_runner.py 的 run_native_batch 生成 returncode、stdout_sha256、stderr_sha256 等返回信息；qualified hia_agent_service.py _invoke_lease_body 普通分支在返回 owned outcome 时丢弃这些字段，只有 checked-execution 分支另存 execution receipt。v2不修改这个运行库，未来应另行审阅保留诊断的接口扩展。

源码与原始证据的精确hash见 INHERITED_LIMIT_STATIC_AUDIT.json 和 PROTOCOL.inputs。当前只有源码准备/AST检查，没有resource探针、child启动、Core/native、SPD/残差或模型执行。
