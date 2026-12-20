# 固定 677d promise bridge：一次不可变准备与四个独立 law

状态：仅源码准备、文字与保存元数据核；未运行 compiler、replay、R、模型或新科学进程。原 fee-wire 实际退出 2、UNKNOWN_PARTIAL，四个已完整 hidden_J bulk 保留，不能据它们声明全部菜单完成。

## 1. 不变问题与唯一优化范围

原输入仍是 controller、audit、real-tree manifest 与 22 个完整 graph，共 25 件、47,311,025 B。固定生成器 677d、原 95899 的 κ、两种 domain、两种 visibility、p64/all_A 两个端点、三种 R 及 1/8 根权重均不变。实际观测与隐藏 J、target quality 的区分不变。

只改变确定性准备的调用次数。六个模块中只换 compiler；driver 改为一次 prepare_catalog_inputs，再对两个 visibility 各调用两次 compile_prepared_catalog。旧 replay、promise adapter、episode adapter、dyadic controller、R 源全部原字保留。

每个 p/visibility 的 public 条件律、原四底线和全部 R 调用仍独立重算，四 catalogue、88 replay、11,176 事件与八个 bulk 均保留。replay 的原图解析、原控制器构造与完整 127 事件验证也保留。本版没有通过跳过 replay 或 R 来节省预算。

## 2. 完整身份与缓存键

prepare_catalog_inputs 的返回对象 CatalogPreparation 只存在于本次进程内。它没有磁盘缓存、跨运行加载、按文件名猜测或从 prior partial 读取的分支。

preparation_id 绑定：controller 与 audit 的全部 bytes/SHA256/Git 身份；按原顺序的 22 个 graph 路径和三重身份；driver、INPUT、real-tree manifest 与六模块的三重身份；原语义 profile、两种 visibility 及既定 A/R 依赖。合起来是当前 33 个实际读取角色的身份。driver 只在全部原字准入以后构造这九个 carrier bindings，不接外部自报缓存命中。

每个 PreparedFamily 还绑定同一 preparation_id、domain、root 和按原控制器顺序的列。public 路径由该 family 下的 visibility 键选择；从结构上它的键是 (preparation_id, domain, root, visibility, column, atom)。private flow 的键则是 (preparation_id, domain, root)，其每个状态另含列 J。p 不进入 private flow，但仍进入每个实际 public family 的 identity。

旧 compile_catalog 入口保留为每次重新 prepare 的兼容入口；新 driver 不调用它。只有新 driver 传完整 carrier 身份。本版不把通用兼容入口单独声称为具有该完整 carrier 准入的执行入口。

## 3. private flow 为什么可以复用

令列 j 的终端原子为 ω，原质量为 Q(j,ω)，原概率为 m(j,ω)=count/1024。原图中的完整私有路径从 BEGIN 起包含 J。对私有状态 v，程序计算

    reach_j(v) = Σ_{ω: v 在路径上} m(j,ω),
    promise_j(v) = Σ m(j,ω) Q(j,ω) / reach_j(v).

子状态的 transition 也是相同两项 reach 的比。此处没有列混合权重 p；private=True 使 J 从一开始便存在，所以后续 visibility 是否在首个 OBSERVE 揭示 J 不影响私有路径。原实现即使 p=1，也以列自身概率保存 B 列的 private flow，而不是删除它。新实现保持这个规则。

因此同一完整原列集合下，这个表可在一次准备中精确计算并核四维 martingale，随后被四个 catalogue 引用。在 all_A 下 public B 状态不可达时，原 public_promise_envelope 使用相同 B 私有条件表作条件极限，接口与含义不变。

## 4. public 部分为什么仍须独算

给定 visibility v，public key 是原私有路径按既定揭示时点的投影。列权重为 w_A=p、w_B=1−p。因此每个 public 状态的 reach、品质分子与 posterior 分子都按 w_j(p)m(j,ω) 重新累加；normalize 后才得到条件承诺。不同 p 不能直接复用某端点的 public promise，两个 visibility 也不能合用一张投影表。

