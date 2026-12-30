# 53 个原始实体地址的多值记忆与撤回

[英文解析器](../slot_expansion/README_ZH.md)的任务名和实体名直接作为地址，不经旧版有损映射。此处有两个独立入口。`consume` 完成一次性私有分支回读，`Memory.apply` 允许调用方跨轮保存结构化事件。所有回复固定为 `DENY_ALL` 和 `executed=False`。设备和角色只是本地标识，没有外部动作。

## 请求入口

从研究目录使用[请求适配器](__init__.py)。

```python
from slot_memory import consume

r = consume("PlayMusic", "Play “Dawn” and “Sunset”.")
assert r["status"] == "draft"
assert r["slots"] == {"track": ["Dawn", "Sunset"]}

q = consume("PlayMusic", "Play “Dawn” or “Sunset”.")
assert q["status"] == "review" and not q["slots"]
```

* `consume(task, text, mode="weights")` 接受已确定的任务名和文本。上游没有任务时返回 `unresolved_intent`。无槽、解析需核实、重复实体含替代关系或批写失败时返回 `review`，整批不交付，区间和槽值均为空。
* `route(router, text, version="both", mode="weights")` 调用传入的 [RequestOrgan.read](../request_organ/organ.py)。`base` 取首个路由，`both` 取末个路由，按原任务顺序选址。这里用固定返回值的测试替身核对路由接口，未将它算作 HIA 实跑结果。
* `remember(task, slots, mode="weights", plural=())` 一次原子写入全部已解析值，显式分叉，恢复源分支空版本，验证子分支可回读，清除源分支全部历史，再次回读子分支，最后验证截止时刻两边均无可达槽记录。`consume` 只在通过这些检查后才交付 `draft`。这是一次请求内部的离线核对，多轮使用需要保留自己的 `Memory` 实例。

同一实体最多四个值。允许多值的 8 个地址为歌单操作的 `artist`、`entity_name`，播放的 `artist`、`album`、`track`、`playlist`，创作搜索的 `object_name` 和放映搜索的 `movie_name`。自动入口要求相邻出现之间有明确 `and` 或 `&`，可以有引号、空白及可选逗号。没有明确并列时保守拒绝，部分合法列表也可能因此被拒绝。结构化事件必须显式列出多值标签。相同值重复、其余地址出现多个值、任一地址冲突均拒绝整批。

## 跨轮接口

[状态机](memory.py)按 `(role, device, session)` 三元组区分分支。三个标识都使用旧版的 ASCII 语法。请求号为分支内严格递增的正整数，修订号须与当前值相同。有效头部到达已有分支时消耗请求号，后续拒绝不会退回该号。非递减整数 `now` 由可信离线调度方提供，先推进共享时钟，再处理请求。拒绝的请求也可能使已到期的记录失效。

```python
from slot_memory import Memory

m = Memory()
scope = dict(role="reviewer", device="desk", session="one")
def submit(op, req, rev, **fields):
    event = dict(scope, op=op, request=req, rev=rev, **fields)
    return m.apply(event, now=req)

assert submit("open", 1, 0)["status"] == "opened"
assert submit("put", 2, 1, task="PlayMusic", slots={"track": ["A", "B"]},
              plural=["track"], ttl=30)["status"] == "stored"
assert submit("withdraw", 3, 2, task="PlayMusic", slot="track")["rev"] == 3
assert submit("restore", 4, 3, source_rev=2)["rev"] == 4
assert submit("recall", 5, 4, task="PlayMusic")["slots"] == {}
assert m.audit()["historical_cells"] == 0
```

|操作|额外字段|约束及效果|
|---|---|---|
|open|无|新建空分支，修订 0 变为 1|
|put|task、slots、plural、ttl|仅向空地址批写，同批任一项冲突则不写任何项|
|replace|同 put，另加 expected|所有目标地址当前活值须按顺序逐项匹配 expected|
|recall|task|只读该任务的有效值，返回新列表|
|fork|child_role、child_device、child_session|同角色、尚未占用的目标分支继承当前快照，子分支修订为 1|
|withdraw|task、slot|从当前分支所有历史快照移除该地址，再追加新修订|
|restore|source_rev|复制本分支仍保留的较早修订内容，产生新修订|
|clear|无|丢弃本分支全部历史，只记录下一空修订，请求水位不回退|

