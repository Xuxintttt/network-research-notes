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

ART={}
