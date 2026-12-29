# 固定五个完整N2 forward协议

固定同一shared B2 checkpoint58数组、原P18_08/P31_06、旧base23/kernel/价格/eta4。
当前只源码；root独占实际一次资格。不存在预报通过值。

## 固定顺序

center：2行forward/8 LINEARIZE，同图一次5列reverse/8 VJP；
parameters_minus、parameters_plus：原11块固定方向的±2^-14 endpoint，各完整N2；
gain_minus、gain_plus：四gain方向的±2^-14 endpoint，各完整N2。
原owner从同一起点独立propose；任何clipped_words>0先保存返回再拒绝，不调整方向。

参数方向：proposals.NAMES块index i、flat index j，符号由(j+3i)%7<3固定，幅度2^-6。
gain方向=(1,-1,1,-1)*2^-6。
center gains=(1/8,3/16,1/4,7/16)，duration1。
五列各两方向，共十个central FD。
容差=2^-18+2^-8*max(|FD|,|analytic|)；保留±值、signal、误差、容差和absolute-floor主导标记。
这是经验门，不是rigorous/uniform梯度或高相对精度保证。

## 固定目标无关terminal

q_m=(1+mean(output_m)/scale_m)/2，text scale256，numeric scale1。
J terminal为四q均值。完整F64返回转Fraction保存，output-adjoint固定。
这不是hard质量，不读target/label，不调用codec，不根据结果换probe。
以后真实task terminal必须新profile准入。

## 成功调用矩阵

5完整N2 forward、10行；root/input/initial各10；common root actuator40。
physical children80，每个16ticks，共1280 q.step。
readout/head90；actor80、kernel80；critic10、policy10。
active candidate80；terminal provider90。
CE cells235、每格raw/zero两次共470；event np.log40。
fresh native 1：HELLO1+LINEARIZE40+VJP8+QUIT1=50commands，40contexts，199callbacks。
中心16个active tape一次移交；每tape5列，共80candidate raw PB、80child readout PB、80physical PB。
common candidate PB40；root readout/initial/input各10；critic PB10；event-law PB40。
矩阵16255×5，embedding返回两行。FD10。
0optimizer/0hard codec/0encoder/0新target。

原input Recorder65、checkpoint Recorder61必须独立；每行physics/prefix Recorder194。
其中包含8次完整 gc.full_rollout 返回；active/terminal/CE/native另完整保全。
内容相同的physical/Stop身份可跨gain endpoint重复；调用数与内容去重身份数分开报告。

## 保全与失败

请求完整durable ACK后才计算；每次完整返回先落盘再校验。
每个返回独立typed图，完整27类/array/dense tuple/stencil/别名，最终用原entry引用，不合成全80对象巨图。
失败保留已成功原返回和首错，不裁剪/改参数/自动重试。
若未到FD，失败不能标成FD失败。
中心handle只消费一次；其余forward-only真实handle留至同session QUIT，失败abort。

root实际源发布、24原文件预飞、资源批准、正常request与明确本profile授权都先于科学。
本包不要求无法证明的全局“从未运行”断言；新profile/版本/实际normal全记录，不能标新holdout。

## 实际验收

生产者success0后还需全RESULT/PROCESS/RETENTION_CLOSE/source前后/ZIP/receipt同normal。
独立reader核normal完整两流、job/request/key/source、全成员SHA/CRC/EOF、typed原件与同一child→terminal→native/中心reverse关联。
reader不重跑梯度或FD；仅两层都实际通过才能称固定图接线资格。
不推出hard质量提升、foundation训练、统一可行步长、全局最优或泛化。

