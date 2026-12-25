# 九项原例加一项预算回归的 stdlib 资格 v2

本包接替尚未执行的 Python9 入口；旧候选及旧入口原件保留。只加载原产品六模块，其中 audio_mailbox.py 为已冻结 remaining 修订；测试文件保留原九方法逐字，并追加一项真实文件边界测试。整 candidate_v1 清单和 budget_revision_v2 清单均作为固定输入双遍读取。其余五产品/测试依赖按完整 pins 复用，无假 decoder 或替代 owner。

## 执行合同
固定 /usr/bin/python3.14 7477160 B / 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41，保持 -I -S -B。入口自身bytes/SHA参数、8显式输入、固定10名称与顺序全部冻结。原 read_pin/put/module_origins/Recorded/finalize 逻辑不变；相对九例入口8hunk +18/-12，仅root/schema、2源pin、修订清单输入、10数量及新增名称。

工作20s / 收尾27s / H30s，512MiB、CPU100。source账仍64read/20MiB；正常双遍54read、15088790 B、20 file attempts。所加载标准库只作实际来源路径观察，不冒全stdlib字节资格。产品Mailbox内部局部IO独立于source账，最多12实例，各保持20000逻辑read/4MiB returned、10write/5×64KiB body帽。修订后每次payload读取真实上限含remaining；EOF哨兵也预留1B。最后manifest_for真实小文件的identity仍8MiB帽；未把这部分算进source读取数。

## 十项与失败
CASE_PLAN中原九名称不变；第十项使用真实普通64B文件，remaining32/64指定拒绝且payload返回计数不变；remaining65完整返回64B。边界计数器设置是合成状态，不是模型费用或OS测量。开fd/metadata可发生，不能称零FS作用。

测试临时目录固定在新root/fixture_files_v1；原TemporaryDirectory cleanup行为不改，父目录保留。没有Torch、模型、网络、Owner/process launch、/proc扫描、内核资源修改。failfast 保留首错、未运行及未完成；后置source/close失败令整体不通过。

正常 create-only 输出3件 TEST_OUTPUT.txt≤64KiB、RESULT.json≤64KiB、OUTPUT_MANIFEST.json≤8KiB；逐字回读、fsync/close、最终库存与SHA均保留。任何晚期失败保存既有原件，尽力另写FINALIZATION_FAILED.json≤64KiB，保存first_error及late_error并返回非零。H0及完整EOF/实际原件只能由Root收取。本包0执行，不能由旧5例H0或静审推当前10通过。

## 交付
MATERIALIZATION_MAP列9运行文件，总67235 B；其余文档不需放运行源码目录。REQUEST.proposed.json无未填执行字段，Root审源、正常发表、create-only物化后可原样派发。Rust23资格另接同真实crate，模型阶段另由Root核provider/runtime/weights；两者均不由本测试代替。
