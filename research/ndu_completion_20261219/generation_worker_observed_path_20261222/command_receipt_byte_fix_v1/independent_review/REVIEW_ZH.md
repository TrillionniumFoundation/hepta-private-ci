# Worker command receipt 字节修订独立窄审

## 结论与范围

已完整读取固定14成员与DELIVERY_INDEX，合计15件83641B；首末全文逐字及SHA相同。限定本次唯一生产hunk、原writer/owner实际接口、八项有限fixture及其入口来源/预算，未见确定源码阻断。
本审只有不可变Git读、纯JS字符串patch/身份对接及数学/源码检查；0 H、host、import、AST、subprocess、Cargo、fixture、模型或ref写入。八项仍是事前预期，不是已执行结果。

## 精确修订

父worker_checks为15658B/5e785ff44901bb75868f0eaa5768be0232b6ebcc5e918031634a8da6d9dcc0f7；新15911B/793894d8fd45eb021dcc1ca385ae84f4adb4e78b3fb6e0f1a09bd9fca04913eb。
COMMAND_RECEIPT_BYTES.patch为1hunk、+4/−1，纯JS正反应用都完整重建对应源；其余生产字节不变。
原byte_inputs.write_json用sort_keys=True、separators=(",",":")、末尾换行及默认UTF-8。新成功分支按全部相同格式编码returned["receipt"]，另加allow_nan=False和1MiB返回线帽，再与实际receipt_raw完整相等。stdout原完整字节门保持。
tuple经原JSON编码为array，加载后为list；所以原原生对象相等会拒绝同一wire内容。新门检查整个wire对象，不挑选字段。NaN/±Inf拒绝，任何嵌套字段变化、额外字段或原保存文件的空白改变仍拒绝。该修复不主张原tuple/list类型一致。
argv、严格整数退出码、每条流的完整字节/SHA、started/wait/ECHILD/group-absent、双EOF、cleanup、首错及原expected-nonzero分支均不变；owner和writer原字节复用。

## 八例与费用

完整fixture确实调用原owned_command.run八次；没有mock Popen/wait/EOF。实际固定Python SHA在首末整读。FixtureDisk只测本fixture根，真实创建marker文件与symlink，link使用原9元stamp tuple，target显式list。
R01旧wrapper因tuple/list拒绝；R02新完整字节等同通过；R03返回嵌套peak+1拒绝；R04保存receipt追加空格拒绝；R05–R07三种非有限值拒绝；R08真实child退出1，原owner失败receipt及指定非零分支通过。
注入发生在真实owner已关闭之后；每例先另存original.receipt.json，原历史目录不修改。失败capture与原owner异常分开记录；仅已进入case计attempted，余项not_run保留。
预期8 owned started、7 normal returned；wrapper正常返回2、指定拒绝6。不能写成8个child都exit0或新v5完整构建已通过。
每case原owner5文件加original.receipt共6；8case共48，加marker/link与最终两metadata，正常52成员吻合。最后完整inventory仍≤64/8MiB；每metadata≤1MiB，write总≤2MiB，原IO另收紧64MiB读/4MiB写。原stream每条64KiB、最多8命令，aggregate流留存上界1MiB。

## 入口与身份

冻结5源64202B，加freeze821B，物化6文件65023B；freeze/map/MF全部成员bytes/SHA/blob逐项相接。固定Python7477160B/52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41；请求为-I -S -B及精确freeze SHA。
work45/final55/H60、512MiB/CPU100保持；单child3秒及原owner5秒清理不是新增无界重试。source/Python首末与实际输出库存检查失败仍失败；最终stdout后还有55秒门。实际H失败不能因较早保存的passed字段转成成功。
source加载仅冻结的原byte_inputs/owned_command及before/after checks；生产其他功能没有在fixture中执行。FixtureDisk的可读统计不代替真实多根磁盘、proc观测、Rust8命令17项或host能力证明。

## 历史与后继界限

v4 H1及六native通过/0framework的描述来自本包明确引用的Root闭合报告；本审没有重新读取其3969682B实际RESULT，因此不新增该实际文件全读声明，也不重标原H1。
这份报告只支持源码修订和有限fixture按冻结请求交Root执行。v5第六根、完整失败lineage及17项仍须后续包的独立源/实际审查。原proc6/finish5/copy3不因本审重跑。
所有读取身份见READ_IDENTITIES.json，可由固定blob重取。当前new_actual=null。
