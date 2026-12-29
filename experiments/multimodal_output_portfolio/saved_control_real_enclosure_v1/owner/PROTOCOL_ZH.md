# 四个原控制点的区间资格：一次 owner

状态 SOURCE_ONLY。此包没有发起 H、导入数值模块、运行参考或重新求控制。Root 是唯一 dispatcher，普通 Git ref 不在本任务中变更。

## 固定来源和入口

科学源为 `0e6e54be84514b7046a73884140ed557b58ab2e7`：1745910B / SHA256 `68b454f5359b02ef82df6b700fbb8e59f06ff577897cf997ad6c9db4727912a9`，24成员，完整保留 reviewed core 13成员。SOURCE_FREEZE 为3811B / `7e47d9cf97822605906364048c3755fac690374f12b2df4c102d349a2a3e3b59`。它冻结9运行源、4证明/方法/原freeze记录、4个原candidate；另将 SOURCE_FREEZE 自身加入外层18件前后核验。

原包以 zlib+base64 无损运输：压缩256434B，stdin342211B，均在准确 request 中固定。owner先核 stdin、压缩串及解压完整原字的 bytes/SHA，再解析24成员并逐件核 pin。解压上限8MiB，stdin上限1MiB；不接受尾接数据、额外压缩流或替代成员。

新私有目录与 key 均为 `ndu-saved-control-real-enclosure-282018-v1`，目录在 `/home/qian-qi/` 下。`/usr/bin/python3.14 -I -B` 的实际版本须为3.14.4。父进程只做部署/监督/收取；仅一次 fresh child、一次 `runpy.run_module("interval_qualify")`。不安装库、不加载 NumPy/SciPy、不重新执行旧80/one-hot/多目标/alpha资格。

## 原科学规模与负结果

固定顺序为13辅助组，再M0–M3各一次 `evaluate_saved`，成功返回后同一个Work一次 `bounds`。辅助是6组精确 Fraction/整数/解析粗界检查和7组声明拒绝，成功时47个断言。四个保存点最多返回20个原根中心的残差包围；新控制solve、root search、模型F/B、训练全部0。

原float记录只作比较数据；真正准入是160bit dyadic输入、精确recourse可行域、正risk margin、严格正μ下端和全20维Γ。保留强化半径 `sqrt(Γ/(2μ_F))` 及 z 梯度数值误差。不把Work检查点计数说成所有bigint指令，也不把z参数误差自动扩成神经参数误差。

数值case失败可以留下已完成前缀并进入下一个预定case；I/O或身份失败停止科学后继。原1e-8阈值、精度、系列次数及输入均不变。不要求正收益，也不要求M2出现某个预定结果。完整包围但Γ未过门仍保留原件，child/outer非零，不重试。

## 时间与监督

H600s、CPU100%、2GiB、nice15与父owner一致。科学main480s从main起点计，模块导入受H总帽。辅助最多30s、每case最多120s，同时受同一个main绝对截止；预算不会按case刷新。

准备至outer45s。child观察线为 `min(outer_start+535, child_start+490)`；过线未结束就保存 CHILD_UNFINISHED，继续监督原进程组到真实终态或原H600硬帽。没有新session、kill/killpg、提前退出遗留child或自动重派。归档至570s、最终receipt至590s，均是同一outer起点。

## 完整原件回收

owner对18个部署文件、launcher、完整source bundle、压缩运输原件及解释器作全字节/九字段metadata前后核验。结果目录仅允许7个固定JSON。四个case文件、AUXILIARY和INPUT_BINDING必须逐对象等于完整RESULT里的对应记录；成功计数须为4次forward、4次constants、20个返回根和0个新solve/search/model/train。

归档正常18成员：7科学输出、3个child/launcher日志、4原candidate、原source bundle、原运输包、SOURCE_FREEZE和ARTIFACT_INDEX。观察超时记录存在时最多19。失败只归档真实存在的allowlist前缀，并逐项记录缺失，不制造完成文件。归档固定mtime0单gzip member，核CRC/ISIZE、tar allowlist、每件bytes/SHA及整包roundtrip。OUTER_RESULT在归档外，按原请求完整stdout回传其物理身份。

owner读取帽384MiB、自身写帽64MiB、压缩档案帽24MiB、解码tar帽32MiB。解释器两次各128MiB是读帽中的主要保守项。runner输出另受总12MiB/每件2MiB门。child双流各1MiB是结束后的完整读取门，未使用静默截断器；若实际越帽则保留远端文件并记录捕获失败。最外层receipt自身写回身份由stdout给出，不把receipt内的前置计数冒作包含自身最终写入。

## 继承边界

父owner `57e6f6e862d130bcccfda283402e94bebffbd6e6` 的完整template/owner/CFG/launcher before及4份精确patch均随包。底层read/Sink/primary-vs-cleanup/supervise/gzip验证正文不变。新变化仅为固定新输入/菜单的语义接合、压缩运输、18件身份、7结果和小allowlist。全部检查在执行前冻结，未知/失败由Root保留，不自动换key。
