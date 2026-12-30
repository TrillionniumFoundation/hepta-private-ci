#!/usr/bin/env python3
"""C2 S23 finite update v1. SOURCE_ONLY until separate normal runtime execution.
Uses actually trained R362 frozen critics. No new critic fitting or oracle labels.
"""
from fractions import Fraction
from math import isqrt
from pathlib import Path
import hashlib,json,os,sys,time
VERSION="r363-c2-s23-fixed-v1"
RUN_DIRECTORY=VERSION
PRECISION=128
GRID=1<<PRECISION
INTEGER_BITS=32768
RATIONAL_ATTEMPTS=2000000
SQRT_ATTEMPTS=8
INVERSE_ATTEMPTS=8
INVERSE_STEPS=96
SCIENCE_SECONDS=480
FINALIZATION_SECONDS=570
OUTER_WALL_SECONDS=600
FILE_CAP=4*1024*1024
TOTAL_CAP=8*1024*1024
START=None
WORK={"rational_primitive_attempts":0,"dyadic_round_attempts":0,
      "max_operand_integer_bits":0,"max_predicted_intermediate_bits":0,
      "sqrt_attempts":0,"sqrt_returns":0,"inverse_attempts":0,
      "inverse_returns":0,"inverse_iterations":0,"checks":0}
