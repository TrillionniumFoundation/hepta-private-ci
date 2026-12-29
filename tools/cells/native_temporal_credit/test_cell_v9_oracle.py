import struct
import unittest
from fractions import Fraction as F
from cell_v9_oracle import S, Request, ProtocolError, qmul, encode, decode, evaluate, run_into, make_fixtures, flatten_tasks, experiment, fraction_reference
from proof_checks import matrix_checks, check_request

class IndependentOracleTests(unittest.TestCase):
    def test_signed_division_is_toward_zero(self):
        self.assertEqual(qmul(-1,S//2),0)
        self.assertEqual(qmul(-3,S//2),-1)

    def test_one_step_hand_calculation(self):
        r=Request(1,S//4,S//4,-S//2,((S//2,-S//2,S//4,1),))
        self.assertEqual(evaluate(r),(8192,16384,32768,0,0,-32768,-12288,-12288,4608,16384,-32768,19456,-29696,1))
        self.assertEqual(decode(encode(r)),r)

    def test_reset_clears_state_and_trace_not_batch_sums(self):
        row=(S//2,-S//2,S//4,1)
        single=evaluate(Request(1,S//4,S//4,-S//2,(row,)))
        double=evaluate(Request(1,S//4,S//4,-S//2,(row,row)))
        self.assertEqual(single[:-1],double[:-1])
        self.assertEqual(double[-1],2)

    def test_late_invalid_input_preserves_entire_output(self):
        r=Request(1,S//4,0,0,((0,0,0,1),(0,0,0,0)))
        data=bytearray(encode(r))
        struct.pack_into("<q",data,len(data)-8,2)
        output=bytearray(b"Z"*112)
        before=bytes(output)
        with self.assertRaises(ProtocolError): run_into(bytes(data),output)
        self.assertEqual(bytes(output),before)

    def test_all_header_and_row_boundaries_reject(self):
        valid=encode(Request(1,0,0,0,((0,0,0,1),)))
        for field,value in ((0,2),(1,0),(1,129),(2,-1),(2,5),(3,-1),(3,S//4+1),
                            (4,S+1),(5,-S-1),(6,S+1),(7,-S-1),(8,8*S+1),(9,2)):
            bad=bytearray(valid)
            struct.pack_into("<q",bad,8*field,value)
            with self.subTest(field=field,value=value):
                with self.assertRaises(ProtocolError): decode(bytes(bad))
        for bad in (valid[:-1],valid+b"\x00"*8,b""):
            with self.assertRaises(ProtocolError): decode(bad)

    def test_output_length_exact_and_invalid_buffers_preserved(self):
        data=encode(Request(1,0,0,0,((0,0,0,1),)))
        for length in (0,111,113,128):
            output=bytearray(b"Q"*length)
            with self.assertRaises(ProtocolError): run_into(data,output)
            self.assertEqual(output,bytearray(b"Q"*length))
        output=bytearray(b"R"*112)
        run_into(data,output)
        self.assertEqual(struct.unpack("<14q",output),evaluate(decode(data)))

    def test_exact_real_derivative_and_rank(self):
        report=matrix_checks(make_fixtures())
        self.assertTrue(report["gradient_central_difference_exact"])

    def test_boundary_quantization_all_modes(self):
        rows=tuple((S if k%2 else -S,S if k%3 else -S,8*S if k%5 else -8*S,int(k%11==0)) for k in range(128))
        for mode in range(5): check_request(Request(mode,S//4,S,-S,rows))

    def test_common_direction_preserves_equal_weights(self):
        rows=flatten_tasks(make_fixtures()["train"])
        b=[0,0]
        for _ in range(64):
            out=evaluate(Request(4,S//4,*b,rows)); b=list(out[11:13])
            self.assertEqual(b[0],b[1])
            self.assertEqual(out[6],out[7])

    def test_fixed_dataset_and_resolution_qualification(self):
        fixtures=make_fixtures()
        self.assertEqual(len(fixtures["train"])+len(fixtures["heldout"]),24)
        train_sequences={tuple(tuple(r[:2]) for r in t["rows"]) for t in fixtures["train"]}
        test_sequences={tuple(tuple(r[:2]) for r in t["rows"]) for t in fixtures["heldout"]}
        self.assertFalse(train_sequences & test_sequences)
        report=experiment(fixtures); arms=report["arms"]
        self.assertLess(arms["vector"]["final_heldout_loss_q16"],arms["common_direction"]["final_heldout_loss_q16"])
        self.assertLess(arms["vector"]["final_heldout_loss_q16"],arms["frozen"]["final_heldout_loss_q16"])
        self.assertEqual(arms["vector"]["final_heldout_loss_q16"],0)
        self.assertGreater(F(arms["vector"]["final_real_relaxation_heldout_loss"]),0)
        # No claim or gate requires full vector to outperform diagonal traces.

if __name__=="__main__": unittest.main()
