// Arithmetic illustration only: not native Rust or a checkpoint execution.
const buf=new ArrayBuffer(8), view=new DataView(buf);
function bits(x){view.setFloat64(0,x,false);return view.getBigUint64(0,false);}
function from(b){view.setBigUint64(0,b,false);return view.getFloat64(0,false);}
function up(x){if(x===0)return Number.MIN_VALUE;return from(bits(x)+(x>0?1n:-1n));}
function down(x){return -up(-x);}
function point(x){return {lo:x,hi:x};}
function add(a,b){return {lo:a.lo===0?b.lo:b.lo===0?a.lo:a.lo===-b.lo?0:down(a.lo+b.lo),hi:a.hi===0?b.hi:b.hi===0?a.hi:a.hi===-b.hi?0:up(a.hi+b.hi)};}
function neg(a){return {lo:-a.hi,hi:-a.lo};}
function sub(a,b){return add(a,neg(b));}
function scale(a,m){if(m===0)return point(0);if(m===1)return {...a};return {lo:a.lo===0?0:down(m*a.lo),hi:a.hi===0?0:up(m*a.hi)};}
function mul(a,b){if(b.lo===b.hi&&b.lo>=0)return scale(a,b.lo);if(a.lo===a.hi&&a.lo>=0)return scale(b,a.lo);const ps=[a.lo*b.lo,a.lo*b.hi,a.hi*b.lo,a.hi*b.hi];return {lo:down(Math.min(...ps)),hi:up(Math.max(...ps))};}
function nnmul(a,b){if(!(a.lo>=0&&b.lo>=0&&a.hi>=a.lo&&b.hi>=b.lo))throw Error("not certified nonnegative");const rawLo=a.lo*b.lo,rawHi=a.hi*b.hi;return {lo:rawLo===0?0:down(rawLo),hi:(rawHi===0&&(a.hi===0||b.hi===0))?0:up(rawHi)};}
function show(a){return {...a,lo_bits:bits(a.lo).toString(16).padStart(16,"0"),hi_bits:bits(a.hi).toString(16).padStart(16,"0")};}
const band={lo:up(.5),hi:up(up(.5))}, prob={lo:.5,hi:up(.5)}, zeroProb={lo:0,hi:2**-10};
const old=scale(sub(scale(band,2),point(1)),2), stable=scale(sub(band,point(.5)),4);
const report={
schema:"hepta.terminal-permutation.source-arithmetic-counterexample.v1",
scope:"JavaScript binary64 evaluation of the read Rust Band expressions; not native Rust execution or a realizable complete checkpoint witness",
source_commit:"08c930228e141cbe92ed07a985ce25b303ced11d",
source_path:"src/mcp/weight_semantic/policy_interval.rs",
posterior:show(band),branch:show(prob),old_terminal_difference:show(old),old_parent_weighted_delta:show(mul(old,prob)),
algebraically_stable_terminal_difference:show(stable),stable_parent_weighted_delta:show(mul(stable,prob)),
zero_lower_branch:show(zeroProb),stable_generic_product_with_zero_lower_branch:show(mul(stable,zeroProb)),
proved_nonnegative_product_with_zero_lower_branch:show(nnmul(stable,zeroProb)),
model_forwards:0,native_handler_calls:0,complete_checkpoint_constructed:false
};
if(typeof console!=="undefined") console.log(JSON.stringify(report,null,2));
