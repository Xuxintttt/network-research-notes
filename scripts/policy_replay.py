"""Replay selected version-pinned functions with synthetic data. No system calls to PF/nft/systemd.
Input is a *local Git checkout with history*. The only subprocess is git show on public blobs.
"""
import ast
import contextlib
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
V3='6c7e1bd42c0252df2f53fa3f65202c2633bb2818'
V4='3fe7bc1ea6ae50217a8342c297b821d56f67bbd0'
FILES={
 (V3,'mac/policy.py'):'dd7988aed8a14a317b66d82e8cf771a182b7530246d39a50db86d258511f8c41',
 (V4,'mac/policy.py'):'a10aef8542591fc43110e311552ffcad99198773cbcf60a3ef6557df02c15c47',
 (V4,'gateway/server/policy.py'):'e245a7ff320f5edcd27169a6445ca7f20bff90204addfcc9818f9461ec8458d8'
}


def source(key):
    data=subprocess.check_output(['git','-C',sys.argv[1],'show',':'.join(key)])
    data=data.replace(b'\r\n',b'\n')
    if hashlib.sha256(data).hexdigest()!=FILES[key]:
        raise ValueError('version mismatch')
    return data


def client(ver):
    p={'__name__':'fixture'}
    exec(compile(source((ver,'mac/policy.py')),'mac/policy.py','exec'),p)
    m=dict(Endpoint='8.8.4.4',Gateway='192.168.88.1',PC='192.168.88.1',
           Mac='192.168.88.35',Mask='255.255.255.0',Nic='en3',Version='2.1.0',
           ID='1'*32,User='sample',UID=502,Key='SHA256:'+'A'*43,
           Zone='Asia/Tokyo',Original='Automatic',Management=False,
           ManagementPeer='192.168.88.42',LanBinding='f'*64,WiFiDHCP=True,_vnc_discovery=True)
    dhcp=('dhcp_message_type (uint8): ACK 0x5\nyiaddr = 192.168.88.35\n'
          'subnet_mask (ip): 255.255.255.0\nrouter (ip_mult): {192.168.88.1}\n')
    snapshot=lambda text:p['dhcp_snapshot'](m,text,m['Mac'])
    # Test only a parser of text. The extra field is opaque, never sent to a DHCP client.
    assert snapshot(dhcp)==snapshot(dhcp+'classless_static_route (opaque): synthetic\n')
    try: snapshot(dhcp.split('router (ip_mult)')[0])
    except ValueError: pass
    else: raise AssertionError('router missing')
    route=('0/1 link U utun6\n128.0/1 link U utun6\ndefault link U utun6\n'
           '8.8.4.4 192.168.88.1 UGH en3\n')
    validate=lambda s:p['route_table'](s,'utun6',m)
    assert validate(route) and not validate(route+'192.0.2/24 192.168.88.1 UG en3\n')
    out={}
    for mode in ('','dhcp','utun6'):
        rows=p['rules'](m,mode).splitlines()
        assert rows[-1]=='block drop quick all'
        assert all('no state' in s for s in rows if s.startswith('pass '))
        out[mode or 'closed']={k:sum(token in s for s in rows) for k,token in
          [('management','<mgs_win37>'),('discovery','42109'),('endpoint',m['Endpoint']),
           ('tunnel','on utun'),('dhcp','port 67 ')]}
    assert [list(v.values()) for v in out.values()]==[[4,0,2,0,0],[0,0,0,0,7],[4,2,2,2,0]]
    return dict(lines=out,extra_text_ignored=True,missing_router_rejected=True,
                added_gateway_route_rejected=True)


class Blocked(Exception):
    pass


def check(condition,reason):
    if not condition: raise Blocked(reason)


