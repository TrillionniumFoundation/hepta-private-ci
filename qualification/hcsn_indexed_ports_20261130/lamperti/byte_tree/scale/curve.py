"""Time genuine compact dictionary training, full wall compilation and original held-validation wall readout."""
import argparse
import json
from pathlib import Path
import platform
import tempfile
import time

import numpy as np
from scale import Port,binary_decode,binary_split,call,coordinates,input_bytes,model,sha

PANEL=[0,107,213,320,427,534,640,747,854,961,1067,1174,1281,1388,1494,1601,1708,1815,1921,2028,2135,2242,2348,2455,2562,2669,2775,2882,2989,3096,3202,3309,3416,3523,3629,3736,3843,3950,4056,4163,4270,4377,4483,4590,4697,4804,4910,5017,5124,5231,5337,5444,5551,5658,5764,5871,5978,6085,6191,6298,6405,6512,6618,6725,6832,6939,7045,7152,7259,7366,7472,7579,7686,7793,7899,8006,8113,8220,8326,8433,8540,8647,8753,8860,8967,9074,9180,9287,9394,9501,9607,9714,9821,9928,10034,10141,10248,10355,10461,10568,10675,10782,10888,10995,11102,11208,11315,11422,11529,11635,11742,11849,11956,12062,12169,12276,12383,12489,12596,12703,12810,12916,13023,13130,13237,13343,13450,13557,13664,13770,13877,13984,14091,14197,14304,14411,14518,14624,14731,14838,14945,15051,15158,15265,15372,15478,15585,15692,15799,15905,16012,16119,16226,16332,16439,16546,16653,16759,16866,16973,17080,17186,17293,17400,17507,17613,17720,17827,17934,18040,18147,18254,18361,18467,18574,18681,18788,18894,19001,19108,19215,19321,19428,19535,19642,19748,19855,19962,20069,20175,20282,20389,20496,20602,20709,20816,20923,21029,21136,21243,21350,21456,21563,21670,21776,21883,21990,22097,22203,22310,22417,22524,22630,22737,22844,22951,23057,23164,23271,23378,23484,23591,23698,23805,23911,24018,24125,24232,24338,24445,24552,24659,24765,24872,24979,25086,25192,25299,25406,25513,25619,25726,25833,25940,26046,26153,26260,26367,26473,26580,26687,26794,26900,27007,27114,27221,27327,27434,27541,27648,27754,27861,27968,28075,28181,28288,28395,28502,28608,28715,28822,28929,29035,29142,29249,29356,29462,29569,29676,29783,29889,29996,30103,30210,30316,30423,30530,30637,30743,30850,30957,31064,31170,31277,31384,31491,31597,31704,31811,31918,32024,32131,32238,32345,32451,32558,32665,32772,32878,32985,33092,33198,33305,33412,33519,33625,33732,33839,33946,34052,34159,34266,34373,34479,34586,34693,34800,34906,35013,35120,35227,35333,35440,35547,35654,35760,35867,35974,36081,36187,36294,36401,36508,36614,36721,36828,36935,37041,37148,37255,37362,37468,37575,37682,37789,37895,38002,38109,38216,38322,38429,38536,38643,38749,38856,38963,39070,39176,39283,39390,39497,39603,39710,39817,39924,40030,40137,40244,40351,40457,40564,40671,40778,40884,40991,41098,41205,41311,41418,41525,41632,41738,41845,41952,42059,42165,42272,42379,42486,42592,42699,42806,42913,43019,43126,43233,43340,43446,43553,43660,43766,43873,43980,44087,44193,44300,44407,44514,44620,44727,44834,44941,45047,45154,45261,45368,45474,45581,45688,45795,45901,46008,46115,46222,46328,46435,46542,46649,46755,46862,46969,47076,47182,47289,47396,47503,47609,47716,47823,47930,48036,48143,48250,48357,48463,48570,48677,48784,48890,48997,49104,49211,49317,49424,49531,49638,49744,49851,49958,50065,50171,50278,50385,50492,50598,50705,50812,50919,51025,51132,51239,51346,51452,51559,51666,51773,51879,51986,52093,52200,52306,52413,52520,52627,52733,52840,52947,53054,53160,53267,53374,53481,53587,53694,53801,53908,54014,54121,54228,54335,54441,54548]
REFERENCE={"38071":{"256":"e1f54e60b6279d4b9fc4f5ba8e985c311fac3056deeca05f42af3861c7c3be18","1024":"803c2e74e7c512a77f3bfbd0c55957f15c426223402944b5a0833a3dc0754f26","3121":"998f05e5c67c13f06c305cabd16b58275277bcca922d2d4b3b2fcfcff669d1d7","6242":"b3a80a94ea7fbdf44b1e8e10bbdb1a8ec36c3eb9468b88be0596d455181c164d","12483":"f6f7695f9514739635616516493864f0f6f4dded10ccf8ea575b43c94ebb99c0","24966":"479973ece68e6c4dae43fac92ccff130cda8397969912023a394e70322421fba"},"38113":{"256":"defd1f41fb4d4a694f366e3f7d24ed35d4ee5498e1138e820fdc785104147803","1024":"a714961bbdb8169c850aa1d38356b6f9c334bf0158a0eec61e51de11a11cfb50","3121":"f12c7a7657ded7b1aac2aebc42a0d2dbea85a9173eb30f84872886496276cb7f","6242":"3d308f364da696ecbc671c281d9751b0eab320547cf7a905895848eabb7828f2","12483":"f105e1de3ce04863a5012be88eb203a51bbbe2c84163b9cb0fc7b550fca1e2e6","24966":"502545fc8c846e667df5eb6f1d71021b1a30db7ca5a6c777531c637eacacc5ae"},"38287":{"256":"6832d0ad5d23bacd623bad3e5b62552016eac09dff7361dc78d17fc17be5e3b2","1024":"0479bc36d43d6651ff1286528b56d4b3b199cb447c7ace2e017f3a1d2cc97bc7","3121":"bb4b933ef8a4852f57eb58395e617799f8bcba2f657d445f9741d097c9317e70","6242":"dd20eada6d6c973ba06f74d1aba4f480447de532ad879ea275e3c46a9a4219f1","12483":"a15c02151f0b523c42e19d806441f2257d119ebcc929b7c019564ea181ed5f64","24966":"bdc3a2dfd0a23d66585c7684c17c88c2902d2589da7e9ddead7fb131de0a040e"}}
RUNGS=(256,1024,3121,6242,12483,24966)


