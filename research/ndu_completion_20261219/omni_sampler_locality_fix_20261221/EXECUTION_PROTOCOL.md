# Locality 新资格执行合同

SOURCE ONLY。原七件修复与原 67 份结果保持不变。独立审阅、身份冻结、真实发布回读与根代理唯一执行授权前，不运行新 prepare/Torch/案例/Owner。AST 通过不能代替真实资格。

## 固定科学范围

`CASES.json` 原 16 例各执行一次，预期 30 Spy forward，硬上限 40；batch≤2、sequence≤6、vocab=3。原源码经固定 patch 后，只提取四函数；三个 token helper 的 AST/位置属性保持原字节语义，重新核对完整投影 SHA 与 patch。无真实模型模块 import、权重、数据、训练或 decoder。

13 COMPLETE / 3 INCOMPLETE 必须由保存结果验收，失败后不改预期。每例显式 classify 一次、require_complete 一次；后者内部再分类，所以公共 classify=16，require_complete=16，实际分类函数调用总计32。分类额外生成调用0；无MASK不等于真实词表/质量有效。

L01/L02/L03 与原 case1/2/3 保存 JSON 比较全部共同字段：每个事件、张量/概率、history、完整初末 RNG、forward/helper 数、原选项和恢复状态。只排除不同 schema/source filename；旧 case 的 expectation 不在新 case 的共同字段内。原9例重跑数0。其余新例不要求复现旧错误路径；origin 全局合同保持，不能误用块内断言否定它。

每次非origin都检查实际当前行/当前物理块合法 MASK 集、各行 k、选位与最终提交。checker 对固定 M≤2、steps∈{1,2} 的配额独立手算，不声称覆盖任意浮点 schedule。第13例选中MASK仍可能不改变值，selected与changed数分开。所有proposal、selected/discarded、实际位置抽样、helper/forward成本保留，不能以交付位置数代替生成调用数。

frame trace 只在 `_sample` 唯一 `if transfers:` 前读取 locals，不回写。helper和multinomial观察器各调用原函数一次；新菜单/位置抽样记在独立列表/事件流，旧三例的原事件顺序不插入新事件。只有显式初始化fixture可预填；后续hook只观察。finally恢复全部借用hook/trace，恢复失败使整例失败。

## 完整来源与入口

计划新根 `/home/qian-qi/.cache/hepta-ndu-omni-sampler-locality-282018167c22-v1`；source仅含common.SOURCES的17个普通文件，冻结后唯一新增SOURCE_FREEZE.json。canonical候选/审阅清单不混入执行source。额外文件、目录、bytecode或链接都拒绝。

ENVIRONMENT_BINDING 是旧绑定的逐字节副本：Python3.14.4、Torch2.14.0+cpu和14个明确原源/解释器/Torch入口库/Owner。这不是完整OS依赖闭包。Torch可间接import NumPy，必须记录实际事实；不安装升级、不使用远程模型API。原F32 timestep与Spy F64 logits各自保持；BOA151684只由有限假embedding无查表接受。

PRIOR_BINDING只迁移八个保存原件到新prior目录：旧内外RESULT/MANIFEST、三份case、实际H terminal。私有nonce仍留原件，Git只发布字节身份与路径。门核对旧真实job/exit0/complete/durable/terminal confirmed、Owner实际wait0/WNOWAIT/ECHILD、双manifest对case归属。它不声称此次重读全部旧67件，其余原件仍保留归档。

完整冻结=17源码+14环境+8旧证据=39身份；freeze不自包含。唯一身份命令为固定解释器 `-I -B source/locality_common.py --collect`，只哈希字节/声明元数据，不import科学。当前尚未执行此命令或创建remote根。

真实root发布收据schema=`hepta.omni.sampler.locality-publication.v1`，必须含publication、source_freeze_sha256、remote_content_and_git_blobs_verified=true以及18成员的bytes/SHA。必须来自实际Git内容/blob回读，不能把任意40位字符串当证明。

唯一H请求直接执行下列可见argv，全部占位符须先固定，并另获根代理授权：

```text
/home/qian-qi/.cache/hepta-ndu-joint-282018167c22/venv/bin/python -I -B <root>/source/outer_locality.py
  --phase qualification --role outer --freeze-sha256 <freeze>
  --publication <commit> --publication-receipt <receipt> --publication-receipt-sha256 <receipt-sha>
  --output <root>/qualification_v1
```

H 300秒；建议CPU200%、内存2GiB、nice10，固定新key。实际ROG输出卷开始前≥512MiB余量，不依赖workspace瞬时空间，不放宽系统限制。不运行formal、真实模型或训练。

## 导入、异常和真实收尾

父子都通过同一outer的 `-I -B` stdlib bootstrap，先核完整源码集合、全部本地字节、freeze和真实receipt，再将source加入sys.path。唯一子进程显式 `--role child`，输出固定qualification_v1/inner；qualify_locality没有独立CLI入口。父子在Torch import前/后各核39身份、发布和旧资格门，记录实际模块路径、单线程及默认dtype。

每例首次异常先写完整记录再停，不重试。科学事件I/O错误锁存并中断当前例，仍尝试保存partial case。Owner callback日志异常不向外传播，也不跳过cleanup，但永久锁存为失败；最终emit/close和stream fsync错误也算失败。RESULT/MANIFEST或最后stdout写失败，以真实H非零为准，不能用已写passed字段掩盖。

原Owner字节不改。内部leader wait180秒，WNOWAIT观测自建PID终态后与真实Popen.wait核码，再要求adopted drain最终ECHILD且observed=[]。超时只清理自己创建的组，不操作其他作业。preflight I/O和cleanup不冒充180秒以内；外部300秒H终态/完整streams仍须另行保存。不得仅凭inner passed宣布总体通过。

actual wait、ECHILD、完整journal和stream关闭才可output_complete=true；closed failure与科学成功分开，未知收尾仅snapshot/incomplete。bootstrap在候选import前失败时尚无child目录，以原H stderr/exit保留。全部修后资格须新版本、新目录、新key和预先授权。

保存16完整case、16checker、源码/patch/函数AST来源、环境、父子首末身份、日志、streams、真实wait及manifest（不含自身）。不省略full RNG或tensor来压缩。预计数MiB，无性能计时或质量结论；不外推CFG、真实vocab/decoder、batch BOA、跨batch penalty或任意可写hook。计划中的SOURCE ONLY字段是预声明文档历史身份，未来实际阶段/计数由RESULT另列。
