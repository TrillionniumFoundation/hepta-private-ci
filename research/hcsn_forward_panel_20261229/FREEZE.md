# 先提交权重预测，再等待公开结果

要解决的问题是已知历史上选择了权重后，下一批结果仍有多大收益。以往留出在计算前已经公开。本次只计入 GitHub 对预测承诺提交记录的时间之后新创建的工作流运行。数据仅为公开仓 GitHub Actions 的编号、时间、工作流编号与成败。无外部动作，无生产用户。

## 时段和抽样

协议提交后，每仓取 Actions 最新两页，每页一百条。按运行 ID 去重，冲突版本剔除。成功记一，失败记零，其他状态不使用。同工作流内按 UTC 更新时间排序，剔除同一秒的多结果。每仓保留历史至少 16 次且数量最多的至多三个工作流，同数按工作流 ID 升序。只取最后 16 条。保留全成、全败、缺失和失败请求记录，不替换仓。训练期未出现过的仓和曾用仓都纳入，不能称作全新项目盲测。

rails/rails、kubernetes/kubernetes、nodejs/node、denoland/deno、vitejs/vite、vuejs/core、facebook/react、redis/redis、elastic/elasticsearch、neovim/neovim、home-assistant/core、llvm/llvm-project、pytorch/pytorch、microsoft/vscode、rust-lang/rust、tensorflow/tensorflow、huggingface/transformers、apache/airflow、django/django、openjdk/jdk、apache/spark、vercel/next.js、python/cpython、golang/go、grafana/grafana、docker/compose、NixOS/nixpkgs、godotengine/godot、scikit-learn/scikit-learn、pandas-dev/pandas、numpy/numpy、microsoft/TypeScript、apache/kafka、angular/angular、torvalds/linux、spring-projects/spring-boot。

在现场结果读取前先提交包含每个工作流未来四步全部 15 种历史前缀的预测和摘要。主时钟采用该 Git 提交的 UTC committer 日期加 60 秒，至其后 32 小时为止。以公开记录的 created_at 和 updated_at 均在窗内为准。结果按同一去重、去同秒规则保留前四次。相邻运行可能重叠，序列以结论可见时间排序。能取得一到三次的按实际数量评分，零次的单列。提交前已启动、重跑同一 ID、窗外结果、排序冲突均排除。追踪同一工作流的定向列表，分页不足导致无法覆盖起点者标为不可核验，不能选最新四次代替。中途状态不能提前决定完成。

## 直写干预

每个节点以最近 16 个已知结果重新构造 lane 0 的 32 维输入，起始双状态清零。主干为 0.1B 首层已编辑的版本，读取全 24 层终态的隐藏向量，量化到 Q24。倾向估计 r 仅依赖已知历史。n 是 15 个已见相邻转移中起点等于当前结果的次数，k 是其中终点为成功的次数，m 是全 16 次成功数。取

$$a=(m+1)/18,\qquad r=(k+4a)/(n+4).$$

HIA 物理改写 PRED 第一行及偏置为 W/4、1/8+3r/4，以 F32 存，Q24 点积向零截断，结果限于 [0,1]。每步从基准父行直接构造，不叠加减半。没有训练、搜索、标签反馈调参或激活动作。对照为原始行、沿用上次、a、单独 r、只读的原始概率四分之一加 r 四分之三，以及此前的 HIA 行 W/2 和 (4+最近四次成功数)/12。只读混合先用未截断的 Q24 端点，最终才限幅。前缀树包含全部对照。若未来四次只出现部分，仍保留其余承诺。

## 判据

按流先平均、再按仓平均、最后仓等权。主指标为 Brier 和 eta=2 指数风险，保留逐仓结果、覆盖和漏报失败。使用仓级成对差，固定种子 61229，重抽仓 20,000 次给出 95% 双侧百分位区间。以主指标逐项比较，不把多次比较当成独立显著性证明。若不足 12 个有结果的仓、30 个流或 12 个失败目标，只做描述。即使足量，只有相对原始、沿用上次、a、r 和旧编辑两指标所有区间上界均小于零才支持此面板的稳定收益。相对只读混合需要独立优势才支持物理改写本身。即使有收益，同一类工作流的观察也不能证明多任务 RSI 闭环。保留原始承诺及失败对照，任何修订从新的未来时段开始。
