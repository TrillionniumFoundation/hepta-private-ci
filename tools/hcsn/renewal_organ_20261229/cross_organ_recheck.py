"""Post-hoc evidence reacquisition on the prespecified frozen primary.

The synthetic fixture owner links two independently recorded takes to the
same intended task. This emulates responses, not a live user interaction.
Labels never enter the review policy or the sensory encoders.
"""
import argparse
import json
from pathlib import Path
import numpy as np
import cross_organ as c


def align_for_repeat(truth):
    # Evaluation harness only. Match the other take of the original query
    # and another real handwriting example. Do not supply digits to policy.
    image,voice=truth
    links=[]
    for first in range(0,12,2):
        i=np.argsort(image[first+1])[image[first]]
        j=np.argsort(voice[first+1])[voice[first]]
        c.check(len(set(i))==len(set(j))==10,"nonbijective pairing")
        links.append((i,j))
    return links


def review(output,links,w):
    # The fresh decisions are precomputed for consistency checks. Only a
    # first-stage proposal can request or emit a second-stage result.
    first=output["primary"][::2]
    routes={k:np.full_like(first,c.HOLD) for k in
            ("same_capture","new_voice","new_image","both_fresh","misrouted_voice")}
    requests=readbacks=corruptions=0
    for b,(I,J) in enumerate(links):
        other=2*b+1
        for i,j in np.ndindex(10,10):
            d=int(first[b,i,j])
            if d==c.HOLD:
                continue
            requests+=1
            # One previously recorded image and voice item each, delivered
            # from the other take of this controlled counterfactual task.
            fresh_v=int(output["image_only"][other,I[i],J[j]])
            fresh_a=int(output["voice_only"][other,I[i],J[j]])
            fresh_y=int(output["primary"][other,I[i],J[j]])
            wrong_a=int(output["voice_only"][other,I[i],(J[j]+1)%10])
            for name,evidence in (("same_capture",d),("new_voice",fresh_a),("new_image",fresh_v),
                                  ("both_fresh",fresh_y),("misrouted_voice",wrong_a)):
                if evidence==d:
                    routes[name][b,i,j]=d
            if fresh_y==d:
                received,n=c.closed_loop(d,w)
                c.check(received==d,"review readback")
                readbacks+=1
                corruptions+=n
    c.check(np.array_equal(routes["same_capture"],first),"duplicate input changed")
    c.check(all(not ((x!=c.HOLD)&(first!=x)).any() for x in routes.values()),"review invented proposal")
    return routes,dict(requested=requests,confirmed_readbacks=readbacks,corruptions_rejected=corruptions)


def run(args):
    frozen=json.loads((c.HERE/"cross_organ.json").read_text())
    protocol=json.loads((c.HERE/"cross_organ_protocol.json").read_text())
    c.check(c.forge.sha(c.HERE/"cross_organ_protocol.json")==c.PROTOCOL,"protocol changed")
    c.check(c.forge.sha(Path(c.__file__))==frozen["source_sha256"]["cross_organ.py"],"runner changed")
    w=c.load_weights(args.weights)
    blind,truth=c.assemble(args)
    links=align_for_repeat(truth)
    output,checks=c.infer(args,blind,w,protocol["arms"])
    c.check(checks==frozen["checks"],"original decision evidence differs")
    routes,stats=review(output,links,w)
    scores={k:c.metrics(z,truth[0][::2],truth[1][::2]) for k,z in routes.items()}
    return dict(scope="post-hoc, two real recordings and two real images per identity; synthetic linkage",
                prior_sha256=c.forge.sha(c.HERE/"cross_organ.json"),runner_sha256=c.forge.sha(Path(__file__)),
                prior_reproduced=True,physical_devices=0,first_and_second_pairs=600,stats=stats,scores=scores,
                result_sha256={k:c.arr_sha(z) for k,z in routes.items()})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("root","field","weights","support","query","images","elf","out"):
        p.add_argument("--"+key,type=Path,required=True)
    args=p.parse_args()
    c.check(not args.out.exists(),"new result path required")
    result=run(args)
    with args.out.open("x") as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write("\n")
    print(result["stats"])
    for k,s in result["scores"].items():
        print(k,s["correct_match"],s["issued"],s["wrong_digit_on_match"],
              s["unmatched_false_proposals"],s["balanced_score"])
