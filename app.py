from flask import Flask, request, jsonify, g, make_response
from werkzeug.security import generate_password_hash, check_password_hash
from pathlib import Path
import sqlite3, secrets, hashlib, datetime as dt, random, math, os
BASE=Path(__file__).resolve().parent
app=Flask(__name__,static_folder='static',static_url_path='')
app.config['MAX_CONTENT_LENGTH']=32768
DB=Path(os.environ.get('LUME_DB',BASE/'database/lume_recife.db'))
KEYS=['tensao_minima','tensao_maxima','corrente_minima','corrente_maxima','potencia_minima','potencia_maxima','leituras_consecutivas','tolerancia_sem_comunicacao_seg']
def db():
    if 'db' not in g:
        g.db=sqlite3.connect(DB,timeout=15); g.db.row_factory=sqlite3.Row; g.db.execute('PRAGMA foreign_keys=ON')
    return g.db
@app.teardown_appcontext
def close(e):
    if 'db' in g: g.db.close()
def rows(sql,args=()): return [dict(r) for r in db().execute(sql,args)]
def err(s,n=400): return jsonify(erro=s),n
def digest(t): return hashlib.sha256(t.encode()).hexdigest()
def body(): return request.get_json(silent=True) or {}
def number(v): return type(v) in (int,float) and math.isfinite(v) and v>=0
@app.before_request
def guard():
    if not request.path.startswith('/api/'): return
    if request.method not in ('GET','HEAD','OPTIONS'):
        origin=request.headers.get('Origin'); expected=os.environ.get('LUME_ORIGIN',request.host_url.rstrip('/'))
        if origin and origin!=expected: return err('Origem não autorizada',403)
        if not request.is_json: return err('JSON obrigatório',415)
    if request.path in ('/api/auth/login','/api/health','/api/health/database'): return
    token=request.cookies.get('lume_session','')
    u=rows('SELECT u.id_usuario,u.nome,u.email FROM usuarios u JOIN sessoes s USING(id_usuario) WHERE token_hash=? AND revogada_em IS NULL AND expira_em>CURRENT_TIMESTAMP AND ativo=1',(digest(token),))
    if not u: return err('Não autenticado',401)
    g.user=u[0]
@app.get('/')
def index(): return app.send_static_file('index.html')
@app.get('/api/health')
@app.get('/api/health/database')
def health(): db().execute('SELECT 1'); return jsonify(status='ok')
@app.post('/api/auth/login')
def login():
    b=body(); u=rows('SELECT * FROM usuarios WHERE email=? COLLATE NOCASE AND ativo=1',(str(b.get('email','')),))
    if not u or not check_password_hash(u[0]['senha_hash'],str(b.get('senha',''))): return err('Credenciais inválidas',401)
    token=secrets.token_urlsafe(32)
    with db(): db().execute("INSERT INTO sessoes(id_usuario,token_hash,expira_em) VALUES(?,?,datetime('now','+8 hours'))",(u[0]['id_usuario'],digest(token)))
    r=make_response(jsonify(mensagem='Login realizado')); r.set_cookie('lume_session',token,httponly=True,samesite='Strict',secure=os.environ.get('LUME_HTTPS','0')=='1',max_age=28800); return r
@app.get('/api/auth/me')
def me(): return jsonify(g.user)
@app.post('/api/auth/logout')
def logout():
    with db(): db().execute('UPDATE sessoes SET revogada_em=CURRENT_TIMESTAMP WHERE token_hash=?',(digest(request.cookies.get('lume_session','')),))
    r=make_response(jsonify(mensagem='Sessão encerrada')); r.delete_cookie('lume_session'); return r
TABLES={'postes':'postes','sensores':'sensores','leituras':'leituras ORDER BY id_leitura DESC LIMIT 200','alertas':'alertas ORDER BY id_alerta DESC LIMIT 200','ordens':'ordens_manutencao ORDER BY id_ordem DESC LIMIT 200','regras':'regras_monitoramento'}
@app.get('/api/<name>')
def listing(name):
    if name not in TABLES: return err('Não encontrado',404)
    return jsonify(rows('SELECT * FROM '+TABLES[name]))
@app.get('/api/postes/<int:id>')
def poste(id):
    r=rows('SELECT * FROM postes WHERE id_poste=?',(id,)); return jsonify(r[0]) if r else err('Poste inexistente',404)
@app.post('/api/postes')
def create_poste():
    b=body(); c=b.get('codigo'); e=b.get('endereco'); status=b.get('status','operacional'); lat=b.get('latitude'); lon=b.get('longitude')
    if not isinstance(c,str) or not 0<len(c.strip())<=20 or not isinstance(e,str) or not 0<len(e.strip())<=255 or status not in ('operacional','alerta','offline') or any(v is not None and (type(v) not in (int,float) or not math.isfinite(v) or abs(v)>m) for v,m in [(lat,90),(lon,180)]): return err('Poste inválido')
    try:
        with db():
            x=db().execute('INSERT INTO postes(codigo,endereco,latitude,longitude,status) VALUES(?,?,?,?,?)',(c.strip(),e.strip(),lat,lon,status))
            db().executemany('INSERT INTO sensores(id_poste,tipo) VALUES(?,?)',[(x.lastrowid,t) for t in ('tensao','corrente','potencia','brilho','movimento')])
    except sqlite3.IntegrityError: return err('Código duplicado',409)
    return jsonify(id_poste=x.lastrowid),201