`slots` 和 `expected` 都是原始标签到非空字符串列表的映射，`plural` 是本次待写入值数超过 1 的标签列表。值至多 96 个 UTF-8 字节，`ttl` 为 1 至 86400 个逻辑时钟单位。请求号、修订号与截止时刻不超过 $2^{31}-1$。最多同时保存 16 个分支，每个分支只留最近 32 份修订。更早的版本不能恢复，清空后旧版本也不能恢复。检查与写入按单进程序列执行，不提供多线程、分布式或崩溃恢复保证。

## 不保留明文请求的限定证明

**保证范围是每次调用结束时，由受支持 API 维护的普通 `Memory` 实例自身的三个数据字段及其递归可达的数据。** 排除类定义、模块、临时栈帧、调用者、上游路由、传入对象和返回对象。`consume` 在外层提取槽位，`Memory.apply` 没有原始请求文本参数，正文中夹带 `text` 会被拒绝。

1. 初始数据只有两个整数及空字典。作用域的三个 ASCII 标识转为大端整数。标识禁止前导零字节，编码无歧义。任务与槽名查表转为 0 到 52 的整数。请求号、修订号、时钟经严格内置整数校验，不接受布尔值。
2. 写入前先核验完整批次。通过后，`weights` 模式把每个槽值写成 97 个整数的 [Q24 列](../task_memory/README_ZH.md)，`dict` 对照把每个字符编码成整数码点元组。两者只保留整数、元组和内置字典。入参列表、文本及回读列表均不作为持久引用保存。
3. 分叉和恢复复制映射，其他操作只在这些类型上增加或删除记录。历史快照的值为不可变元组。归纳可得，任何被接受的事件序列之后，三个实例字段都不再引用字符串、字节串、原请求对象或解析结果。拒绝分支至多推进水位、时钟和过期清理，也不引入其他类型。
4. `audit()` 遍历三个字段、所有键和值、所有元组元素，按精确内置类型核验。六个故意放入文本、字节串、可变字节数组或其他容器的负例均被拒绝。该检查不记录被核验内容。

**数字载荷可以逆向恢复槽值。** 这项结构性质不能证明机密性或不可恢复性。一个槽值可能恰好包含整句内容。活动记录、可恢复历史和独立子分支仍可读回相应值。撤回只移除当前分支对目标列的引用，已分叉副本不级联撤回。达到绝对截止时刻后，下一次推进时钟会清理所有分支对应历史记录。没有承诺覆盖 Python 运行时内存、堆分配区、进程转储或外部日志。角色和会话字段不提供身份认证。

## 验收

[检查程序](check.py)同时运行整数列和码点字典后端。[结果](RESULTS.json)包含以下检查。

|检查|结果|
|---|---|
|53 个任务槽地址，8 个多值地址各写 4 项|共 77 个值，14 次抗输入和输出列表改动的读取通过|
|同角色跨会话、显式跨设备分叉、同名不同角色|三个分支各两步的 90 种保序交错，1890 次读取符合各自预期|
|14 个无效或冲突批次与 14 个重复请求|所有拒绝均未造成部分写入|
|撤回、过期、清空、历史淘汰|均无法通过恢复读回相应旧记录|
|明显替代、重复值和超容量|三种请求均整批待核实|
|原字节固定的 700 条有标注开发例，已给定意图|698 条草稿，2 条待核实，676 条全匹配，精确实体命中 1763 个，预测 1787 个，参考 1794 个|

开发组已用于上游解析器编辑，不能据此估计独立泛化。与解析器的允许局部返回策略相比，整批拒绝少交付了一个原本正确的实体。没有读取额外语料。

从研究目录运行第一条只执行人工和枚举检查。第二条的 `VALIDATE_DIR` 指向原七份 validate 文件，只接受已锁定的开发文件字节。

```sh
python -B slot_memory/check.py
python -B slot_memory/check.py "$VALIDATE_DIR" | cmp - slot_memory/RESULTS.json
```