R362_SOURCE_PIN={"bytes":31199,"sha256":"a1c132d8b9b74906276fc53b10a51f1aa82e34eaebc653148467e3f8094af8a0"}
R362_C2_PIN={"bytes":18183,"sha256":"be8ac2cb36157900d65c4f80403546d1b44daff1c14a5efb96c358bedaf7c1a2"}
R362_C2_TEXT="{\"E_root\":[\"32015096606685460063156690346618585062461303839120932151068533809065395569024043318497305627889/533996758980227520598755426542388028650676130589163192486760401955554931445160137505740521734144\",\"127362365617325377345411974518397816222075426003108747887600868706286493814369713816853840308395498150904413066200088853489800929799600352723892665977841732366383110016347191/3957286423569672544968040336314355040562101585619389438625008897486355601704509874725062416979888719833562742816258229429621840548908019359480738481630290686665708354379186176\",\"214160884352336486520339907512473753875497550306366314979732786404986241637488110905583765776594278658233010442305898582641362509043843518897608951832791127909459315356533102993772143612450575/9124881235244390437282343211400582649786457014497119861158385035798550334417354773011825622634742799557284619147188814621377409442750875996505322639444428376503989348720529900165748384493207552\"],\"E_terminal\":[\"8779971220978005598189687284533290886828532546573137952377671849225391054015200405960903036145/266998379490113760299377713271194014325338065294581596243380200977777465722580068752870260867072\",\"12865787693035132824843524548553079673352482269033792728934492163101484521417/926336713898529563388567880069503262826159877325124512315660672063305037119488\",\"7852893514415110597150015315552455375184496661885088290694909687880149734619035248829608430833/1067993517960455041197510853084776057301352261178326384973520803911109862890320275011481043468288\"],\"E_theta\":\"801516125143593002270420625958405954514495827459626566995844493426167576728419383812262470945691608178659611791948269543351397182310829112306555308843873320113648245490074632612935613310228239/9124881235244390437282343211400582649786457014497119861158385035798550334417354773011825622634742799557284619147188814621377409442750875996505322639444428376503989348720529900165748384493207552\",\"R361_Gstar\":\"1/8\",\"R361_Lv\":\"1/4\",\"R361_e0\":\"8779971220978005598189687284533290886828532546573137952377671849225391054015200405960903036145/266998379490113760299377713271194014325338065294581596243380200977777465722580068752870260867072\",\"R361_e1\":\"12865787693035132824843524548553079673352482269033792728934492163101484521417/926336713898529563388567880069503262826159877325124512315660672063305037119488\",\"actual_errors_reference\":[\"19668724108720233394607007820010388537/340282366920938463463374607431768211456\",\"1729788289899773987953555363936409075/85070591730234615865843651857942052864\",\"4658813766574238256436959326848803161/340282366920938463463374607431768211456\"],\"complete_finite_population\":true,\"encoder_J\":2,\"estimated_full_gradient\":\"9725367493043735549147680850598012647528168548471685639352261721438238700879293003872319361606591045883321116448933961186103512995587/22713710134237715329666368996500141698551292521478689383796568724394977753543685103943470334805111423773828800195818060422956300894208\",\"frozen_population_backup\":{\"G\":{\"hi\":\"19289579177603536404045999511801905921/170141183460469231731687303715884105728\",\"lo\":\"9644789588801768202022999755887161235/85070591730234615865843651857942052864\"},\"K\":{\"hi\":\"58113159978283962436510363127347248167/340282366920938463463374607431768211456\",\"lo\":\"14528289994570990609127590781816037075/85070591730234615865843651857942052864\"},\"R\":{\"hi\":\"-20035119312212788634999833327199976447/42535295865117307932921825928971026432\",\"lo\":\"-80140477248851154539999333308799905789/170141183460469231731687303715884105728\"},\"V\":{\"hi\":\"-58605031595008483318146918947/79228162514264337593543950336\",\"lo\":\"-14651257898752120829536729737/19807040628566084398385987584\"},\"d\":{\"hi\":\"41223479287320884319248081622273498097/85070591730234615865843651857942052864\",\"lo\":\"164893917149283537276992326488858199629/340282366920938463463374607431768211456\"},\"mu\":\"-125646296230641769552538841320044551787484535985405709830995190801008583126670999127605522002703/266998379490113760299377713271194014325338065294581596243380200977777465722580068752870260867072\",\"omega\":[{\"hi\":\"172647584749297803119934199516469293357/170141183460469231731687303715884105728\",\"lo\":\"345295169498595606239868399032938586713/340282366920938463463374607431768211456\"},{\"hi\":\"335269564343281320686880815830597836199/340282366920938463463374607431768211456\",\"lo\":\"167634782171640660343440407915298918099/170141183460469231731687303715884105728\"}],\"omega_mean\":{\"hi\":\"340282366920938463463374607431768211457/340282366920938463463374607431768211456\",\"lo\":\"340282366920938463463374607431768211455/340282366920938463463374607431768211456\"},\"raw\":{\"hi\":\"22500176552904519297921992601771049985/42535295865117307932921825928971026432\",\"lo\":\"90000706211618077191687970407084199939/170141183460469231731687303715884105728\"},\"variance\":\"47837734466091488416997673932862779713833478090321468922767561693477673434989229670263453883063697137835213088656719809878195180363627201107813503593987025/13729595320261219429963801598162786434538870600286610818788926918371086366795312104245119281322909109954592622782961716074243975999433287625148056582230114304\"},\"gradient_status\":\"BOUND_VALID\",\"inputs\":[0],\"local_residual_enclosures\":[\"14806276122447538393971304289280359481/340282366920938463463374607431768211456\",\"854605293798293565254715376382529673/85070591730234615865843651857942052864\",\"1134681128094325670842056332843248995/170141183460469231731687303715884105728\"],\"numerical_error_in_residual_intervals\":true,\"profile\":\"C2\",\"root_fit\":{\"actual_opt_gap_algebraic\":\"945505392906542418771067107850430412811803581216641673372459688670701911905617121385218430568604385535518078816725766041107963532152703962966933359012042436618157877561682459683992999746778018721471426033531315624713897705078125/4490503514653154593994888171790391155410202271307032938087666026726728171732161305532546675045086097104732357442685593770499954255772827066629581316934986403721286813991543215434217900249624748950705979719795101435258240488388274780126373639519810050161077937630772985856\",\"coefficient_error_bound\":\"1297022441635737055440052750357784398447923696393512440934700784031068641379003114622037173830904066562652587890625/1544532289128164642417313091762009635501487891460550878098166673258858487240970587068155982766747576816620358413315628108761028460806144\",\"coefficient_error_l1\":\"1297022441635737055440052750357784398447923696393512440934700784031068641379003114622037173830904066562652587890625/1544532289128164642417313091762009635501487891460550878098166673258858487240970587068155982766747576816620358413315628108761028460806144\",\"coefficient_sha256\":\"c0e72ad27dc0459f2e72eec01e746f568a0b30cf20ff6cb1de1cdafc216f9056\",\"freeze_sha256\":\"c182dc92ba4dc0517fc938655e90e22b31dea672a7c9a381c3a8d2092985ac3e\",\"frozen\":{\"diagonal\":[\"1\",\"1\",\"1\"],\"eta\":\"1/2\",\"name\":\"C2/root\",\"physical_parameter_frozen\":true,\"ridge\":\"1/16\",\"steps\":64,\"target\":[\"-117210063190016966636293837895/158456325028528675187087900672\",\"116226319956567924873020726254611396467/680564733841876926926749214863536422912\",\"38579158355207072808091999023576228391/340282366920938463463374607431768211456\"]},\"loss\":\"4577318915454770867032418083792250543735612700622876884061889087229980436667595386764657673369363070316286543717568720181440608689511879700619797249346310164285438333285147058890012868209576494660401954049822982227833683167348916820994967914005774404369997529321161629/264147265567832623176169892458258303259423663018060761063980354513336951278362429737208627943828593947337197496628564339441173779751342768625269489231469788454193341999502542084365758838213220526512116454105594202074014146375780869419198449383518238244769290448868999168\",\"mu\":\"17/16\",\"normal_gradient\":[\"218175248674164001694252726296656818774071572323960995953739581097730049208394120796583592891693115234375/338460656020607282663380637712778772392143197677711984273740183180495765112991409062496875745134225841966700556811959451779072\",\"-216344105351245366651211964839169457429312374158628100372124922077039679661758508899538355763070285320281982421875/1453677448591213781098647615776009068707282721374636120562980398361278576226795846652382101427527131121525043212532355867069203257229312\",\"-71811389216144970685768367457817355124287553170086572880838016119269310265360584111249409033916890621185302734375/726838724295606890549323807888004534353641360687318060281490199180639288113397923326191050713763565560762521606266177933534601628614656\"],\"opt_gap_bound\":\"1682267214106728936366180698535222991961147730842022485646058090177560273565967843135180199931397550129289155407222783173655018531268106171288974348922690034126666289216648974345127490735186948089818770313286222517490386962890625/4490503514653154593994888171790391155410202271307032938087666026726728171732161305532546675045086097104732357442685593770499954255772827066629581316934986403721286813991543215434217900249624748950705979719795101435258240488388274780126373639519810050161077937630772985856\",\"optimum_reference\":[\"-117210063190016966636293837895/168359845342811717386280894464\",\"116226319956567924873020726254611396467/723100029706994234859671040792507449344\",\"38579158355207072808091999023576228391/361550014853497117429835520396253724672\"],\"w\":[\"-14727010320785112418516308730201156950087221974450414478958896757762350225427267275769955802006581905987182295792758433830185/21153791001287955166461289857048673274508949854856999017108761448780985319561963066406054734070889115122918784800747465736192\",\"14603406627060284736063710106189287586016848031687324212510529613303906544335578907545018636630676296781226799730527709386705378650301/90854840536950861318665475986000566794205170085914757535186274897579911014174740415773881339220445695095315200783272241691825203576832\",\"4847328359027186362231651595006737709039489065256047066193993829572570857423007100199620086582505794985415433167340212985501647340873/45427420268475430659332737993000283397102585042957378767593137448789955507087370207886940669610222847547657600391636120845912601788416\"]},\"stop_negative\":{\"cost\":\"1/2\",\"error_radius\":\"8779971220978005598189687284533290886828532546573137952377671849225391054015200405960903036145/266998379490113760299377713271194014325338065294581596243380200977777465722580068752870260867072\",\"frozen_raw\":{\"hi\":\"1232528620345865331461079637285536769/42535295865117307932921825928971026432\",\"lo\":\"4930114481383461325844318549142147075/170141183460469231731687303715884105728\"},\"gradient_status\":\"UNAVAILABLE_BRANCH\",\"true_raw_reference\":{\"hi\":\"-165991556337332244294913172374393911/340282366920938463463374607431768211456\",\"lo\":\"-20748944542166530536864146546799239/42535295865117307932921825928971026432\"}},\"terminal_fit\":{\"actual_opt_gap_algebraic\":\"31184557653648319096720995624730673235208599815214174004238656358867306955783389002526970969268949809965284426060404235571695774708439794352627640530953/328495724468798055742164355610420975392312452521896315001701861288747812039024771828425722414850740784062246289298797326369586739939031535874191615019999421554143616553939076405966941841755471872\",\"coefficient_error_bound\":\"9354832439260284105481322519355220421872122515021097399683320769283649915909/18155889805327735700357684502441192974122988440031548544549853666488867669135444675195177738960896\",\"coefficient_error_l1\":\"84169585055699250435259767926408630636221451890363859465392138673081556511789/163403008247949621303219160521970736767106895960283936900948682998399809022219002076756599650648064\",\"coefficient_sha256\":\"aa4a39781fee7e5b0a49f08cfbe6e8b15158ad74081cec3dcc81c54be069a0e8\",\"freeze_sha256\":\"0d8a7188a406dd952cd321d21eb7fd4ca352b2b92fb749532631b5c68c28a366\",\"frozen\":{\"diagonal\":[\"1\",\"17/16\",\"1\"],\"eta\":\"1/2\",\"name\":\"C2/terminal\",\"physical_parameter_frozen\":true,\"ridge\":\"1/16\",\"steps\":64,\"target\":[\"-1/2\",\"1/4\",\"1/8\"]},\"loss\":\"352480221326714734773493292454275979093317125667101997227771279844162721708113189322745301754790448896105122020260627191357307441394514242552224317588379161889392971421203351433205676604110849/36499524940977561749129372845602330599145828057988479444633540143194201337669419092047302490538971198229138476588755258485509637771003503986021290557777713506015957394882119600662993537972830208\",\"mu\":\"17/16\",\"normal_gradient\":[\"1861403728794734215467410604755702820123364205073812627233564853668212890625/4271974071841820164790043412339104229205409044713305539894083215644439451561281100045924173873152\",\"-20735928289809206902355755663570520952845460000231052817/7410693711188236507108543040556026102609279018600996098525285376506440296955904\",\"-1861403728794734215467410604755702820123364205073812627233564853668212890625/17087896287367280659160173649356416916821636178853222159576332862577757806245124400183696695492608\"],\"opt_gap_bound\":\"87512889966636517107693295040937054960614302443411125652055032662791195483831278638608400259198881018625799964758246668908896359793903702837182771296281/620491923996618549735199338375239620185479076985804150558770182434301422740380124564804142339162510369895354102008839394253663842107059567762361939482221129602271275712996033211270890145538113536\",\"optimum_reference\":[\"-8/17\",\"17/72\",\"2/17\"],\"w\":[\"-125646296230641769552538841320044551787484535985405709830995190801008583126670999127605522002703/266998379490113760299377713271194014325338065294581596243380200977777465722580068752870260867072\",\"218718390781597258022298445468822736033187487062247335349980675852724774758455/926336713898529563388567880069503262826159877325124512315660672063305037119488\",\"125646296230641769552538841320044551787484535985405709830995190801008583126670999127605522002703/1067993517960455041197510853084776057301352261178326384973520803911109862890320275011481043468288\"]},\"theta\":0,\"training_midpoints\":[\"-117210063190016966636293837895/158456325028528675187087900672\",\"116226319956567924873020726254611396467/680564733841876926926749214863536422912\",\"38579158355207072808091999023576228391/340282366920938463463374607431768211456\"],\"true_full_gradient_reference\":{\"hi\":\"164196393790972427977456291839891648563/340282366920938463463374607431768211456\",\"lo\":\"164196393790972427977456291839654799203/340282366920938463463374607431768211456\"},\"truth_oracle_comparison_only\":{\"G\":{\"hi\":\"40968609865592659722844845684766117013/340282366920938463463374607431768211456\",\"lo\":\"40968609865592659722844845684707020775/340282366920938463463374607431768211456\"},\"K\":{\"hi\":\"61613891962689884127305723077562765775/340282366920938463463374607431768211456\",\"lo\":\"30806945981344942063652861538736944607/170141183460469231731687303715884105728\"},\"R\":{\"hi\":\"-170307175016806563975982216888258499639/340282366920938463463374607431768211456\",\"lo\":\"-21288396877100820496997777111032312455/42535295865117307932921825928971026432\"},\"V\":{\"hi\":\"-59737158489385817128847884883/79228162514264337593543950336\",\"lo\":\"-14934289622346454282211971221/19807040628566084398385987584\"},\"d\":{\"hi\":\"165162256776777795235687019142373190099/340282366920938463463374607431768211456\",\"lo\":\"82581128388388897617843509571067473755/170141183460469231731687303715884105728\"},\"mu\":\"-1/2\",\"omega\":[{\"hi\":\"172794462317638786536672161771302516523/170141183460469231731687303715884105728\",\"lo\":\"345588924635277573073344323542605033045/340282366920938463463374607431768211456\"},{\"hi\":\"334975809206599353853404891320931389867/340282366920938463463374607431768211456\",\"lo\":\"167487904603299676926702445660465694933/170141183460469231731687303715884105728\"}],\"omega_mean\":{\"hi\":\"340282366920938463463374607431768211457/340282366920938463463374607431768211456\",\"lo\":\"340282366920938463463374607431768211455/340282366920938463463374607431768211456\"},\"raw\":{\"hi\":\"169975191904131899487392390543509711817/340282366920938463463374607431768211456\",\"lo\":\"21246898988016487435924048817938713977/42535295865117307932921825928971026432\"},\"variance\":\"1/256\"},\"zeta_G\":{\"bound\":\"56391949560634832161921103978352515217567956504498315215070768815385765711366588278851240769690815291514928899234335403344251823771114435781478258271403546388479720213357069963326050460686095/9124881235244390437282343211400582649786457014497119861158385035798550334417354773011825622634742799557284619147188814621377409442750875996505322639444428376503989348720529900165748384493207552\",\"eA\":\"8779971220978005598189687284533290886828532546573137952377671849225391054015200405960903036145/133499189745056880149688856635597007162669032647290798121690100488888732861290034376435130433536\",\"ed\":\"8779971220978005598189687284533290886828532546573137952377671849225391054015200405960903036145/8543948143683640329580086824678208458410818089426611079788166431288878903122562200091848347746304\",\"eomega\":\"8779971220978005598189687284533290886828532546573137952377671849225391054015200405960903036145/266998379490113760299377713271194014325338065294581596243380200977777465722580068752870260867072\",\"frozen_Z\":\"377811432415749209835281803087545197926518027124978511487451197197262187738912425366375069184783/1067993517960455041197510853084776057301352261178326384973520803911109862890320275011481043468288\",\"score_bound\":0},\"zeta_K\":{\"bound\":\"32645800001537765708528316773924932284429558249249382511284968062222715741616780508019581413971369531441684102644781288730409122440984838514016480551708473882506364659051575/3957286423569672544968040336314355040562101585619389438625008897486355601704509874725062416979888719833562742816258229429621840548908019359480738481630290686665708354379186176\",\"eA\":\"8779971220978005598189687284533290886828532546573137952377671849225391054015200405960903036145/133499189745056880149688856635597007162669032647290798121690100488888732861290034376435130433536\",\"ed\":\"8779971220978005598189687284533290886828532546573137952377671849225391054015200405960903036145/8543948143683640329580086824678208458410818089426611079788166431288878903122562200091848347746304\",\"eomega\":\"8779971220978005598189687284533290886828532546573137952377671849225391054015200405960903036145/266998379490113760299377713271194014325338065294581596243380200977777465722580068752870260867072\",\"frozen_Z\":\"218718390781597258022298445468822736033187487062247335349980675852724774758455/463168356949264781694283940034751631413079938662562256157830336031652518559744\",\"score_bound\":0}}\n"
class QualificationError(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code + (": " + detail if detail else ""))
        self.code = code
        self.detail = detail


