# "OnCue-etude" – an original showcase piece (no copyright issues) for B-flat trumpet, written pitch.
# Uses as many notation features as possible, to show what OnCue can read and play.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import demolib as L
from demolib import bar
OUT = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/demo/etude.musicxml'

L.new('OnCue-etude – alt hvad det kan', 'Henrik J. Koch & Claude (2026) – original', '1. Trompet (B♭)',
      arranger='KOCH Engineering')
# pickup: 16ths + eighth
bar(['A4:16', 'B4:16', 'C#5:8'], attrs={'div': 1, 'key': 2, 'time': '4/4', 'clef': 1}, implicit=True,
    dirs=[dict(words='Allegro', tempo=116), dict(dyn='mf')])
# [A] 4/4, D major: dotted rhythms, staccato, syncopation and ties, triplets, 16th runs, accidentals, grace note
A = [['D5:8.', 'E5:16', 'F#5:8', 'D5:8', 'A4:q^', 'A4:q^'],
     ['B4:8', 'C#5:16', 'D5:16', 'E5:8', 'F#5:8~', 'F#5:h'],
     ['t:G5,F#5,E5', 'D5:8', 'C#5:8', 'B4:q', 'r:q'],
     ['A4:16', 'B4:16', 'C#5:16', 'D5:16', 'E5:16', 'F#5:16', 'G5:16', 'A5:16', 'D5:h>'],
     ['r:8', 'D5:8^', 'r:8', 'D5:8^', 'C5:q', 'B4:q'],
     ['Bb4:q.', 'A4:8', 'G#4:8', 'A4:8', 'r:q'],
     ['g:E5:q', 'D5:q', 'r:16', 'A4:16', 'B4:16', 'C#5:16', 'D5:8^', 'A4:8^', 'F#4:8^', 'A4:8^'],
     ['D5:h!', 'r:h']]
for i, t in enumerate(A):
    d = [dict(reh='A', words='Rytmer')] if i == 0 else [dict(wedge='crescendo')] if i == 2 else [dict(wedge='stop'), dict(dyn='f')] if i == 3 else []
    bar(t, dirs=d)
# [B] 3/4, B-flat major: waltz with quarter-note triplet and a tie over the bar line
B = [['F4:q', 'Bb4:q', 'D5:q'], ['F5:h.'], ['Eb5:q.', 'D5:8', 'C5:q'], ['t4:Bb4,C5,D5', 'Eb5:q'],
     ['F5:8', 'Eb5:8', 'D5:8', 'C5:8', 'Bb4:8', 'A4:8'], ['Bb4:h.~'], ['Bb4:h', 'r:q']]
for i, t in enumerate(B):
    bar(t, attrs={'key': -2, 'time': '3/4'} if i == 0 else None,
        dirs=[dict(reh='B', words='Vals'), dict(dyn='mp')] if i == 0 else [])
# [C] multirest while the flute plays, then flute cue notes
bar(['R:3'], mr=3, dirs=[dict(reh='C', words='Fløjte-solo')]); bar(['R:3']); bar(['R:3'])
bar(['c:F5:8', 'c:G5:8', 'c:A5:q', 'c:F5:q'], dirs=[dict(words='Fl.')])
# [D] 6/8, G major: jig with dotted quarters and 16ths
D = [['D5:8', 'B4:8', 'G4:8', 'A4:q.'], ['G4:8', 'A4:8', 'B4:8', 'C5:8', 'D5:8', 'E5:8'],
     ['D5:q', 'B4:8', 'A4:q', 'F#4:8'], ['G4:q.^', 'r:q.'], ['B4:16', 'C5:16', 'D5:8', 'B4:8', 'G4:8', 'B4:8', 'D5:8'],
     ['E5:q.', 'D5:q.'], ['C5:8', 'B4:8', 'A4:8', 'G4:q.!']]
for i, t in enumerate(D):
    bar(t, attrs={'key': 1, 'time': '6/8'} if i == 0 else None,
        dirs=[dict(reh='D', words='Jig – 6/8'), dict(dyn='f')] if i == 0 else [])
# [E] 2/2 (alla breve), C major: march
E = [['C5:q^', 'G4:q^', 'E4:q^', 'G4:q^'], ['C5:h', 'D5:h'], ['E5:q.', 'D5:8', 'C5:q', 'E5:q'], ['D5:w'],
     ['C5:q>', 'r:q', 'G4:q>', 'r:q'], ['C5:w^']]
for i, t in enumerate(E):
    bar(t, attrs={'key': 0, 'time': '2/2'} if i == 0 else None,
        dirs=[dict(reh='E', words='Marsch – alla breve'), dict(dyn='ff')] if i == 0 else [])
# [F] 5/4 and [G] 7/8, F major
F = [['F4:q', 'A4:q', 'C5:q', 'A4:q', 'F4:q'], ['G4:8', 'A4:8', 'Bb4:q', 'G4:q', 'C5:h']]
for i, t in enumerate(F):
    bar(t, attrs={'key': -1, 'time': '5/4'} if i == 0 else None,
        dirs=[dict(reh='F', words='5/4'), dict(dyn='mp')] if i == 0 else [])
G = [['D5:q', 'A4:q', 'F4:8', 'G4:8', 'A4:8'], ['Bb4:8^', 'A4:8^', 'G4:8^', 'F4:8^', 'E4:8', 'F4:8', 'G4:8'],
     ['A4:q', 'C5:q', 'F5:q.']]
for i, t in enumerate(G):
    bar(t, attrs={'time': '7/8'} if i == 0 else None,
        dirs=[dict(reh='G', words='7/8 (2+2+3)'), dict(dyn='mf')] if i == 0 else [])
# [H] 4/4 swing, C major
H = [['r:8', 'G4:8', 'A4:8', 'C5:8~', 'C5:8', 'A4:8', 'G4:8', 'E4:8'], ['t:C5,D5,C5', 'A4:q', 'G4:8', 'E4:8~', 'E4:q'],
     ['F4:8', 'F#4:8', 'G4:8', 'A4:8', 'Bb4:8', 'B4:8', 'C5:q>'], ['r:8', 'E5:8^', 'r:q', 'Eb5:8', 'D5:8', 'C5:q']]
for i, t in enumerate(H):
    bar(t, attrs={'key': 0, 'time': '4/4'} if i == 0 else None,
        dirs=[dict(reh='H', words='Swing'), dict(dyn='mp')] if i == 0 else [])
# [I] finale, D major: 32nds, dotted 16ths, 16th triplets, straight again
I = [['D5:32', 'E5:32', 'F#5:32', 'G5:32', 'A5:8', 'F#5:16.', 'D5:32', 'A4:8', 't16:D5,E5,F#5', 't16:G5,F#5,E5', 'C#5:16', 'B4:16', 'A4:8'],
     ['D5:8^', 'D5:8^', 'r:8', 'D5:8^', 'E5:8.', 'F#5:16', 'G5:q>'],
     ['A5:q>', 'G5:8', 'F#5:8', 'E5:8', 'D5:8', 'C#5:8', 'B4:8'],
     ['g:B4:q', 'A4:h.', 'r:q'],
     ['D5:w!>']]
for i, t in enumerate(I):
    d = [dict(reh='I', words='Straight – Finale'), dict(dyn='f')] if i == 0 else [dict(words='rit.'), dict(wedge='crescendo')] if i == 3 else [dict(wedge='stop'), dict(dyn='ff')] if i == 4 else []
    bar(t, attrs={'key': 2} if i == 0 else None, dirs=d)
print('etude', L.save(OUT))
