"""Exact sensitivity, identifiability and model checks. Python 3.10+, no dependencies.
Usage: python review.py --write   or    python review.py   to compare with saved output.
"""
from collections import Counter
import csv, json, sys, hashlib
from pathlib import Path
from fractions import Fraction as F
from math import comb
from itertools import product, combinations_with_replacement

ROOT=Path(__file__).resolve().parent
B=F(1,100)
SIZES=range(1,17)
SHA={'pairs':'a2fa5eaece21a443f9104dae333c497dc7a3b1561ae4d2da8c3442ccaa67a4b8',
     'windows':'16380b9ea0bab41bc91b1c6f5e8a2288ea95ce0f6c1429ad70722f228621536d'}


def load(name):
    p=ROOT/'data'/(name+'.csv')
    assert hashlib.sha256(p.read_bytes()).hexdigest()==SHA[name]
    with p.open(encoding='utf-8-sig',newline='') as f:
        return [{k:v if k in ('round','load_path') else int(v) for k,v in r.items()} for r in csv.DictReader(f)]


def observations():
    ws={r['round']:r for r in load('windows')}
    pairs=load('pairs')
    assert len({(r['round'],r['pair']) for r in pairs})==len(pairs)==64
    for x in pairs:
        w=ws[x['round']]
        a,b=w['body_start_us'],w['body_end_us']
        s0,i0=x['s_start_us'],x['i_start_us']
        s1,i1=x['s_end_us'],x['i_end_us']
        assert abs(s0-i0)<=250000 and max(s0,i0)<min(s1,i1)
        assert {x['s_rc'],x['i_rc']}<={0,28}
        l,h=min(s0,i0),max(s1,i1)
        x.update(label=f"{x['round']}#{x['pair']}",arm=w['load_path'],
                 strict='before' if h<=a else 'during' if a<=l and h<=b else 'after' if l>=b else 'cross',
                 start='before' if l<a else 'during' if l<b else 'after',
                 delta=F(x['s_total_us']-x['i_total_us'],10**6))
    return pairs


def optimum(a,b):
    assert b>0
    js={i:a/i+i*b for i in SIZES}
    return [i for i in js if js[i]==min(js.values())]


def describe(x):
    b=sum(r['s_rc']==28 and r['i_rc']==0 for r in x)
    c=sum(r['s_rc']==0 and r['i_rc']==28 for r in x)
    d=b+c
    p=min(F(1),F(2*sum(comb(d,j) for j in range(min(b,c)+1)),2**d))
    return dict(n=len(x),b=b,c=c,exact_p=str(p),mean_delta_s=float(sum(r['delta'] for r in x)/len(x)))


def contrast(rows,rule='strict',arm='both'):
    groups=[[r for r in rows if r[rule]==period and r['arm']==a and
             (a=='I' or arm in (r['round'],'both'))]
            for a in ('S','I') for period in ('during','before')]
    assert all(groups)
    means=[sum(r['delta'] for r in cells)/len(cells) for cells in groups]
    a=means[0]-means[1]-means[2]+means[3]
    return a,dict(cells=[len(x) for x in groups],means_s=list(map(float,means)),
                  contrast_fraction=str(a),contrast_s=float(a),
                  model_m_at_10ms=optimum(a,B) if a>=0 else None)


def regret(m,a,b):
    return max(a*(F(1,m)-F(1,k))+b*(m-k) for k in SIZES)


def robust(lo,hi,b0=B,b1=B):
    assert 0<=lo<=hi and 0<b0<=b1
    risk={m:max(regret(m,lo,b1),regret(m,hi,b0)) for m in SIZES}
    for m in SIZES:
        # Independent enumeration of a grid including all four corners.
        assert risk[m]==max(regret(m,lo+(hi-lo)*F(i,4),b0+(b1-b0)*F(j,4))
                           for i,j in product(range(5),repeat=2))
    return dict(minimax=[m for m,r in risk.items() if r==min(risk.values())],
                maximum_regret_ms={str(k):float(v*1000) for k,v in risk.items()},
                common_optima=[m for m,v in risk.items() if v==0])


