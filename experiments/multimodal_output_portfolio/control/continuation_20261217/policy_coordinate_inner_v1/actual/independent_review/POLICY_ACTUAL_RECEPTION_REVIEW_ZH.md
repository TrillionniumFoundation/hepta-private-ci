# Policy-only V1：完整 60 原件与生成器后继输入独立核对

范围：仅保存的 ZIP、原字节、JSON、F32 词的精确有理解释和整数/区间端点算术。没有执行 actor、Torch、模型、候选、原 interval core、exp/log、AST 或 H；没有修改 ref。

## 1. 完整收件

- 独立读取 ROOT 恢复的 60 文件，并核 ZIP 60 个无重复名字、全部 CRC、逐文件 ZIP/本地原字相等。
- 59 个 manifest 项加 manifest 自身，共 10,037,249 B；result 的 58 个 completed_files 加 result、manifest 正好闭合。
- 五个已给 Git 原件（result、manifest、selection、evaluation、word_diff）全文 bytes/SHA/Git 与本地一致。
- 全部检查 478,057 项通过。局部磁盘读采用 nofollow、普通文件/nlink=1、读前后 stat 一致；这不证明远端目录没有额外文件，也不证明全集原子快照或持有 lease。
- ROOT 的 supervisor 成功观察仍是外部来源；本次没有取得新的原始 START/terminal blob，也没有从 result 自报重新认证作业状态。

## 2. 已保存 920 条候选逐项核对

- 23 份 JSONL 各 40 行，全部 canonical JSON 原字，index 0..919 完整，无漏重；顺序是 115 原词 × 四个固定 step × minus/plus。
- 每候选的旧词均来自同一实际基线；新词用精确有理数和邻接 F32 midpoint/ties-to-even 核对，全部在原 [-4,4] 盒内，且只改变声明坐标。
- 从保存的 72×5 个概率词精确导出合法 Hamilton count/16；未重新计算这些概率。每个完整实际 NN 输入及相同 history 摘要别名的保存结果均一致。
- 按原规范路径重建 8×73 个整数叶质量；每树 1024、根混合 8192，全部路径及正支持保留；counts SHA 和 strict-input SHA 逐条匹配。
- 共 40 个不同训练叶 law；相同 law 的七个缓存数值/身份字段完全相同，cache-hit 字段吻合顺序。这里只校验保存端点的绑定、顺序、宽度与选择算术，未重算 analytic exp/log 包络。
- incumbent 的每次更新均按 lower(new)−upper(old)>2^-32 精确核；all 更新索引为 [134,839,855]，bias 子集为 [886,919]。
- 最终 all=855、bias=919 与完整 selection/word_diff/binary 相同；两者最终训练 law 完全相同，早先 855 保留符合预序/overlap 规则。
- 三个选后 eval 法则的保存概率→counts→584 叶 law、输入 SHA、相对 eval baseline 的区间减法均核同；没有以 eval 修改选择。
- 原报告 66,600 actor 调用和 6 reference 的调度算式一致。这是原报告与固定源码的对账，不是本次重新执行了这些调用。

## 3. 后继必须加载的真实完整状态

- selected_checkpoint.f32le：3,308,492 B，SHA ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2。
- selected_policy.f32le：460 B，SHA dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d。
- 两文件已从完整归档直接读取。原 checkpoint 的 [0,57088) 和 [57548,3308492) 与新件逐字相同；合计 3,308,032 B 生成器内容未变。
- 仅 policy coordinate106（STOP 行、恒定 text mask 列）从 c3998c3b 改为 9a8c803f；bias-only 坐标114有同一旧/新词。
- baseline_layout.original.json 仍内钉原 dfa478… checkpoint。它是旧结构/身份原件，不能冒称它的内部 SHA 绑定新 ef11…；新加载器须分别核旧布局及新完整权重，并在需要时生成新的派生 layout。
- 采用 θ=生成器、φ=115 策略词的记号。冻结 φ 不等于切断 φ(h) 对 h 的链式导数；生成器 proposal 的 norm/update/clip 范围必须明确为 14 块。
- 新基线必须重建当前 h、菜单、完整媒体树和 law，并与实际 selection.best_all_policy 的 train 输入 SHA 494442c9a0e9e5ca2396606d8d721404a8e13a7b65ea4f1e704f0d8fab2996b7 对齐。
- 新 G 只比较最新 P 后的完整状态，仍过原 CE∧四模态严格正 μ 门。P 的 μ 相等没有通过旧 B，也没有证明策略加权品质底线。
- 候选855与919在全一 mask 上有相同实数预激活平移；F32 路径不同不得解释成新增状态反馈。新阶段不得借此改参数化或旧基线词。

## 4. 数据检查器自身的可追溯范围

首版检查器对 result.completed_files 的三键记录先投影为两键，却与 manifest 的三键记录比较，产生一次表示层误报；查看原件后仅改为整个三键 record 精确相等。初稿、异常、单行修正一并保留。修后一次完整纯数据运行通过；没有修改任何科学输入/输出或重跑科学作业。

产物中的原字 Git IDs 均按实际 body 计算；本包发布其数据索引与检查源码。二进制正文的 computed Git ID 不声称由本次单独创建，完整正文已包含在 ROOT 的实际 ZIP 中。
