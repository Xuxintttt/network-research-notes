"""Read-only reproduction of the distributed evidence; only standard library required."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def verify():
    if not __debug__: raise SystemExit("Run without -O")
    files={}
    for record in (ROOT/'SHA256SUMS').read_text(encoding='utf8').splitlines():
        digest,name=record.split('  ',1)
        target=(ROOT/name).resolve()
        if ROOT not in target.parents or name in files:raise ValueError(name)
        if hashlib.sha256(target.read_bytes()).hexdigest()!=digest:raise ValueError('Digest mismatch: '+name)
        files[name]=digest
    def run(script,*args):
        subprocess.run([sys.executable,'-B',str(ROOT/'scripts'/script),*args],cwd=ROOT,check=True)
    run('recompute.py')
    run('check_lab.py')
    run('check_lab.py','results/ssh-repeat.json')
    subprocess.run([sys.executable,'-B',str(ROOT/'history'/'check.py')],cwd=ROOT,check=True)
    study=ROOT/'studies'/'ssh-sensitivity'
    subprocess.run([sys.executable,'-I','-B',str(study/'verify.py')],cwd=study,check=True)
    for dataset in ('pairs.csv','windows.csv'):
        assert (ROOT/'data'/dataset).read_bytes()==(study/'data'/dataset).read_bytes(),dataset
    rows=json.loads((ROOT/'results'/'windows-replay.json').read_text())['runs']
    assert len({r['run'] for r in rows})==2
    assert all(r['checks']==155 and r['counterexamples']==1 and
               r['streamFamilies']==[4,6] for r in rows)
    tests=(ROOT/'results'/'data-lanes.txt').read_text()
    for name in ('TestDataLinksConcurrentUseAndRevocation','TestDataLinkDenyFirst',
                 'TestDataLinkRevokedDuringOpen','TestDataTransportReplacement'):
        assert tests.count('--- PASS: '+name+' ')==3
    events=json.loads((ROOT/'results'/'policy.json').read_text())['server']
    assert len(events)==10 and events['foreign_route']['result']=='route-drift'
    assert events['lost_ack']['result']==['confirmed']*3
    print('OK:',len(files),'file digests and bundled results. See REPRODUCE.md for original-source tests.')


if __name__=='__main__': verify()
