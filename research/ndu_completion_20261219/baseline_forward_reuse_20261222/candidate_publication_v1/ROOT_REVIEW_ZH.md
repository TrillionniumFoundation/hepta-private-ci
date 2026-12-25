# Baseline复用组合源与115项实际有限检查

日期：2026-12-22（America/New_York）。

## 已完成

Root完整回读组合96件、731,056 B，逐件核固定SHA。68个已发表同字节文件通过当前正常Git ref全文核对后复用，28件新文件分9组发表。所有9个提交的实际Git改动行数均小于500；GIT_FILE_MAP精确映射完整96件，可从共同source commit 13df57b82c57bc0a350570eb1dba5dd5c207e937 取回。

parent revision02四文件的差分和完整字节已核。它保留主异常，分别尝试数组关闭、历史关闭和进度保存；独立审阅报告一同保留。旧SOURCE_BINDINGS、RUNTIME、32个机械映射目标保持原身份；显式libc10恢复profile保留原恢复H与新单链接文件身份，未改写旧nlink约定。

## 实际115检查

H 1a2a7dcba1d-d253-1ba48，request digest 3a23679abb118cdfa7ba18c36cdee65ba0d1386989a4bd7b3e98195bf0a58614。实际退出0，complete/durable/terminal confirmed，stdout125 B、stderr0 B，两端EOF。

RESULT原件58,413 B、SHA 6eddf77863fe841aadc1535334dbede7f595d535f5d59085ba8deea814c84c54。115名称与固定BOUNDARY_PLAN顺序相同，全部passed；95份源文件、158份runtime文件绑定同一清单。工作至RESULT前wall 3596987942 ns、CPU 3568106542 ns。

这是62个原逻辑项、8个机械映射项、18个staged项与27个cache项的有限实际执行，包含修订后的真实关闭函数负例。0模型、0梯度、0LP、0NPZ解码、0原科学输入与0实际端点。

## 尚未执行的科学部分

当前baseline历史等价实验仍需原306历史文件的完整逐行对照。已观察到数值trace缺失，因此没有把有限检查通过记成该科学比较通过，没有放宽历史门，也没有用新输出替代旧历史。

19个端点块相对于32个块、origin/hit角色复制数量与预计MAC节省仍是固定成功范围下的结构计数；本实验的新实际wall/CPU收益未观察。新mixed96候选实验采用自己的同次运行baseline对照，另有明确新源与结果，不关闭此历史可用性问题。