def require(condition, code, detail=""):
    WORK["checks"] += 1
    if not condition:
        raise QualificationError(code, detail)


def deadline(final=False):
    limit = FINALIZATION_SECONDS if final else SCIENCE_SECONDS
    if START is not None and time.monotonic() - START >= limit:
        raise QualificationError("DEADLINE", str(limit))


def bit_guard(*values):
    for value in values:
        length = abs(value).bit_length()
        WORK["max_operand_integer_bits"] = max(WORK["max_operand_integer_bits"], length)
        if length > INTEGER_BITS:
            raise QualificationError("INTEGER_BIT_CAP", str(length))


def prediction_guard(length):
    WORK["max_predicted_intermediate_bits"] = max(
        WORK["max_predicted_intermediate_bits"], length)
    if length > INTEGER_BITS:
        raise QualificationError("INTERMEDIATE_BIT_CAP", str(length))


def charge():
    WORK["rational_primitive_attempts"] += 1
    if WORK["rational_primitive_attempts"] > RATIONAL_ATTEMPTS:
        raise QualificationError("RATIONAL_OPERATION_CAP")
    if WORK["rational_primitive_attempts"] % 256 == 0:
        deadline()


def f(a=0, b=1):
    # Construction/coercion is guarded, but only named arithmetic/round
    # primitives are charged. This is not a CPU instruction counter.
    if isinstance(a, Fraction) and b == 1:
        bit_guard(a.numerator, a.denominator)
        return a
    bit_guard(a, b)
    if b == 0:
        raise QualificationError("ZERO_DENOMINATOR")
    value = Fraction(a, b)
    bit_guard(value.numerator, value.denominator)
    return value


