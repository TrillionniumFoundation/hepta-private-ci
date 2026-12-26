"""Post-F-only helper for three separately released payment artifacts."""
from circuit import *
from argparse import ArgumentParser
from settle_new import main as settle
def main(path,device):
    q=get('new_seal.json')
    assert sha(device/'new.npz')==q['inputs']
    # Only after the last independent stage has passed may all three payments be combined.
    assert (path/'seal_F.json').is_file()
    for a,b in [('B','C'),('C','F')]:
        r=json.loads((path/('seal_'+b+'.json')).read_text())
        assert r['parent']==sha(path/('seal_'+a+'.json'))
    pay={}
    for k in 'BCF':
        p=device/(k+'.npz');s=json.loads((path/('seal_'+k+'.json')).read_text())
        assert sha(p)==s['source']
        with np.load(p,allow_pickle=False)as f:pay[k+'_pay']=f[k+'_pay']
    np.savez_compressed(O/'new_cash.npz',**pay);settle(device/'new.npz',O/'new_cash.npz')
if __name__=='__main__':
    parser=ArgumentParser();parser.add_argument('path',type=Path);parser.add_argument('device',type=Path)
    q=parser.parse_args();main(q.path,q.device)
