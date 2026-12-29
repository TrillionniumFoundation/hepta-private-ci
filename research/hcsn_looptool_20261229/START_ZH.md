# HCSN 0.1B 循环多跳 CPU 工具

可在本机写入、查询、修改和撤回自己的单值关系事实。每个命名空间有独立实体和关系含义。最多 7 个命名空间，共用 24 页，每页 1,023 个键，合计 **24,552 个键**。每次查询接受 1 至 4 个关系 ID。输入为结构化 ID，不会自行理解自然语言或联网核实事实。

解压后进入含 loop.py 的目录。需要本机 Python 3.10 以上与 NumPy，实测 Python 3.12 和 NumPy 2.3.5。命令行默认限制常见 CPU 矩阵库使用一个线程。运行不需要网络、GPU、HIA 编译器或任何题库。

## 先跑一个合成例子

```sh
python -B loop.py --db demo.db init --file demo.json
python -B loop.py --db demo.db query north Q1 P1 P2 P3 P4
python -B loop.py --db demo.db query south Q1 P1 P2 P3 P4
python -B loop.py --db demo.db replace north Q2 P2 Q6 --expect 0
python -B loop.py --db demo.db query north Q1 P1 P2 P3 P4 --drift-seed 290732 --physical
python -B loop.py --db demo.db undo --expect 1
python -B loop.py --db demo.db status
```

前两次查询的答案分别为 Q5 和 Q99。只改 north 的中间一步后，north 的答案变为 Q8，south 仍为 Q99。撤回后 north 又是 Q5，版本号从 0 增至 1 再增至 2。初始化拒绝覆盖已有文件，再次演示请换一个新文件名。

`trace` 是已找到的实体路径。只有所有步都完成时 `answer` 才有值。缺边会返回 `unresolved` 和已确认的前缀。非法 ID、超过四步、状态损坏、旧版本写入或超范围漂移会以非零状态退出。程序不会用短前缀填补最终答案。

## 插入、删除和批量改写

下一组命令承接上面的版本 2。每次写入前可用 `status` 查看最新版本。

```sh
python -B loop.py --db demo.db delete north Q3 P3 --expect 2
python -B loop.py --db demo.db query north Q1 P1 P2 P3
python -B loop.py --db demo.db add north Q3 P3 Q4 --expect 3
python -B loop.py --db demo.db apply batch.json --expect 4
python -B loop.py --db demo.db undo --expect 5
```

删除后到第三步停止，已确认的前缀为 Q2、Q3。批量改写示例可直接查看 batch.json。整个批次只提交一次，`undo` 也会撤回整个批次。批内禁止同一键出现两次。先释放删除的槽位再分配新增键，因此满载也可在同一批换键。`add` 仅允许新增，`replace` 必须命中现有键且新值不同，`delete` 对缺失键报错。

### 编写自己的初始文件

```json
{
  "namespaces": ["库房", "配送"],
  "facts": [
    ["库房", "Q1", "P1", "Q2"],
    ["库房", "Q2", "P2", "Q3"],
    ["配送", "Q1", "P1", "Q4"]
  ]
}
```

第一项是命名空间，随后是主体、关系和目标。实体范围 Q1 至 Q536870911，关系范围 P1 至 P65535，不接受前导零。同一命名空间内，主体和关系唯一确定目标。初始事实可为空数组。命名空间在创建文件时确定，不能在同一文件里重排。名称支持可打印 Unicode 字符，不超过 64 个字符。不同命名空间可以复用同一个局部 ID。每次查询固定一个命名空间，不能借用另一空间的中间实体。

### 复用 Python 会话

```python
from tools.hcsn.looptool_20261229.session import Session

with Session("demo.db") as s:
    print(s.query("north", "Q1", ["P1", "P2"]))
    rev = s.status()["revision"]
    print(s.apply([["add", "north", "Q20", "P3", "Q21"]], rev))
    print(s.undo(rev + 1))
```

## 两种前向模式

默认启动会从本地快照重建 24 页约 8.06 MB 的 F32 系数，以及按驱动符号排序的索引。索引只保存签名和物理行位置。每跳计算所选行的驱动、双状态和输出，再加上每页未命中项与负参考列的净残差。下一跳读取上一跳的原始浮点实体片段，每次重新初始化双状态，最多使用同一份模型四次。该应用专做关系查询。

加 `--physical` 会从随包因子额外展开 208 个张量、100,824,092 个 F32 参数，在 32 条重复输入组成的批次中独立计算并核对路径。实测时建议给该模式预留约 1 GB 内存。两种模式的求和次序不同，隐藏值有浮点差异。如路径不一致，物理校验会报错。默认模式的结果不能当成在新机器上执行过完整密集校验的证据。

默认时钟为 +24。`--offset` 允许 [−4,4] 范围内的整体偏移，`--drift-seed` 接受 0 到 4294967295 的整数，为每行生成 [−4,4] 中的独立均匀扰动。两者任选其一。当前 F32 计算把该区间内时间步都舍入为 1，应用会显式核验这一条件。这牺牲了区间内的时间分辨率，不适合依赖连续时间或长期状态的事件预测。

## 自检与存储

```sh
sha256sum -c SHA256SUMS
python -B check.py
```

首行适用于有 sha256sum 的系统。自检只用合成示例和临时文件，会展开一次完整 0.1B 模型，并验证紧凑满载四跳、事务失败恢复、漂移边界、并发会话与撤销。REFERENCE.json 保存一次运行结果，浮点误差和底层数值库有关。

会话以 SQLite 保存，每份快照包含带标签的紧凑 ID、目标列的符号位和各页实际参考列，约 3,083 + 12 × 有效键数个字节，另有 SQLite、命名空间、摘要和历史版本开销。冷启动重建后验证全部活跃 F32 字段的摘要。版本与摘要用于防止陈旧提交和发现意外损坏。会话文件含可还原的明文事实和撤回历史，删除只影响当前状态，不能保证历史擦除。请将用户数据库保存在自己的受控目录。工具不提供身份认证或加密。
