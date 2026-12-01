from app import app, db, BASE
from werkzeug.security import generate_password_hash
from getpass import getpass
with app.app_context():
    c=db(); c.executescript((BASE/'database/schema.sql').read_text())
    with c:
        for i,end in enumerate(['Avenida Boa Viagem','Avenida Agamenon Magalhães','Avenida Caxangá','Avenida Norte','Rua da Aurora','Avenida Conde da Boa Vista'],1):
            code=f'POSTE-{i:03}'; c.execute('INSERT OR IGNORE INTO postes(codigo,endereco) VALUES(?,?)',(code,end)); id=c.execute('SELECT id_poste FROM postes WHERE codigo=?',(code,)).fetchone()[0]
            for t in ['tensao','corrente','potencia','brilho','movimento']: c.execute('INSERT OR IGNORE INTO sensores(id_poste,tipo) VALUES(?,?)',(id,t))
        c.execute("INSERT OR IGNORE INTO regras_monitoramento(nome,tensao_minima,tensao_maxima,corrente_minima,corrente_maxima,potencia_minima,potencia_maxima) VALUES('Simulação padrão',198,242,.1,1.5,20,250)")
    if not c.execute('SELECT 1 FROM usuarios').fetchone():
        email=input('E-mail do gestor: ').strip(); senha=getpass('Senha (mínimo 12 caracteres): ')
        if '@' not in email or len(senha)<12: raise SystemExit('Credenciais inválidas; execute novamente.')
        with c: c.execute('INSERT INTO usuarios(nome,email,senha_hash) VALUES(?,?,?)',('Gestor Lume Recife',email,generate_password_hash(senha)))
    print('Banco inicializado.')
