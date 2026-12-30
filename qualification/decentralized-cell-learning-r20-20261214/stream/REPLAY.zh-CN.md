# 复核本机回放

第一步只需标准库，检查本目录散列、三条前缀计数、撤回记录、逐例分数和联盟均值。它不能替代原始轨迹上的重算。

~~~bash
python3 -B check_archive.py
~~~

完整复跑需要 Linux，Python 3.12，NumPy 2.3.5，Pydantic 2.13.4，以及相邻的 R14/shadow、R15/bridge、R15/adapter、R20/telecom。源码与依赖指纹记录在 dependencies.json。输入取自 sierra-research/tau2-bench 的固定提交 d92229001ad574251e4696545abcae1e74c3edaf，使用 telecom/manifest.json 的原始相对路径，并由 world.fetch 逐文件校验。程序不下载上游原始对话。运行位置为本目录，TAU 指向上述副本，临时状态需要可写目录。

~~~bash
TAU=/path/to/pinned/tau2-bench
python3 -B live.py
python3 -B simulator.py all --repo "$TAU" --verify
python3 -B simulator.py won --repo "$TAU" --verify
python3 -B evaluate.py --repo "$TAU" --verify
python3 -B anti_leak.py --repo "$TAU" | diff -u controls.json -
python3 -B distill.py serve --repo "$TAU" --verify
python3 -B distill.py score --repo "$TAU" --verify
python3 -B fold_q24.py --repo "$TAU" --verify
python3 -B coalitions.py --repo "$TAU" --verify
~~~

去掉 --verify 后，结果输出到标准输出，进度在标准错误。模型计时不参与重跑相等检查。每次新建独立状态目录，流程在结束前关闭并用原目录重启一次，最后清除临时数据库。回放仅保留语义绑定的摘要、预测、版本和终局统计等诊断，不保存原对话。原始 R15 读出是来源快照上的岭回归加 Q24 整数化。真实桥执行预测，另从确认事件增量维护一份影子统计用于逐调用比对。evaluate.py 再从训练任务、来源和实例的分组计数构造充分统计，无须逐行经过事件编码器，即可独立复核所有前缀的 Q24 摘要与选择。anti_leak.py 分别在前两臂注入未来模型、未来快照、篡改的终局、重复任务、替换预测、未反映撤回和错误词表，14 个负控均被拒绝。此处检查的是记录一致性，不能代替独立授权者或远程证明。

## 数据和资源

每份 raw 文件以本地轨迹模拟的角色区分。原始全量记录见 raw_all.json，已知成功记录见 raw_won.json，经过训练环境的合成样本存在 raw_distilled.json。三臂训练与测试结果分别见 results.json 和 distilled.json。主结果中首选主桥标为 primary。native 是本机 Python 独立 14 输出岭解，在同一前缀训练，不是 Rust 读端。no_cross 将所有交互项归零。shuffle 在每个训练实例内部采用相同的动作目标置换。每行计分数组按成功、操作数、额外操作、缺失操作、集合精确、精确且成功、成功且无额外项、提案超 12 步的顺序保存。

| 输入 | 首次会话与重启总调用 | 宿主写入字节 | 宿主回读字节 | 会话墙钟秒 |
|---|---:|---:|---:|---:|
| 全轨迹 | 3,387 | 5,172,159 | 235,120 | 134.47 |
| 已成功 | 2,927 | 2,708,181 | 225,845 | 123.58 |
| 训练模拟器删减 | 2,733 | 1,593,714 | 218,172 | 41.84 |

这些是初次运行的主机 JSON 行字节，不含内部进程间通信、原始数据加载、独立的模拟器核对或真实网络。每次会话包括双端模拟授权、客户端校验、重启、撤回和重播。第三臂在线训练中的删减使用本地模拟器，相关时间在会话内。各臂交叠运行且宿主负载变化大，不能以此比较训练速度。原始输入准备时间另列在 raw 各文件的 meter。

coalitions.json 的 0 至 15 是按低位至高位分别代表来源 0 至 3 的集合掩码。duplicate_j 只在离线重解时重复第 j 家的充分统计，duplicate_all 重复全部。模型的训练样本分布、正则相对权重均可能随计数改变。遍历四个来源的 24 种排列，逐指标给出每个来源相对先前集合的边际、平均值和从全集中移除的单点差异。没有把试验价格、算法奖励或跨用户货币量写入报告。
