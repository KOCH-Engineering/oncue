# Convert a MIDI.js MusyngKite soundfont to OnCue's embedded format: 8-bit mu-law PCM, 22050 Hz, with loop points
import re,sys,json,base64,subprocess,numpy as np
SR=22050; NN=['C','Db','D','Eb','E','F','Gb','G','Ab','A','Bb','B']
def name(m): return NN[m%12]+str(m//12-1)
def decode(datauri):
    raw=base64.b64decode(datauri.split(',',1)[1])
    p=subprocess.run(['ffmpeg','-v','error','-i','pipe:0','-ar',str(SR),'-ac','1','-f','f32le','pipe:1'],input=raw,capture_output=True)
    return np.frombuffer(p.stdout,dtype=np.float32).copy()
def find_loop(x,midi):
    # pick a loop where the level is steady (MusyngKite notes swell) and the waveform joins well
    P=SR/(440*2**((midi-69)/12)); best=None; W=48; E=int(0.03*SR)
    c=np.concatenate([[0],np.cumsum(x.astype(np.float64)**2)])
    rms=lambda a,b:np.sqrt((c[b]-c[a])/max(b-a,1))
    step=max(int(P),int(0.01*SR))
    for ls in range(int(0.25*SR),int(1.0*SR),step):
        for k in range(1,2000):
            le=int(round(ls+k*P))
            if le-ls<0.15*SR: continue
            if le-ls>0.45*SR or le+W>=len(x): break
            mean=rms(ls,le)+1e-9
            seg=[rms(i,i+E) for i in range(ls,le-E,E)]
            flat=(max(seg)-min(seg))/mean
            join=abs(rms(le-E,le)-rms(ls,ls+E))/mean
            wav=np.mean((x[ls:ls+W]-x[le:le+W])**2)/mean**2
            err=flat+2*join+0.3*wav
            if best is None or err<best[0]: best=(err,ls,le)
    return best
def mulaw(x):
    y=np.sign(x)*np.log1p(255*np.abs(np.clip(x,-1,1)))/np.log(256)
    return np.clip(np.round((y+1)/2*255),0,255).astype(np.uint8).tobytes()
src,out,lo,hi,target=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]),float(sys.argv[5])
s=open(src).read(); notes=dict(re.findall(r'"([A-G]b?-?\d)":\s*"(data:audio/[^"]+)"',s))
res={}; rms=[]; raw={}
for m in range(lo,hi+1):
    x=decode(notes[name(m)])[:int(1.6*SR)]
    raw[m]=x; rms.append(np.sqrt(np.mean(x[int(0.3*SR):int(1.0*SR)]**2)))
g=target/np.median(rms)
for m,x in raw.items():
    x=np.clip(x*g,-1,1); L=find_loop(x,m); x=x[:max(L[2]+64,int(0.8*SR))] if L else x
    if L:
        ls,le=L[1],L[2]; F=min(int(0.04*SR),ls,(le-ls)//3)
        w=np.linspace(0,1,F,dtype=np.float32)   # bake a crossfade so the loop seam is inaudible
        x[le-F:le]=x[le-F:le]*(1-w)+x[ls-F:ls]*w
        x=x[:le+64]; x[le:le+64]=x[ls:ls+64]
    res[str(m)]={'d':base64.b64encode(mulaw(x)).decode(),'ls':int(L[1]) if L else int(0.4*SR),'le':int(L[2]) if L else len(x)-1}
    print(m,name(m),round(L[0],4) if L else None,file=sys.stderr)
json.dump({'sr':SR,'n':res},open(out,'w'),separators=(',',':'))
