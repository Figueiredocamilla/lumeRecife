const $=id=>document.getElementById(id), el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n};
const labels={operacional:'Operacional',alerta:'Alerta',offline:'Offline',ativo:'Ativo',resolvido:'Resolvido',aberta:'Aberta',em_andamento:'Em andamento',concluida:'Concluída',eletrica:'Elétrica',comunicacao:'Comunicação'};
const pages={visao:'Visão geral',postes:'Postes',alertas:'Alertas',ordens:'Manutenção',regras:'Regras de monitoramento',relatorios:'Relatórios'};
let timer,busy=false,epoch=0;const msg=t=>$('msg').textContent=t;
async function api(path,method='GET',data){const r=await fetch('/api/'+path,{method,headers:{'Content-Type':'application/json'},...(data===undefined?{}:{body:JSON.stringify(data)})});const j=await r.json();if(!r.ok){const e=Error(j.erro||j.mensagem||`HTTP ${r.status}`);e.status=r.status;throw e}return j}
function page(id){for(const k of Object.keys(pages)){$(k).hidden=k!==id;$("nav-"+k).setAttribute('aria-current',String(k===id))}$('titulo').textContent=pages[id]}
for(const [k,v] of Object.entries(pages)){const b=el('button',v);b.id='nav-'+k;b.onclick=()=>page(k);$('nav').append(b)}page('visao');
function date(v){if(!v)return '—';const d=new Date(String(v).replace(' ','T')+(/Z$|[+-]\d\d:\d\d$/.test(v)?'':'Z'));return isNaN(d)?v:d.toLocaleString('pt-BR',{timeZone:'America/Recife'})}
function num(v){return v==null?'—':Number(v).toLocaleString('pt-BR',{maximumFractionDigits:3})}
function table(id,rows,cols,action){const t=el('table'),h=t.createTHead().insertRow();for(const [k,l] of cols)h.append(el('th',l));if(action)h.append(el('th','Ação'));const body=t.createTBody();for(const x of rows){const r=body.insertRow();for(const [k] of cols){const c=r.insertCell(),v=x[k];c.textContent=k==='medido_em'?date(v):['tensao','corrente','potencia','brilho_percentual'].includes(k)?num(v):labels[v]??v??'—';if(k==='status')c.className=v}if(action)action(r.insertCell(),x)}$(id).replaceChildren(rows.length?t:el('p','Nenhum registro.'))}
const ac=[['id_poste','Poste'],['tipo','Tipo'],['descricao','Descrição'],['status','Status']];
function charts(ps){$('graficos').replaceChildren();for(const [k,title,unit] of [['tensao','Tensão','V'],['corrente','Corrente','A'],['potencia','Potência','W']]){const a=el('article');a.append(el('h2',title+' ('+unit+')'));const max=Math.max(1,...ps.map(p=>Number(p[k])||0));for(const p of ps){const row=el('div');row.className='barrow';const track=el('div');track.className='track';const fill=el('div');fill.className='fill '+p.status;fill.style.width=Math.max(0,Math.min(100,Number(p[k])/max*100||0))+'%';track.append(fill);row.append(el('small',p.codigo.replace('POSTE-','P')),track,el('span',num(p[k])));a.append(row)}a.append(el('small','Offline: última leitura disponível'));$('graficos').append(a)}}
const fields={tensao_minima:'Tensão mínima (V)',tensao_maxima:'Tensão máxima (V)',corrente_minima:'Corrente mínima (A)',corrente_maxima:'Corrente máxima (A)',potencia_minima:'Potência mínima (W)',potencia_maxima:'Potência máxima (W)',leituras_consecutivas:'Leituras consecutivas',tolerancia_sem_comunicacao_seg:'Tolerância offline (s)'};
for(const [k,v] of Object.entries(fields)){const l=el('label',v),i=el('input');i.id='r-'+k;i.type='number';i.step=k.includes('consecutivas')||k.includes('_seg')?'1':'any';i.min='0';i.required=true;l.append(i);$('campos').append(l)}
let dirty=false, salvandoRegra=false;
const formRegra=$('regraForm');
function avisoRegra(t){$('regraAviso').textContent=t;}
function mostrarRegra(rule){
 if(!rule){$('regraInfo').textContent='Nenhuma regra ativa encontrada';$('salvarRegra').disabled=true;return;}
 $('regraInfo').textContent=rule.nome+' · Regra nº '+rule.id_regra+' · Ativa · Última alteração: '+(rule.atualizado_em||'—')+' (horário registrado no banco)';
 for(const k of Object.keys(fields)){$('r-'+k).value=rule[k];$('valor-'+k).textContent='Valor salvo: '+num(rule[k]);}
 $('salvarRegra').disabled=false;dirty=false;
}
async function carregarRegra(){const rs=await api('regras');mostrarRegra(rs.find(r=>Number(r.ativa)===1));}
for(const k of Object.keys(fields)){const c=el('small');c.id='valor-'+k;$('r-'+k).parentElement.append(c);}
formRegra.oninput=()=>{dirty=true;avisoRegra('Alterações ainda não salvas.');};
$('nav-regras').addEventListener('click',async()=>{if(dirty||salvandoRegra)return;try{await carregarRegra()}catch(e){avisoRegra(e.message)}});
$('restaurarRegra').onclick=async()=>{if(salvandoRegra)return;try{await carregarRegra();avisoRegra('Valores salvos recarregados.')}catch(e){avisoRegra(e.message)}};
formRegra.onsubmit=async e=>{e.preventDefault();if(salvandoRegra)return;salvandoRegra=true;$('salvarRegra').disabled=true;
 const data=Object.fromEntries(Object.keys(fields).map(k=>[k,$('r-'+k).valueAsNumber]));
 for(const k of Object.keys(fields))$('r-'+k).disabled=true;
 try{await api('regras','PATCH',data);await carregarRegra();avisoRegra('Regras salvas e confirmadas no banco de dados.');}
 catch(e){dirty=true;avisoRegra('Não foi possível confirmar o salvamento: '+e.message);}
 finally{salvandoRegra=false;$('salvarRegra').disabled=false;for(const k of Object.keys(fields))$('r-'+k).disabled=false;}
};
function loggedOut(){epoch++;clearInterval(timer);$('painel').hidden=true;$('loginBox').hidden=false;dirty=false}
async function refresh(){if(busy)return;busy=true;const current=epoch;try{await api('simular','POST',{});const [{postes:ps},as,os,rs]=await Promise.all(['dashboard','alertas','ordens','regras'].map(x=>api(x)));if(current!==epoch)return;$('cards').replaceChildren();for(const [label,count,cls] of [['Total',ps.length,''],...['operacional','alerta','offline'].map(k=>[labels[k],ps.filter(p=>p.status===k).length,k])]){const d=el('div');d.className='kpi';const n=el('strong',count);n.className=cls;d.append(el('small',label),n);$('cards').append(d)}charts(ps);table('ativos',as.filter(x=>x.status==='ativo'),ac);table('listaPostes',ps,[['codigo','Código'],['endereco','Endereço'],['status','Status'],['tensao','Tensão (V)'],['corrente','Corrente (A)'],['potencia','Potência (W)'],['brilho_percentual','Brilho (%)'],['medido_em','Última leitura (Recife)']]);table('listaAlertas',as,ac);if(!$('listaOrdens').contains(document.activeElement))table('listaOrdens',os,[['id_ordem','Ordem'],['id_alerta','Alerta'],['descricao','Descrição'],['status','Status']],(c,x)=>{const s=el('select');s.setAttribute('aria-label','Status da ordem '+x.id_ordem);for(const k of ['aberta','em_andamento','concluida'])s.add(new Option(labels[k],k));s.value=x.status;s.onchange=async()=>{s.disabled=true;try{await api('ordens/'+x.id_ordem,'PATCH',{status:s.value});msg('Ordem atualizada')}catch(e){s.value=x.status;msg(e.message)}finally{s.disabled=false;s.blur();await refresh()}};c.append(s)});const rule=rs.find(r=>Number(r.ativa)===1);if(!dirty&&!salvandoRegra)mostrarRegra(rule);$('conexao').textContent='● Sistema online';$('atualizacao').textContent='Atualizado às '+new Date().toLocaleTimeString('pt-BR',{timeZone:'America/Recife'});$('painel').hidden=false;$('loginBox').hidden=true;clearInterval(timer);timer=setInterval(refresh,10000)}catch(e){if(current!==epoch)return;if(e.status===401)loggedOut();else{$('conexao').textContent='Falha de comunicação';msg(e.message)}}finally{busy=false}}
$('login').onsubmit=async e=>{e.preventDefault();try{await api('auth/login','POST',{email:$('email').value,senha:$('senha').value});$('senha').value='';msg('');await refresh()}catch(e){msg(e.message)}};$('sair').onclick=async()=>{try{await api('auth/logout','POST',{});loggedOut();msg('Sessão encerrada')}catch(e){msg(e.message)}};refresh();

