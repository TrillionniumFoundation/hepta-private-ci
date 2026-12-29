# 联合事务资格预声明

固定20条：normal_cases.py的16个边界、admit后退出65、共同事务写完第一个成员但尚未COMMIT时退出67、共同COMMIT后返回丢失时退出69，以及四轮双进程竞争的合并记录。commit后由不同PID恢复；每轮竞争双方持同一初始frontier，恰好一个batch获准、模拟一步并提交。

状态均为自有合成字节。Cost中的neural_calls是夹具预留单位，实际模型/native/训练均为0；不能替代HCSN tensor或部署策略整合。无断电、多机或网络交付结论。

manual_snapshot_restore_reads仅指恢复路径未绕过restore_portfolio另行拼接snapshot；恢复后的receipt会直接查询数据库snapshot作为审计摘要，此项明确标记。mid-commit可见性由父进程中的独立SQLite读事务检查，并非第三个OS进程。

科学只执行一次完整20条。失败不调阈、不删记录、不在原目录重跑。SOURCE_FREEZE.json按source root相对路径绑定全部源和依赖，前后核对；独审与资源路由完成前只AST解析。保留所有JSONL部分记录、失败traceback、child日志、退出码、SQLite和barrier原件。

主科学进程设置并回读1 CPU affinity、256MiB RLIMIT_AS；主循环内部50秒门，child等待10秒，barrier等待5秒。外部监督科学60秒，确认所有本任务后代已停止才读/hash产物。AS是每进程限制，不能写成Colab整树cgroup保证。fixture子进程不分离session、不创建其他子进程。

public目录仅资格、逐项记录及资源；private目录保存合成owner数据库与进程窗口原件。输出目录必须新建，断言必须启用。模块joint_state_v1.qualify_joint的参数--public-output、--private-output、--source-freeze、--expected-freeze-sha256必须明确。隔离Python只添加冻结source root，不读用户site或继承PYTHONPATH。

通过要求20条全过、源不变、所有真实退出码正确、失败保留预留和旧snapshot及pending、成功共同写入两份新状态、恢复同时更新epochs、余额/操作数一致、四轮各一个胜者。公共输入只有自有源码，无私有权重或原始用户数据。
