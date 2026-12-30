# 七类任务的多轮精确槽位记忆

[实现](memory.py)接收上游已给定的任务、槽名、值和操作，按设备与会话保存版本。读取时可以指定槽，也可以取回一个任务的全部有效值。没有读入验证语料，也不解析自然语言、不推断真值、不判断任务是否完成。所有结果固定为 `authority="DENY_ALL"`、`executed=False`。本目录没有设备调用、外发、联网或生产采用步骤。

## 调用

在本研究目录运行。以下两次读操作得到的标题都是 `月面 α`，即便源分支随后撤回它，先前显式创建的独立分支仍保留自身的版本。

```python
from task_memory import Memory

m = Memory()
root = dict(device="desk", session="alpha")
title = dict(task="PlayMusic", slot="title")
m.apply(dict(**root, request=1, rev=0, op="open"), now=0)
m.apply(dict(**root, request=2, rev=1, op="put", **title,
             value="月面 α", ttl=30), now=1)
first = m.apply(dict(**root, request=3, rev=2, op="read", **title), now=2)
m.apply(dict(**root, request=4, rev=2, op="fork",
             child_device="phone", child_session="alpha"), now=2)
m.apply(dict(**root, request=5, rev=2, op="withdraw", **title), now=3)
other = m.apply(dict(device="phone", session="alpha", request=1,
                     rev=1, op="read", **title), now=4)
assert first["value"] == other["value"] == "月面 α"
assert first["authority"] == other["authority"] == "DENY_ALL"
```

任务名严格沿用 [intent.weights.TASKS](../intent/weights.py) 的顺序。下列 31 个地址是本地手工约定的子集，未从任何验证样本提取，未核验与外部实体标注体系的一致性。

|任务标识|允许的槽标识|
|---|---|
|AddToPlaylist|playlist、title、artist、album|
|BookRestaurant|restaurant、city、location、time、party_size、cuisine|
|GetWeather|city、location、time、condition|
|PlayMusic|title、artist、album、playlist、genre、service|
|RateBook|title、rating、scale|
|SearchCreativeWork|title、creator、work_type|
|SearchScreeningEvent|title、cinema、city、location、time|

一个事件必须包含 `device`、`session`、`request`、`rev`、`op`，只接受下表相应的额外字段。设备及会话是区分大小写的 ASCII 标识，以字母开头，其后允许字母、数字、下划线及连字符，总长 1 至 24。值为合法 UTF-8 的非空字符串，最多 96 字节。保留大小写、空格、组合字符和内嵌零字节，不做规范化。`time` 等仅作文本存取，程序没有时间、位置、评分或身份语义校验。

|op|额外字段|效果|
|---|---|---|
|open|无|新建空分支，输入修订号 0，成功后为 1|
|put|task、slot、value、ttl|写空槽。已有活值时拒绝，哪怕内容相同|
|replace|task、slot、expected、value、ttl|仅当前活值与 expected 逐字节相同时替换|
|read|task、slot|只返回指定活值及绝对截止时刻，没有则 missing|
|recall|task|返回该任务全部活值。没有值时返回空映射|
|withdraw|task、slot|撤回当前分支中该地址的全部旧版本，即使目前为空|
|fork|child_device、child_session|从当前修订复制活值到全新分支，子分支从修订 1 开始，源内容不变|
|restore|source_rev|把当前分支的某个较早修订过滤后写成新修订，不回退请求号|

## 版本、时钟和拒绝条件

