"""Exact arithmetic checks for the transport and authorization notes. Python 3.10+."""
import csv
import json
from collections import Counter
from fractions import Fraction as Q
from itertools import combinations_with_replacement, product
from math import comb, ceil
from pathlib import Path
from sys import argv

ROOT = Path(__file__).resolve().parents[1]


def exact_p(b, c):
    d = b+c
    return min(Q(1), 2*Q(sum(comb(d,k) for k in range(min(b,c)+1)), 2**d))


def paired():
    def read(fn):
        with (ROOT/'data'/fn).open(encoding='utf-8-sig', newline='') as f:
            return [{k:(v if k in ('round','load_path') else int(v)) for k,v in r.items()}
                    for r in csv.DictReader(f)]
    windows = {r['round']:r for r in read('windows.csv')}
    rows = read('pairs.csv')
    assert len({(x['round'],x['pair']) for x in rows}) == len(rows) == 64
    for r in rows:
        w = windows[r['round']]
        a,b = w['body_start_us'], w['body_end_us']
        l,h = min(r['s_start_us'], r['i_start_us']), max(r['s_end_us'],r['i_end_us'])
        assert abs(r['i_start_us']-r['s_start_us']) <= 250000
        assert max(r['s_start_us'],r['i_start_us']) < min(r['s_end_us'],r['i_end_us'])
        assert {r['s_rc'],r['i_rc']} <= {0,28}
        r['phase'] = ('before' if h<=a else 'after' if l>=b else
                      'during' if a<=l and h<=b else 'transition')
        r['start'] = a<=l<b
        r['load'] = w['load_path']
    def describe(group):
        hist = Counter((r['s_rc']==28,r['i_rc']==28) for r in group)
        b,c = hist[1,0],hist[0,1]
        total = sum(r['s_total_us']-r['i_total_us'] for r in group)
        return dict(n=len(group), neither=hist[0,0], only_s=b, only_i=c, both=hist[1,1],
                    discordant=[r['round']+'#'+str(r['pair']) for r in group if r['s_rc']!=r['i_rc']],
                    total_s_minus_i_us=total, mean_difference_sec=round(total/len(group)/1e6,9),
                    exact_two_sided=str(exact_p(b,c)))
    out = {'all':describe(rows),'phases':dict(Counter(x['phase'] for x in rows))}
    for k in ('P1','P2','I1','S','I'):
        sample = [x for x in rows if k in (x['load'],x['round'])]
        out[k+'-start'] = describe([r for r in sample if r['start']])
        out[k+'-strict'] = describe([r for r in sample if r['phase']=='during'])
    assert out['S-strict']['n']==12 and out['S-strict']['exact_two_sided']=='1/2'
    assert out['S-start']['n']==14 and out['S-start']['exact_two_sided']=='1'
    return out


def power(n, b=Q(1,6), c=Q(0)):
    # Unconditional power of the conditional test. b,c are joint discordance probabilities.
    if c==0:
        return sum(comb(n,i)*b**i*(1-b)**(n-i) for i in range(6,n+1))
    ans=Q(0)
    for d in range(n+1):
        for i in range(d+1):
            if exact_p(i,d-i)<=Q(1,20):
                ans+=comb(n,d)*comb(d,i)*b**i*c**(d-i)*(1-b-c)**(n-d)
    return ans


def design():
    n=next(k for k in range(1,101) if power(k)>=Q(4,5))
    assert n==46 and exact_p(5,0)==Q(1,16) and exact_p(6,0)==Q(1,32)
    return dict(minimum=n, baseline={i:float(power(i)) for i in (12,45,46,60)},
                reverse_discordance_1_over_50_at_46=float(power(46,c=Q(1,50))))


def wait(res,m):
    q=1-Q(1,m)
    return sum(r*q**k/m for k,r in enumerate(sorted(res,reverse=True)))


