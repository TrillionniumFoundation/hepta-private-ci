"""SOURCE_ONLY: one fixed-prime sufficient test, no real-rank negative claim.

NumPy is supplied by the qualified caller. This module never imports it and
contains no model, target dot product, Gram, candidate, or native operation.
"""
import time

P=65521
M=768
N=504
G=280
CAPS={
    'prime_trial_divisions':254,
    'primary_f32_words':387072,
    'primary_power_table_products':253,
    'pivot_scan_cells':260316,
    'inverse_calls':504,
    'inverse_modular_products':15624,
    'inverse_checks':504,
    'multiplier_terms':259812,
    'elimination_product_terms':76271160,
    'elimination_subtract_mod_terms':76271160,
    'independent_f32_words':254016,
    'verification_matmul_dot_terms':128024064,
    'verification_reduce_entries':254016,
    'determinant_modular_products':504,
}


class Unresolved(Exception): pass


class Budget:
    def __init__(self):
        self.started=time.process_time_ns()
        self.attempted={k:0 for k in CAPS}
        self.completed={k:0 for k in CAPS}
        self.operation_intents={}
        self.operation_returns={}

    def check_time(self):
        if time.process_time_ns()-self.started>40000000000:
            raise Unresolved('cooperative_cpu_40s')

    def call(self, name, terms, function):
        self.check_time()
        if self.attempted[name]+terms>CAPS[name]:
            raise Unresolved('logical_operation_cap:'+name)
        self.attempted[name]+=terms
        self.operation_intents[name]=self.operation_intents.get(name,0)+1
        value=function()
        self.operation_returns[name]=self.operation_returns.get(name,0)+1
        self.completed[name]+=terms
        return value


def fixed_prime_check(budget):
    # 256^2 > 65521. Trying every integer 2..255 is a complete fixed primality
    # proof; there is one preselected modulus, never a data-dependent search.
    remainders=[]
    for d in range(2,256):
        r=budget.call('prime_trial_divisions',1,lambda d=d:P%d)
        if r==0: raise ArithmeticError('frozen modulus is not prime')
        remainders.append(r)
    return remainders


def inverse_prime(a,budget):
    if not 0<a<P: raise ValueError('nonzero residue pivot')
    budget.call('inverse_calls',1,lambda:None)
    r=1
    # 65519 has 16 bits, 15 set: exactly 31 modular products per inverse.
    for bit in range(15,-1,-1):
        r=budget.call('inverse_modular_products',1,lambda r=r:(r*r)%P)
        if ((P-2)>>bit)&1:
            r=budget.call('inverse_modular_products',1,lambda r=r:(r*a)%P)
    check=budget.call('inverse_checks',1,lambda:(a*r)%P)
    if check!=1: raise ArithmeticError('pivot inverse does not verify')
    return r


def primary_matrix(np,packed,budget):
    if len(packed)!=72*7*M*4: raise ValueError('fixed72 original extent')
    def decode():
        original=np.frombuffer(packed,dtype='<u4').reshape(72*7,M)
        words=np.concatenate((original[224:,:],original[:224,:]),axis=0).T.astype(np.int64)
        exponents=(words>>23)&255
        if bool(np.any(exponents==255)): raise ValueError('nonfinite original F32')
        fractions=words&0x7fffff
        significands=np.where(exponents==0,fractions,fractions+0x800000)
        shifts=np.where(exponents==0,0,exponents-1)
        powers=[1]
        for _ in range(253):
            powers.append(budget.call('primary_power_table_products',1,lambda a=powers[-1]:(2*a)%P))
        table=np.asarray(powers,dtype=np.int64)
        residues=((significands%P)*table[shifts])%P
        residues=np.where((words>>31)!=0,(-residues)%P,residues)
        return np.ascontiguousarray(residues,dtype=np.int64)
    result=budget.call('primary_f32_words',M*N,decode)
    if result.shape!=(M,N) or result.dtype!=np.dtype('int64'):
        raise ValueError('primary integer matrix shape/dtype')
    return result


