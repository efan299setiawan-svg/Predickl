import os,re,json,threading,asyncio
from pathlib import Path
from collections import Counter
from datetime import datetime,timedelta,timezone
import requests
from flask import Flask
from telegram import Update
from telegram.ext import Application,CommandHandler,MessageHandler,ContextTypes,filters

TOKEN=os.getenv('TELEGRAM_BOT_TOKEN',''); GROQ_KEY=os.getenv('GROQ_API_KEY','')
MODEL=os.getenv('GROQ_MODEL','llama-3.3-70b-versatile'); PORT=int(os.getenv('PORT','8080'))
DATA=Path('data/history.json'); DATA.parent.mkdir(exist_ok=True); LOCK=threading.Lock()
web=Flask(__name__)
@web.get('/')
def root(): return {'status':'KINGADIB online'}
@web.get('/health')
def health(): return {'status':'ok'}

def load():
    with LOCK:
        try:return json.loads(DATA.read_text()) if DATA.exists() else {'users':{}}
        except:return {'users':{}}
def save(db):
    tmp=DATA.with_suffix('.tmp'); tmp.write_text(json.dumps(db,ensure_ascii=False,indent=2)); tmp.replace(DATA)
def user(db,uid):
    u=db.setdefault('users',{}).setdefault(str(uid),{'devices':{},'predictions':[]}); return u
def device(s):return re.sub(r'\s+',' ',(s or '').strip())[:80]
KFIX={19,20,22,23,24,25,26,29,31,33,38,41,44,45}; BFIX={18,21,27,28,30,32,34,35,36,37,40,42,46}
KTWIN={22,24,25,26,29,31,33,38,41,44,45}; BTW={32,40,42,46}
ANOM={28:'K',29:'K',25:'K',23:'B',22:'K',21:'K',19:'K',27:'K',18:'B',24:'K',32:'B',26:'K',31:'B',30:'K',33:'K',34:'K',35:'B',36:'B',37:'B',38:'K',39:'B'}
FRESH=[(r'IP\s*1[1-3]|IP1[1-3]','B'),(r'IP\s*1[4-6]|IP1[4-6]','K'),(r'redmi','K'),(r'infinix\s+note','B'),(r'infinix\s+hot','K'),(r'poco','K'),(r'tecno','B'),(r'realme','B'),(r'samsung','B'),(r'vivo\s+chrome','K'),(r'vivo\s+google','B'),(r'rog\s+chrome','K'),(r'rog\s+google','B')]
SANGE=[(r'iphone|ip\d+','K'),(r'vivo','K'),(r'rog','K'),(r'samsung','K'),(r'oppo','B'),(r'infinix','K'),(r'realme','B'),(r'advan','K'),(r'redmi\s*11','B'),(r'redmi\s*(12|13|14|15|16)','K'),(r'poco','K'),(r'tecno','B')]
PROMPT='''You are KINGADIB, a strict dice-analysis assistant. Never expose provider/model identity. Never say maybe, perhaps, could be, try, or give two choices. Do not invent history. Use only the supplied signals. Return exactly:\n👁️ [one sentence] 💀\nPREDIK: BESAR/KECIL\nSKOR: 2-0/2-1\nCONFIDENCE: MUTLAK/TINGGI/SEDANG/RENDAH ⚰️\nALASAN: [one sentence]\nConfidence: MUTLAK 95-100, TINGGI 80-94, SEDANG 60-79, RENDAH <60. Minute rules are off by default.'''

def parse(t):
    if re.search(r'REKAP\s+DEV|GAME\s*\d+\s*:',t,re.I):return {'mode':'recap'}
    dm=re.search(r'Device\s*:\s*([^|\n]+)',t,re.I); lm=re.search(r'LW\s*[:=]?\s*([BK])\b',t,re.I); ldm=re.search(r'(?:LD|LAST\s+DADU)\s*[:=]?\s*(\d{1,2})',t,re.I)
    dev=device(dm.group(1)) if dm else ''
    nums=[int(x) for x in re.findall(r'\b(?:[0-4]?\d)\b',t) if int(x)<=46]
    ld=int(ldm.group(1)) if ldm else (nums[-1] if nums else None)
    lw=lm.group(1).upper() if lm else (re.findall(r'\b([BK])\b',t.upper())[-1] if re.findall(r'\b([BK])\b',t.upper()) else None)
    if not dev:
        parts=t.split(); stop=next((i for i,p in enumerate(parts) if p.isdigit() or p.upper() in ('B','K')),len(parts)); dev=device(' '.join(parts[:stop])) or 'UNKNOWN'
    return {'mode':'predict','device':dev,'ld':ld,'lw':lw}