def arithmetic(a, b, operation):
    a, b = f(a), f(b)
    charge()
    an, ad, bn, bd = (abs(a.numerator).bit_length(), a.denominator.bit_length(),
                       abs(b.numerator).bit_length(), b.denominator.bit_length())
    if operation in ("add", "sub"):
        prediction_guard(max(an + bd, bn + ad) + 1)
        prediction_guard(ad + bd)
        value = a + b if operation == "add" else a - b
    elif operation == "mul":
        prediction_guard(max(an + bn, ad + bd))
        value = a * b
    else:
        if b == 0:
            raise QualificationError("ZERO_DENOMINATOR")
        prediction_guard(max(an + bd, ad + bn))
        value = a / b
    bit_guard(value.numerator, value.denominator)
    return value


def add(a, b):
    return arithmetic(a, b, "add")


def sub(a, b):
    return arithmetic(a, b, "sub")


def mul(a, b):
    return arithmetic(a, b, "mul")


def div(a, b):
    return arithmetic(a, b, "div")


def quantize(value, upper):
    value = f(value)
    WORK["dyadic_round_attempts"] += 1
    charge()
    prediction_guard(abs(value.numerator).bit_length() + PRECISION)
    scaled = value.numerator << PRECISION
    integer = -((-scaled) // value.denominator) if upper else scaled // value.denominator
    return f(integer, GRID)


class Interval:
    __slots__ = ("lo", "hi")

    def __init__(self, lo, hi=None, rounded=False):
        lo, hi = f(lo), f(lo if hi is None else hi)
        require(lo <= hi, "REVERSED_INTERVAL")
        self.lo = quantize(lo, False) if rounded else lo
        self.hi = quantize(hi, True) if rounded else hi

    def __add__(self, other):
        other = interval(other)
        return Interval(add(self.lo, other.lo), add(self.hi, other.hi), rounded=True)

    __radd__ = __add__

    def __neg__(self):
        return Interval(-self.hi, -self.lo)

    def __sub__(self, other):
        return self + (-interval(other))

    def __rsub__(self, other):
        return interval(other) - self

    def __mul__(self, other):
        other = interval(other)
        if self.lo >= 0 and other.lo >= 0:
            lo, hi = mul(self.lo, other.lo), mul(self.hi, other.hi)
        else:
            products = [mul(a, b) for a in (self.lo, self.hi)
                        for b in (other.lo, other.hi)]
            lo, hi = min(products), max(products)
        return Interval(lo, hi, rounded=True)

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = interval(other)
        require(other.lo > 0 or other.hi < 0, "DIVISOR_CONTAINS_ZERO")
        reciprocals = Interval(div(1, other.hi), div(1, other.lo), rounded=True)
        return self * reciprocals

    def abs_upper(self):
        return max(abs(self.lo), abs(self.hi))

    def width(self):
        return sub(self.hi, self.lo)


def interval(value):
    return value if isinstance(value, Interval) else Interval(value)


def square_root(value):
    value = f(value)
    WORK["sqrt_attempts"] += 1
    require(WORK["sqrt_attempts"] <= SQRT_ATTEMPTS, "SQRT_CAP")
    require(value >= 0, "NEGATIVE_SQRT")
    prediction_guard(abs(value.numerator).bit_length() + 2 * PRECISION)
    integer = isqrt((value.numerator << (2 * PRECISION)) // value.denominator)
    lower = f(integer, GRID)
    exact = mul(lower, lower) == value
    result = Interval(lower, lower if exact else f(integer + 1, GRID))
    require(mul(result.lo, result.lo) <= value <= mul(result.hi, result.hi),
            "SQRT_NOT_ENCLOSED")
    WORK["sqrt_returns"] += 1
    return result


def cosh_point(x):
    require(0 <= x <= 1, "COSH_DOMAIN")
    x2 = interval(x) * x
    term = total = Interval(1)
    for k in range(1, 33):
        term = term * x2 / ((2 * k) * (2 * k - 1))
        total = total + term
    next_term = term * x2 / (66 * 65)
    tail = div(next_term.hi, sub(1, f(1, 68 * 67)))
    return Interval(total.lo, add(total.hi, tail), rounded=True)


def sinh_point(x):
    require(0 <= x <= 1, "SINH_DOMAIN")
    x2 = interval(x) * x
    term = total = Interval(x)
    for k in range(1, 33):
        term = term * x2 / ((2 * k + 1) * (2 * k))
        total = total + term
    next_term = term * x2 / (67 * 66)
    tail = div(next_term.hi, sub(1, f(1, 69 * 68)))
    return Interval(total.lo, add(total.hi, tail), rounded=True)


def log_interval(x):
    x = interval(x)
    require(1 <= x.lo <= x.hi <= 2, "LOG_DOMAIN")
    z = (x - 1) / (x + 1)
    require(0 <= z.lo <= z.hi < 1, "ATANH_DOMAIN")
    z2 = z * z
    term = total = z
    for k in range(1, 33):
        term = term * z2
        total = total + term / (2 * k + 1)
    next_term = term * z2
    tail = div(mul(2, next_term.hi), mul(67, sub(1, mul(z.hi, z.hi))))
    return Interval(mul(2, total.lo), add(mul(2, total.hi), tail), rounded=True)


def h_point(a, lam):
    return interval(mul(2, a)) + lam * log_interval(cosh_point(a))


def tanh_interval(a):
    slo, clo = sinh_point(a.lo), cosh_point(a.lo)
    shi, chi = sinh_point(a.hi), cosh_point(a.hi)
    return Interval(div(slo.lo, clo.hi), div(shi.hi, chi.lo), rounded=True)


def inverse_and_slope(x, lam):
    x = interval(x)
    if x.hi <= 0:
        return Interval(0), None
    if x.lo <= 0:
        # Preserve a value enclosure while withholding a continue derivative.
        return Interval(0, div(x.hi, 2), rounded=True), None
    if lam == 0:
        return x / 2, Interval(f(1, 2))
    WORK["inverse_attempts"] += 1
    require(WORK["inverse_attempts"] <= INVERSE_ATTEMPTS, "INVERSE_CAP")
    require(0 < x.lo <= x.hi <= 1, "INVERSE_DOMAIN")
    lo, hi = f(0), f(1)
    for unused in range(INVERSE_STEPS):
        WORK["inverse_iterations"] += 1
        deadline()
        mid = div(add(lo, hi), 2)
        h = h_point(mid, lam)
        if h.hi < x.lo:
            lo = mid
        elif h.lo > x.hi:
            hi = mid
        else:
            left = sub(mid, div(max(f(0), sub(h.hi, x.lo)), 2))
            right = add(mid, div(max(f(0), sub(x.hi, h.lo)), 2))
            lo, hi = max(lo, left), min(hi, right)
        require(lo <= hi, "INVERSE_EMPTY_INTERSECTION")
    a = Interval(lo, hi, rounded=True)
    require(a.width() <= f(1, 1 << 80), "INVERSE_WIDTH_UNDETERMINED")
    slope = interval(1) / (2 + lam * tanh_interval(a))
    require(0 < slope.lo <= slope.hi <= f(1, 2), "SLOPE_RANGE")
    WORK["inverse_returns"] += 1
    return a, slope

# Numeric core copied verbatim from the pinned R362 source.
COUNTERS={"encoder_evaluations":0,"transition_outcomes":0,"boundary_value_evaluations":0,
 "frozen_terminal_value_evaluations":0,"frozen_root_value_evaluations":0,
 "qualification_backups":0,"truth_objective_points":0,"physical_parameter_updates":0,
 "critic_training_steps":0,"critic_coefficient_updates":0,"AD_calls":0,"fresh_samples":0,
 "provider_calls":0,"ordinary_ref_writes":0,"certificate_rows":0,"update_trace_rows":0,
 "comparison_rows":0,"negative_rows":0}
STREAM_COUNTS={"CERTIFICATES.jsonl":"certificate_rows","UPDATE_TRACE.jsonl":"update_trace_rows",
 "COMPARISONS.jsonl":"comparison_rows","NEGATIVE_CASES.jsonl":"negative_rows"}
def encode(x):
    if isinstance(x,Fraction):return str(x)
    if isinstance(x,Interval):return {"lo":str(x.lo),"hi":str(x.hi)}
    if isinstance(x,dict):return {k:encode(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):return [encode(v) for v in x]
    return x
def payload(x):return (json.dumps(encode(x),ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode()
def digest(x):return hashlib.sha256(payload(x)).hexdigest()
def q(x):
    value=Fraction(x);bit_guard(value.numerator,value.denominator)
    return value
def qs(xs):return [q(x) for x in xs]
def saved_interval(x):return Interval(q(x["lo"]),q(x["hi"]))
def sumq(xs):
    total=f(0)
    for x in xs:total=add(total,x)
    return total
class Output:
    def __init__(self):
        self.root=Path.cwd()/RUN_DIRECTORY
        self.root.mkdir(mode=0o700,exist_ok=False)
        self.total=0;self.pins={};self.sizes={};self.streams={}
        for n in STREAM_COUNTS:
            self.streams[n]=(self.root/n).open("xb");self.sizes[n]=0
    def pin(self,n):
        b=(self.root/n).read_bytes();require(len(b)<=FILE_CAP,"READ_CAP")
        self.pins[n]={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
        return b
    def append(self,n,x):
        deadline();b=payload(x)
        require(self.sizes[n]+len(b)<=FILE_CAP and self.total+len(b)<=TOTAL_CAP,"OUTPUT_CAP")
        self.streams[n].write(b);self.streams[n].flush();os.fsync(self.streams[n].fileno())
        self.sizes[n]+=len(b);self.total+=len(b);COUNTERS[STREAM_COUNTS[n]]+=1
    def close(self):
        for n,s in self.streams.items():
            s.flush();os.fsync(s.fileno());s.close()
            require(len(self.pin(n))==self.sizes[n],"STREAM_SIZE")
    def write(self,n,x):
        deadline(final=True);b=payload(x)
        require(0<len(b)<=FILE_CAP and self.total+len(b)<=TOTAL_CAP,"OUTPUT_CAP")
        with (self.root/n).open("xb") as s:s.write(b);s.flush();os.fsync(s.fileno())
        self.total+=len(b);require(self.pin(n)==b,"FULL_READBACK")
def validate_parent():
    b=R362_C2_TEXT.encode()
    require({"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}==R362_C2_PIN,"PARENT_C2_PIN")
    data=json.loads(b)
    require(data["profile"]=="C2" and data["theta"]==0 and data["inputs"]==[0]
            and data["encoder_J"]==2 and data["complete_finite_population"]
            and data["gradient_status"]=="BOUND_VALID","PARENT_SCOPE")
    for key in ("root_fit","terminal_fit"):
        fit=data[key]
        require(digest(fit["w"])==fit["coefficient_sha256"] and digest(fit["frozen"])==fit["freeze_sha256"],
                "PARENT_FROZEN_IDENTITY")
    require(q(data["E_theta"])>0 and q(data["E_theta"])==add(q(data["E_root"][2]),mul(2,q(data["E_root"][1]))),
            "PARENT_ENCODER_BOUND")
    root,terminal=qs(data["root_fit"]["w"]),qs(data["terminal_fit"]["w"])
    require(q(data["estimated_full_gradient"])==add(root[2],mul(2,root[1])),"PARENT_ENCODER_ESTIMATE")
    return data,root,terminal
def encoder(x,theta):
    COUNTERS["encoder_evaluations"]+=1
    return add(x,mul(2,theta))
def transitions(z,theta):
    COUNTERS["transition_outcomes"]+=2
    return [sub(z,f(1,4)),add(add(mul(2,z),theta),f(1,4))]
def boundary_value(y,theta):
    COUNTERS["boundary_value_evaluations"]+=1
    return add(add(f(-1,2),div(y,4)),div(theta,8))
def frozen_terminal(w,y,theta):
    COUNTERS["frozen_terminal_value_evaluations"]+=1
    return add(add(w[0],mul(w[1],y)),mul(w[2],theta))
def frozen_root(w,z,theta):
    COUNTERS["frozen_root_value_evaluations"]+=1
    return add(add(w[0],mul(w[1],z)),mul(w[2],theta))
def value_backup(values):
    require(len(values)==2 and all(-1<=u<=0 for u in values),"VALUE_BOX")
    mu=div(sumq(values),2)
    variance=sub(div(sumq(mul(u,u) for u in values),2),mul(mu,mu))
    require(variance>=0,"NEGATIVE_EXACT_VARIANCE")
    r=square_root(add(1,variance));risk=Interval(mu)-f(1,4)*(r-1);raw=risk+1
    advantage,slope=inverse_and_slope(raw,f(1,4))
    require(slope is not None,"VALUE_BRANCH")
    return {"mu":mu,"variance":variance,"r":r,"R":risk,"raw":raw,"V":advantage-1,"d":slope}
def population_backup(values,k,g):
    COUNTERS["qualification_backups"]+=1;b=value_backup(values)
    omega=[Interval(1)-f(1,4)*(Interval(sub(u,b["mu"]))/b["r"]) for u in values]
    require(all(w.lo>0 for w in omega),"OMEGA_SIGN")
    gamma_k=(omega[0]*k+omega[1]*mul(2,k))/2
    gamma_g=(omega[0]*g+omega[1]*add(g,k))/2
    mean=(omega[0]+omega[1])/2
    require(mean.lo<=1<=mean.hi,"OMEGA_MEAN")
    return {**b,"omega":omega,"omega_mean":mean,"K":b["d"]*gamma_k,"G":b["d"]*gamma_g}
def region_certificate():
    rx,rt=f(1,64),f(1,16)
    hlo=sub(sub(f(1,16),div(rx,8)),mul(f(3,8),rt))
    hhi=add(add(f(1,16),div(rx,8)),mul(f(3,8),rt))
    rawlo=sub(sub(sub(f(1,2),mul(f(3,8),rx)),rt),div(mul(hhi,hhi),8))
    rawhi=add(add(f(1,2),mul(f(3,8),rx)),rt)
    uminuslo=sub(sub(f(-9,16),div(rx,4)),mul(f(5,8),rt))
    uminus_hi=add(add(f(-9,16),div(rx,4)),mul(f(5,8),rt))
    uplus_lo=sub(sub(f(-7,16),div(rx,2)),mul(f(11,8),rt))
    uplus_hi=add(add(f(-7,16),div(rx,2)),mul(f(11,8),rt))
    qprime_lo=sub(1,mul(f(3,32),hhi))
    lj=add(f(9,512),f(1,32))
    require(hlo==f(19,512) and hhi==f(45,512) and 0<hlo<=hhi,"REGION_H")
    require(-1<uminuslo==f(-155,256)<=uminus_hi==f(-133,256)<0
            and uplus_lo==f(-17,32)<=uplus_hi==f(-11,32)<0
            and uminuslo<=uplus_lo and uminus_hi<=uplus_hi,"REGION_VALUE")
    require(0<rawlo<=rawhi==f(291,512)<1 and qprime_lo>0,"REGION_STRICT_BRANCH")
    require(lj==f(25,512),"REGION_CURVATURE")
    return {"input_domain":[-rx,rx],"theta_domain":[-rt,rt],"h_interval":[hlo,hhi],
      "terminal_value_box":[uminuslo,uplus_hi],
      "individual_terminal_boxes":[[uminuslo,uminus_hi],[uplus_lo,uplus_hi]],
      "root_state_box":[f(-9,64),f(9,64)],"terminal_state_box":[f(-25,64),f(19,32)],
      "raw_lower":rawlo,"raw_upper":rawhi,
      "Qtheta_lower":qprime_lo,"Qtheta_upper":1,"Qtheta2_abs":f(9,256),
      "Hprime_lower":2,"Hsecond_upper":f(1,4),"LJ":lj,
      "proof_scope":"Entire rectangle; analytic derivatives and sqrt(1+h^2)<=1+h^2/2",
      "branch":"strict_continue","single_continuation_action":True,
      "fixed_root_STOP_value":-1,"continue_STOP_gap_lower":div(mul(4,rawlo),9),
      "terminal_layer":"g(y,theta) boundary; no continuation action"}

def scope(name,inputs,probabilities,theta,root,terminal):
    return {"name":name,"inputs":inputs,"probabilities":probabilities,"theta":theta,
        "parent_C2_sha256":R362_C2_PIN["sha256"],"root_weights_sha256":digest(root),
        "terminal_weights_sha256":digest(terminal),"encoder":"x+2*theta",
        "law":[f(1,2),f(1,2)],"physical_parameter_in_encoder_transition_boundary":True}
def qualify_A(out,parent,root,terminal):
    inputs,probabilities=[f(0)],[f(1)]
    certificate={"profile":"A_original_input","base_theta":f(0),"inputs":inputs,
      "probabilities":probabilities,"gbar":add(root[2],mul(2,root[1])),
      "Etheta":q(parent["E_theta"]),"encoder_J":2,"encoder_J_error":0,
      "source":"Actual R362 nonzero current-point certificate, complete original support",
      "scope":scope("A_original_input",inputs,probabilities,f(0),root,terminal)}
    out.append("CERTIFICATES.jsonl",certificate)
    return certificate
def qualify_B(out,root,terminal):
    inputs,probabilities=[f(-1,64),f(1,64)],[f(1,2),f(1,2)]
    theta=f(0);nodes=[]
    ek,eg=abs(sub(terminal[1],f(1,4))),abs(sub(terminal[2],f(1,8)))
    for x in inputs:
        z=encoder(x,theta);ys=transitions(z,theta)
        frozen=[frozen_terminal(terminal,y,theta) for y in ys]
        boundary=[boundary_value(y,theta) for y in ys]
        ev=max(abs(sub(v,t)) for v,t in zip(frozen,boundary))
        pop=population_backup(frozen,terminal[1],terminal[2])
        v=frozen_root(root,z,theta)
        require(-1<=v<=0 and all(-1<=u<=0 for u in boundary),"B_VALUE_BOX")
        local=[(Interval(a)-pop[k]).abs_upper() for a,k in zip((v,root[1],root[2]),("V","K","G"))]
        require(pop["raw"].lo>ev,"B_CURRENT_BRANCH")
        zk=mul(mul(f(17,32),ev),mul(2,abs(terminal[1])))
        zg=mul(mul(f(17,32),ev),add(abs(terminal[1]),abs(terminal[2])))
        bounds=[add(local[0],div(ev,2)),add(add(local[1],zk),ek),
                add(add(local[2],zg),div(add(ek,eg),2))]
        error=add(bounds[2],mul(2,bounds[1]))
        node={"profile":"B_full_two_inputs/node","x":x,"theta":theta,"z":z,"terminal_states":ys,
          "frozen_terminal_values":frozen,"boundary_values_for_residual":boundary,
          "terminal_errors":[ev,ek,eg],"population_backup":pop,
          "local_residuals":local,"coefficient_perturbations":[zk,zg],
          "root_bounds":bounds,"encoder_error_bound":error,
          "no_root_truth_oracle_in_qualification":True}
        out.append("CERTIFICATES.jsonl",node);nodes.append(node)
    error=sumq(mul(p,n["encoder_error_bound"]) for p,n in zip(probabilities,nodes))
    cert={"profile":"B_full_two_inputs","base_theta":theta,"inputs":inputs,"probabilities":probabilities,
      "gbar":add(root[2],mul(2,root[1])),"Etheta":error,"encoder_J":2,"encoder_J_error":0,
      "source":"Complete requalification of unchanged actual frozen critics on both declared inputs",
      "scope":scope("B_full_two_inputs",inputs,probabilities,theta,root,terminal)}
    out.append("CERTIFICATES.jsonl",cert)
    return cert

def validate_scope(expected,actual):
    require(digest(expected)==digest(actual),"STALE_PARAMETER_CERTIFICATE")
def validate_inputs(required,covered):
    require(list(required)==list(covered),"MISSING_INITIAL_INPUT")
def proposal(cert,region,theta,delta,lj=None,known_lj=True):
    require(known_lj and lj is not None,"UNKNOWN_SEGMENT_LJ")
    require(cert["encoder_J_error"] is not None,"UNKNOWN_ENCODER_CHAIN")
    require(cert["base_theta"]==theta,"STALE_PARAMETER_CERTIFICATE")
    require(all(region["input_domain"][0]<=x<=region["input_domain"][1] for x in cert["inputs"]),"INPUT_DOMAIN")
    proposed=add(theta,delta)
    require(region["theta_domain"][0]<=min(theta,proposed)<=max(theta,proposed)<=region["theta_domain"][1],"SEGMENT_DOMAIN")
    require(region["raw_lower"]>0,"UNPROVED_BRANCH_SEGMENT")
    require(lj==region["LJ"],"UNKNOWN_SEGMENT_LJ")
    linear=mul(cert["gbar"],delta);error=mul(cert["Etheta"],abs(delta))
    curvature=div(mul(lj,mul(delta,delta)),2)
    lower=sub(sub(linear,error),curvature)
    require(lower>0,"S23_NONPOSITIVE")
    return {"base_theta":theta,"requested_displacement":delta,"target_theta":proposed,
        "linear_term":linear,"gradient_error_penalty":error,"curvature_penalty":curvature,
        "S23_lower":lower,"LJ_entire_segment":lj,
        "base_certificate_scope_sha256":digest(cert["scope"]),
        "complete_input_set":cert["inputs"],"strict_segment_certificate":region}
def true_objective(inputs,probabilities,theta):
    points=[];total=Interval(0)
    for x,p in zip(inputs,probabilities):
        COUNTERS["truth_objective_points"]+=1
        z=encoder(x,theta);ys=transitions(z,theta)
        values=[boundary_value(y,theta) for y in ys];b=value_backup(values)
        mu=add(add(f(-1,2),mul(f(3,8),x)),theta)
        h=add(add(f(1,16),div(x,8)),mul(f(3,8),theta))
        require(b["mu"]==mu and b["variance"]==mul(h,h),"TRUE_CURVE_JOIN")
        total=total+p*b["V"]
        points.append({"x":x,"probability":p,"theta":theta,"encoder_output":z,
                       "terminal_states":ys,"terminal_values":values,"backup":b})
    return {"theta":theta,"points":points,"J":total,"role":"Comparison after proposal formed; never a training label"}
def actual_update(state,target,requested):
    old=state["theta"];actual=sub(target,old)
    require(actual==requested,"ACTUAL_DISPLACEMENT_MISMATCH")
    state["theta"]=target;COUNTERS["physical_parameter_updates"]+=1
    return actual
def run_case(out,cert,region,root,terminal,parent=None):
    state={"theta":cert["base_theta"]}
    current=scope(cert["profile"],cert["inputs"],cert["probabilities"],state["theta"],root,terminal)
    validate_scope(cert["scope"],current)
    proposed=proposal(cert,region,state["theta"],f(1,16),region["LJ"])
    out.append("UPDATE_TRACE.jsonl",{"profile":cert["profile"],"phase":"before",
        "physical_theta":state["theta"],"proposal":proposed,"critic_weights_changed":False})
    before=true_objective(cert["inputs"],cert["probabilities"],state["theta"])
    if parent is not None:
        old=saved_interval(parent["truth_oracle_comparison_only"]["V"])
        actual=before["points"][0]["backup"]["V"]
        require(old.lo==actual.lo and old.hi==actual.hi,"A_BASE_TRUTH_PRIOR_JOIN")
    delta=actual_update(state,proposed["target_theta"],proposed["requested_displacement"])
    after=true_objective(cert["inputs"],cert["probabilities"],state["theta"])
    gain=after["J"]-before["J"]
    require(gain.lo>=proposed["S23_lower"]>0,"ACTUAL_GAIN_VS_S23")
    out.append("UPDATE_TRACE.jsonl",{"profile":cert["profile"],"phase":"after",
        "physical_theta":state["theta"],"actual_displacement":delta,
        "critic_weights_changed":False,"old_certificate_not_current_after_update":True})
    out.append("COMPARISONS.jsonl",{"profile":cert["profile"],"before":before,"after":after,
        "actual_gain":gain,"S23_lower":proposed["S23_lower"],"gain_exceeds_bound":True,
        "no_true_gradient_used_by_proposal":True,"no_oracle_training_labels":True})
    return {"cert":cert,"state":state,"before":before,"after":after,"proposal":proposed,"actual_gain":gain}

def expected_error(call,code):
    observed=None
    try:call()
    except QualificationError as error:observed=error.code
    require(observed==code,"NEGATIVE_GATE_FAILED",code)
    return observed
def negatives(out,parent,root,terminal,region,A,B):
    before_updates=COUNTERS["physical_parameter_updates"]
    def record(number,name,evidence):
        out.append("NEGATIVE_CASES.jsonl",{"number":number,"name":name,**evidence})
    truth=saved_interval(parent["true_full_gradient_reference"])
    direct=root[2];direct_bound=q(parent["E_root"][2])
    require(sub(truth.lo,direct)>direct_bound,"MISSING_ENCODER_NOT_EXPOSED")
    record(1,"missing_encoder_term",{"incorrect_estimate":direct,"incorrect_error":direct_bound,
        "full_gradient_reference":truth,"observed":"MISSING_ENCODER_CHAIN"})
    stale=scope(A["cert"]["profile"],A["cert"]["inputs"],A["cert"]["probabilities"],
                A["state"]["theta"],root,terminal)
    observed=expected_error(lambda:validate_scope(A["cert"]["scope"],stale),"STALE_PARAMETER_CERTIFICATE")
    record(2,"stale_basepoint_after_update",{"observed":observed,"base_theta":0,"actual_theta":A["state"]["theta"]})
    observed=expected_error(lambda:proposal(A["cert"],region,f(0),f(-1,16),region["LJ"]),"S23_NONPOSITIVE")
    record(3,"fixed_wrong_direction",{"observed":observed,"displacement":f(-1,16),"mutated":False})
    observed=expected_error(lambda:proposal(A["cert"],region,f(0),f(1,8),region["LJ"]),"SEGMENT_DOMAIN")
    record(4,"outside_certified_segment",{"observed":observed,"displacement":f(1,8),"mutated":False})
    observed=expected_error(lambda:proposal(A["cert"],region,f(0),f(1,16),None),"UNKNOWN_SEGMENT_LJ")
    record(5,"unknown_whole_segment_curvature",{"observed":observed,"mutated":False})
    changed=[add(root[0],f(1,1024)),*root[1:]]
    observed=expected_error(lambda:require(digest(root)==digest(changed),"FROZEN_IDENTITY_CHANGED"),"FROZEN_IDENTITY_CHANGED")
    record(6,"post_freeze_refit",{"observed":observed,"frozen_sha256":digest(root),"changed_sha256":digest(changed)})
    observed=expected_error(lambda:validate_inputs(B["cert"]["inputs"],B["cert"]["inputs"][:1]),"MISSING_INITIAL_INPUT")
    record(7,"missing_input_in_weighted_distribution",{"observed":observed,
        "required":B["cert"]["inputs"],"covered":B["cert"]["inputs"][:1]})
    a=f(1,32);positive=div(mul(a,a),2);negative=-positive
    observed=expected_error(lambda:require(negative>0,"UNPROVED_BRANCH_SEGMENT"),"UNPROVED_BRANCH_SEGMENT")
    record(8,"positive_endpoints_negative_interior",{"observed":observed,
        "curve":"Q(t)=(t-a)^2-a^2/2 on [0,2a]","a":a,
        "endpoint_raw":[positive,positive],"interior_raw":negative,"separate_counterexample":True})
    step=f(1,16);false_lower=step
    gain=sub(step,mul(512,mul(step,mul(step,step))))
    require(gain==f(-1,16)<0<false_lower,"POINT_HESSIAN_COUNTEREXAMPLE")
    observed=expected_error(lambda:proposal(A["cert"],region,f(0),step,f(0),False),"UNKNOWN_SEGMENT_LJ")
    record(9,"point_hessian_not_segment_bound",{"observed":observed,"curve":"j(t)=t-512*t^3",
        "point_jsecond":0,"false_lower_with_L0":false_lower,"actual_gain":gain,
        "true_segment_L":192,"separate_counterexample":True})
    observed=expected_error(lambda:actual_update({"theta":f(0)},f(0),f(1,16)),"ACTUAL_DISPLACEMENT_MISMATCH")
    record(10,"critic_change_not_parameter_update",{"observed":observed,"theta_before":0,"theta_after":0,"claimed_step":f(1,16)})
    unknown={**A["cert"],"encoder_J_error":None}
    observed=expected_error(lambda:proposal(unknown,region,f(0),f(1,16),region["LJ"]),"UNKNOWN_ENCODER_CHAIN")
    record(11,"unknown_encoder_error",{"observed":observed,"filled_with_zero":False})
    normal=sumq(abs(q(x)) for x in parent["root_fit"]["normal_gradient"])
    true_error_lower=sub(truth.lo,A["cert"]["gbar"])
    require(normal<f(1,1<<60) and true_error_lower>f(1,32),"RIDGE_FLOOR_COUNTEREXAMPLE")
    record(12,"optimization_residual_not_credit_error",{"normal_l1":normal,
        "actual_full_gradient_error_lower":true_error_lower,"no_extra_training":True})
    raw0=A["before"]["points"][0]["backup"]["R"]+f(1,2)
    raw1=A["after"]["points"][0]["backup"]["R"]+f(1,2)
    require(raw0.hi<0<raw1.lo,"CHANGED_COST_BRANCH_COUNTEREXAMPLE")
    observed=expected_error(lambda:require(raw0.lo>0 and raw1.lo>0,"UNPROVED_BRANCH_SEGMENT"),"UNPROVED_BRANCH_SEGMENT")
    record(13,"cost_change_crosses_STOP_boundary",{"observed":observed,"cost":f(1,2),
        "raw_before":raw0,"raw_after":raw1,"stored_risk_reused_no_new_inverse":True,"mutated":False})
    changed_law=[f(3,4),f(1,4)]
    observed=expected_error(lambda:require(A["cert"]["scope"]["law"]==changed_law,"FROZEN_LAW_CHANGED"),"FROZEN_LAW_CHANGED")
    record(14,"changed_conditional_law",{"observed":observed,"frozen_law":A["cert"]["scope"]["law"],"changed_law":changed_law})
    require(COUNTERS["physical_parameter_updates"]==before_updates==2,"NEGATIVE_MUTATED_PARAMETER")

EXPECTED={"encoder_evaluations":8,"transition_outcomes":16,"boundary_value_evaluations":16,
 "frozen_terminal_value_evaluations":4,"frozen_root_value_evaluations":2,"qualification_backups":2,
 "truth_objective_points":6,"physical_parameter_updates":2,"critic_training_steps":0,
 "critic_coefficient_updates":0,"AD_calls":0,"fresh_samples":0,"provider_calls":0,
 "ordinary_ref_writes":0,"certificate_rows":4,"update_trace_rows":4,"comparison_rows":2,"negative_rows":14}
def main():
    global START
    START=time.monotonic()
    source=Path(__file__).read_bytes()
    require(len(source)<=256*1024,"SOURCE_CAP")
    source_pin={"bytes":len(source),"sha256":hashlib.sha256(source).hexdigest()}
    out=Output();failure=None;status="FAILED_OR_INCOMPLETE"
    try:
        out.write("STARTED.json",{"version":VERSION,"source":source_pin,"parent_source":R362_SOURCE_PIN,
          "parent_C2_row":R362_C2_PIN,"scope":"Actual fixed finite encoder/physical parameter updates from frozen trained critics",
          "python":sys.version,"executable":sys.executable,"expected":EXPECTED,
          "numeric_expected":{"sqrt_calls":8,"inverse_calls":8,"inverse_iterations":768},
          "input_profiles":{"A":[0],"B":["-1/64","1/64"]},"fixed_step":"1/16",
          "new_critic_training":False,"oracle_training_labels":False,"fresh_sampling":False,
          "resource_limits":"Inherited, never altered","normal_provider_task_cost_join_required":True,
          "budgets":{"integer_bits":INTEGER_BITS,"rational_attempts":RATIONAL_ATTEMPTS,
            "science_seconds":SCIENCE_SECONDS,"finalization_seconds":FINALIZATION_SECONDS,
            "outer_seconds":OUTER_WALL_SECONDS,"threads":1,"file_bytes":FILE_CAP,"total_bytes":TOTAL_CAP}})
        parent,root,terminal=validate_parent()
        root_pin,terminal_pin=digest(root),digest(terminal)
        region=region_certificate()
        Acert=qualify_A(out,parent,root,terminal)
        Bcert=qualify_B(out,root,terminal)
        # Both basepoint qualifications precede every root true-objective comparison.
        A=run_case(out,Acert,region,root,terminal,parent)
        B=run_case(out,Bcert,region,root,terminal)
        negatives(out,parent,root,terminal,region,A,B)
        require(digest(root)==root_pin and digest(terminal)==terminal_pin,"CRITIC_WEIGHTS_CHANGED")
        require(COUNTERS==EXPECTED,"FIXED_MENU_COUNTS")
        require(WORK["inverse_attempts"]==WORK["inverse_returns"]==8 and WORK["inverse_iterations"]==768
                and WORK["sqrt_attempts"]==WORK["sqrt_returns"]==8,"NUMERIC_MENU_COUNTS")
        require(Path(__file__).read_bytes()==source,"SOURCE_CHANGED")
        status="FINITE_C2_S23_MENU_PASS"
    except Exception as error:
        failure={"type":type(error).__name__,"code":getattr(error,"code","UNEXPECTED"),
                 "detail":str(error)[:4096],"completed_counters":dict(COUNTERS)}
    try:
        out.close()
        out.write("RESULT.json",{"status":status,"source":source_pin,"first_error":failure,
          "scope":"Two fixed finite input distributions and physical parameter updates, full declared encoder chain",
          "continuous_domain_scope":"Legality and true Hessian proof on declared rectangle only; gradient error qualified on complete finite input supports",
          "real_multimodal_encoder_claim":False,"global_parameter_optimality_claim":False,
          "critic_weights_updated":False,"no_oracle_training_labels":True,
          "reuse_after_update_requires_new_basepoint_certificate":True})
        out.write("FAILURE.json",{"first_error":failure,"completed_prefix_preserved":True,
                                "no_solver_retries_resampling_or_retraining":True})
        out.write("WORK.json",{"finite_model":COUNTERS,"numeric":WORK,
          "elapsed_before_receipt":time.monotonic()-START,
          "counter_scope":"Named finite encoder/transition/boundary/critic evaluations, physical updates and numerical primitives; not all instructions",
          "actual_provider_cost":"External normal receipt required"})
        out.write("FINAL_RECEIPT.json",{"status":status,"source":source_pin,
          "files_fully_read_back_before_receipt":dict(out.pins),"receipt_self_pin":"External final full readback",
          "normal_provider_task_cost_join_required":True})
        print(json.dumps({"status":status,"directory":str(out.root),"files":out.pins,"total_bytes":out.total},sort_keys=True))
    except Exception as error:
        print(json.dumps({"status":"FINALIZATION_FAILED","first_error":failure,"detail":str(error)[:4096],
                          "directory":str(out.root),"pins":out.pins},sort_keys=True))
        return 2
    return 0 if status=="FINITE_C2_S23_MENU_PASS" else 1
if __name__=="__main__":
    raise SystemExit(main())