def location(column):
    if not 0<=column<N: raise ValueError('fixed column')
    return (32+column//7,column%7) if column<G else ((column-G)//7,(column-G)%7)


def independent_selected(np,packed,selected_rows,budget):
    """Independent scalar decoder from original words, no primary residues.

    This uses integer divmod and the full exact I149 shift, whereas the primary
    decoder uses vector bit fields and a power-of-two residue lookup table.
    """
    if len(selected_rows)!=N or len(set(selected_rows))!=N or any(not 0<=x<M for x in selected_rows):
        raise ValueError('504 distinct original feature rows')
    result=np.empty((N,N),dtype=np.int64)
    for r,feature in enumerate(selected_rows):
        budget.check_time()
        for c in range(N):
            ordinal,marker=location(c)
            at=((ordinal*7+marker)*M+feature)*4
            def decode(at=at):
                word=int.from_bytes(packed[at:at+4],'little')
                sign=-1 if word>=2147483648 else 1
                exponent,fraction=divmod(word%2147483648,8388608)
                if exponent==255: raise ValueError('independent nonfinite word')
                integer=fraction if exponent==0 else (8388608+fraction)<<(exponent-1)
                return (sign*integer)%P
            result[r,c]=budget.call('independent_f32_words',1,decode)
    return result


def residue_bytes(np,array):
    if array.dtype!=np.dtype('int64') or bool(np.any(array<0)) or bool(np.any(array>=P)):
        raise ValueError('lossless residue serialization domain')
    return array.astype('<u2').tobytes(order='C')


def certify(np,packed,sink,budget,state,progress):
    prime=fixed_prime_check(budget)
    sink.object('PRIME_REMAINDERS.u16le',np.asarray(prime,dtype='<u2').tobytes())
    x=primary_matrix(np,packed,budget)
    sink.object('INPUT_MODP.u16le',residue_bytes(np,x))
    u=x.copy()
    lower=np.zeros((M,N),dtype=np.int64)
    perm=np.arange(M,dtype=np.int64)
    state.update({'u':u,'lower':lower,'perm':perm})
    pivots=[]
    for j in range(N):
        progress.update({'active_column':j,'completed_pivots':j,'phase':'pivot_search'})
        nonzero=budget.call('pivot_scan_cells',M-j,lambda j=j:np.flatnonzero(u[j:,j]))
        if len(nonzero)==0:
            return {'decision':'UNRESOLVED_MODULAR_RANK',
                    'full_column_rank_mod_p':False,'real_full_column_rank_certified':False,
                    'completed_prefix_modular_rank':j,'full_modular_rank':None,
                    'real_rank_claimed':None,'first_dependent_prefix_column':j,
                    'reason':'Failure of this single-prime sufficient test is not real-rank deficiency.'}
        at=j+int(nonzero[0])
        original_row=int(perm[at])
        if at!=j:
            u[[j,at],:]=u[[at,j],:]
            lower[[j,at],:j]=lower[[at,j],:j]
            perm[j],perm[at]=int(perm[at]),int(perm[j])
        pivot=int(u[j,j])
        inv=inverse_prime(pivot,budget)
        sink.pivot(j,at,original_row,pivot,inv,1)
        lower[j,j]=1
        rows,cols=M-j-1,N-j
        factors=budget.call('multiplier_terms',rows,lambda j=j,inv=inv:(u[j+1:,j]*inv)%P)
        lower[j+1:,j]=factors
        product=budget.call('elimination_product_terms',rows*cols,
                            lambda j=j,factors=factors:factors[:,None]*u[j,j:][None,:])
        updated=budget.call('elimination_subtract_mod_terms',rows*cols,
                            lambda j=j,product=product:(u[j+1:,j:]-product)%P)
        u[j+1:,j:]=updated
        if bool(np.any(u[j+1:,j]!=0)):
            raise ArithmeticError('eliminated pivot column is not zero')
        pivots.append((pivot,inv))
        sink.pivot(j,at,original_row,pivot,inv,2)
        progress.update({'completed_pivots':j+1,'phase':'pivot_committed'})
    selected=[int(v) for v in perm[:N]]
    progress['phase']='independent_original_word_P_L_U_verification'
    direct=independent_selected(np,packed,selected,budget)
    sink.object('SELECTED_SOURCE_MODP.u16le',residue_bytes(np,direct))
    l=lower[:N,:]
    top=u[:N,:]
    for matrix in (l,top):
        if matrix.shape!=(N,N) or matrix.dtype!=np.dtype('int64') or bool(np.any(matrix<0)) or bool(np.any(matrix>=P)):
            raise ArithmeticError('PLU integer range precondition before dot products')
    if bool(np.any(np.diag(l)!=1)) or bool(np.any(np.triu(l,1)!=0)) or bool(np.any(np.tril(top,-1)!=0)):
        raise ArithmeticError('unit lower / upper triangular structure')
    if any(int(top[j,j])!=pivots[j][0] for j in range(N)):
        raise ArithmeticError('saved pivot diagonal identity')
    # Each exact int64 accumulator has at most 504 products, each <=65520^2.
    # Thus it is nonnegative and <2^41, far below signed-int64 overflow.
    full=budget.call('verification_matmul_dot_terms',N*N*N,lambda:l@top)
    if full.dtype!=np.dtype('int64') or bool(np.any(full<0)) or bool(np.any(full>N*(P-1)*(P-1))):
        raise ArithmeticError('non-modular int64 product bound')
    sink.object('PLU_PRODUCT_EXACT.u64le',full.astype('<u8').tobytes(order='C'))
    reduced=budget.call('verification_reduce_entries',N*N,lambda:full%P)
    sink.object('PLU_REDUCED.u16le',residue_bytes(np,reduced))
    if not bool(np.array_equal(reduced,direct)):
        raise ArithmeticError('independent original-word selected minor differs from L U mod p')
    determinant=1
    for a,_ in pivots:
        determinant=budget.call('determinant_modular_products',1,lambda d=determinant,a=a:(d*a)%P)
    if determinant==0: raise ArithmeticError('nonzero pivots yielded zero determinant')
    progress['phase']='certificate_complete'
    return {'decision':'REAL_FULL_COLUMN_RANK_CERTIFIED',
            'full_column_rank_mod_p':True,'real_full_column_rank_certified':True,
            'real_joint_rank':504,'real_G_rank_deduced':280,'real_N_rank_deduced':224,
            'rank_deductions_are_from_one_full_column_rank_proof':True,
            'selected_rows_in_pivot_order':selected,'minor_determinant_in_that_order_mod_p':determinant,
            'all_504_pivots_nonzero':True,'selected_matrix_equals_L_U_mod_p':True,
            'arbitrary_real_four_row_targets_are_representable':True,
            'candidate_constructed':False,'F32_storage_or_quality_qualified':False}
