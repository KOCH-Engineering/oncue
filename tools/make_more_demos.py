# More OnCue demos: original arrangements of public-domain melodies (written pitch for B-flat trumpet)
import sys; sys.path.insert(0, __import__('os').path.dirname(__file__))
import demolib as L
from demolib import bar

# ---------- When the Saints Go Marching In (traditional) – swing, multirest, cues ----------
L.new('When the Saints Go Marching In – OnCue demo', 'Traditionel (amerikansk)', '1. Trompet (B♭)')
bar(['G4:q', 'B4:q', 'C5:q'], attrs={'div': 1, 'key': 1, 'time': '4/4', 'clef': 1}, implicit=True,
    dirs=[dict(words='Moderato', tempo=104), dict(dyn='mf')])
A = [['D5:w'], ['r:q', 'G4:q', 'B4:q', 'C5:q'], ['D5:w'], ['r:q', 'G4:q', 'B4:q', 'C5:q'],
     ['D5:h', 'B4:h'], ['G4:h', 'B4:h'], ['A4:w'], ['r:q', 'B4:q', 'B4:q', 'A4:q'],
     ['G4:h.', 'B4:q'], ['D5:h', 'D5:q', 'C5:q~'], ['C5:w'], ['r:q', 'B4:q', 'C5:q', 'D5:q'],
     ['B4:h', 'G4:h'], ['A4:h', 'A4:h'], ['G4:h', 'r:h']]
for i, t in enumerate(A): bar(t, dirs=[dict(reh='A')] if i == 0 else [])
bar(['R:4'], mr=3, dirs=[dict(reh='B', words='Klarinet-solo')]); bar(['R:4']); bar(['R:4'])
bar(['c:D5:q', 'c:B4:q', 'c:G4:q', 'c:A4:q'], dirs=[dict(words='Kl.')])
B = [['r:q', 'G4:8', 'B4:8', 'C5:q', 'D5:8', 'D5:8~'], ['D5:h.', 'r:q'], ['r:q', 'G4:8', 'B4:8', 'C5:q', 'D5:8', 'E5:8~'],
     ['E5:h', 'D5:h'], ['r:q', 'G4:8', 'B4:8', 'C5:8', 'D5:8', 'B4:8', 'G4:8'], ['B4:8', 'A4:8', 'G4:8', 'B4:8~', 'B4:h'],
     ['A4:h.', 'r:q'], ['r:q', 't:B4,C5,B4', 'A4:q', 'G4:q'], ['G4:h', 'r:8', 'G4:8', 'B4:8', 'D5:8~'],
     ['D5:q', 'D5:8', 'C5:8~', 'C5:h'], ['r:q', 'B4:8', 'C5:8', 'D5:q', 'E5:q>'], ['D5:8', 'B4:8', 'G4:8', 'B4:8~', 'B4:h'],
     ['A4:q.', 'A4:8', 'D5:q>', 'C5:q'], ['B4:h', 'A4:h'], ['G4:w!>']]
for i, t in enumerate(B):
    bar(t, dirs=[dict(reh='C', words='Swing – alle'), dict(dyn='f')] if i == 0 else [])
print('saints', L.save('app/static/demos/saints.musicxml'))

# ---------- Menuet i G (Anna Magdalena Bachs nodebog, 1725) – 3/4, written in C for trumpet ----------
L.new('Menuet i G – OnCue demo', 'J. S. Bach / Chr. Petzold (Anna Magdalena Bachs nodebog, 1725)', '1. Trompet (B♭)'); L.mnum[0] = 1
MA = [['G4:q', 'C4:8', 'D4:8', 'E4:8', 'F4:8'], ['G4:q', 'C4:q', 'C4:q'], ['A4:q', 'F4:8', 'G4:8', 'A4:8', 'B4:8'],
      ['C5:q', 'C4:q', 'C4:q'], ['F4:q', 'G4:8', 'F4:8', 'E4:8', 'D4:8'], ['E4:q', 'F4:8', 'E4:8', 'D4:8', 'C4:8'],
      ['B3:q', 'C4:8', 'D4:8', 'E4:8', 'C4:8']]
end1 = [['D4:h.']]
end2 = [['D4:q', 'E4:8', 'D4:8', 'C4:8', 'B3:8'], ['C4:h.']]
for i, t in enumerate(MA + end1):
    bar(t, attrs={'div': 1, 'key': 0, 'time': '3/4', 'clef': 1} if i == 0 else None,
        dirs=[dict(words='Menuet', tempo=112), dict(reh='A'), dict(dyn='mp')] if i == 0 else [])