@app.get('/api/dashboard')
def dashboard(): return jsonify(postes=rows('SELECT p.*,l.tensao,l.corrente,l.potencia,l.brilho_percentual,l.medido_em FROM postes p LEFT JOIN leituras l ON l.id_leitura=(SELECT MAX(id_leitura) FROM leituras WHERE id_poste=p.id_poste) ORDER BY p.id_poste'))
@app.patch('/api/regras')
def rules():
    v=[body().get(k) for k in KEYS]
    if not all(number(x) for x in v) or any(v[i]>v[i+1] for i in (0,2,4)) or max(v[:6])>999999 or type(v[6])!=int or not 1<=v[6]<=100 or type(v[7])!=int or not 10<=v[7]<=86400: return err('Limites inválidos')
    with db(): db().execute('UPDATE regras_monitoramento SET '+','.join(k+'=?' for k in KEYS)+', atualizado_em=CURRENT_TIMESTAMP WHERE ativa=1',v)
    r=rows('SELECT * FROM regras_monitoramento WHERE ativa=1'); return jsonify(regra=r[0],mensagem='Regras atualizadas') if r else err('Regra inexistente',404)
@app.patch('/api/ordens/<int:id>')
def order(id):
    s=body().get('status')
    if s not in ('aberta','em_andamento','concluida'): return err('Status inválido')
    with db(): x=db().execute("UPDATE ordens_manutencao SET status=?,id_usuario_responsavel=?,atualizada_em=CURRENT_TIMESTAMP,concluida_em=CASE WHEN ?='concluida' THEN CURRENT_TIMESTAMP END WHERE id_ordem=?",(s,g.user['id_usuario'],s,id))
    return jsonify(status=s) if x.rowcount else err('Ordem inexistente',404)
def alert(id,tipo,desc):
    db().execute("INSERT INTO alertas(id_poste,tipo,severidade,descricao) VALUES(?,?,'alta',?) ON CONFLICT(id_poste,tipo_ativo) DO UPDATE SET descricao=excluded.descricao",(id,tipo,desc))
    db().execute("INSERT OR IGNORE INTO ordens_manutencao(id_alerta,descricao) SELECT id_alerta,descricao FROM alertas WHERE id_poste=? AND tipo=? AND status='ativo'",(id,tipo))
def resolve(id,tipo): db().execute("UPDATE alertas SET status='resolvido',resolvido_em=CURRENT_TIMESTAMP WHERE id_poste=? AND tipo=? AND status='ativo'",(id,tipo))
def state(id):
    a=rows("SELECT tipo FROM alertas WHERE id_poste=? AND status='ativo'",(id,)); s='offline' if any(x['tipo']=='comunicacao' for x in a) else 'alerta' if a else 'operacional'; db().execute('UPDATE postes SET status=?,atualizado_em=CURRENT_TIMESTAMP WHERE id_poste=?',(s,id))
def reading(id,v,c,p,b,m):
    x=db().execute('INSERT INTO leituras(id_poste,tensao,corrente,potencia,brilho_percentual,movimento_detectado,medido_em) VALUES(?,?,?,?,?,?,CURRENT_TIMESTAMP)',(id,v,c,p,b,m)); resolve(id,'comunicacao')
    r=rows('SELECT * FROM regras_monitoramento WHERE ativa=1')
    if r:
        a=r[0]; n=a['leituras_consecutivas']; ls=rows('SELECT * FROM leituras WHERE id_poste=? ORDER BY id_leitura DESC LIMIT ?',(id,n)); bad=lambda l:any(not a[k+'_minima']<=l[k]<=a[k+'_maxima'] for k in ('tensao','corrente','potencia'))
        if len(ls)==n and all(map(bad,ls)): alert(id,'eletrica','Leituras consecutivas fora dos limites')
        elif len(ls)==n and not any(map(bad,ls)): resolve(id,'eletrica')
    state(id); return x.lastrowid
@app.post('/api/leituras')
def ingest():
    b=body(); id=b.get('id_poste'); v=[b.get(k) for k in ('tensao','corrente','potencia','brilho_percentual','movimento_detectado')]
    if type(id)!=int or not all(number(x) for x in v[:3]) or type(v[3])!=int or not 0<=v[3]<=100 or type(v[4])!=bool: return err('Telemetria inválida')
    with db():
        if not rows('SELECT 1 FROM postes WHERE id_poste=?',(id,)): return err('Poste inexistente',404)
        x=reading(id,*v)
    return jsonify(id_leitura=x),201
