"""Replay published LoopedWSP maze/Hanoi weights; independent seeded fixtures.
No GPT generation, optimizer, GPU, paid API, or market data is used.
"""
from __future__ import annotations
import collections, copy, hashlib, importlib.util, json, pathlib, random, sys, time
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('official_loopedwsp', ROOT/'vendor/weights/run.py')
official = importlib.util.module_from_spec(spec)
spec.loader.exec_module(official)
OUTPUT = ROOT/'results.json'
SEEDS = [1001, 1002, 1003]
SIDES = [7, 11, 15]
DISKS = list(range(1, 11))
DIRECTIONS = [(1,0), (0,-1), (0,1), (-1,0)]

def maze(seed, n):
    """Seeded DFS maze with cycle openings that preserve connectedness."""
    rng = random.Random(seed)
    grid = [['#']*n for _ in range(n)]
    grid[1][1] = ' '
    stack = [(1,1)]
    while stack:
        r,c = stack[-1]
        choices = [(r+dr,c+dc) for dr,dc in ((2,0),(-2,0),(0,2),(0,-2))
                   if 0 < r+dr < n-1 and 0 < c+dc < n-1 and grid[r+dr][c+dc]=='#']
        if not choices:
            stack.pop(); continue
        nr,nc = rng.choice(choices)
        grid[(r+nr)//2][(c+nc)//2] = grid[nr][nc] = ' '
        stack.append((nr,nc))
    for _ in range(n):
        choices = [(r,c) for r in range(1,n-1) for c in range(1,n-1)
                   if grid[r][c]=='#' and any(grid[r+dr][c+dc]==' ' for dr,dc in DIRECTIONS)]
        if choices:
            r,c = rng.choice(choices); grid[r][c] = ' '
    (sr,sc),(gr,gc) = rng.sample([(r,c) for r in range(n) for c in range(n) if grid[r][c]==' '], 2)
    grid[sr][sc],grid[gr][gc] = 'S','G'
    return '\n'.join(''.join(row) for row in grid)

def maze_oracle(text, output):
    rows = text.splitlines(); n=len(rows)
    open_cells = {(r,c) for r in range(n) for c in range(n) if rows[r][c]!='#'}
    start = next((r,c) for r,c in open_cells if rows[r][c]=='S')
    goal = next((r,c) for r,c in open_cells if rows[r][c]=='G')
    dist={goal:0}; queue=collections.deque([goal])
    while queue:
        r,c=queue.popleft()
        for dr,dc in DIRECTIONS:
            p=r+dr,c+dc
            if p in open_cells and p not in dist:
                dist[p]=dist[r,c]+1; queue.append(p)
    assert start in dist
    p=start; path=[p]
    while p!=goal:
        p=next((p[0]+dr,p[1]+dc) for dr,dc in DIRECTIONS
               if dist.get((p[0]+dr,p[1]+dc))==dist[p]-1)
        path.append(p)
    expected=[list(row) for row in rows]
    for r,c in path[1:-1]: expected[r][c]='o'
    expected='\n'.join(''.join(row) for row in expected)
    actual=output.splitlines()
    shape_ok=len(actual)==n and all(len(row)==n for row in actual)
    unchanged=shape_ok and all(actual[r][c]==rows[r][c] or
                              (rows[r][c],actual[r][c])==(' ','o') for r in range(n) for c in range(n))
    marked={(r,c) for r in range(n) for c in range(n) if shape_ok and actual[r][c] in 'oSG'}
    degree_ok=all(sum((r+dr,c+dc) in marked for dr,dc in DIRECTIONS)==(1 if (r,c) in (start,goal) else 2)
                  for r,c in marked)
    reached={start};queue=collections.deque([start])
    while queue:
        r,c=queue.popleft()
        for dr,dc in DIRECTIONS:
            p=r+dr,c+dc
            if p in marked and p not in reached: reached.add(p);queue.append(p)
    valid=bool(unchanged and degree_ok and marked==reached and goal in reached)
    return {'valid_path':valid,'shortest':bool(valid and len(marked)-1==dist[start]),
            'exact_tiebreak':output==expected,'optimal_path_edges':dist[start],
            'expected_output':expected}

def hanoi_oracle(n, io, generated):
    import ast
    pegs=[list(range(n,0,-1)),[],[]]; legal=True; reason=None
    moves=[]
    for token in generated:
        try:
            move=ast.literal_eval(io['vocab'][token])
            if not isinstance(move,(tuple,list)) or len(move)!=3: raise ValueError('not a three-element move')
            disk,source,target=move
            if not all(isinstance(x,int) for x in move): raise ValueError('noninteger move')
            if not (0<=source<3 and 0<=target<3 and source!=target): raise ValueError('bad peg')
            if not pegs[source] or pegs[source][-1]!=disk: raise ValueError('disk not on top')
            if pegs[target] and pegs[target][-1]<disk: raise ValueError('larger on smaller')
            pegs[target].append(pegs[source].pop());moves.append(list(move))
        except (ValueError,SyntaxError,TypeError,IndexError) as exc:
            legal=False;reason=str(exc);break
    goal=legal and pegs==[[],[],list(range(n,0,-1))]
    return {'all_moves_legal':legal,'goal_reached':goal,
            'optimal':bool(goal and len(generated)==2**n-1),
            'move_count':len(generated),'optimal_move_count':2**n-1,
            'first_invalid_reason':reason,'valid_move_prefix':moves}

def zero_block(net):
    result=copy.deepcopy(net); zeroed=0
    for layer in result['layers']:
        for key,val in layer.items():
            if key=='heads':continue
            if isinstance(val,official.Sparse):
                zeroed+=int(np.count_nonzero(val.vals));val.vals[:]=0.
            elif isinstance(val,np.ndarray):
                zeroed+=int(np.count_nonzero(val));val[:]=0.
    return result,zeroed

def flush(results, status):
    summary={}
    for task in ('maze','hanoi'):
        summary[task]={}
        for method in ('published_weights','zero_shared_block'):
            selected=[r for r in results if r['task']==task and r['method']==method]
            if selected:
                key='exact_tiebreak' if task=='maze' else 'optimal'
                summary[task][method]={'cases':len(selected),'passed':sum(bool(r['oracle'][key]) for r in selected),
                                      'wall_seconds':sum(r['wall_seconds'] for r in selected)}
    report={'status':status,'date':'2026-12-29','kind':'published_weight_replay_with_negative_control',
            'repository_commit':json.loads((ROOT/'provenance.json').read_text())['commit'],
            'numpy_version':np.__version__,'python_version':sys.version.split()[0],
            'maze_sides':SIDES,'maze_seeds':SEEDS,'hanoi_disks':DISKS,
            'protocol':{'runner':'unmodified official weights/run.py',
                        'hanoi_external_token_budget':'2^n+1 generated ids; same for both methods',
                        'zero_control':'All shared-block tensors zeroed in memory; embeddings, readout, mask and loop rule preserved.',
                        'weight_generation':'No new LLM generation. Published author-written parameters replayed.',
                        'gradient_training_baseline':False,'market_data_or_rewards':False,
                        'maze_distribution':'Seeded DFS spanning-tree grid plus connected cycle openings, not original Maze-Hard dataset.'},
            'summary':summary,'cases':results}
    OUTPUT.write_text(json.dumps(report,indent=2)+'\n')
    return report

def main():
    results=[]; start=time.perf_counter()
    for task in ('maze','hanoi'):
        base=official.load(task)
        negative,zeroed=zero_block(base)
        variants=[('published_weights',base),('zero_shared_block',negative)]
        if task=='maze':
            fixtures=[(n,seed,maze(seed,n)) for n in SIDES for seed in SEEDS]
            for n,seed,text in fixtures:
                for method,net in variants:
                    t=time.perf_counter()
                    toks=official.prompt(task,net['cfg']['io'],text)
                    with np.errstate(over='raise',invalid='raise'):
                        gen=official.generate(net,toks)
                    output=official.answer(task,net['cfg']['io'],gen)
                    measured=maze_oracle(text,output)
                    author=official.maze_check(text.replace('\n',''),output.replace('\n',''),n)
                    assert tuple(measured[k] for k in ('valid_path','shortest','exact_tiebreak'))==author
                    results.append({'task':task,'method':method,'side':n,'seed':seed,
                                    'input':text,'input_sha256':hashlib.sha256(text.encode()).hexdigest(),
                                    'output':output,'oracle':measured,
                                    'loops':official.loops(net['cfg']['loops'],len(toks),len(toks)),
                                    'zeroed_nonzero_parameters':zeroed if method=='zero_shared_block' else 0,
                                    'wall_seconds':time.perf_counter()-t})
                    flush(results,'running')
                    print(json.dumps({'task':task,'method':method,'size':n,'seed':seed,
                                      'pass':measured['exact_tiebreak'],'seconds':results[-1]['wall_seconds']}),flush=True)
        else:
            for n in DISKS:
                for method,net in variants:
                    t=time.perf_counter()
                    eval_net=dict(net);eval_net['cfg']=dict(net['cfg'])
                    eval_net['cfg']['max_new']=2**n+1
                    toks=official.prompt(task,eval_net['cfg']['io'],str(n))
                    with np.errstate(over='raise',invalid='raise'):
                        gen=official.generate(eval_net,toks)
                    measured=hanoi_oracle(n,eval_net['cfg']['io'],gen)
                    author=official.check(task,n,eval_net['cfg']['io'],gen)
                    assert (measured['all_moves_legal'],measured['goal_reached'],measured['move_count'],measured['optimal_move_count'])==author
                    results.append({'task':task,'method':method,'disks':n,'input_ids':toks,
                                    'generated_ids':gen,'oracle':measured,'output_budget':2**n+1,
                                    'zeroed_nonzero_parameters':zeroed if method=='zero_shared_block' else 0,
                                    'wall_seconds':time.perf_counter()-t})
                    flush(results,'running')
                    print(json.dumps({'task':task,'method':method,'size':n,
                                      'pass':measured['optimal'],'seconds':results[-1]['wall_seconds']}),flush=True)
    report=flush(results,'completed')
    print(json.dumps({'status':'completed','total_seconds':time.perf_counter()-start,
                      'summary':report['summary']}),flush=True)

if __name__=='__main__':main()

