# Helpers for writing OnCue demo arrangements as MusicXML
import xml.etree.ElementTree as ET
DIV=24
DUR={'w':96,'h.':72,'h':48,'q.':36,'q':24,'8.':18,'8':12,'16.':9,'16':6,'32':3}
TYPE={'w':'whole','h.':'half','h':'half','q.':'quarter','q':'quarter','8.':'eighth','8':'eighth','16.':'16th','16':'16th','32':'32nd'}
TUP={'t':(8,'eighth'),'t4':(16,'quarter'),'t16':(4,'16th')}  # triplets: eighth, quarter, 16th
STEPS={'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}
score=part=None; mnum=[0]
def new(title,composer,partname,arranger='OnCue demo-arrangement · KOCH Engineering'):
    global score,part,_prev_tied
    score=ET.Element('score-partwise',version='4.0')
    w=ET.SubElement(score,'work'); ET.SubElement(w,'work-title').text=title
    ident=ET.SubElement(score,'identification'); ET.SubElement(ident,'creator',type='composer').text=composer
    ET.SubElement(ident,'creator',type='arranger').text=arranger
    pl=ET.SubElement(score,'part-list'); sp=ET.SubElement(pl,'score-part',id='P1'); ET.SubElement(sp,'part-name').text=partname
    part=ET.SubElement(score,'part',id='P1'); mnum[0]=0; _prev_tied=set()
def save(path):
    for m in part.findall('measure'):
        if m.find('direction/direction-type/rehearsal') is None: continue
        for d in [d for d in m.findall('direction') if d.find('direction-type/words') is not None]:
            notes=m.findall('note')
            if len(notes)>1: m.remove(d); m.insert(list(m).index(notes[max(1,len(notes)//2)]),d)  # mid-bar, clear of the box
    last=part.findall('measure')[-1]; bl=ET.SubElement(last,'barline',location='right'); ET.SubElement(bl,'bar-style').text='light-heavy'
    ET.ElementTree(score).write(path,encoding='UTF-8',xml_declaration=True)
    return len(part.findall('measure'))

def pitch(n,p):
    step=p[0]; acc=0; rest=p[1:]
    while rest and rest[0] in '#b': acc+=1 if rest[0]=='#' else -1; rest=rest[1:]
    pe=ET.SubElement(n,'pitch'); ET.SubElement(pe,'step').text=step
    if acc: ET.SubElement(pe,'alter').text=str(acc)
    ET.SubElement(pe,'octave').text=rest
def direction(m,words=None,dyn=None,tempo=None,reh=None,place='above',wedge=None):
    if wedge:
        d=ET.SubElement(m,'direction',placement='below'); ET.SubElement(ET.SubElement(d,'direction-type'),'wedge',type=wedge)
        if not (words or dyn or tempo or reh): return
    if reh:  # rehearsal mark in its own direction, so the renderer shows it next to any words
        dr=ET.SubElement(m,'direction',placement='above'); ET.SubElement(ET.SubElement(dr,'direction-type'),'rehearsal').text=reh
        if not (words or dyn or tempo): return
    d=ET.SubElement(m,'direction',placement=place if not dyn else 'below'); dt=ET.SubElement(d,'direction-type')
    if words: ET.SubElement(dt,'words').text=words
    if dyn: dd=ET.SubElement(dt,'dynamics'); ET.SubElement(dd,dyn)
    if tempo: ET.SubElement(d,'sound',tempo=str(tempo))
def measure(tokens,attrs=None,implicit=False,mr=None,dirs=()):
    m=ET.SubElement(part,'measure',number=str(mnum[0])); 
    if implicit: m.set('implicit','yes')
    mnum[0]+=1
    if attrs or mr:
        a=ET.SubElement(m,'attributes')
        if attrs:
            if 'div' in attrs: ET.SubElement(a,'divisions').text=str(DIV)
            if 'key' in attrs: k=ET.SubElement(a,'key'); ET.SubElement(k,'fifths').text=str(attrs['key'])
            if 'time' in attrs: t=ET.SubElement(a,'time'); b,bt=attrs['time'].split('/'); ET.SubElement(t,'beats').text=b; ET.SubElement(t,'beat-type').text=bt
            if 'clef' in attrs: c=ET.SubElement(a,'clef'); ET.SubElement(c,'sign').text='G'; ET.SubElement(c,'line').text='2'
        if mr: ms=ET.SubElement(a,'measure-style'); ET.SubElement(ms,'multiple-rest').text=str(mr)
    for kw in dirs: direction(m,**kw)
    tied=set()
    for tok in tokens:
        if tok.startswith('R:'):  # whole-bar rest of given length in quarters
            n=ET.SubElement(m,'note'); r=ET.SubElement(n,'rest',measure='yes'); ET.SubElement(n,'duration').text=str(int(float(tok[2:])*DIV)); continue
        if tok.split(':')[0] in TUP and ',' in tok:  # triplet group, e.g. t:C5,D5,E5  t4:...  t16:...
            kind,ps=tok.split(':',1); du,ty=TUP[kind]; ps=ps.split(',')
            for i,p in enumerate(ps):
                n=ET.SubElement(m,'note')
                if p=='r': ET.SubElement(n,'rest')
                else: pitch(n,p)
                ET.SubElement(n,'duration').text=str(du); ET.SubElement(n,'voice').text='1'; ET.SubElement(n,'type').text=ty
                tm=ET.SubElement(n,'time-modification'); ET.SubElement(tm,'actual-notes').text='3'; ET.SubElement(tm,'normal-notes').text='2'
                if i in (0,len(ps)-1): no=ET.SubElement(n,'notations'); ET.SubElement(no,'tuplet',type='start' if i==0 else 'stop',bracket='yes')
            continue
        grace=tok.startswith('g:'); cue=tok.startswith('c:')
        if grace or cue: tok=tok[2:]
        flags=''
        while tok[-1] in '~!>^':
            flags+=tok[-1]; tok=tok[:-1]
        p,d=tok.split(':')
        n=ET.SubElement(m,'note')
        if grace: ET.SubElement(n,'grace',slash='yes')
        if cue: ET.SubElement(n,'cue')
        if p=='r': ET.SubElement(n,'rest')
        else: pitch(n,p)
        if not grace: ET.SubElement(n,'duration').text=str(DUR[d])
        if p!='r' and p in tied: ET.SubElement(n,'tie',type='stop'); tied.discard(p)
        if '~' in flags: ET.SubElement(n,'tie',type='start'); tied.add(p)
        ET.SubElement(n,'voice').text='1'
        ty=ET.SubElement(n,'type'); ty.text='16th' if grace else TYPE[d]
        if cue: ty.set('size','cue')
        if d.endswith('.'): ET.SubElement(n,'dot')
        nots=[]
        if p!='r' and any(f in flags for f in '~!>^'):
            no=ET.SubElement(n,'notations')
            if '~' in flags: ET.SubElement(no,'tied',type='start')
            if '!' in flags: ET.SubElement(no,'fermata',type='upright')
            if '>' in flags or '^' in flags:
                ar=ET.SubElement(no,'articulations')
                if '>' in flags: ET.SubElement(ar,'accent')
                if '^' in flags: ET.SubElement(ar,'staccato')
    return m
# carry ties across bars
_prev_tied=set()
def bar(tokens,**kw):
    global _prev_tied
    m=measure(tokens,**kw)
    # add tie-stop to first matching note if the previous bar tied into this one
    for n in m.findall('note'):
        pe=n.find('pitch')
        if pe is None: continue
        key=pe.findtext('step')+('#' if pe.findtext('alter')=='1' else 'b' if pe.findtext('alter')=='-1' else '')+pe.findtext('octave')
        if key in _prev_tied:
            t=ET.Element('tie',type='stop'); n.insert(list(n).index(n.find('duration'))+1,t)
            no=n.find('notations'); no=no if no is not None else ET.SubElement(n,'notations'); ET.SubElement(no,'tied',type='stop'); _prev_tied.discard(key)
        break
    _prev_tied=set()
    last=[n for n in m.findall('note') if n.find('pitch') is not None]
    if last and any(t.get('type')=='start' for t in last[-1].findall('tie')):
        pe=last[-1].find('pitch'); _prev_tied={pe.findtext('step')+('#' if pe.findtext('alter')=='1' else 'b' if pe.findtext('alter')=='-1' else '')+pe.findtext('octave')}
    return m