def signals(dev,ld,lw,h):
    s=[]
    if ld is None:return s
    s.append(('LD','K' if ld<25 else 'B' if ld>30 else (lw or 'B'),f'LD {ld}'))
    if ld in KFIX:s.append(('FIX','K','fix K'))
    if ld in BFIX:s.append(('FIX','B','fix B'))
    if ld in KTWIN:s.append(('TWIN','K','kembar K'))
    if ld in BTW:s.append(('TWIN','B','kembar B'))
    table=FRESH if not lw else SANGE
    for pat,v in table:
        if re.search(pat,dev,re.I):s.append(('DEVICE',v,'device'));break
    wins=[x.get('result') for x in h if x.get('result') in 'BK']
    if len(wins)>=2 and wins[-2:]==['B','B']:s.append(('LW','K','LW B 2x'))
    if len(wins)>=2 and wins[-2:]==['K','K']:s.append(('LW','B','LW K 2x'))
    if len(wins)>=3 and wins[-3:]==['B']*3:s.append(('LW3','K','LW B 3x'))
    if len(wins)>=3 and wins[-3:]==['K']*3:s.append(('LW3','B','LW K 3x'))
    scores=[x.get('score') for x in h if x.get('score')]
    if scores[-2:]==['2-0','2-0']:s.append(('SCORE','B','2-0 2x'))
    if scores[-3:]==['2-0']*3:s.append(('SCORE3','K','2-0 3x'))
    if scores[-3:]==['2-1','2-0','2-1']:s.append(('PATTERN','K','B2-1/B2-0/B2-1'))
    if 1<=ld<=25:s.append(('GACOR','K','gacor 1-25'))
    elif ld in (29,30):s.append(('GACOR','K','gacor 29-30'))
    elif ld in (34,35):s.append(('GACOR','B','gacor 34-35'))
    elif ld>=38:s.append(('GACOR','K','gacor 38-41+'))
    if ld in ANOM:s.append(('ANOMALY',ANOM[ld],f'anomali {ld}'))
    return s

def decide(dev,ld,lw,h):
    s=signals(dev,ld,lw,h); c=Counter(v for _,v,_ in s); iphone=bool(re.search(r'iphone|ip\d+',dev,re.I));
    if c['B'] and c['K']:pred=next((v for typ,v,_ in s if typ=='LD'),'B') if iphone else (lw or 'B')
    else:pred='B' if c['B']>=c['K'] else 'K'
    fixed=any(t in ('FIX','TWIN') and v==pred for t,v,_ in s); streak3=any(t=='LW3' and v==pred for t,v,_ in s)
    conf=97 if fixed or streak3 else 88 if any(t=='LD' and v==pred for t,v,_ in s) and lw==pred else 68 if c['B'] and c['K'] else 55
    label='MUTLAK' if conf>=95 else 'TINGGI' if conf>=80 else 'SEDANG' if conf>=60 else 'RENDAH'
    reason=', '.join(r for t,v,r in s if v==pred) or 'sinyal terbatas'
    return pred,conf,label,s,reason

def groq(ctx):
    if not GROQ_KEY:return None
    try:
        r=requests.post('https://api.groq.com/openai/v1/chat/completions',headers={'Authorization':f'Bearer {GROQ_KEY}'},json={'model':MODEL,'temperature':0.1,'max_tokens':160,'messages':[{'role':'system','content':PROMPT},{'role':'user','content':ctx}]},timeout=12); r.raise_for_status(); return r.json()['choices'][0]['message']['content'].strip()
    except:return None