def check_pools():
    cases=0
    for n in range(1,7):
        for res in combinations_with_replacement((1,2,4),n):
            for m in range(1,6):
                # Conditional on a fixed target. Count all colorings via binary hit masks.
                e=Q(sum(max((r*z for r,z in zip(res,hits)),default=0)*(m-1)**(n-sum(hits))
                        for hits in product((0,1),repeat=n)),m**n)
                assert e==wait(res,m)
                if m>=ceil((n+1)/2):
                    assert e-2*wait(res,m+1)+wait(res,m+2)>=0
                cases+=1
    costs={m:wait([1]*4,m)+Q(2,25)*m for m in range(1,14)}
    assert min(costs,key=costs.get)==5 and costs[5]==Q(619,625)
    assert costs[2]>costs[1] and costs[3]<costs[1] and 13*Q(2,25)>costs[5]
    # Deterministic round robin under a stable assignment epoch.
    rr=0
    for m,g,t in product(range(1,13),range(1,25),range(31)):
        assert ((t+g)%m==t%m)==(g%m==0)
        rr+=1
    return dict(cases=cases, costs={m:str(v) for m,v in costs.items()}, optimum=5,
                round_robin_checks=rr, gap_three_hits=[3%m==0 for m in (2,3,4)])


def stale():
    """Check the delayed-observation extension in note 09 against explicit history pairs.
    States 0..2, state 0 mandatory, all are requests. Labels of sampled states:
    0 and 1 both say ok, 2 says other. Unseen evolution is arbitrary, unit duration.
    """
    count=0
    for graph in range(1<<9):
        succ={x:{y for y in range(3) if graph & (1 << (3*x+y))} for x in range(3)}
        belief=[{0,1},{2}]
        paths=[(x,) for x in range(3)]
        for delta in range(4):
            # Independently enumerate all histories of length <= delta and match labels.
            compatible={q[-1] for p in paths if p[-1]==0 for q in paths if (p[0]==2)==(q[0]==2)}
            for d in product((0,1,3),repeat=3):
                oracle=min(d[x] for x in compatible)
                computed=min(d[x] for group in belief if 0 in group for x in group)
                assert computed==oracle
                count+=1
            if delta!=3:
                paths.extend([p+(n,) for p in paths if len(p)==delta+1 for n in succ[p[-1]]])
                belief=[group.union(*(succ[x] for x in group)) for group in belief]
    return dict(topologies=512,age_bounds=[0,1,2,3],comparisons=count)


def segments(seq,f):
    block=set()
    count=0
    for edge in seq:
        if len(edge)>f: return None
        if not count or len(block|edge)>f:
            count+=1
            block=set()
        block|=edge
    return count


def brute(seq,f):
    # Enumerate every placement of cuts. No greedy choice.
    for k in range(1,len(seq)+1):
        from itertools import combinations
        for cuts in combinations(range(1,len(seq)),k-1):
            bounds=(0,*cuts,len(seq))
            if all(len(set.union(*seq[a:b]))<=f for a,b in zip(bounds,bounds[1:])):
                return k
    return None


def lease():
    cases=0
    for n in range(1,6):
        for seq in product((set(),{'A'},{'B'},{'A','B'}),repeat=n):
            for f in range(3):
                assert segments(seq,f)==brute(seq,f)
                cases+=1
    assert segments(({'A'},{'B'}),1)==2
    # Independent enumeration of grant instants, adversarial ages and execution lag.
    # A single clock from sampling. At equality the cut always wins.
    trials=0
    for d,a,e,h in product(range(10),range(6),range(4),range(1,11)):
        safe=all(not (max(0,d-age)<h+lag) for age in range(a+1) for lag in range(e+1))
        assert safe==(h<=d-a-e)
        trials+=1
    # Distinct pre-grant dynamics. A stale observation admits an unseen state B.
    after={'A':10,'B':0}
    assert after['A']-1==9 and min(after[x] for x in ('A','B'))==0
    return dict(partitions=cases, delay_clock_cases=trials, old_minus_one=9,
                expanded_belief_bound=0, serial_minimum_blocks=2)


if __name__=='__main__':
    if not __debug__: raise SystemExit("Run without -O")
    result=dict(pairs=paired(),power=design(),pool=check_pools(),lease=lease(),delayed=stale())
    s=json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+'\n'
    path=ROOT/'results'/'exact.json'
    if '--write' in argv: path.write_text(s,encoding='utf8',newline='\n')
    assert path.read_text(encoding='utf8')==s
    print("Verified exact.json",result['power'],result['lease'],result['pool']['cases'])