function initReports(){
const today=new Date().toLocaleDateString('en-CA',{timeZone:'America/Recife'});$('reportStart').value=today;$('reportEnd').value=today;
let rows=[],cols=[];
$('nav-relatorios').addEventListener('click',async()=>{try{const {postes}=await api('dashboard');const select=$('reportPost'),old=select.value;select.replaceChildren(new Option('Todos',''),...postes.map(p=>new Option(p.codigo,p.id_poste)));select.value=old}catch(e){msg(e.message)}});
$('reportForm').onsubmit=async e=>{e.preventDefault();rows=[];cols=[];$('reportResults').replaceChildren();$('reportCSV').disabled=$('reportPrint').disabled=true;try{const q=new URLSearchParams({tipo:$('reportType').value,inicio:$('reportStart').value,fim:$('reportEnd').value,poste:$('reportPost').value,status:$('reportStatus').value});const result=await api('relatorios?'+q);rows=result.rows;cols=result.cols;$('reportNote').textContent=result.note+' | '+rows.length+' registros';table('reportResults',rows,cols);$('reportCSV').disabled=$('reportPrint').disabled=!rows.length}catch(e){$('reportNote').textContent=e.message}};
$('reportCSV').onclick=()=>{const quote=v=>'"'+String(v??'').replace(/^[=+@\-]/,"'$&").replaceAll('"','""')+'"';const csv=[cols.map(c=>quote(c[1])).join(';'),...rows.map(r=>cols.map(c=>quote(r[c[0]])).join(';'))].join('\r\n');const url=URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'}));const a=el('a');a.href=url;a.download='lume-relatorio.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};$('reportPrint').onclick=()=>window.print();
}initReports();

// Cadastro de postes
$('abrirCadastroPoste').onclick=()=>{$('cadastroPoste').hidden=false;$('avisoPoste').textContent='';$('novoCodigo').focus()};
$('cancelarPoste').onclick=()=>{$('cadastroPoste').reset();$('cadastroPoste').hidden=true;$('avisoPoste').textContent=''};
$('cadastroPoste').onsubmit=async e=>{
 e.preventDefault();const b=$('salvarPoste');if(b.disabled)return;b.disabled=true;$('cancelarPoste').disabled=true;
 const coord=id=>$(id).value===''?null:$(id).valueAsNumber;
 try{await api('postes','POST',{codigo:$('novoCodigo').value.trim(),endereco:$('novoEndereco').value.trim(),latitude:coord('novaLatitude'),longitude:coord('novaLongitude')});$('cadastroPoste').reset();$('cadastroPoste').hidden=true;$('avisoPoste').textContent='Poste e sensores cadastrados com sucesso.';await refresh()}
 catch(e){$('avisoPoste').textContent=e.message}finally{b.disabled=false;$('cancelarPoste').disabled=false}
};
