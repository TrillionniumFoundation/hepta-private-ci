# 共享 checkpoint 动态控制：固定 Fraction 检查唯一实际

## 结果

原 checker dd7f0c28c32dd94a540c35d65a09e9fcbedf7f7b 已且仅执行一次，退出码 0。完整 stdout 的 status 为 PASS_FIXED_RATIONAL_IDENTITIES；三个解析族全部完成，四个预声明半径齐全，61 项谓词全部通过，分族为 33、13、15。记录到 769 次 bounded Fraction 结果，最大实际存储位宽 9 bits。owner 与外部捕获器均 PASS、退出 0；两层 stderr 均为 0 字节。没有重放或更换菜单。

这是构造参数 β=1/4、δ=1、H(u)=2u 的有理恒等检查。实际训练 H 的系数未替换进来；0 风险/H solver、0 sqrt/isqrt、0 Torch/模型/provider、0训练、0普通 Git 引用修改。checker 内 scientific_calls.candidate=0 是“未调用其它候选优化器”的范围字段；本次固定 checker 的真实执行次数是 1，由 owner 的 child_launch_attempts=1 及完整原流记录，不能将二者混淆。

## 原始实际身份

- 原 stdout：7981 B，SHA256 b6254674a742aac783c804538d98238c2eb5d52b22d571fe8141b2a6c71776ed。
- owner EXECUTION.json：23397 B，SHA256 fb560388be2f88bf2c9694ed19ca44dba0b36e078ce2f025a6a53ce7e3132014；与外部 OWNER.stdout.original.json 逐字相同。
- 外部 RESULT.json：1561 B，SHA256 04e69e8dcd31618cf04405714673fb704d802f5546a9ae45d574ece7631fd16d。
- 实际 child 准入：878 B，SHA256 ebbfbf4fc7bd271bbe7214ce8f8dde681efb55d423e6829ffd9f6dbec58edced。
- 执行前完整源冻结：Git blob 5f59074ac63d0c95d4cfb57454e5f76689a109b2，363291 B / dc185c73057ca444a632447ea212fe7af963ffd8d3573da02c8d930539bca5e1。
- 首份完整实际原件包：Git blob c15b7f40944e59363b5e6c293776deef27d8be70，93700 B / e43d5f0617e221659d07bd9b521745c793de8dcf430ed3476ea447893cb6fbff；已全文回读相同。

本包同时保留完整 source/actual 文本、读取与物化原始回执、owner/runtime freeze 和所有分族原始 evidence。不是从摘要重构 stdout。

## 物理运行与源身份

固定 Python 为 /opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12，13363368 B / ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796；版本实际为 CPython 3.12.16。16 份冻结 runtime 输入前后元数据及完整字节身份相同，解释器前后身份相同。归档时再次全字节比较 16 份源与运行前冻结文本，也相同。

实际 child PID 6、PGID/SID 5，单 CPU affinity [0]、nice 15、-I -S -B。观察到的 rlimits 为 CPU[5,10] 秒、AS[268435456,268435456]、FSIZE[1048576,1048576]、NOFILE[64,64]、CORE[0,0]。原源未借执行修改。

owner 记录 wall 0.3410729920033191 秒；外部监督 wall 0.5022648640006082 秒。child rusage 为 user 0.070381 秒、system 0.067772 秒、max_rss 21524 KiB，包含启动及 bootstrap，不冒称纯 Fraction 算术时间。无超时，cleanup 窗调用数为 0。原上界是总监督 15 秒及一个共同清理窗，成功实际没有使用该窗；不从这一次正常退出推出所有故障时的全进程树静止性。

owner 的 helper 原字复用已审 bank12 保存/读取/首错处理；本次新增仅固定身份、资源设置、原 checker 唯一调用和保存 JSON 接合。执行前对新增 owner/bootstrap/launcher 做了三份 AST 解析，原 checker 没有额外 AST 或预运行；这三次静态解析不计科学执行。

## 三个解析族的实际证据

P2 从两个事件的 child payoff 多项式重建均值、二阶矩与方差。中心 θ=1/2 方差为 0，根值 -1/16；逐节点参数放松的 0 上界与共享参数真值相差 1/16。r=0、1/8、1/4、1/2 四个原半径的 upper/gap/单份误差关系全部保留并通过。

P3 保留同一预先固定成本 Cθ=(1−θ)²/4。旧值 -1/8，新 θ=1 真值 -1/4，而陈旧 continuation 的预测值为 0，预测提升 +1/8 与真实变化 -1/8 方向相反；传播误差 1/4 达到且安全采用门拒绝。P3 全合法净盒修正为 [-5/4,0]、βD=5/16，使用修正版主文 29af10e5e1582ffce9ac6ad55e88dbc998ab6f54；原稿与一行勘误均保留，checker 原字不变。

P6 固定动作 A/B 的完成平方式通过，精确逐块选优可停在 θ=0、A、-1/4，联合最优为 θ=1、B、-1/8。θ=1/4 时 envelope=-17/64 低于两端弦值 -7/32，原非凹反例保持。

连续域最优、共同盒保序及多时刻误差归纳仍由正文证明承担；本次有限恒等检查不填入任何真实神经模型模量，不证明实际学习全局最优。

## 本地原件位置

- runtime：/tmp/ndu_shared_parameter_fraction3_282018_v1
- 外部请求、结果和完整 owner 双流：/tmp/ndu_shared_parameter_fraction3_282018_v1_external
- 最终自包含交付：/tmp/ndu_shared_parameter_fraction3_delivery_v1

所有原件保持不改；任何后续验证应只读这些保存数据，不再启动 checker。
