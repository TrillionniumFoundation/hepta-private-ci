# CP39：分配早停实际闭合、四个 HIA 算子采用、完整树界与资源修复

本提交以 CP38 `3c7d307f8ea5241a76e065d32c87145bd153b020` 为唯一父，仅新增 checkpoint39。根按完整原字核验本轮完成内容，使用预期旧 ref 的非强制快进推送；不改变旧失败实验或其他分支。

## 1. 同输入分配求解取得实际进展

八案固定条件分配子问题的新 producer 和独立 saved reader 各实际执行一次。完整 80 / 76 成员归档及请求、状态、日志、来源、所有原结果关系闭合。相同输入、起点、更新与 `1/1000` 阈值下，记录点从333降到98，更新从324降到89；8案全部达标。独立reader完成18,251项检查，不新增求解点或平方根搜索。

新停止规则增加75次强凹切线界与170次成本平面界计算，保留全部原求解/边界情形和额外算术成本。CP37已通过保存算术让旧333点轨迹达标；新结果把这些界前移用于真正早停，不是给旧轨迹换标签。点数下降不等同壁钟或基础模型训练加速。完整逐案精确结果见allocation_R1_actual。

先实际尝试Colab，因runtime不是本任务所有而未派发科学调用；三个Kaggle配置也未ready，随后使用已冻结ROG profile。两个资源选择目录完整保存原拒绝、错误与实际host结果。没有长期空跑或定时续研任务。

## 2. HIA已有四个实际native程序与条件采用

grid56_decode、mask_top、compare128_fold、cdf_rank_step共37个不同固定案例，baseline/candidate共74次原native调用，VM/reference关系及native观察完整无mismatch。四个程序都有Core准入、encoding与受限scalar lowering refinement返回，以及服务当前权限/版本条件通过后的0/0→1/1采用。33份追加证明材料、一个已保存object、四份完整cost ledger和所有原始分页/等待/失败响应都保留。

这些是明确假设下的无环unsigned scalar子集。两测量臂使用同一artifact，字节指标unchanged，不声称性能收益或全语言安全。retained outer新lease/77scalar调用尚未执行；原MCP管理员artifact root配置仍未知，不能以空root改变冻结authority门。此未闭合项写在HIA报告中。

## 3. 数学上显式处理83与818的距离

完整frontier正文和独立peer一起保留。它固定同一W、原law/费用/质量定义，把83节点视为受限动作集，默认包含root reset的全合法树上限818。证明给出现金值盒、flow与initial的不同单调常数、完整动作的乐观上界、同一可行政策下界、加权误差传播及14δ/5残差界。未展开分支必须进入上界，own-policy上界不能改称最优上界，共享actor下界需实现性证据。正文及peer均为条件数学/源码结论，未来saved consumer实际仍为空。

## 4. 修复真实forward的saved模板拒绝问题

原7876模板的AS/archive/captures/member_count/normal_memory五值残留父配置。默认metadata生成不覆盖它们，而active reader要求整个resources字典相等，导致默认路径必被拒。原peer旁追加明确勘误，未覆盖其原文。正式后继MF `9e731129c35b742e47ba71fda401d5ec81ca6f5f69192d2525d32bf5d42a806b` 将五值对齐原active合同，并使用新的部署namespace；数学、接受门和active预算不变。完整旧源、变更前像、12件精确差分、新源及全部normal都在交付ZIP中，所有future actual仍null。

## 完整保全与实际范围

三个完成目录以全量ZIP快照、连续450KiB原字分片及逐文件清单保留；同名摘要另置可直接阅读。来源/peer/交付ZIP保留已有immutable Git对象，根重新核对完整本地正文、Git对象SHA及原create_blob返回。DIRECTORY.json与REASSEMBLE_COMPLETE.py可还原整个完成目录，不能把摘要当完整证据。source-only资料与实际结果分别标明，本提交没有宣称全仓语义审计、四模态端到端训练或所有blocker已经完成。