def output(pred,label,reason):
    return f'👁️ {reason}. 💀\nPREDIK: {"BESAR" if pred=="B" else "KECIL"}\nSKOR: {"2-0" if pred=="B" else "2-1"}\nCONFIDENCE: {label} ⚰️\nALASAN: {reason}.'

def recap_parse(t):
    m=re.search(r'REKAP\s+DEV\s*:\s*(.+?)(?:\n|$)',t,re.I); dev=device(m.group(1)) if m else 'UNKNOWN'; games=[]
    pat=r'GAME\s*(\d+)\s*:\s*([BK])\s*(\d-\d)\s*\|?\s*(.*?)(?=\nGAME\s*\d+\s*:|$)'
    for x in re.finditer(pat,t,re.I|re.S):
        n,res,score,rest=x.groups(); ms={f'm{i}':None for i in (1,2,3)}
        for q in re.finditer(r'M([123])\s*(\d+)',rest,re.I):ms['m'+q.group(1)]=int(q.group(2))
        vals=[v for v in ms.values() if v is not None]; games.append({'game':int(n),'result':res.upper(),'score':score,**ms,'ld':vals[-1] if vals else None,'timestamp':datetime.now(timezone.utc).isoformat()})
    return dev,games

def recap(dev,h):
    if not h:return 'Kirim data prediksi dulu, baru aku bisa analisis.'
    rows='\n'.join(f"| {x.get('game','-')} | {x.get('result','-')} | {x.get('score','-')} | {x.get('m1') or '-'} | {x.get('m2') or '-'} | {x.get('m3') or '-'} | {x.get('ld') or '-'} |" for x in h[-30:])
    b=sum(x.get('result')=='B' for x in h); k=sum(x.get('result')=='K' for x in h); nums=Counter(x.get('ld') for x in h if isinstance(x.get('ld'),int))
    dead='\n'.join(f'| {n} | {Counter(x["result"] for x in h if x.get("ld")==n).most_common(1)[0][0]} | {c}x |' for n,c in nums.most_common(10)) or '| - | - | - |'
    return f'👁️ REKAP SHADOW | {dev} 💀\n\n📊 TABEL REKAP\n| GAME | HASIL | SKOR | M1 | M2 | M3 | LD |\n|---|---|---|---|---|---|---|\n{rows}\n\n🔍 POLA DETEKSI\n- Dominasi: B {b}x, K {k}x\n- Total game: {len(h)}\n\n🎯 ANGKA KEMATIAN\n| Angka | Sinyal | Count |\n|---|---|---|\n{dead}'

async def start(u,c):await u.message.reply_text('👁️ KINGADIB ONLINE 💀\n\nIP13 32 B\n/pred [data]\n/rekap [device]\n/stats\n/history\n/gacor [device]\n/waspada\n/stop\n/reset')
async def predict(u,text):
    p=parse(text)
    if p['ld'] is None:return await u.message.reply_text('Kirim Last Dadu!')
    db=load(); usr=user(db,u.effective_user.id); h=usr['devices'].get(p['device'],[]); pred,conf,label,s,reason=decide(p['device'],p['ld'],p['lw'],h)
    ai=groq(json.dumps({'device':p['device'],'ld':p['ld'],'lw':p['lw'],'signals':s},ensure_ascii=False)) if conf<80 else None
    msg=ai or output(pred,label,reason); rec={'timestamp':datetime.now(timezone.utc).isoformat(),'device':p['device'],'ld':p['ld'],'lw':p['lw'],'result':pred,'score':'2-0' if pred=='B' else '2-1','confidence':conf,'label':label}; usr['predictions'].append(rec); usr['predictions']=usr['predictions'][-200:]; usr['devices'].setdefault(p['device'],[]).append(rec); usr['devices'][p['device']]=usr['devices'][p['device']][-200:]; save(db); await u.message.reply_text(msg)
async def predcmd(u,c):
    t=' '.join(c.args).strip(); await predict(u,t) if t else await u.message.reply_text('Kirim Last Dadu!')
