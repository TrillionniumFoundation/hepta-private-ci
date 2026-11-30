import {Q,rne32,word32,dot32,ballHalfspaceObstruction,finalRowObstruction,minimumSingleHalfspace,factorCounterexample} from "./exact_margin.mjs";
export function runControls(){
  let passed=0;
  const equal=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw new Error("unequal objects: "+JSON.stringify([a,b]));};
  const reject=fn=>{let threw=false;try{fn();}catch{threw=true;}if(!threw)throw new Error("expected rejection");};
  // Exact rounding boundaries independently specified by IEEE bit patterns.
  equal([word32(rne32(new Q((1n<<24n)+1n,1n<<24n))),
    word32(rne32(new Q((1n<<24n)+3n,1n<<24n))),
    word32(rne32(new Q(1n,1n<<150n))),
    word32(rne32(new Q(3n,1n<<150n))),
    word32(rne32(new Q(-1n,1n<<150n)))],
    [0x3f800000,0x3f800002,0,2,0x80000000]);
  reject(()=>rne32(new Q(1n<<128n)));passed++;
  // A dyadic witness proves exact effective equality with a finite output gap.
  const witness=factorCounterexample();
  for(const row of witness.cases)equal(
    {effective:row.effectiveWords,canonical:row.canonicalEffectiveWords,
      split:row.splitWord,canonicalSplit:row.canonicalSplitWord,merged:row.mergedWord},
    {effective:[0,0x3f800000],canonical:[0,0x3f800000],
      split:0,canonicalSplit:0x3f800000,merged:0x3f800000});
  equal(witness.cases.length,4);passed++;
  // The boundary is feasible; only strict separation is an exclusion.
  equal([ballHalfspaceObstruction([[1,0]],[1],[1],1).status,
    ballHalfspaceObstruction([[1,0]],[new Q(3n,2n)],[1],1).status],
    ["NO_EXCLUSION","EXACT_REAL_BALL_EXCLUSION"]);passed++;
  // Two individually reachable inequalities can be jointly inconsistent.
  equal(ballHalfspaceObstruction([[1,0],[-1,0]],[1,1],[1,1],100).status,
    "EXACT_REAL_BALL_EXCLUSION");
  reject(()=>ballHalfspaceObstruction([[1,0]],[1],[-1],1));passed++;
  // A final-row obstruction excludes a reversal at small radius, not all edits.
  const blocked=finalRowObstruction([1,0],[0,0],[1,0],.25);
  const boundary=finalRowObstruction([1,0],[0,0],[1,0],1);
  equal([blocked.status,boundary.status,blocked.oldMargin.toJSON()],
    ["EXACT_REAL_BALL_EXCLUSION","NO_EXCLUSION",{numerator:"-1",denominator:"1"}]);passed++;
  // Exact projection has the claimed minimum norm and satisfies its constraint.
  equal(minimumSingleHalfspace([3,4],5),
    {status:"EXACT_REAL_MINIMUM",delta:[new Q(3n,5n),new Q(4n,5n)],normSquared:new Q(1n)});
  equal(minimumSingleHalfspace([0,0],1),{status:"EMPTY_HALFSPACE",delta:null,normSquared:null});
  equal(minimumSingleHalfspace([3,4],-1),
    {status:"ZERO_MINIMUM",delta:[new Q(0n),new Q(0n)],normSquared:new Q(0n)});passed++;
  return {schema:"hepta.laya-exact-margin-manufactured-controls.v1",passed,expected:6,
    witness,originalInputs:0,originalForwards:0,GPUCalls:0,neuralGradients:0,
    sourceScope:"executed exact same ES module definitions; no filesystem or external libraries"};
}
