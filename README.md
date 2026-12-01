# Lume Recife — Flask + SQLite

## Local
Python 3.10 ou superior. Execute `python3 -m venv .venv`, `source .venv/bin/activate`, `pip install -r requirements.txt`, `python init_db.py`, `python app.py`. Abra http://localhost:3000.

## PythonAnywhere
Envie o ZIP em Files e extraia no Bash com `unzip LumeRecife-PythonAnywhere.zip -d ~/lume-recife-python`. Entre na pasta e execute `python3 -m venv ~/.virtualenvs/lume`, `source ~/.virtualenvs/lume/bin/activate`, `pip install -r requirements.txt`, `python init_db.py`. Em Web, crie aplicação Manual configuration com a mesma versão Python do ambiente virtual. Configure Virtualenv para `/home/SEU_USUARIO/.virtualenvs/lume`. Edite o arquivo WSGI indicado em Web:

```python
import os, sys
sys.path.insert(0, '/home/SEU_USUARIO/lume-recife-python')
os.environ['LUME_ORIGIN'] = 'https://SEU_USUARIO.pythonanywhere.com'
os.environ['LUME_HTTPS'] = '1'
from app import app as application
```

Substitua SEU_USUARIO pelo nome real. Clique Reload e acesse a URL HTTPS. Não configure mapeamento estático para a pasta do banco. Não publique o arquivo .db nem credenciais. O simulador roda por requisições autenticadas do navegador, no máximo um ciclo por 10 segundos; sem acesso não há simulação. O banco começa com seis postes, 30 sensores e regra padrão; histórico MySQL não foi importado. O cadastro inicial é pelo terminal. Não há limitação de tentativas de login nesta versão; use senha exclusiva e forte. Testes de integração Flask e navegador ainda necessários.
