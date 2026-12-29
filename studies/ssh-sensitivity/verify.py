"""Verify the published sensitivity study offline. Standard library only."""
from pathlib import Path
import hashlib
import subprocess
import json
import sys

root=Path(__file__).resolve().parent


def main():
    seen=set()
    for ln in (root/'SHA256SUMS').read_text(encoding='utf8').splitlines():
        digest,name=ln.split('  ',1)
        item=(root/name).resolve()
        if item in seen or root not in item.parents or hashlib.sha256(item.read_bytes()).hexdigest()!=digest:
            raise ValueError(name)
        seen.add(item)
    summary=(root/'sensitivity.json').read_text(encoding='utf8').strip()
    page=(root/'复核演示.html').read_text(encoding='utf8')
    assert page==(root/'layout/explore.template').read_text(encoding='utf8').replace('__DATA__',summary)
    for script,args in [('review.py',[]),('summarize.py',[]),('summarize.py',['--repeat']),('summarize_capacity.py',[])]:
        subprocess.run([sys.executable,'-I',str(root/script),*args],check=True,cwd=root)
    follow=json.loads((root/'repeat/events.json').read_text(encoding='utf8'))
    assert follow['connections']==96
    assert len(follow['events'])==8 and all(e['code']=='10054' and e['phase']=='teardown' for e in follow['events'])
    diagnostics=(root/'loopback/stderr.txt').read_text(encoding='utf8').splitlines()
    assert len(diagnostics)==5 and all('10054' in line for line in diagnostics)
    closing=json.loads((root/'closure.json').read_text(encoding='utf8'))
    assert closing['completed']==72 and len(closing['events'])==2
    assert all(e['phase']=='after_reply' and e['code']=='10054' for e in closing['events'])
    metrics=json.loads((root/'resources-summary.json').read_text(encoding='utf8'))
    assert metrics['idle_cpu_zero']==26 and metrics['reset_messages']==2
    assert metrics['paired_9_minus_8']['handles_delta']['all']==[39]*5
    assert metrics['paired_9_minus_8']['threads_delta']['all']==[2]*5
    print('Diagnostics by phase:',[e['phase'] for e in follow['events']])
    print('OK:',len(seen),'verified files. All arithmetic reproduced. No timing runs repeated.')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Do not disable assertions')
    main()