@app.post('/api/simular')
def simulate():
    with db():
        db().execute('BEGIN IMMEDIATE')
        last=rows("SELECT CAST(strftime('%s','now') AS INTEGER)-CAST(strftime('%s',MAX(recebido_em)) AS INTEGER) atraso FROM leituras")[0]['atraso']
        if last is not None and last<10: return jsonify(ciclo=False)
        for p in rows('SELECT id_poste FROM postes'):
            id=p['id_poste']; phase=int(dt.datetime.now(dt.timezone.utc).timestamp())//10%24
            if id==6 and 6<=phase<18: continue
            v=170 if id==3 and phase<12 else random.randint(215,230); c=round(random.uniform(.4,.7),3); reading(id,v,c,round(v*c,2),80,True)
        r=rows('SELECT * FROM regras_monitoramento WHERE ativa=1')
        if r:
            for p in rows("SELECT p.id_poste FROM postes p LEFT JOIN leituras l USING(id_poste) GROUP BY p.id_poste HAVING (julianday('now')-julianday(COALESCE(MAX(l.recebido_em),p.criado_em)))*86400>=?",(r[0]['tolerancia_sem_comunicacao_seg'],)):
                alert(p['id_poste'],'comunicacao','Sem comunicação'); state(p['id_poste'])
    return jsonify(ciclo=True)
@app.get('/api/relatorios')
def reports():
    q=request.args; t=q.get('tipo'); p=q.get('poste'); s=q.get('status'); args=[]
    try:
        a=dt.date.fromisoformat(q.get('inicio','')); b=dt.date.fromisoformat(q.get('fim','')); assert 0<=(b-a).days<=31; assert not p or p.isdigit()
    except (ValueError,AssertionError): return err('Período ou poste inválido')
    def period(f):
        args.extend([str(a)+' 03:00:00',str(b+dt.timedelta(days=1))+' 03:00:00']); return f+' >= ? AND '+f+' < ?'
    def filt(f, v):
        if not v: return ''
        args.append(v); return ' AND '+f+'=?'
    note='Até 5.000 registros. Datas em UTC, exibidas em Recife para telemetria.'
    if t=='disponibilidade':
        sql='SELECT codigo,endereco,status FROM postes WHERE 1=1'+filt('id_poste',p)+filt('status',s); cols=[('codigo','Poste'),('endereco','Endereço'),('status','Status')]; note='Retrato atual; período não se aplica.'
    elif t in ('telemetria','energia'):
        w=period('l.medido_em')+filt('l.id_poste',p); base=' FROM leituras l JOIN postes p USING(id_poste) WHERE '+w
        if t=='telemetria':
            sql='SELECT p.codigo,l.medido_em,l.tensao,l.corrente,l.potencia,l.brilho_percentual'+base+' ORDER BY l.medido_em DESC LIMIT 5000'; cols=[('codigo','Poste'),('medido_em','Data (Recife)'),('tensao','Tensão (V)'),('corrente','Corrente (A)'),('potencia','Potência (W)'),('brilho_percentual','Brilho (%)')]
        else:
            sql='SELECT p.codigo,COUNT(*) amostras,ROUND(AVG(l.potencia),2) media_w,ROUND(SUM(l.potencia)*10/3600000.0,5) estimativa_kwh'+base+' GROUP BY p.codigo'; cols=[('codigo','Poste'),('amostras','Amostras'),('media_w','Potência média (W)'),('estimativa_kwh','Energia estimada (kWh)')]; note='Estimativa de 10 segundos por amostra; não inclui lacunas.'
    elif t=='manutencao':
        sql='SELECT p.codigo,o.id_ordem,o.descricao,o.status,o.criada_em FROM ordens_manutencao o JOIN alertas a USING(id_alerta) JOIN postes p ON p.id_poste=a.id_poste WHERE '+period('o.criada_em')+filt('p.id_poste',p)+filt('o.status',s)+' ORDER BY o.id_ordem DESC LIMIT 5000'; cols=[('codigo','Poste'),('id_ordem','Ordem'),('descricao','Descrição'),('status','Status'),('criada_em','Criação (UTC)')]
    elif t in ('eletrica','comunicacao'):
        args.append(t); sql='SELECT p.codigo,a.descricao,a.status,a.criado_em FROM alertas a JOIN postes p USING(id_poste) WHERE a.tipo=? AND '+period('a.criado_em')+filt('p.id_poste',p)+filt('a.status',s)+' ORDER BY a.id_alerta DESC LIMIT 5000'; cols=[('codigo','Poste'),('descricao','Descrição'),('status','Status'),('criado_em','Criação (UTC)')]
    else: return err('Tipo inválido')
    return jsonify(rows=rows(sql,args),cols=cols,note=note)
@app.errorhandler(500)
def internal(e): return err('Erro interno do servidor',500)
if __name__=='__main__': app.run(port=3000)