def run(archive,prices,out,exe,seed):
    overall=time.perf_counter();out.mkdir(parents=True,exist_ok=True)
    panel=np.array(PANEL,dtype='<i8')
    assert sha(panel.tobytes())=='f81bf9f4899a328a382ef36ed012e9c6a1abc86163dec189e2a32975a4806eef'
    train,raw=input_bytes(archive,out,'train');valid,vr=input_bytes(archive,out,'validation')
    source=np.lib.stride_tricks.sliding_window_view(vr,22)[::21]
    assert sha(source[panel].tobytes())=='90e10708a196e9f4c61c384e54e47280ba70235d186d92aefe705825448c770c'
    valid_targets=source[panel,1:].ravel()
    compare_ids=np.ones(len(source),dtype=bool);compare_ids[panel]=False
    ids=np.random.default_rng(seed).integers(0,(len(raw)-1)//21,size=(24966,32),dtype=np.int64)
    table=Port(json.loads(prices.read_bytes()))
    prep=time.perf_counter()-overall;points={}
    for rung in RUNGS:
        now=time.perf_counter()
        digest=sha(ids[:rung].astype('<i8').tobytes());assert digest==REFERENCE[str(seed)][str(rung)]
        with tempfile.TemporaryDirectory(dir=out) as temp:
            folder=Path(temp);prefix=folder/'fit'
            freq=np.bincount(ids[:rung].ravel(),minlength=(len(raw)-1)//21).astype('<u4')
            freq.tofile(folder/'weights')
            fit=call(exe,['fit',train,folder/'weights',prefix])
            keys=np.loadtxt(prefix.with_suffix('.tsv'),dtype=np.uint64)
            counts=np.fromfile(prefix.with_suffix('.counts'),dtype='<u4').reshape(len(keys),256)
            ix,y,index_s=coordinates(exe,folder,prefix,'validation',valid,vr)
            non=ix.reshape(-1,21)[compare_ids].ravel();yy=y.reshape(-1,21)[compare_ids].ravel()
            panel_ix=ix.reshape(-1,21)[panel].ravel()
            t=time.perf_counter();best=None;all_val=[]
            for form,alphas in [('constant',(1,4,16,64)),('distinct',(.5,1,2,4))]:
                for alpha in alphas:
                    p=model(counts,keys[:,0],keys[:,2],form,alpha)
                    score=float(-np.log2(p[non,yy]).mean())
                    all_val.append([form,alpha,score])
                    if best is None or score<best[2]:best=(form,alpha,score)
            p=model(counts,keys[:,0],keys[:,2],best[0],best[1]);tune=time.perf_counter()-t
            t=time.perf_counter()
            with (folder/'walls.bin').open('wb') as fp:
                for k in range(0,len(p),512):
                    q=binary_split(p[k:k+512]);w=table.walls(np.clip(q,table.domain[0],np.nextafter(1.,0.)))
                    w=np.minimum(w,np.nextafter(1.,0.))
                    assert np.isfinite(w).all()
                    fp.write(w.astype('<f8').tobytes())
            export=time.perf_counter()-t
            t=time.perf_counter()
            weights=np.memmap(folder/'walls.bin',mode='r',dtype='<f8',shape=(len(p),255))
            uniques,inv=np.unique(panel_ix,return_inverse=True);prob=binary_decode(table.prob(weights[uniques]))
            physical=float(-np.log2(prob[inv,valid_targets]).mean())
            ordinary=float(-np.log2(p[panel_ix,valid_targets]).mean())
            read_s=time.perf_counter()-t
            point=dict(exposures=rung*32*21,stream_sha256=digest,compiled_wall_count=int(len(keys)*255),
                count_s=fit,valid_index_s=index_s,full_validation_s=tune,write_all_walls_s=export,read_and_score_s=read_s,
                materialized_bytes=int(weights.nbytes),selected=best,nonpanel_validation=all_val,original_validation_bpb=physical,ordinary_bpb=ordinary)
            del weights
        point['pipeline_seconds']=time.perf_counter()-now;point['elapsed_if_repeated_from_scratch_s']=time.perf_counter()-overall
        points[rung]=point
        (out/f'curve-{seed}.json').write_text(json.dumps(dict(seed=seed,prepare_s=prep,points=points,
            hardware=platform.processor() or platform.machine()),indent=2)+'\n')
        print(seed,rung,physical,point['pipeline_seconds'],flush=True)


if __name__=='__main__':
    a=argparse.ArgumentParser()
    for v in ['archive','prices','out','exe']:a.add_argument(v,type=Path)
    a.add_argument('seed',type=int);run(**vars(a.parse_args()))