for i, t in enumerate(MA[:6] + [['D4:q', 'E4:8', 'D4:8', 'C4:8', 'B3:8']] + [['C4:h.']]):
    bar(t)
MB = [['E5:q', 'C5:8', 'D5:8', 'E5:8', 'C5:8'], ['D5:q', 'G4:8', 'A4:8', 'B4:8', 'G4:8'], ['C5:q', 'A4:8', 'B4:8', 'C5:8', 'G4:8'],
      ['F#4:q', 'E4:8', 'F#4:8', 'D4:q'], ['D4:8', 'E4:8', 'F#4:8', 'G4:8', 'A4:8', 'B4:8'], ['C5:q', 'B4:q', 'A4:q'],
      ['B4:q', 'D4:q', 'F#4:q'], ['G4:h.']]
for i, t in enumerate(MB): bar(t, dirs=[dict(reh='B'), dict(dyn='mf')] if i == 0 else [])
for i, t in enumerate(MA[:6] + end2):
    bar(t, dirs=[dict(reh='C', words='Temaet igen'), dict(dyn='p')] if i == 0 else [])
# final bar: fermata on the last note
L.part.findall('measure')[-1].findall('note')[-1].append(L.ET.fromstring('<notations><fermata type="upright"/></notations>'))
print('menuet', L.save('app/static/demos/menuet.musicxml'))

# ---------- Ode til glæden (Beethoven, 1824) – a 2nd part: rest with cues, then harmony ----------
L.new('Ode til glæden – OnCue demo', 'Ludwig van Beethoven (9. symfoni, 1824)', '2. Trompet (B♭)'); L.mnum[0] = 1
mel = [['E4:q', 'E4:q', 'F4:q', 'G4:q'], ['G4:q', 'F4:q', 'E4:q', 'D4:q'], ['C4:q', 'C4:q', 'D4:q', 'E4:q'], ['E4:q.', 'D4:8', 'D4:h'],
       ['E4:q', 'E4:q', 'F4:q', 'G4:q'], ['G4:q', 'F4:q', 'E4:q', 'D4:q'], ['C4:q', 'C4:q', 'D4:q', 'E4:q'], ['D4:q.', 'C4:8', 'C4:h']]
up = lambda t: [x.replace('4:', '5:') for x in t]      # cues written an octave up, as the 1st part sounds
bar(['R:4'], attrs={'div': 1, 'key': 0, 'time': '4/4', 'clef': 1}, mr=4,
    dirs=[dict(words='Allegro assai', tempo=120), dict(reh='A', words='1. stemme')])
bar(['R:4']); bar(['R:4']); bar(['R:4'])
bar(['c:' + x for x in up(mel[4])], dirs=[dict(words='1. tpt.')]); bar(['c:' + x for x in up(mel[5])])
bar(['c:' + x for x in up(mel[6])]); bar(['c:D5:q.', 'c:C5:8', 'r:h'])
harm = [['C4:q', 'C4:q', 'D4:q', 'E4:q'], ['E4:q', 'D4:q', 'C4:q', 'B3:q'], ['A3:q', 'A3:q', 'B3:q', 'C4:q'], ['C4:q.', 'B3:8', 'B3:h'],
        ['C4:q', 'C4:q', 'D4:q', 'E4:q'], ['E4:q', 'D4:q', 'C4:q', 'B3:q'], ['A3:q', 'A3:q', 'B3:q', 'C4:q'], ['B3:q.', 'G3:8', 'G3:h'],
        ['B3:q', 'B3:q', 'C4:q', 'A3:q'], ['B3:q', 'C4:8', 'D4:8', 'C4:q', 'A3:q'], ['B3:q', 'C4:8', 'D4:8', 'C4:q', 'B3:q'],
        ['A3:q', 'B3:q', 'G3:h'],
        ['C4:q', 'C4:q', 'D4:q', 'E4:q'], ['E4:q', 'D4:q', 'C4:q', 'B3:q'], ['A3:q', 'A3:q', 'B3:q', 'C4:q'], ['B3:q.', 'G3:8', 'G3:h!']]
for i, t in enumerate(harm):
    d = [dict(reh='B', words='2. stemme – tutti'), dict(dyn='mf')] if i == 0 else [dict(reh='C'), dict(dyn='f')] if i == 8 else []
    bar(t, dirs=d)
print('ode', L.save('app/static/demos/ode.musicxml'))
