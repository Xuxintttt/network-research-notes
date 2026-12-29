"""Verify the archived run() texts and DNS results without importing MiniGate.
With two more arguments, compare a local mac/solo.py or Source.zip against a row.
"""
import ast
import difflib
import hashlib
import json
from pathlib import Path
import sys
import zipfile

DIR=Path(__file__).resolve().parent
ROWS=json.loads((DIR/'versions.json').read_text(encoding='utf8'))
VERSIONS={r['version']:r for r in ROWS}


def need(ok,msg):
    if not ok:raise ValueError(msg)


def normalized(src):
    return src.decode('utf-8-sig').replace('\r\n','\n').replace('\r','\n')


def extract(src):
    text=normalized(src)
    nodes=[n for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name=='run']
    need(len(nodes)==1,'expected one module-level run()')
    node=nodes[0]
    return node.lineno,node.end_lineno,'\n'.join(text.splitlines()[node.lineno-1:node.end_lineno])+'\n'


def check_local(version,local):
    r=VERSIONS[version]
    if local.suffix.lower()=='.zip':
        if 'source_zip_sha256' in r:
            need(hashlib.sha256(local.read_bytes()).hexdigest()==r['source_zip_sha256'],'source archive changed')
        with zipfile.ZipFile(local) as package:
            items=[p for p in package.namelist() if p.endswith('/mac/solo.py') or p=='mac/solo.py']
            need(len(items)==1,'source file missing or ambiguous')
            raw=package.read(items[0])
    else:
        raw=local.read_bytes()
    a,b,fn=extract(raw)
    need((a,b)==(r['line_start'],r['line_end']),'line numbers differ')
    need(hashlib.sha256(fn.encode()).hexdigest()==r['run_sha256'],'function mismatch')
    print(f'{version}: mac/solo.py lines {a}..{b}, run() matches')


def check_history():
    need(len(ROWS)==len(VERSIONS)==19,'snapshot count')
    need(sum('source_zip_sha256' in r for r in ROWS)==17,'archive count')
    need(sum('public_source' in r for r in ROWS)==4,'public references')
    roots=[r['version'] for r in ROWS if r['version']==r['body']]
    need(roots==['3.0.0','3.0.1','3.7.1','4.5.0','4.6.0','4.7.3','4.7.4'],'representatives')
    texts={v:normalized((DIR/'run'/(v+'.txt')).read_bytes()) for v in roots}
    need(len({ast.dump(ast.parse(x),include_attributes=False) for x in texts.values()})==7,'distinct syntax trees')
    for r in ROWS:
        fn=texts[r['body']]
        a,b,block=extract(fn.encode('utf8'))
        need(a==1 and fn==block and b==r['line_end']-r['line_start']+1,r['version'])
        need(hashlib.sha256(fn.encode()).hexdigest()==r['run_sha256'],r['body'])
    diff=''.join(line for a,b in zip(roots,roots[1:]) for line in difflib.unified_diff(
        texts[a].splitlines(True),texts[b].splitlines(True),fromfile=a,tofile=b,n=2))
    need(diff==normalized((DIR/'changes.diff').read_bytes()),'diff mismatch')
    print('19 rows, 7 distinct function bodies and ASTs, 6 consecutive diffs verified')


def check_dns(data):
    expected={'upstream_servfail':('SERVFAIL',1),'bad_certificate':('SERVFAIL',1),
              'lost_permit':('SERVFAIL',1),'normal':('NOERROR',1),
              'second_try_2s':('NOERROR',2),'second_try_3s':('NOERROR',2),
              'both_time_out':('SERVFAIL',2)}
    need(data['historical_short_retry_passes']==data['ordinary_budget_tests_passed']==3,'short test and ordinary DNS')
    arms=data['arms']
    need(set(arms)=={'v4.7.3','v4.7.3-inner-9s-only','v4.7.4'},'control arms')
    for k,rows in arms.items():
        limit=7000 if k=='v4.7.3' else 9000
        cases={'second_try_3s'} if k.endswith('only') else set(expected)
        need(len(rows)==len(cases)*3 and {r['case'] for r in rows}==cases,'case count')
        for c in cases:
            group=[r for r in rows if r['case']==c]
            answer,n=expected[c]
            if c=='second_try_3s' and limit==7000:answer='SERVFAIL'
            need(len(group)==3 and all((r['answer'],r['calls'],r['limit_ms'])==(answer,n,limit) for r in group),k+' '+c)
        points=[r for r in rows if r['case']=='second_try_3s']
        print(k,points[0]['answer'],[r['elapsed_ms'] for r in points],'ms')
    need(7000-4200-120==2680 and 4200+120+3000==7320 and 4200*2+120==8520,'timing model')


if __name__=='__main__':
    check_history()
    check_dns(json.loads((DIR/'experiments/dns-results.json').read_text(encoding='utf8')))
    if len(sys.argv)==3:
        check_local(sys.argv[1],Path(sys.argv[2]))
    elif len(sys.argv)!=1:raise SystemExit(__doc__)
