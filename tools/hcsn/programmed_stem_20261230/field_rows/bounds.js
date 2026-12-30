'use strict';
// Bounds from the published V1 aggregates only. This does not time or reconstruct the graph.
function check(b){if(!b)throw new Error('inconsistent aggregates')}
function estimate(parent,v){
  const R=v.rows-parent.rows,E=v.arcs-parent.arcs,C=v.affected_rows;
  const J=(v.bytes[1]-parent.bytes[1])/8,B=(v.bytes[2]-parent.bytes[2])/2;
  const d=v.removed,a=v.added,N=parent.bytes[0]/8-1;
  check(v.bytes[0]===parent.bytes[0]&&J*8+B*2===v.appended_row_and_arc_bytes);
  check(E===a-d+v.reverse-parent.reverse);
  let lo=Infinity,hi=-1,states=0,minShared=Infinity;
  // Relax node identity and the pairing of transpose endpoints.
  for(let x=0;x<=C;x++){
    const y=x+R,z=C-x-y,q=J-y-z;
    if(Math.min(y,z,q)<0)continue;
    for(let D=d;D<=2*d;D++){
      const A=D+E;
      if(A<a||A>2*a||x>D||y>A||D+A<C)continue;
      if(D>N*(x+z)||A>N*(y+z))continue;
      // K retained endpoints on changed rows, only surviving rows may contain them.
      const bottom=Math.max(0,x+z-D,y+z-A,B-q*N-A);
      const top=Math.min(z*N,N*(x+z)-D,N*(y+z)-A,B-q-A);
      if(top<bottom)continue;
      states++;minShared=Math.min(minShared,q);
      lo=Math.min(lo,D+bottom);hi=Math.max(hi,D+top);
    }
  }
  check(states&&lo>=0&&hi<=parent.arcs);
  const p=Math.ceil((N+1)/128),s=v.affected_vertices;
  return {changed_rows:C,changed_sources:s,directory_pages:[Math.ceil(s/128),Math.min(s,p)],
      checked_rows_per_parent_nonempty_row:C/parent.rows,reissued_headers:J,reissued_targets:B,
      min_referenced_unchanged_rows:minShared,feasible_count_pairs:states,
      checked_old_targets:[lo,hi],checked_old_fraction_hi:hi/parent.arcs,
      checked_new_targets:[lo+E,hi+E],new_contiguous_payload:[0,1].map(i=>
          parent.bytes.reduce((x,y)=>x+y)+8*J+2*([lo,hi][i]+E))};
}
function aggregate(v){
  const out={};
  for(const name of ['swapped','renamed','deleted'])out[name]=estimate(v.parent,v[name]);
  return out;
}
if(typeof module!=='undefined'&&typeof require!=='undefined'&&require.main===module){
  const v=require('../field_matrix/OUTPUT.json').versions;
  console.log(JSON.stringify(aggregate(v)));
}
