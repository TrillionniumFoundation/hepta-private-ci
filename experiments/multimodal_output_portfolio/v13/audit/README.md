# 从已核验的 5,796 个分支端点更新至 5,799 个

基准取 [V12 对象审计](../../v12/audit/content.md) 真正遍历的本地 Git 引用。最初向服务器列名和收到对象之间，有两个分支又前进了一个版本。这里固定为收到的版本。第二个截面于纽约时间 2026 年 12 月 14 日 22 时 33 分取得，早于 V13 的第一次写入。主线保持在 [7f467abb](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7f467abbd6d64bf4c939010d2f0863499f3fd09c)。

[差分结果](delta.json)中有 5,786 个未动端点，10 个前移、3 个新增、0 个删除。每个变动端点先逐路径比较模式、类型和对象标识。对新增分支以旧主线为参照，再按 V12 相同扩展名筛选，并复核 6,539 个各异对象的内容和 Git 哈希，共 70,960,079 字节。其中可能包含其他旧分支出现过的内容。因此不能把这些对象直接加到原来的 100,036 上。路径数也不能用来推断净研发量。

值得单独检查的是 [81ddeadf 的 worker](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/81ddeadf78645dacab00b6ca9229c420d53e25b9/codex-rs/hepta-infer-worker-host/src/joint_generation)。该目录可见生成器、规划器和交付评价，冻结主线没有该目录。另有较早的 [联合生成器研究线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1b589b66b4e342200ef595b4c49cd1fad2de4e63/research/ndu-portfolio-control/20261209)。其中冻结的前向资格测试只做梯度检查。另一条训练与观测记录有实际参数更新。本轮分别重放和检验。

基线分为三个独立的 gzip 流，按下列顺序解压。两个截面的全部引用均以 SHA-256 核对。运行需要包含所列提交的本地 Git 对象库，仓库浅克隆通常不含这些对象。脚本不切换分支或运行分支中的代码。

```sh
gzip -dc refs-0.tsv.gz refs-1.tsv.gz refs-2.tsv.gz > old.tsv
python3 - <<'PY'
from pathlib import Path
import json,hashlib
d=json.load(open('delta.json'))
r={v:k for k,v in map(str.split,Path('old.tsv').read_text().splitlines())}
for b in d['deleted']:
    del r['refs/heads/'+b]
for b,v in d['updated'].items():
    r['refs/heads/'+b]=v['head']
p=Path('new.tsv')
p.write_text(''.join(f'{r[b]}\t{b}\n' for b in sorted(r)))
assert hashlib.sha256(p.read_bytes()).hexdigest()==d['new']['sha256']
PY
python3 -B delta.py "$GIT_OBJECT_REPO" old.tsv new.tsv > replay.json
cmp replay.json delta.json
```
