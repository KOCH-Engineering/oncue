# Generates an original OnCue demo arrangement of "Jingle Bells" (J. L. Pierpont, 1857 – public domain)
# for B-flat trumpet, showcasing the player's features.
import xml.etree.ElementTree as ET
DIV=12
DUR={'w':48,'h.':36,'h':24,'q.':18,'q':12,'8.':9,'8':6,'16':3}
TYPE={'w':'whole','h.':'half','h':'half','q.':'quarter','q':'quarter','8.':'eighth','8':'eighth','16':'16th'}
STEPS={'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}
score=ET.Element('score-partwise',version='4.0')
w=ET.SubElement(score,'work'); ET.SubElement(w,'work-title').text='Jingle Bells – OnCue demo'
ident=ET.SubElement(score,'identification'); ET.SubElement(ident,'creator',type='composer').text='James Lord Pierpont (1857)'
ET.SubElement(ident,'creator',type='arranger').text='OnCue demo-arrangement · KOCH Engineering'
pl=ET.SubElement(score,'part-list'); sp=ET.SubElement(pl,'score-part',id='P1'); ET.SubElement(sp,'part-name').text='1. Trompet (B♭)'
part=ET.SubElement(score,'part',id='P1')
mnum=[0]
def pitch(n,p):
    step=p[0]; acc=0; rest=p[1:]
    while rest and rest[0] in '#b': acc+=1 if rest[0]=='#' else -1; rest=rest[1:]
    pe=ET.SubElement(n,'pitch'); ET.SubElement(pe,'step').text=step
    if acc: ET.SubElement(pe,'alter').text=str(acc)
    ET.SubElement(pe,'octave').text=rest
def direction(m,words=None,dyn=None,tempo=None,reh=None,place='above'):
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
        if tok.startswith('t:'):  # eighth-note triplet
            ps=tok[2:].split(',')
            for i,p in enumerate(ps):
                n=ET.SubElement(m,'note'); pitch(n,p); ET.SubElement(n,'duration').text='4'; ET.SubElement(n,'voice').text='1'; ET.SubElement(n,'type').text='eighth'
                tm=ET.SubElement(n,'time-modification'); ET.SubElement(tm,'actual-notes').text='3'; ET.SubElement(tm,'normal-notes').text='2'
                if i in (0,2): no=ET.SubElement(n,'notations'); ET.SubElement(no,'tuplet',type='start' if i==0 else 'stop',bracket='yes')
            continue
        grace=tok.startswith('g:'); cue=tok.startswith('c:')
        if grace or cue: tok=tok[2:]
        flags=''
        while tok[-1] in '~!>.' and not tok.endswith('q.') and not tok.endswith('h.') and not tok.endswith('8.'):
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
        if d in ('h.','q.','8.'): ET.SubElement(n,'dot')
        nots=[]
        if p!='r' and any(f in flags for f in '~!>'):
            no=ET.SubElement(n,'notations')
            if '~' in flags: ET.SubElement(no,'tied',type='start')
            if '!' in flags: ET.SubElement(no,'fermata',type='upright')
            if '>' in flags: ar=ET.SubElement(no,'articulations'); ET.SubElement(ar,'accent')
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
# ---------------- the arrangement (written pitch, G major = concert F) ----------------
bar(['D4:8','D4:8'],attrs={'div':1,'key':1,'time':'4/4','clef':1},implicit=True,
    dirs=[dict(words='Allegro',tempo=138),dict(dyn='mf')])
V=[['D4:q','B4:q','A4:q','G4:q'],['D4:h.','D4:8','D4:8'],['D4:q','B4:q','A4:q','G4:q'],['E4:w'],
   ['E4:q','C5:q','B4:q','A4:q'],['F#4:w'],['D5:q','D5:q','C5:q','A4:q'],['B4:h','r:q','D4:8','D4:8'],
   ['D4:q','B4:q','A4:q','G4:q'],['D4:h.','D4:8','D4:8'],['D4:q','B4:q','A4:q','G4:q'],['E4:h.','E4:q'],
   ['E4:q','C5:q','B4:q','A4:q'],['D5:q','D5:q','D5:q','D5:q'],['E5:q','D5:q','C5:q','A4:q'],['G4:h','r:h']]
for i,t in enumerate(V): bar(t,dirs=[dict(reh='A')] if i==0 else [])
bar(['R:4'],mr=2,dirs=[dict(reh='B',words='Tutti')]); bar(['R:4'])
bar(['c:B4:q','c:B4:q','c:B4:h'],dirs=[dict(words='Fl.')])
C=[['B4:q>','B4:q','B4:h'],['B4:q','B4:q','B4:h'],['B4:q','D5:q','G4:q.','A4:8'],['B4:w'],
   ['C5:q','C5:q','C5:q.','C5:8'],['C5:q','B4:q','B4:q','B4:8','B4:8'],['B4:q','A4:q','G#4:q','A4:q'],['A4:h','D5:h'],
   ['B4:q','B4:q','B4:h'],['B4:q','B4:q','B4:h'],['B4:q','D5:q','G4:q.','A4:8'],['B4:w'],
   ['C5:q','C5:q','C5:q','C5:q'],['C5:q','B4:q','B4:q','t:B4,C5,B4'],['g:C#5:16','D5:q','D5:q','C5:q','A4:q'],['G4:h','r:h']]
for i,t in enumerate(C): bar(t,dirs=[dict(reh='C',words='“Jingle bells”'),dict(dyn='f')] if i==0 else [])
bar(['R:2'],attrs={'time':'2/4'},dirs=[dict(words='Break')])
bar(['R:4'],attrs={'time':'4/4'},mr=4,dirs=[dict(reh='D')]); bar(['R:4']); bar(['R:4']); bar(['R:4'])
S=[['B4:8','B4:8','B4:q','B4:8','B4:8','B4:q'],['B4:8','D5:8','G4:8','A4:8','B4:h'],
   ['C5:8','C5:8','C5:8','C5:8','C5:8','B4:8','B4:q'],['B4:8','A4:8','A4:8','B4:8','A4:q','D5:q'],
   ['t:B4,C5,B4','t:A4,B4,A4','G4:h'],['r:q','D5:h.~'],['D5:h','r:h']]
for i,t in enumerate(S): bar(t,dirs=[dict(words='Easy Swing',tempo=None),dict(dyn='mp')] if i==0 else [])
W=[['C#5:q','C#5:q','C#5:q'],['C#5:h.'],['C#5:q','E5:q','A4:q'],['B4:q','C#5:h'],
   ['D5:q','D5:q','D5:q'],['D5:q','C#5:q','C#5:q'],['E5:q','E5:q','D5:q'],['B4:h.']]
for i,t in enumerate(W): bar(t,attrs={'key':3,'time':'3/4'} if i==0 else None,dirs=[dict(words='Light Waltz'),dict(dyn='mp')] if i==0 else [])
F=[['C#5:q>','C#5:q','C#5:h'],['C#5:q','C#5:q','C#5:h'],['C#5:q','E5:q','A4:q.','B4:8'],['C#5:w'],
   ['D5:q','D5:q','D5:q','D5:q'],['D5:q','C#5:q','C#5:q','t:C#5,D5,C#5'],['E5:q','E5:q','D5:q','B4:q'],['A4:w!>']]
for i,t in enumerate(F): bar(t,attrs={'time':'4/4'} if i==0 else None,dirs=[dict(words='Brightly – Finale'),dict(dyn='ff')] if i==0 else [])
last=part.findall('measure')[-1]; bl=ET.SubElement(last,'barline',location='right'); ET.SubElement(bl,'bar-style').text='light-heavy'
for m in part.findall('measure'):  # words next to a rehearsal box start at beat 2, so they don't overlap it
    if m.find('direction/direction-type/rehearsal') is None: continue
    for d in [d for d in m.findall('direction') if d.find('direction-type/words') is not None]:
        notes=m.findall('note')
        if len(notes)>1: m.remove(d); m.insert(list(m).index(notes[1]),d)
ET.ElementTree(score).write('/home/claude/demo/demo.musicxml',encoding='UTF-8',xml_declaration=True)
print('measures',len(part.findall('measure')))
