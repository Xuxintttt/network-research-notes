"""Reuse the two earlier typesetting helpers (see README)."""
from pathlib import Path
import json,os,sys
from datetime import datetime,timezone
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'layout'))
import typeset as t
import art

def plot():
    vals=json.loads((root/'sensitivity.json').read_text())['contrast']
    a=art.Chart('boundary','四种差分尺度与 8、9 条连接的成本分界')
    x=lambda s: 116+310*s
    a.label(7,13,'取样方法',9.8,'start')
    a.label(x(.72),13,'0.720 分界',10.0,bold=True)
    a.label(470,13,'条件解',9.8,'end')
    a.line(5,21,474,21,.6)
    a.line(x(.72),23,x(.72),127,.8,True)
    for i,(s,k) in enumerate([('只留 P1 与 I1','strict_P1'),('只留 P2 与 I1','strict_P2'),
                              ('原稿严格口径','strict_both'),('四组按起点重分','start_both')]):
        row=vals[k]
        v=row['contrast_s']
        y=36+25*i
        a.label(7,y+3,s,10.5,'start',i==2)
        a.line(113,y,400,y,.3,True)
        a.dot(x(v),y,3,i==2)
        a.label(x(v)-8 if v<.8 else x(v)+8,y-3,f'{v:.6f}',9.7,'end' if v<.8 else 'start',i==2)
        a.label(451,y+3,str(row['model_m_at_10ms'][0]),11,bold=i==2)
    a.line(x(0),129,x(.92),129)
    for i in range(5):
        a.line(x(i/5),129,x(i/5),133)
        a.label(x(i/5),145,f'{i/5:.1f}',9.8)
    a.label(462,145,'秒',9,'end')
    return a

def sessions():
    first=json.loads((root/'timing-summary.json').read_text(encoding='utf8'))
    second=json.loads((root/'repeat-summary.json').read_text(encoding='utf8'))
    a=art.Chart('sessions','各轮相对独立预热传输的平均耗时差')
    def x(v):return 115+(v+1)*56
    a.label(5,13,'相对独立预热',9.8,'start')
    a.label(470,13,'每点一个下载区组，横轴为毫秒',9.7,'end')
    a.line(5,20,474,20)
    for i in range(-1,6):
        a.line(x(i),23,x(i),131,.7 if not i else .35,bool(i))
        a.label(x(i),145,str(i),9.5)
    for i,(label,data,key) in enumerate([
        ('共享 / 初测',first,'shared_minus_separate'),
        ('共享 / 复验',second,'shared_minus_separate'),
        ('新建 / 初测',first,'cold_minus_separate'),
        ('新建 / 复验',second,'cold_minus_separate')]):
        yy=35+26*i
        values=data[key]['all_block_means_ms']
        a.label(5,yy+3,label,10.6,'start')
        a.line(112,yy,451,yy,.3,True)
        for j,v in enumerate(values):
            assert -1<v<5
            a.dot(x(v),yy+(j-5.5)*1.6,1.8,i%2==0)
    a.line(111,131,454,131)
    return a

def main():
    art.ROOT=root
    os.environ['SOURCE_DATE_EPOCH']=str(int(datetime(2026,12,29,tzinfo=timezone.utc).timestamp()))
    text=(root/'review.md').read_text(encoding='utf8')
    t.SOURCE=text
    t.ROOT=root
    for graph in [plot()]+([sessions()] if 'figures/sessions.svg' in text else []):
        graph.save()
        t.ART[graph.num]=graph
        t.EXTRA+=''.join(e[3] for e in graph.ops if e[0]=='text')
    t.allpages=[('S',p.strip()) for p in text.split('<!-- page -->')]
    t.fonts()
    for i,(_,p) in enumerate(t.allpages):
        print(i+1,'bottom',round(t.layout(None,i,p),1))
    t.book('sensitivity.pdf',t.allpages)

if __name__=='__main__':main()
