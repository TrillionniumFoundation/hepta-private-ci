# 固定分布下的在线参数库提交研究版

本目录补的是**提交一致性**：在外部评估前预占精确的风险 b 和置信失败 η 额度，绑定 frozen backbone、μ、字段类别、支撑与当前 bank revision，并将完整小 payload、不可变 successor、head 和终态回执原子提交。它不调用模型，不替代生产 owner，也不构成网络共识或去中心化学习完成的证据。

## 使用顺序

1. create 创建全新账本，固定六个身份、维度、全局 B 与 Eta。
2. register 冻结完整计划；只有持久 accepted=true 后才可开展该计划的外部评估。每个 operation ID 固定唯一规范化计划。
3. commit 提交同一 plan SHA 的评估记录与原始系数字节；再次检查旧 revision/bank/support。abort 明确终结待处理计划。已预占的 b、η 都不退还。
4. 超时或确认丢失后先 lookup 同一个 ID/hash。ABSENT/PENDING 不授权盲重放；可以继续查询，或显式 abort 后以终态栅栏阻止延迟 commit。
5. view 返回不可变 bank 与当前预占预算。实际运行者必须传入真实 backbone/runtime/μ 等对应身份，不能把元数据字段相等当成模型实际相同的证明。

CLI 只接受明确动作，没有自动重试。JSON 字段见 contract.py 和合成案例。预算一律用例如 "1/100" 的字符串，禁止 JSON 浮点数。candidate payload 用规范 base64，入库前核对冻结 SHA256。

    python3 -I -B cli.py --db ./research.sqlite create --input config.json
    python3 -I -B cli.py --db ./research.sqlite register --input plan.json
    python3 -I -B cli.py --db ./research.sqlite lookup --input lookup.json
    python3 -I -B cli.py --db ./research.sqlite commit --input completed_assessment.json

## 冻结实验与重放

PROTOCOL.json 固定八组试验、19 个真实 spawn 子进程和八个进程崩溃边界。比较的是同一主机上的并发一致性；没有模型、训练或真实新数据。正式执行必须在父代理发布 SOURCE_MANIFEST 后以新的输出和工作目录运行一次，保留所有失败和原始数据库。

    python3 -I -B run_tests.py --work-dir /tmp/online_commit_replay_work \
      --output ./replay_v1 --expected-manifest-sha256 <已发布清单的SHA256>

输出 RESULTS.json 包含逐项检查、每组和每个子进程的结果及时间，STATE_DUMPS.json 保存完整合成计划、预算、snapshot、payload 摘要和终态。PUBLIC_ARTIFACTS.json 绑定输出字节。原始合成数据库和异常堆栈留在独立工作目录，不能以丢弃失败并重跑来覆盖正式记录。首次准备阶段不预填任何通过数；运行后另写结果审阅，不改冻结源码。

## 证据与边界

- EXISTING_PATHS_AUDIT_ZH.md 和 EXISTING_PATHS.json：已有生产路径的限定审计及复用依据。
- INVARIANTS_ZH.md：精确预预算、CAS、未知结果查询、统计前提和支撑几何证明。
- contract.py / schema.py / ledger.py / cli.py：最小实现。
- test_support.py / test_cases.py / test_crashes.py / run_tests.py：有界并发、实际进程退出和独立账务复算。

SQLite 使用本地 rollback journal DELETE 与 synchronous FULL，不使用 WAL。锁和持久化仍依赖正常工作的本地文件系统。一次 os._exit 试验不等于掉电测试；本模块没有多主网络共识、外部评估真值核验、生产权限集成或训练收益保证。风险 b/η 也不能因启动新账本而在同一个权威 bank 上重置。

总体风险推论必须额外满足条件有效的评估界以及已绑定的组合模型。本版拒绝扩大支撑相交，避免把各 cell 的孤立界错误搬到交叠组合。对于其他字段类别、分布或全模型更新，必须重新建立相应证明；原 G=17 不自动迁移。
