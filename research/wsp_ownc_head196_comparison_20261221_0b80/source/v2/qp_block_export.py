"""Export the existing four-block stored QP without changing its arithmetic."""
from event_io import need,pin
HEADS=('Q1','Q2','Q3','belief_logit')

def export(out,A_raw,g_raw,G_raw,constant_raw,rho_squared):
 need(len(A_raw)==len(G_raw)==4*49*49*8 and len(g_raw)==4*49*8 and len(constant_raw)==8,'stored QP byte shapes')
 artifacts={};head_records=[]
 full={label:bytearray(196*196*8) for label in ('A','GRAM')}
 for j,name in enumerate(HEADS):
  A=A_raw[j*49*49*8:(j+1)*49*49*8];g=g_raw[j*49*8:(j+1)*49*8];G=G_raw[j*49*49*8:(j+1)*49*49*8]
  row=dict(head=j,name=name,theta49_slice=[49*j,49*(j+1)],A=out.save('QP_BLOCKS/head'+str(j)+'_A.f64le',A),
   g=out.save('QP_BLOCKS/head'+str(j)+'_g.f64le',g),GRAM=out.save('QP_BLOCKS/head'+str(j)+'_GRAM.f64le',G))
  head_records.append(row)
  for label,block in (('A',A),('GRAM',G)):
   for r in range(49):
    begin=((49*j+r)*196+49*j)*8;full[label][begin:begin+49*8]=block[r*49*8:(r+1)*49*8]
 zero_block=b'\x00'*(49*49*8)
 for label,raw in full.items():
  source=A_raw if label=='A' else G_raw
  for j in range(4):
   for k in range(4):
    block=b''.join(raw[((49*j+r)*196+49*k)*8:((49*j+r)*196+49*(k+1))*8] for r in range(49))
    expected=source[j*49*49*8:(j+1)*49*49*8] if j==k else zero_block
    need(block==expected,'actual diagonal block and exact +0 off-block byte identity')
  artifacts[label]=out.save('QP_BLOCKS/'+label+'_BLOCK_DIAGONAL196.f64le',bytes(raw))
 artifacts['g']=out.save('QP_BLOCKS/g_HEAD_MAJOR196.f64le',g_raw)
 artifacts['constant']=out.save('QP_BLOCKS/BASELINE_CONSTANT.f64le',constant_raw)
 return out.json('QP_BLOCKS/BLOCK_LAYOUT.json',dict(schema='hepta.own-c-head196.stored-block-QP.v1',
  A_block_shape=[4,49,49],GRAM_block_shape=[4,49,49],g_block_shape=[4,49],full_matrix_shape=[196,196],
  dtype='F64 little-endian C row-major',heads=head_records,full_artifacts=artifacts,
  source_A=pin(A_raw),source_g=pin(g_raw),source_GRAM=pin(G_raw),
  verified_off_diagonal_zero_blocks_per_matrix=12,theta_order='head major; 48 W2 entries then its bias',
  objective='constant + 0.5*delta.T*A*delta - g.T*delta; A is the already stored regularized matrix',
  rho_squared_exact=rho_squared,one_shared_ball_and_mu=True,four_independent_balls=False,
  scope='pure byte export of same stored objective; no fit ordering or target changes'))
