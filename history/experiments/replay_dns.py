"""Offline three-way regression test. Only accepts the two pinned public release archives.
Usage: python replay_dns.py VERSION473.zip VERSION474.zip [go-binary]
Creates temporary source copies, uses no credentials and never installs Solo.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE=Path(__file__).resolve().parent
PINS={
 '4.7.3':'572257114016e8656f99beeee01c176b885ae8fa119fd924d3a8ffe600ec7fa6',
 '4.7.4':'1c70119681100271dd4e397c8daad9615f6875a177a26c34c3d39886a1a8d622'
}


def unpack(archive,version,base):
    data=Path(archive).read_bytes()
    if hashlib.sha256(data).hexdigest()!=PINS[version]:
        raise ValueError('Expected the v'+version+' release Source.zip')
    import io
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for key in z.namelist():
            prefix='Source/gateway/'
            if not key.startswith(prefix) or key.endswith('/'):continue
            dest=(base/key[len(prefix):]).resolve()
            if base not in dest.parents:raise ValueError(key)
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(z.read(key))


def run(go,base,pattern,overlay=None):
    env=dict(os.environ,GOTOOLCHAIN='local',GOENV='off',GOFLAGS='',GOWORK='off',
             GOPROXY='off',GOSUMDB='off',CGO_ENABLED='0',GOTELEMETRY='off')
    args=[go,'test','-mod=vendor','-buildvcs=false','-parallel=8','-count=3','-timeout=150s','-v']
    if overlay:args+=['-overlay='+str(overlay)]
    args+=['-run',pattern,'.']
    p=subprocess.run(args,env=env,cwd=base,capture_output=True,encoding='utf8',timeout=300)
    if p.returncode:raise RuntimeError(p.stdout[-3500:]+'\n'+p.stderr[-500:])
    rows=[]
    for name,limit,answer,elapsed,remain,n in re.findall(
          r'RESULT case=(\w+) budget_ms=(\d+) outcome=(\w+) elapsed_ms=(\d+) second_ms=(\d+) calls=(\d+)',p.stdout):
        rows.append(dict(case=name,limit_ms=int(limit),answer=answer,elapsed_ms=int(elapsed),
                         second_attempt_remaining_ms=int(remain),calls=int(n)))
    return rows,p.stdout


def main():
    if len(sys.argv) not in (3,4):raise SystemExit(__doc__)
    go=str(Path(sys.argv[3]).resolve()) if len(sys.argv)==4 else shutil.which('go')
    if not go:raise SystemExit("Go 1.27.x required")
    info=subprocess.check_output([go,'version'],text=True,env=dict(os.environ,GOTOOLCHAIN='local')).strip()
    with tempfile.TemporaryDirectory(prefix='solo-control-replay-') as tmp:
        root=Path(tmp).resolve()
        prev,new=root/'old',root/'new'
        unpack(sys.argv[1],'4.7.3',prev)
        unpack(sys.argv[2],'4.7.4',new)
        shutil.copyfile(HERE/'incident_diagnostic_test.go',prev/'incident_diagnostic_test.go')
        old,log=run(go,prev,'^(TestIncidentDoH|TestDNSControlSecondTrySurvivesFiveSeconds)$')
        if log.count('--- PASS: TestDNSControlSecondTrySurvivesFiveSeconds ')!=3:
            raise RuntimeError('Missing historical short-retry control')
        # Keep the outer query argument at 8 s. The diagnostic hook simulates dig,
        # it is not a real dig invocation. Change only the inner deadline in this arm.
        file=prev/'dns_check.go'
        expr='const dnsReplyBudget = 7 * time.Second'
        outer='const controlSeconds = int(dnsReplyBudget/time.Second) + 1'
        text=file.read_text(encoding='utf8')
        if text.count(expr)!=1 or text.count(outer)!=1:raise ValueError('source mismatch')
        change=root/'control.go'
        change.write_text(text.replace(expr,expr.replace('7','9')).replace(outer,'const controlSeconds = 8'),encoding='utf8')
        overlay=root/'overlay.json'
        overlay.write_text(json.dumps({'Replace':{str(file):str(change)}}),encoding='utf8')
        trial,_=run(go,prev,'^TestIncidentDoH$/^second_try_3s$',overlay)
        current,log=run(go,new,'^(TestControlTimeoutMatrix|TestOrdinaryDNSBudgetAndAmbiguity)$')
        if log.count('--- PASS: TestOrdinaryDNSBudgetAndAmbiguity ')!=3:
            raise RuntimeError('Missing ordinary-query checks')
    arms={'v4.7.3':old,'v4.7.3-inner-9s-only':trial,'v4.7.4':current}
    for name,rows in arms.items():
        target=[r for r in rows if r['case']=='second_try_3s']
        expected='SERVFAIL' if name=='v4.7.3' else 'NOERROR'
        if len(rows)!=(3 if name.endswith('only') else 21) or len(target)!=3 or any(r['answer']!=expected for r in target):
            raise RuntimeError('Unexpected result for '+name)
    print(json.dumps(dict(go=info,iterations_per_case=3,network='mock transport + simulated dig',
                          historical_short_retry_passes=3,ordinary_budget_tests_passed=3,arms=arms),
                     indent=2,sort_keys=True))


if __name__=='__main__': main()
