# 12 个互不相交 Cell：一次原生 full-head 验收准备 V1R1

状态：仅源码；未 import、编译、运行资格、解码 NPZ、执行 gate 或模型，未派 plan/execute/collect，未改 ref。原 shared-W1 gated-native88 实际与全部原字节保持。新候选必须独立准入，不能继承旧三行 gold。

## 输入和路由

固定 checkpoint 28,143,920 B / 116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1；原 12 teacher、64 已暴露开发保护、四组递归目标及 token 顺序均不变。新 18,432 B 绝对三行 bundle / 65e92cc316ce7fc280913d4c924b98d0ccf939f6f017b5f7185d8d4a6640f10d 只加载，不计算秩一解、不重求投影、不 RNE。6528 B factor payload / 031175e7f2cb9608df42d478b2ae83315d795667e815989b42f0f9117be0f48d 为 12 条交错 544 B 记录：512 B prototype raw F32、24 B 原 F64 系数（本驱动不解释）、8 B 原 u64 半径。

12 条 prototype 各自与对应旧 teacher hidden 全字节绑定，发生在模型加载之前。路由器设置阶段只把 1536 个固定原型 F32 词按原已审精确整数 Q16 转换为中心，读取原 12 半径；没有新门 query、距离建构、半径调整或权重构造。保持 |h|≤256、S=65536、每合法调用完整 12×128 距离；非法 query 选父并记录。多个命中直接拒绝，不能任取一个。route 0 表父，route 1..12 表 cell_index+1。新半径按已冻结理论为旧保护距离与邻 teacher 距离最小值的 1/16 向下取整，当前源码不重算。

head pre-hook 仅接收当次实际 hidden，不接收标签、目标或 gold。其后 index_copy_ 只写固定三行，再继续原 50304×128 torch.nn.Linear 完整头部。保存父 3 行及 12 份固定三行并逐次检查前态/写入字节；不把三行 GEMV 替代原图。模型须串行独占；此研究 helper 不是并发锁、typed owner 准入或生产热替换。

## 7 个科学门与恢复

1. 12 teacher 的真实 target margin≥1。
2. teacher i 必须选择 cell i。
3. 64 开发保护必须选择父。
4. 64 保持原 1/5000 容差与 argmax 门。
5. 64 的全部 50304 logits 必须逐字等原父 capture。
6. 四组真实 argmax 递归必须包括原 EOS、每步 margin≥1；早 EOS 停止，不填充调用。
7. 每次可用原前缀的 hidden 与 50301 未编辑 logits 逐字相同，所选 Cell 与该原型一致。teacher/free 的三个新 logit 不比较旧 W1 字节；新 margin 由实际完整头计算。偏离前缀没有对应 gold，明确负面。

正常正面恰 88 forwards /1136 positions（120+438+458+120）。早停负面可有80..88次；完整负面仍归档。attempted/invoked/returned/validated和位置分别记录，不把预留位置称实际硬件工作。12新margin、64父输出与恢复独立记录。

每阶段重新观察完整76参数字段。新 head 的期望身份由父完整字节和选中1536 B补丁流式 SHA 形成，只做字节替换/哈希，不新构造数值权重；其他75字段必须一致。finally 删除自有hook、关闭capture、恢复完整父头并重新核76字段。source/input/module before-after沿用原门，失败/partial和具体异常保留。

## 资源与完整成本

正常 public-ml-600s-work1g-art32m-v1、总600 s、art32 MiB、work1 GiB；science child CPU450/460 s、wall480 s、AS8 GiB、一核、nice≥15；outer CPU500/510 s、alarm550 s、cleanup5 s；原24 MiB科学总输出、metadata1.5 MiB和所有单文件上限不变。AS不是RSS。全套setup与whole-child wait4费用保留，父/运输重叠费用不能相加。

12资产每次完整读取59662304 B，child前后两次；原六NPZ/18数组/152行按旧身份只读作为祖先证据与hidden一致性，历史candidate logits从不作新三行gold，不产生任何baseline forward。新增setup为12 prototype byte绑定、1536中心Q16、12半径读取、4608patch词finite检查；新增expected head最多4次×25755648 B哈希。最多88query、11264query量化、135168距离坐标、88次1536 B三行复制。原六次完整state观察、4捕获最大17754984 B和64近似full-KL对保持。近似KL不是全局知识保持证明或新fresh holdout。

输入factor+absolute bundle合计24960 B；不是6528 B即可直接原生运行，也不是只有1536 B的新参数场。parent full head copy和用于expected hash的原字节各25755648 B，其他buffer/runtime/RSS按实际计。16源STORED ZIP预计167312 B，B85约209140字符；未来运输最终UTF8入口仍须实核≤262144 B，不由此估计冒称已派发。

## 入口与尚未完成项

复用原有bounded outer与cleanup；静态入口为 `python -I -B <source>/gated_native_outer.py --inputs <fixed manifest> --inputs-sha256 <manifest SHA> --freeze-sha256 <SOURCE_FREEZE SHA> --out <new create-only output>`。没有新增通用wrapper或旧资格重跑。实际绝对路径、normal source staging、唯一 request/key、运输输入获得方式须由后续固定transport连接并经Root审阅；此包本身没有授权执行或预写成功。