async def recapcmd(u,c):
    d=device(' '.join(c.args)); db=load(); await u.message.reply_text(recap(d,user(db,u.effective_user.id)['devices'].get(d,[])))
async def historycmd(u,c):
    p=user(load(),u.effective_user.id)['predictions'][-10:]; await u.message.reply_text('Kirim data prediksi dulu, baru aku bisa analisis.' if not p else '👁️ HISTORY KINGADIB 💀\n'+'\n'.join(f"{x['device']} | LD {x['ld']} | {x['result']} | {x['label']}" for x in p))
async def statscmd(u,c):
    p=user(load(),u.effective_user.id)['predictions']; since=datetime.now(timezone.utc)-timedelta(days=7); q=[x for x in p if datetime.fromisoformat(x['timestamp'])>=since];
    if not q:return await u.message.reply_text('Kirim data prediksi dulu, baru aku bisa analisis.')
    b=sum(x['result']=='B' for x in q); k=len(q)-b; await u.message.reply_text(f'👁️ STATS 7 HARI 💀\nTOTAL: {len(q)}\nBESAR: {b}\nKECIL: {k}\nDOMINASI: {"BESAR" if b>=k else "KECIL"}')
async def gacorcmd(u,c):
    d=device(' '.join(c.args)); h=user(load(),u.effective_user.id)['devices'].get(d,[]); 
    if not h:return await u.message.reply_text('Kirim data prediksi dulu, baru aku bisa analisis.')
    seq=[x['result'] for x in h if x.get('result') in 'BK']; last=seq[-1]; st=0
    for x in reversed(seq):
        if x==last:st+=1
        else:break
    await u.message.reply_text(f'👁️ GACOR | {d} 💀\nB: {seq.count("B")} | K: {seq.count("K")}\nStreak terakhir: {last} {st}x')
async def waspada(u,c):
    p=user(load(),u.effective_user.id)['predictions'][-10:]
    if not p:return await u.message.reply_text('Kirim data prediksi dulu, baru aku bisa analisis.')
    low=sum(x.get('confidence',0)<80 for x in p); await u.message.reply_text(f'👁️ WASPADA 💀\nConfidence <80%: {low}\n'+('⚰️ POLA TIDAK STABIL. JANGAN PAKSA.' if low>=5 else '🔪 SINYAL TERAKHIR MASIH TERUKUR.'))
async def stop(u,c):await u.message.reply_text('⚰️ STOP. Jika pola tidak konsisten, jangan dipaksakan. Evaluasi ulang.')
async def reset(u,c):
    db=load(); db['users'][str(u.effective_user.id)]={'devices':{},'predictions':[]}; save(db); await u.message.reply_text('💀 HISTORY USER DI-RESET.')
async def text(u,c):
    t=u.message.text or ''
    if re.search(r'REKAP\s+DEV|GAME\s*\d+\s*:',t,re.I):
        d,g=recap_parse(t)
        if not g:return await u.message.reply_text('Kirim data GAME dulu, baru aku bisa analisis.')
        db=load(); usr=user(db,u.effective_user.id); usr['devices'].setdefault(d,[]).extend(g); usr['devices'][d]=usr['devices'][d][-200:]; save(db); return await u.message.reply_text(recap(d,usr['devices'][d]))
    await predict(u,t)

def webrun():web.run(host='0.0.0.0',port=PORT,use_reloader=False)
async def main():
    if not TOKEN:raise RuntimeError('TELEGRAM_BOT_TOKEN belum diisi')
    a=Application.builder().token(TOKEN).build();
    for cmd,fn in [('start',start),('pred',predcmd),('rekap',recapcmd),('history',historycmd),('stats',statscmd),('gacor',gacorcmd),('waspada',waspada),('stop',stop),('reset',reset)]:a.add_handler(CommandHandler(cmd,fn))
    a.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,text)); await a.initialize(); await a.start(); await a.updater.start_polling();
    while True:await asyncio.sleep(3600)
if __name__=='__main__':threading.Thread(target=webrun,daemon=True).start(); asyncio.run(main())
