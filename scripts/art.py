"""The same drawing instructions produce SVG for GitHub and vectors in the PDF."""
from pathlib import Path
from xml.sax.saxutils import escape
from math import atan2, cos, sin

ROOT=Path(__file__).resolve().parents[1]
class Chart:
    height=157
    def __init__(self,num,title):
        self.num=num
        self.title=title
        self.ops=[]
    def label(self,x,y,s,sz=10,anchor='middle',bold=False):
        self.ops.append(('text',x,y,s,sz,anchor,bold))
    def line(self,x,y,X,Y,w=.65,dashed=False):
        self.ops.append(('line',x,y,X,Y,w,dashed))
    def dot(self,x,y,r=2.7,fill=True):
        self.ops.append(('dot',x,y,r,fill))
    def arrow(self,x,y,X,Y):
        self.line(x,y,X,Y,.9)
        theta=atan2(Y-y,X-x)
        for d in (-.45,.45):self.line(X,Y,X-5*cos(theta+d),Y-5*sin(theta+d),.9)
    def draw(self,c,L,y0,parts,draw,width):
        if c is None:return
        c.saveState()
        c.translate(L,y0)
        for kind,*p in self.ops:
            if kind=='text':
                x,y,s,sz,anchor,bold=p
                row=parts(s,sz,bold)
                shift={'middle':.5,'end':1,'start':0}[anchor]*width(row)
                draw(c,x-shift,-y,row)
            elif kind=='line':
                x,y,X,Y,w,d=p
                c.setLineWidth(w)
                c.setDash([2,3] if d else [])
                c.line(x,-y,X,-Y)
            else:
                x,y,r,f=p
                c.setDash([])
                c.setLineWidth(.9)
                c.setFillGray(0 if f else 1)
                c.circle(x,-y,r,stroke=1,fill=1)
                c.setFillGray(0)
        c.restoreState()
    def save(self):
        svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 157" width="960" height="314">',
             f'<title>{self.title}</title><rect width="480" height="157" fill="white"/>']
        for kind,*p in self.ops:
            if kind=='text':
                x,y,s,sz,a,b=p
                svg.append(f'<text x="{x}" y="{y}" font-family="Noto Serif SC,Songti SC,serif" font-size="{sz}" text-anchor="{a}" font-weight="{650 if b else 400}">{escape(s)}</text>')
            elif kind=='line':
                x,y,X,Y,w,d=p
                dash=' stroke-dasharray="2,3"' if d else ''
                svg.append(f'<line x1="{x:.3f}" x2="{X:.3f}" y1="{y:.3f}" y2="{Y:.3f}" stroke="black" stroke-width="{w}"{dash}/>')
            else:
                x,y,r,f=p
                svg.append(f'<circle cx="{x}" cy="{y:.3f}" r="{r}" stroke="black" fill="{"black" if f else "white"}"/>')
        svg.append('</svg>')
        (ROOT/'figures'/(self.num+'.svg')).write_text('\n'.join(svg)+'\n',encoding='utf8',newline='\n')


def costs():
    a=Chart('01','四个等长阻塞源的总成本')
    a.label(5,12,'总成本（秒）',9.6,'start')
    a.label(473,148,'连接数',9.6,'end')
    y=lambda v:127-760*(v-.98)
    for v in (1,1.04,1.08):
        a.label(36,y(v)+3,f'{v:.2f}',9,'end')
        a.line(45,y(v),460,y(v),.4,True)
    a.line(45,126,460,126)
    xy=[]
    for m in range(1,10):
        x=59+48*(m-1)
        Y=y(1-(1-1/m)**4+.08*m)
        if xy:a.line(*xy[-1],x,Y,1.05)
        xy.append((x,Y))
        a.label(x,140,str(m),10,bold=(m==5))
    for i,(x,Y) in enumerate(xy):a.dot(x,Y,3.1,i==4)
    a.label(107,25,'1.0975',9.5)
    a.label(251,99,'0.9904',10,bold=True)
    return a


def counts():
    a=Chart('02','三个阶段的规则行数')
    for x,t in zip((63,197,312,422),('阶段','配对管理','固定入口','DHCP')):
        a.label(x,18,t,10,bold=True)
    a.line(8,26,471,26)
    for i,(label,seq) in enumerate([('关闭待重连',[4,2,0]),('独占取址',[0,0,7]),('隧道态',[4,2,0])]):
        y=48+i*40
        a.label(63,y+3,label,10)
        for x,n in zip((197,312,422),seq):
            a.label(x-34,y+3,str(n),10,bold=True)
            for k in range(7):
                a.dot(x-19+8*k,y,2.45,k<n)
    a.line(8,148,471,148)
    return a


def branches(delayed=False):
    a=Chart('04' if delayed else '03','延迟观测的两个可能结果' if delayed else '确认丢失的两条可能历史')
    start='看到旧回执' if delayed else '客户端超时'
    middle=('仍在 A，必须签发','转到 B，未被察觉') if delayed else ('确认尚未到达','提交成功，回执丢失')
    end=('签发后 10 秒越界','签发即可能越界') if delayed else ('仍为 staged','已为 confirmed')
    a.label(58,81,start,11,bold=True)
    a.line(98,77,130,77)
    a.line(130,37,130,117)
    for y,t,v in zip((37,117),middle,end):
        a.arrow(130,y,163,y)
        a.label(227,y+4,t,10.5)
        a.arrow(287,y,348,y)
        a.label(408,y+4,v,10.6,bold=True)
    a.label(317,80,'签发' if delayed else '同号复核',9.4)
    a.line(279,76,292,76,.4,True)
    a.line(342,76,355,76,.4,True)
    return a


ART={a.num:a for a in (costs(),counts(),branches(),branches(True))}
if __name__=='__main__':
    for a in ART.values():a.save()
