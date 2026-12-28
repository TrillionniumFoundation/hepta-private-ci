# 快速目录查询为何暂不采用

[查询构造与对照](reg90_trial.py) · [131 个名称](reg90_names.json) · [原始查询结果](reg90_trial.json) · [生成临时 Rust 源](reg90_prepare.py) · [构建](reg90_build.py) · [指纹](reg90_build.json) · [执行](reg90_launch.py) · [预跑](reg90_pilot.json) · [八对](reg90_full.json) · [复核](reg90_review.py) · [统计](reg90_review.json)

**保留 [REG86](REG86_BORROW.md) 的单连接版本。** [分段测量](REG87_PROFILE.md)显示结构清单读取占用较多 CPU。对 Python 驱动的单条查询优化有效，重新链接正式计量用的 Rust 库之后，整批 CPU 降幅只有 0.40%，去掉一对可以改变方向。暂不在运行库引入新的 JSON 查询依赖。

## 两种尺度的实验

取上轮已构建程序当场生成的无所有者空库，禁用 Python 的 SQLite 语句缓存。原查询对每个请求名称执行一次取首行的关联查询。备选先限定到所需名称，再分组计数。单条匹配只需其行号。如果表和触发器同名，仍执行和原来相同的无排序取首行。缺失项要产生空的行号，验证次序保持不变。

初筛的 Python 驱动使用 SQLite 3.46.1。每个配置十轮，每轮 45 次，轮换先后与方向。验证四种状态的正常和反向无序扫描，分别是空库原状、同名触发器与额外索引、缺少必需索引、同名视图替代索引。八个场景中，五种方法的每个位置都与逐个名称查询相符。反向扫描在同名场景确实改变了被选中的对象。无排序选择并无跨版本的固定次序保证。

|初筛方法|450 次 CPU 毫秒|相对原查询|
|---|---:|---:|
|逐名称子查询|227.97|1.000|
|绑定名称和序号后分组|156.15|0.685|
|只传名称，宿主恢复次序|104.68|0.459|
|JSON 数组传名称，库内恢复次序|87.67|0.385|
|JSON 数组传名称，宿主恢复次序|62.49|0.274|

选取库内恢复次序的 JSON 版本进入第二阶段，避免引入新的宿主缺项填充逻辑。该选择只用于测量。独立重建两份 Rust 库，一份使用 REG86，另一份仅替换结构查询。临时源 SHA-256 为 6ba9a35e0a79502e6b21e98659ad7e230433129b3997d4c217ecd2f64ee11fa2，生成脚本在两台机器上复核。Rust 的 SQLx 使用随包构建的 SQLite，初筛中的 Python 对象创建时间和版本都不能代替它。

## 配额下的结果

资源、模板、进程、阶段及顺序和 REG86 一样。预跑从 4.691 秒到 4.585 秒。以下为正式八对，范围是去除任一整对后的降幅。

|指标|当前版本|临时查询|改善对数|去一对降幅|
|---|---:|---:|---:|---:|
|记忆库总进程 CPU 秒|0.596351|0.579153|7/8|1.77% 至 5.42%|
|整组 CPU 秒|1.132830|1.128316|6/8|−0.71% 至 3.25%|
|整组墙钟秒|4.528025|4.526799|6/8|−1.25% 至 3.10%|

两组 CPU 预算及四秒墙钟均为 0/8。所有配对保留。两台机器对原始计数复算一致。当前证据支持继续定位更大的重复工作。完整包测试和部署兼容性未在这个弃用方案上做。

## 复现

已存的两个 Rust 版本可从原查询和生成脚本重建。以下重新计时时需要在独立目录准备 REG86 构建脚本及其输入、REG76 启动器与相同依赖。ONE 是 REG86 计量程序的 one/meter 路径，RS 与 NEW_RS 含义同 REG86。

~~~bash
set -eo pipefail
python3 -B reg90_review.py | cmp - reg90_review.json
cp "$NEW_RS/hepta-memory/src/cognitive_store.rs" candidate.rs
python3 -B reg90_prepare.py > catalog.rs
python3 -B reg90_trial.py "$ONE" > reg90_trial.json
python3 -B reg90_build.py "$RS" "$TARGET/signedcheck" > reg90_build.json
mkdir pilot full
for label in pilot full
do
  cp reg90_launch.py reg90_build.json reg76_launch.py lineage_source.py "$label"
  (cd "$label" && python3 -B reg90_launch.py .. "$label") > "reg90_$label.json"
done
python3 -B reg90_review.py
~~~
