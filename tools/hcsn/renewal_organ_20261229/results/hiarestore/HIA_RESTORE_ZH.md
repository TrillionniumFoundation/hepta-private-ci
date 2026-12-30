# HIA v9 机器码复现

依赖清单详见 hia_sources.json。按指定提交的原始字节逐件验证 Git blob 标识，Python 源码保持原路径，四件 ABI 按 hepta.hia_native_admission_io 的包模式从 docs/ 移至 hepta/_data/docs/。没有加入工程标记文件、系统配置或替代编译器。依赖范围限于本次直接汇编和机器码发射链，不含完整仓库和全部可选后端。

在新目录执行下式。DEPS 为清单中 deployed 相对路径的根，LOCKED_SOURCE 为原始 eventfield_build.py 和 eventfield.hepta 所在目录，NEW_OUTPUT 必须尚不存在。

~~~sh
python3 -I -B verify_hia_event.py DEPS LOCKED_SOURCE NEW_OUTPUT
~~~

先按原样执行锁定验收脚本，含两次独立链接。再单独发射对象、保存目标文件并链接一次，对比完整共享库字节和原脚本四项摘要。桌面环境 GNU ld 2.42 与脚本注释的 2.44 不同，本程序的产物通过原摘要门。该结论只覆盖此固定程序和目标平台。未执行真实问题。