def distributions():
    # Two identical independent assignment laws for the target and each source.
    # Collision probability with n equal residuals of one second.
    def numeric(p,n):
        return 1-sum(x*(1-x)**n for x in p)
    assert numeric([F(1,2)]*2,4)==F(15,16)
    assert numeric([F(1,5),F(4,5)],4)==F(573,625)
    for j in range(101):
        p=F(j,100)
        t=p*(1-p)
        assert numeric([p,1-p],4)==F(11,12)+3*(t-F(1,6))**2
    # Exact weighted multi-source formula vs. enumeration over all assignments.
    checked=0
    for m in (2,3):
        for counts in product(range(1,5),repeat=m):
            p=[F(c,sum(counts)) for c in counts]
            for r in ((1,),(3,2),(4,3,1),(1,1,1,1)):
                value=sum(x*x*sum(v*(1-x)**j for j,v in enumerate(r)) for x in p)
                exp=F(0)
                for dest in product(range(m),repeat=len(r)+1):
                    w=F(1)
                    for a in dest:w*=p[a]
                    exp+=w*max([v for v,a in zip(r,dest[1:]) if a==dest[0]] or [0])
                assert exp==value
                checked+=1
    qcount=0
    for raw in combinations_with_replacement(range(5),4):
        a,b,c,d=raw[::-1]
        beta=2*a-b
        gamma=2*c+d
        best=min(F(1,4),F(beta,2*gamma)) if gamma else F(1,4)
        q=lambda t:a-beta*t+gamma*t*t
        if gamma:assert q(F(1,4))-q(best)==F(max(0,gamma-2*beta)**2,16*gamma)
        for j in range(21):
            p=F(j,20)
            exact=sum(x*x*sum(v*(1-x)**k for k,v in enumerate((a,b,c,d))) for x in (p,1-p))
            assert exact==q(p*(1-p)) and q(best)<=exact
            qcount+=1
    return dict(weighted_two_slot_checks=qcount,uniform_2_n4='15/16',p_one_fifth_2_n4='573/625',
                analytic_minimum_2_n4='11/12',weighted_formula_comparisons=checked)


def main():
    rows=observations()
    contrasts={}
    for method in ('strict','start'):
        for arm in ('both','P1','P2'):
            contrasts[method+'_'+arm]=contrast(rows,method,arm)[1]
    a=contrast(rows)[0]
    assert a==F(181536379,252000000)
    assert optimum(F(72,100),B)==[8,9]
    assert optimum(a,B)==[9]
    idx=[r for r in rows if r['strict'] in ('before','during')]
    influence={}
    loo={str(ms):Counter() for ms in (500,200,100,50,10)}
    for r in idx:
        val=contrast([x for x in rows if x is not r])[0]
        influence[r['label']]=dict(contrast_s=float(val),m=optimum(val,B))
        for ms,counts in loo.items():
            counts[','.join(map(str,optimal)) if (optimal:=optimum(val,F(int(ms),1000))) else 'none']+=1
    hist=Counter(z['m'][0] for z in influence.values())
    assert hist=={7:4,8:14,9:20,10:2,11:1}
    assert all(len(z['m'])==1 for z in influence.values())
    # Construct a distinct parameter pair for every optimizer, keeping J(1)-C=1.
    for k in SIZES:
        x,y=F(k*k,1+k*k),F(1,1+k*k)
        assert x+y==1 and optimum(x,y)==[k]
    costs={str(i):float(a/i+B*i) for i in SIZES}
    all_cases={str(b_ms):optimum(a,F(b_ms,1000)) for b_ms in (500,200,100,50,10)}
    report=dict(method='Historical paired records only. Group order: S during, S before, I during, I before.',
        timeouts={'all':describe(rows),**{s:describe([r for r in rows if r[s]=='during' and r['arm']=='S'])
                    for s in ('strict','start')}},
        contrast=contrasts, original_scale=a.numerator/a.denominator, A_div_B=float(a/B),
        B_at_8_9_ms=float(a/72*1000),B_at_9_10_ms=float(a/90*1000),
        J8_minus_J9_us=float((a/72-B)*10**6),margin_A_ms=float((a-72*B)*1000),
        gap_relative_to_J8_less_C=float((a/72-B)/(a/8+8*B)), costs_less_C_at_10ms=costs,
        original_scenarios=all_cases,strict_influence=hist,leave_one_pair_out=influence,
        loo_m_by_cost_ms=loo,
        drop_cross_window_assignments={r['label']:r['start'] for r in rows if r['strict']=='cross'},
        paired_round_envelope=robust(contrast(rows,'strict','P2')[0],contrast(rows,'strict','P1')[0]),
        alternate_envelope=robust(contrast(rows,'start')[0],contrast(rows,'strict','P1')[0]),
        priced_example=robust(F(3,5),F(21,25),F(9,1000),F(11,1000)),
        assignment=distributions(),synthetic_identifiability_cases=len(SIZES))
    path=ROOT/'sensitivity.json'
    payload=json.dumps(report,indent=2,sort_keys=True)+'\n'
    if '--write' in sys.argv:path.write_text(payload,encoding='utf8',newline='\n')
    assert path.read_text(encoding='utf8')==payload
    print('Leave-one-pair-out',loo)
    for k,v in report.items():
        if 'influence' in k or k in ['B_at_8_9_ms','B_at_9_10_ms','margin_A_ms','J8_minus_J9_us','gap_relative_to_J8_less_C','assignment','timeouts']: print(k,v)
        if k in ('paired_round_envelope','alternate_envelope','priced_example'):
            print(k,v['minimax'],[round(v['maximum_regret_ms'][str(m)],6) for m in (6,7,8,9,10)])


if __name__=='__main__':
    if not __debug__:raise SystemExit("Run with assertions enabled")
    main()