* 每个分支以 `(device, session)` 区分。`request` 是该分支单调递增的正整数，可跳号。已知分支收到有效的基本头部后消耗新请求号，即使后续正文或修订号错误。等于或低于水位的请求直接拒绝。时钟无效、基础字段缺失、标识或数字越界以及不存在的分支都不会推进其请求水位。请求号与时钟均不超过 $2^{31}-1$，布尔值不当作整数。
* `rev` 必须等于该分支当前修订号。存入、替换、撤回、恢复各增加一次。读取和分叉不改变源修订。修订号最多 256，达到上限后拒绝进一步更改，包括撤回。总分支数最多 16，不复用分支名。本机制只适用于有界离线试验。
* `now` 是可信回放端提供的共享非递减整数逻辑时刻，不接受事件正文改写。一次有效时钟调用会推进全局时钟，即使相应操作被拒绝。`ttl` 取 1 至 86400 个逻辑单位，截止时刻不得溢出。写入时确定绝对截止 $E=now+ttl$，在 $now=E$ 已不可读，分叉和恢复均不延长寿命。
* 每个地址记录最近一次撤回修订 $R_j$，每条历史记录有出生修订 $b$。读取或恢复只保留同时满足 $now<E$ 与 $b>R_j$ 的记录。随着时钟和撤回屏障单调增加，已过期或已被撤回的同一记录无法重新可见。显式恢复会覆盖当前整份映射，可能恢复先前被替换但仍有效的旧值。显式重新写入创建新的出生修订。
* 分叉只取当前有效记录，在独立空间内重设出生修订为 1，沿用原绝对截止。各分支拥有独立快照列表、撤回屏障和请求水位，记录与列载荷不可变。没有分支间合并或跨分支撤回。共用时钟意味着一个时刻的推进对全部分支的过期判定生效。
* 这里只保证单进程有序调用。设备、会话和请求号由上游提供，不构成认证。重新启动时需要完整按序回放以重建旧请求水位。历史快照和日志仍含过去的文本，逻辑撤回不构成物理删除。测试输入均为虚构值，不得将这些日志当作真实个人数据的存储设计。

## 稀疏权重的精确性与成本

一个分支对应 $97\times31$ 的非负整数矩阵 $W$。令 $Q=2^{24}$，把 UTF-8 的字节长度、原始字节与尾部零填充拼成 97 维向量 $b$，按列存入 $Qb$。没有活值的列缺省为空，长度 0 不允许作为有效值。槽的存在性和期限由单独元数据管理。

将地址 $j$ 写成新列 $w$ 的更新为

$$W'=W+(w-We_j)e_j^\top.$$

直接替换一个稀疏列即可。因为 $e_j^\top e_k$ 仅在 $j=k$ 时为 1，所以其他地址的列逐项保持不变。查询使用 $q=Qe_j$，整数读出 $Wq/Q$ 恰好等于目标列。每行至多一个非零乘积，最大 $255Q^2<2^{56}$。再除以 $Q$ 得到原始字节及长度，所有除法均整除。代码实际使用 Python 整数作乘除，另用稠密矩阵查询对照。没有调用 HIA 或训练网络。

`Memory("dict")` 直接用任务、槽名二元组和原字符串，执行相同版本策略。两种后端在本次全部检查中结果逐项一致。权重版每个已写地址存 97 个整数，字典版可直接保存原字符串。两版都要处理快照和过期过滤，每次构造有效视图要扫描当前快照的已占地址。本试验没有显示神经网络准确率、速度或内存优势。

## 离线复核

[输入事件](EVENTS.jsonl)全部人工构造，按原顺序在本地执行得到[逐步结果](LOG.jsonl)。[回放器](replay.py)按 UTF-8 解析每行，拒绝重复字段、非有限数和无效外层结构。日志绑定原始输入行字节、前一条摘要和本次回复。只改第 10 行的空白也会改变该行及随后所有摘要。摘要可检验一致性，不提供身份认证或防重写保证。

从研究目录运行。第一条命令只重放现有事件，第二条还执行完整的[测试](check.py)。

```sh
python -B task_memory/replay.py task_memory/EVENTS.jsonl | cmp - task_memory/LOG.jsonl
python -B task_memory/check.py | cmp - task_memory/RESULTS.json
```

[实测汇总](RESULTS.json)包括以下检查。

|检查|范围|结果|
|---|---|---|
|固定事件流|59 次调用，含 2 次分叉、4 次恢复及 2 次撤回|权重与字典两种回放逐字节一致|
|写入局部性|每次新增一列后读全部地址，共 961 次，加 31 次稠密矩阵和 7 次整任务读取|与预期值逐项一致|
|独立小模型|6 种事件、深度 5、共 7,776 条路径及 38,880 次转换|独立参考以字符串记值，撤回时物理清空全部旧快照。每步结果和追加读回均一致|
|三分支交错|每分支按序两步，全部 $6!/(2!)^3=90$ 种交错，1,890 次读取|符合各分支局部结果及到期结果|
|边界拒绝|56 个拒绝检查，包含错误编码、标识、时钟、旧请求和容量边界|全部按预期拒绝|

穷举限制在表中列出的动作、长度及分支脚本。字典与权重后端共享版本策略，单地址参考模型只覆盖该策略的一个子集。结果不支持任意并发时序、分布式一致性或自然语言槽位识别的结论。