def server(scenario):
    # Extract the original decision and cleanup bodies. File and OS effects are fake.
    tree=ast.parse(source((V4,'gateway/server/policy.py')))
    wanted={'perform','rollback','preferred','service','trusted','table_rules'}
    tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in wanted]
    assert len(tree.body)==len(wanted)
    tx='1'*32
    d=dict(tx=tx,program='fixture',deadline=180,boot='first',route={'dev':'test'},exit='example')
    events=[]
    s=dict(marker=False,pending=True,table='ours',route=dict(d['route'],prefsrc='example'),
           active=True,boot='first',seconds=179,timer=True,files=['fire','route'])
    class File(PurePosixPath):
        def read_bytes(self):
            return b'changed' if scenario=='foreign_unit' and self.name=='route' else b'ours'
        def read_text(self):
            return s['boot']
        def is_file(self):
            return s['pending']
        def unlink(self):
            events.append('unlink '+self.name)
            if self.name=='pending': s['pending']=False
            else: s['files'].remove(self.name)
        def rename(self,dest):
            events.append('archive')
    def run(*a,**kw):
        events.append(' '.join(a[:3]))
        if a[:2]==('systemctl','stop'):
            if a[2]=='timer.timer': s['timer']=False
            else: s['active']=False
        elif a[:2]==('nft','delete'):
            if scenario=='delete_failure': raise Blocked('rollback-nft')
            s['table']=None
    def put(path,payload):
        assert path.name=='committed' and payload==tx.encode()
        if scenario=='slow_publish': s['seconds']=181
        s['marker']=True
        events.append('publish')
    def verify(state):
        events.append('verify_server')
        check(s['active'] and s['table']=='ours','services')
    g=dict(Blocked=Blocked,check=check,contextlib=contextlib,control=contextlib.nullcontext,
           time=SimpleNamespace(monotonic=lambda:s['seconds']),state=lambda:d,
           committed=lambda _:s['marker'],active=lambda _:s['timer'],digest=lambda _:'fixture',
           verify_server=verify,put=put,pending_file=lambda _:File('pending'),timer=lambda _:'timer',
           BASE=File('/fixture'),UNITS=File('/units'),TABLE='test',Path=File,run=run,
           units=lambda _:{'fire':b'ours','route':b'ours'},trusted=lambda _:None,
           present=lambda f:f.name in s['files'],live_table=lambda:s['table'],
           matches_table=lambda _,t:t=='ours',default_route=lambda:s['route'],
           change_route=lambda r:s.update(route=r))
    exec(compile(tree,'pinned-server','exec'),g)
    # Stub trusted only for transaction tests. No real file is opened.
    import stat
    g['stat']=stat
    trust=g['trusted']
    for links in [1,2]:
        st=SimpleNamespace(st_uid=0,st_mode=stat.S_IFREG|0o600,st_nlink=links)
        try: trust(SimpleNamespace(lstat=lambda:st))
        except Blocked: assert links==2
        else: assert links==1
    g['trusted']=lambda _:None
    g['as_ip']=lambda a:a
    rules=g['table_rules']('mgmt','egress')
    assert sum('ct state established' in x for x in rules)==2
    assert all('ct direction reply tcp sport 22' in x for x in rules if 'established' in x)
    def action(name,tid=tx):
        args=[name] if name in ('firewall','route') else [name,tid]
        try:return g['perform'](args,b'fixture')['status']
        except Blocked as e:return str(e)
    if scenario=='lost_ack':
        assert action('confirm')=='confirmed'
        s['seconds']=190
        result=[action('verify'),action('confirm'),action('expire')]
        assert result==['confirmed']*3 and events.count('publish')==1
    elif scenario=='restart_unconfirmed':
        s.update(pending=False,timer=False,active=False,table=None,boot='next',route=d['route'])
        # Simulate loss of volatile state. Explicitly ask the service predicate too.
        result=[action('firewall'),action('route'),action('verify')]
        assert result==['unconfirmed','unconfirmed','services']
    elif scenario=='stale_tx':
        result=action('confirm','2'*32)
        assert result=='tx' and not events
    elif scenario in ('exact_boundary','slow_publish'):
        if scenario=='exact_boundary': s['seconds']=180
        result=action('confirm')
        assert result==('expired' if scenario=='exact_boundary' else 'confirmed')
    else:
        if scenario=='foreign_route':s['route']={'dev':'other'}
        if scenario=='foreign_table':s['table']='changed'
        s['seconds']=181
        result=action('expire')
        assert result=={'normal':'restored','foreign_unit':'foreign','foreign_table':'foreign',
                        'foreign_route':'route-drift','delete_failure':'rollback-nft'}[scenario]
        if scenario in ('foreign_unit','foreign_table'): assert not events
        if scenario=='foreign_route': assert not s['active'] and s['table']=='ours'
        if scenario=='delete_failure': assert s['route']==d['route'] and s['table']=='ours'
    return dict(result=result,events=events,fixture_state=s)


if __name__=='__main__':
    if not __debug__: raise SystemExit("Run without -O")
    scenarios='normal lost_ack stale_tx exact_boundary slow_publish restart_unconfirmed foreign_unit foreign_table foreign_route delete_failure'.split()
    result={'mac':{v:client(v) for v in (V3,V4)},'server':{k:server(k) for k in scenarios}}
    path=ROOT/'results'/'policy.json'
    s=json.dumps(result,sort_keys=True,indent=2)+'\n'
    if '--write' in sys.argv: path.write_text(s,encoding='utf8',newline='\n')
    assert path.read_text(encoding='utf8')==s
    print('Verified two rule generators, 10 transaction scenarios and synthetic file metadata.')
