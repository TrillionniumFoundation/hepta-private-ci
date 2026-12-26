# 第二十一次固定版本检查，新增模块 179 项

在[上次修正快照](DELTA20.md) b2b15d1ae2d5cbb5d17e8b142e21ce1f60af45ef 和[本次快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fa3fa4295e532d6102e703c6a7e5de3ea8b2cd88/research/cell_utility)之间，研究子树新增 401 条，只有 README.md 为旧文件改动。9,792 个条目，整仓树 4e2e9b499746c91f194b5b8a81023270f57c4408，子树 29a8d0e3ff7d387238fdf823929a1004226f8ba0。根据文件变化产生 65 个新增测试模块。覆盖这些模块，包括补齐原生 SDK 的 8 模块。未声称本次重跑所有旧模块。

|组|模块|通过|跳过|秒|完整测试名 SHA256|
|---|---:|---:|---:|---:|---|
|非 host|57|147|0|10.727|944532efcf07b05559fe4d7b9cda1e8db50e733da696a709820d126211e31c8d|
|host|8|32|0|10.713|6b53fe7c0e9e4e59fc1c834f77d293c974c23a312a856e338e2ea6a92e52043d|

普通组从固定 Git 对象导出独立目录并按原有 tau2 设置执行。SDK 组按固定 Git 对象核对。第一次物化遗漏一个依赖，补齐共 1,173 个直接或间接依赖后，两项原生夹具仍报告 SQLite 磁盘 I/O 错误。最小建表例在默认临时区也产生 SQLITE_IOERR_WRITE。换到项目独立临时区成功。由于离线模式会清环境，启动解释器时初始化临时目录缓存，随后运行全 8 模块。没有更改受测程序或跳过测试。时间取成功批次。二组名称分别从 recheck.suite.parse 取得，按完整名称排序并以换行连接，无尾换行。模块名前缀不相交。

复验沿用[上次说明](DELTA20.md)，将两端提交替换为本文所列版本。将 TMPDIR 指向有足够空间的单独本地临时目录。SDK 组从研究根目录以该环境解释器执行。

~~~sh
"$SDK_PYTHON" -B -c 'import runpy,tempfile; tempfile.gettempdir(); runpy.run_module("unittest",run_name="__main__",alter_sys=True)' -v $(grep '^host\.' "$out/modules") >"$out/host" 2>&1
~~~
