; benchmark generated from python API
(set-info :status unknown)
(declare-fun input_x () (_ BitVec 64))
(declare-fun initial_cf () Bool)
(assert
 (let ((?x27 (ite (= ((_ extract 31 31) input_x) (_ bv1 1)) (_ bv1 64) (_ bv0 64))))
(let ((?x74 (concat (_ bv0 56) (ite initial_cf (_ bv1 8) (_ bv0 8)))))
(and (distinct ?x74 ?x27) true))))
(check-sat)