新 compile_family 为每次 law 新建 public_totals/public_edges、continuation_atoms/root_stop；按与原实现相同的列顺序、原子顺序加入同样的 Fraction 项。只有 keyed_path 的确定性结果由准备对象提供。finish_rows、四底线、mean tower、三 profile 的 R.aggregate、root/OBS 两层结构、cohort 1/8 平均与序列化全部保持原式。

R 仅在原 BEGIN/OBS 层调用；ACTION/TERMINAL 不新增经济层。未知错误率仍是一个输入回合内共同、固定但未知的参数，不能逐状态切换端点；公开接口继续给区间而非 p64 点值。

## 5. 不可变性与无可变别名

Atom、Column、PromiseRow、PreparedFamily、CatalogPreparation 均为 frozen dataclass。Column 的实际嵌套值在首次共享前显式核为 tuple/Fraction/bytes/str/int/bool/None；不会把解码 JSON 的 list/dict 或控制器对象留进准备对象。

public_paths 是两层以上的 tuple，里面的状态键仍是原不可变事件键。private 表使用 MappingProxyType(dict(rows))：先复制 backing dict，再只暴露只读映射；每个 value 是 frozen PromiseRow，子边、posterior、terminal support 均为 tuple 和不可变数值。BytePool、临时 totals/edges、JSON wrapper、两个原控制器只在 constructor 的局部作用域中使用，不被返回。

后继 catalogue 只共享 private 只读映射。public 表与 summary 均新建；catalog_record 和 public_view 创建新的输出容器。已固定调用链没有修改 frozen 对象或 Fraction 内部属性的路径。driver 在所有 consumer 后再次检查 preparation 的身份和 shape；这只是小后像检查，不将它冒称为全对象序列化校验。深层无可变别名由上述构造和原字调用链保证。全部原文件仍作原先的前后 stat/完整 bytes/SHA 校验。

## 6. 科学输出的条件等价

对同一完整原输入与相同 CPython/模块版本，若两版相应计算正常返回，private 表相同，public 累加项及次序相同，R 输入及调用顺序相同，因此 family/catalog identity、条件品质、posterior、递归值及 replay 的科学字段均相同。预算异常可能在不同位置触发，不把两版失败前缀要求成相同。

本版保留原 catalogue 与 replay bulk 的科学 schema。新 preparation 身份、source/input 版本和计数只写外层 provenance/RESULT/RECEIPT，不混入原 bulk。EXPECTED_HIDDEN_COMPARISON.json 预声明：若新运行完成这四个同名 hidden_J bulk，应逐件与 fee-wire 实际四件的 decoded 原字相同。该对照目前没有执行，actual_comparison_result=null；旧四件不被程序加载为科学输入。

## 7. 操作数量、资源与失败

compiler 内完整 graph decode 从最多 4×22 变为一次 22；private flow 从最多 4×16 变为一次 16；public 两种路径各准备一次。每 law 的 public 验证、R 与全部 88 replay 不减。总检查计数会减少重复的同一确定性检查；所有不同输入与不同 law 必需的语义检查仍在。不重置累计时钟或检查预算。

保持 work 35 CPU/45 wall、publication 累计 39/54、CPU 40/41、alarm 58、AS 1 GiB、FSIZE 4 MiB、NOFILE 48、CORE 0、affinity1/nice15。单进程，无子进程、无 cgroup 或外部 watchdog 宣称。唯一 frame pool 仍限 64 MiB；22×73 原子、两种 public 路径、至多 22×127 private 状态均为有限固定目录。raw inputs、Python 对象开销、两个正在出版的 catalogue/replay 仍共用 AS；没有把逻辑 byte 上界冒称 RSS 实测。

仍是 20 成功文件、八个 gzip level1/mtime0 bulk；单 bulk 物理 4 MiB、解码 12 MiB、联合物理 28 MiB。压缩与完整 bounded roundtrip、namespace 和全部后像检查不变。性能改进仅是删除重复工作的结构结论，未实测 CPU/RSS，也不保证本次窗口必完成。超域保留 UNKNOWN_PARTIAL，不自动扩大预算或补跑余项。
