'use strict'
const $ = s => document.querySelector(s), main=$('#main')
const esc = s => String(s??'').replace(/[&<>"']/g, x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]))
const places = {
 Orchards:[15,27,18,32,'food'],Woodlands:[49,12,48,18,'wood'],Quarry:[84,19,84,24,'stone'],
 Market:[28,63,27,69,'market'],Commons:[56,42,56,47,'home'],Harbor:[81,69,80,74,'harbor']
}
const placeEs = {Orchards:'Huertos',Woodlands:'Bosques',Quarry:'Cantera',Market:'Mercado',Commons:'Plaza',Harbor:'Puerto',Orbit:'Órbita'}
const phaseEs = {Morning:'Mañana',Afternoon:'Tarde',Evening:'Atardecer',Night:'Noche'}
const seasonEs = {Spring:'Primavera',Summer:'Verano',Autumn:'Otoño',Winter:'Invierno'}
const weatherEs = {Clear:'Despejado',Cloudy:'Nublado',Windy:'Ventoso',Rain:'Lluvia',Storm:'Tormenta',Snow:'Nieve'}
const policyEs = {'Equal shares':'Reparto equitativo','Common table':'Mesa común','Private stores':'Reservas privadas'}
const projectEs = {Irrigation:'Riego',Breakwater:'Rompeolas','Tree nursery':'Vivero',Stoneworks:'Cantería',Granary:'Granero',Bathhouse:'Casa de baños'}
const roleEs = {Grower:'Agricultor',Beekeeper:'Apicultor',Fisher:'Pescador',Sailor:'Marinero',Forester:'Silvicultor',Carpenter:'Carpintero',Miner:'Minero',Mason:'Albañil',Merchant:'Comerciante',Weaver:'Tejedor',Healer:'Sanador',Teacher:'Maestro',Child:'Menor'}
const conditionEs = {Healthy:'Saludable',Hungry:'Hambriento',Malnourished:'Desnutrido',Ill:'Enfermo',Critical:'Crítico',Deceased:'Fallecido'}
const biomeEs = {River:'Río',Plains:'Llanuras',Forest:'Bosque',Mountains:'Montañas',Volcano:'Volcán',Snow:'Nieve',Coast:'Costa',Orbit:'Órbita'}
const resourceEs = {food:'comida',wood:'madera',stone:'piedra',metal:'metal',power:'electricidad',parts:'piezas',energy:'energía'}
const causeEs = {starvation:'inanición','old age':'vejez'}
const statusEs = {running:'En curso',accepted:'Aceptada',failed:'Fallida',interrupted:'Interrumpida',pending:'Pendiente',applied:'Aplicado',unapplied:'No aplicado',settled:'Asentado',surveyed:'Explorado',exploring:'Explorando',uncharted:'Inexplorado',adopted:'Adoptada',locked:'Bloqueada',prototype:'Prototipo',research:'Investigación',current:'Actual',proposed:'Propuesta',rejected:'Rechazada',expired:'Expirada',Death:'Fallecimiento'}
const toolEs = {'Stone kit':'Juego de piedra','Bronze kit':'Juego de bronce','Steel kit':'Juego de acero','Power kit':'Juego eléctrico'}
const tabs = {world:['world','Mundo'],live:['pulse','En vivo'],people:['people','Residentes'],progress:['rise','Tecnología'],names:['book','Nombres'],chronicle:['clock','Crónica'],log:['log','Registro de decisiones']}
const actions = {craft:'Elaborar',survey:'Explorar',found:'Fundar pueblo',develop:'Ampliar',tend:'Producir',migrate:'Mudarse',rename:'Renombrar',propose:'Proponer',support:'Apoyar',oppose:'Oponerse',study:'Investigar',explore:'Investigar',apply:'Prototipar',restore:'Restaurar',generate:'Generar electricidad',smelt:'Fundir',fabricate:'Fabricar',assemble:'Ensamblar',launch:'Lanzar',harvest:'Cosechar',log:'Talar',mine:'Extraer',fish:'Pescar',rest:'Descansar',build:'Construir',visit:'Visitar',talk:'Conversar',seek:'Reunirse',vote:'Votar',steal:'Robar',trade:'Comerciar',share:'Compartir',arrival:'Llegada'}
Object.assign(actions,{forage:'Recolectar',raise:'Criar un hijo',call:'Pedir comida',learn:'Aprender',birth:'Nacimiento'})
const tag = a => `<span class="tag ${esc(a)}">${esc(actions[a]||statusEs[a]||a)}</span>`
const fmt = n => Number(n).toLocaleString('es-ES')
const signed = n => n>0?'+'+n:String(n)
const avatar = (p,size=40) => `<img class="avatar" alt="" width="${size}" height="${size}" src="${portrait(p)}">`
const pc = (v,t) => Math.min(100,Math.round(v*100/(t||1)))
const bar = (v,t) => `<div class="bar"><i style="width:${pc(v,t)}%"></i></div>`
const btn = (cmd,ic,title) => `<button data-cmd="${cmd}" title="${title}" aria-label="${title}">${icon(ic)}</button>`
const raw = (title,data,open=false) => `<details ${open?'open':''}><summary>${esc(title)}</summary><pre>${esc(typeof data==='string'?data:JSON.stringify(data,null,2))}</pre></details>`
const time = ts=>new Date(ts*1000).toLocaleTimeString('es-ES',{hour12:false})
const stamp = ts=>new Date(ts*1000).toLocaleString('es-ES')
const turnLink = (id,t)=>`#turn/${id}/${t}`
const when = w=>`Día ${w.day} · ${phaseEs[w.phase]||w.phase} · ${seasonEs[w.season]||w.season} · ${weatherEs[w.weather]||w.weather}`
const roster = new Map()
const person = id => roster.get(+id) || {id:+id,name:'Residente #'+Number(id),role:''}
const link = id=>`<a class="gold" href="#resident/${+id}">${esc(person(id).name)}${person(id).died!=null?' · Fallecido':''}</a>`
const byName=(a,b)=>a.name.localeCompare(b.name)||a.id-b.id
const allResidents=()=>[...roster.values()].sort(byName)
const livingAt=tick=>[...roster.values()].filter(p=>(p.born??0)<=tick&&(p.died==null||p.died>tick)).length
const turnTotal=()=>state.total??state.people.length
const emptyWorld='No hay residentes vivos. El archivo sigue disponible.'
const block = (ic,title,body,extra='')=>`<section class="card"><div class="heading"><h2>${icon(ic,20)}${title}</h2>${extra}</div>${body}</section>`
const route = ()=>(location.hash.slice(1)||'world').split('/')
let state, epoch=0, zoom=1, pageBefore, activeTab
async function fetchData(path,params={}){
 const res=await fetch('/api/'+path+'?'+new URLSearchParams(Object.entries(params).filter(([,v])=>v!==undefined)))
 if(!res.ok)throw Error(res.status)
 return res.json()
}
const publicName=(key,w=state.world)=>{
 const custom=w.names?.labels?.[key]
 if(custom&&custom!==key)return custom
 return placeEs[key]||projectEs[key]||policyEs[key]||toolEs[key]||key
}
const label=(key,w)=>esc(publicName(key,w))
const home=()=>publicName('Alderfall')
const registryLink=key=>'#names/'+encodeURIComponent(key)
const townLink=key=>'#world/'+encodeURIComponent(key)
function headingName(){
 const logo=$('.brand')
 if(logo.title!==home()){
  logo.innerHTML=`<img src="/mark.svg" width="37" height="37" alt=""><span>${esc(home())}</span>`
  logo.title=home()
 }
}
function nameEvent(r){
 const who=person(r.pid)
 return `<article class="logRow">
 <a href="#resident/${r.pid}">${avatar(who,42)}</a>
 <div><div class="row"><b>${esc(r.old)} → ${esc(r.new||'Sin nombre')}</b>${tag(r.status)}<small>Turno ${fmt(r.tick)}</small></div>
 <p class="result">${esc(r.detail)}</p>
 ${['support','oppose','failed','expired','rejected'].includes(r.status)?`<p>${esc(r.reason)}</p>`:''}
 <div class="recordLinks"><a href="${turnLink(r.pid,r.tick)}">${esc(who.name)} · Turno ${r.tick} ↗</a>
 ${r.pid!==r.proposer||r.tick!==r.origin?`<a href="${turnLink(r.proposer,r.origin)}">Propuesta · Turno ${r.origin} ↗</a>`:''}
 <a href="${registryLink(r.key)}">Historial de nombres ↗</a>
 ${r.yes+r.no?`<small>${r.yes} a favor · ${r.no} en contra</small>`:''}</div></div></article>`
}
async function registry(token){
 const key=decodeURIComponent(route()[1]||''), names=state.world.names
 const data=await fetchData('names',{key,before:pageBefore})
 if(token!==epoch)return
 const residents=allResidents()
 const open=Object.values(names?.pending||{}).filter(b=>!key||key===b.key)
 const fields=Object.entries(names?.labels||{}).filter(([k])=>!state.world.lands?.[k]||state.world.lands[k].founded!=null)
 const choice=(k,v,original)=>`<option value="${esc(k)}" ${key===k?'selected':''}>${esc(v)}${original&&v!==original?' · original: '+esc(original):''}</option>`
 main.innerHTML=`<div class="title"><h1>Historial de nombres</h1><small>Identidades estables · Se conservan los nombres originales</small></div>
 <div class="filters"><select aria-label="Historial de nombres" id="subject"><option value="">Todos los nombres</option>
 <optgroup label="Lugares, obras y descubrimientos">${fields.map(([k,v])=>choice(k,v,k)).join('')}</optgroup>
 <optgroup label="Residentes">${residents.map(p=>choice('person:'+p.id,p.name,p.original_name)).join('')}</optgroup></select></div>
 <section class="card pad"><h2>${icon('book')} Reglas de nombres</h2>
 <p class="guide">Cada residente puede elegir su propio nombre. Los cambios públicos requieren la mayoría de los votos emitidos, con al menos cinco residentes que apoyen además del proponente. Las votaciones permanecen abiertas hasta seis turnos. Los nombres anteriores y los registros originales siguen siendo consultables.</p>
 ${open.map(b=>`<div class="proposal"><b>${esc(b.old)} → ${esc(b.new)}</b><p>${esc(b.reason)}</p><div class="recordLinks"><a href="${turnLink(b.proposer,b.origin)}">Propuesto por ${esc(person(b.proposer).name)} ↗</a><small>${b.yes.length} a favor · ${b.no.length} en contra · Cierra el turno ${b.deadline}</small></div></div>`).join('')}
 </section><div class="title"><h2>Decisiones y votos</h2></div><section class="card">${data.rows.map(nameEvent).join('')||'<p class="pad">Aún no hay decisiones de nombres registradas aquí. Los nombres existentes siguen en uso.</p>'}</section>
 ${pagination(data.more,data.rows.at(-1)?.id)}`
 $('#subject').onchange=e=>{location.hash=e.target.value?registryLink(e.target.value):'#names'}
}
function mapTarget(){
 const key=decodeURIComponent(route()[1]||'Alderfall')
 return key==='region'||state.world.lands?.[key]?.founded!=null?key:'Alderfall'
}
function population(key){return state.people.filter(p=>(p.town||'Alderfall')===key)}
function drawRegion(w){
 const points=drawAtlas($('canvas'),w)
 const html=Object.entries(w.lands).filter(([k])=>k!=='Orbit').map(([k,land],i)=>{
  const [x,y]=points[i]
  const known=land.founded!=null
  const title=known?label(k):land.survey?esc(biomeEs[land.biome]||land.biome):'Inexplorado'
  const attr=known?`href="${townLink(k)}"`:`href="#lands/${encodeURIComponent(k)}"`
  return `<a class="pin ${known?'':'unfounded'}" ${attr} style="left:${x}%;top:${y}%;">${icon(known?'home':'pin',14)}${title}<span>${known?population(k).length:land.survey+'/'+land.goal}</span></a>`
 })
 $('#markers').innerHTML=html.join('')
}
function mapNav(w){
 if(!w.lands)return ''
 const current=mapTarget()
 return `<div class="mapNav">
 <a href="#world/region" class="${current==='region'?'selected':''}">${icon('world',16)} Región</a>
 ${Object.entries(w.lands).filter(([,l])=>l.founded!=null).map(([k])=>`<a class="${k===current?'selected':''}" href="${townLink(k)}">${label(k)} · ${population(k).length}</a>`).join('')}
 <a href="#lands">Asentamientos ${icon('arrow',15)}</a></div>`
}
const blockedReason={jobs:'Todas las plazas ocupadas',storage:'Almacén lleno',supplies:'Suministros insuficientes'}
function jobRow(name,entry){
 const {applications,filled,capacity,jobs,storage,supplies}=entry
 const rejected=jobs+storage+supplies
 return `<div class="jobRow">
  <div class="jobTown"><b>${esc(name)}</b><span>${fmt(applications)} solicitud${applications===1?'':'es'}</span></div>
  <div class="jobFill" title="Plazas cubiertas del total disponible al final del turno"><span><strong>${fmt(filled)} / ${fmt(capacity)}</strong> plazas cubiertas</span>${bar(filled,capacity)}</div>
  <div class="jobReasons" title="Cada solicitud rechazada cuenta una vez, bajo el primer motivo que bloqueó la producción."><b class="${rejected?'down':''}">${fmt(rejected)} rechazadas</b>
   <span>Sin plazas <strong>${fmt(jobs)}</strong></span><span>Almacén lleno <strong>${fmt(storage)}</strong></span><span>Faltan suministros <strong>${fmt(supplies)}</strong></span>
  </div>
 </div>`
}
function jobReport(w,focus,expanded=false){
 const keys=Object.keys(w.employment||{})
 if(!keys.length)return ''
 const selected=keys.includes(focus)?[focus]:keys
 const rows=selected.map(key=>jobRow(publicName(key,w),w.employment[key])).join('')
 let content=rows
 if(selected.length>1){
  const total={applications:0,filled:0,capacity:0,jobs:0,storage:0,supplies:0}
  for(const key of selected)for(const field of Object.keys(total))total[field]+=w.employment[key][field]
  content=jobRow('Todos los pueblos',total)+`<details class="jobBreakdown" ${expanded?'open':''}>
   <summary>Por pueblo · ${selected.length}</summary>${rows}</details>`
 }
 return `<section class="card jobReport" aria-label="Empleos por pueblo del turno ${fmt(w.tick)}">
  <div class="jobHeading"><b>${icon('build',18)}Empleos del pueblo</b><small>${focus?'Último turno · ':''}Turno ${fmt(w.tick)}</small>
   <a href="#log/produce/${w.tick}">Registro de producción · Todos los pueblos ${icon('arrow',15)}</a></div>
  ${content}
  ${focus?'':'<small class="jobNote">La capacidad refleja el final del turno. Cada rechazo cuenta una vez, bajo el primer motivo que bloqueó la producción.</small>'}
 </section>`
}
function townCard(key,l){
 const residents=population(key)
 const founded=l.founded!=null
 return `<div class="card pad town"><div class="row"><h2>${icon(founded?'home':'world')} ${founded||l.survey?label(key):'Inexplorado · '+esc(biomeEs[l.biome]||l.biome)}</h2>
 ${tag(founded?'settled':l.survey>=l.goal?'surveyed':l.survey?'exploring':'uncharted')}</div>
 <p>${esc(biomeEs[l.biome]||l.biome)} · ${esc(resourceEs[l.resource]||l.resource)}</p>
 ${founded?`<div class="changes"><div><span>Población</span>${residents.length} / ${l.capacity}</div><div><span>Nivel de construcción</span>${l.level}</div></div>
 <p>${l.level>=6?'Construcciones principales terminadas':`Construcción · ${l.work} / ${l.required}`}</p>${bar(l.level>=6?1:l.work,l.level>=6?1:l.required)}
 ${state.world.employment?.[key]?`<div class="townJobs"><h3>Empleos del pueblo · Turno ${fmt(state.world.tick)}</h3>${jobRow(publicName(key),state.world.employment[key])}</div>`:''}
 <div class="recordLinks"><a href="${townLink(key)}">Mapa del pueblo ↗</a><a href="${registryLink(key)}">Nombres ↗</a>
 ${l.founder?`<a href="${turnLink(l.founder,l.founded)}">Fundado por ${esc(person(l.founder).name)} · Turno ${l.founded} ↗</a>`:'<small>Asentamiento original</small>'}</div>
 <div class="townPeople">${residents.map(p=>`<a href="#resident/${p.id}" title="${esc(p.name)}" aria-label="${esc(p.name)}">${avatar(p,28)}</a>`).join('')}</div>`:
 `<p>Exploración · ${l.survey} / ${l.goal}</p>${bar(l.survey,l.goal)}`}</div>`
}
function landsPage(){
 const w=state.world, lands=w.lands
 if(!lands){main.innerHTML='<p class="pad">Esperando registros regionales.</p>';return}
 const focus=decodeURIComponent(route()[1]||'')
 const ordered=Object.entries(lands).sort(([a],[b])=>Number(b===focus)-Number(a===focus))
 main.innerHTML=`<div class="title"><h1>Asentamientos</h1><a class="more" href="#world/region">${icon('world')} Ver región</a></div>
 <p class="guide">Las exploraciones revelan nuevo terreno. Fundar un pueblo, construir edificios y mudarse entre asentamientos son actos voluntarios. Los residentes comparten los almacenes públicos y pueden conocer a personas de su propio pueblo. Los recuentos de población incluyen solo a residentes vivos.</p>
 <div class="townGrid">${ordered.map(([k,l])=>townCard(k,l)).join('')}</div>`
}

function navigation(){
 const tab=route()[0]
 activeTab=tab==='lands'?'world':tab==='invention'?'progress':tab==='resident'?'people':tab==='turn'?'log':tab
 $('nav').innerHTML=Object.entries(tabs).map(([k,[ic,t]])=>`<a href="#${k}" ${k===activeTab?'aria-current="page"':''}>${icon(ic)}${t}</a>`).join('')
 $('#readonly').innerHTML=icon('eye',16)+'Solo lectura'
 $('footer').innerHTML=`<span>${icon('brain',16)} ${esc(state?.model||'qwen3.5:latest')} · Inferencia local (Ollama)</span><span><a href="https://github.com/WebWalker3D/Emergent-Worlds" target="_blank" rel="noopener noreferrer">Emergent Worlds por Blaine Bouvier</a></span>`
}
const conditionTag=p=>p.condition?`<span class="tag condition ${esc(p.condition)}">${esc(conditionEs[p.condition]||p.condition)}</span>`:''
function census(w){
 const life=w.life
 if(!life)return ''
 const critical=state.people.filter(p=>p.condition==='Critical').length
 const missed=state.people.filter(p=>p.hunger>0).length
 return `<div class="wellbeing card">
  <div class="census">
   <b>${icon('pulse',19)} Año ${fmt(life.year)}</b>
   <a href="#people">Vivos <strong>${fmt(state.people.length)} / ${fmt(life.target)}</strong></a>
   <a href="#people/hunger" title="${fmt(missed)} residentes vivos con una racha de comidas perdidas">Comidas perdidas <strong class="${life.missed?'down':''}">${fmt(life.missed)}</strong></a>
   <span>Recolectado <strong>${fmt(life.gathered)}</strong></span>
   <a href="#people/critical">Críticos <strong class="${critical?'down':''}">${fmt(critical)}</strong></a>
   <a href="#people/descendants">Nacimientos <strong>${fmt(life.births)}</strong></a>
   <a href="#people/memorial">Fallecimientos <strong>${fmt(life.deaths)}</strong></a>
  </div>
  <details class="lifeGuide"><summary>Reglas de salud y familia</summary>
   <div><p><b>Comidas.</b> Una ración restaura 8 de nutrición y, con 56 de nutrición o más, 4 de salud. Una comida perdida cuesta 12 de nutrición y hasta 12 de energía. El hambre continúa con energía a cero. Una nutrición deficiente reduce el rendimiento y el descanso. La salud a cero es mortal.</p>
   <p><b>Cómo conseguir comida.</b> Los residentes comen primero de sus reservas personales y luego de la despensa. Hablar de una comida no mueve comida. Alguien debe cosechar, pescar o compartir. En tierra, cualquier persona de seis años o más sin comida puede recolectar una ración por turno de las reservas locales, incluso con energía a cero.</p>
   <p><b>Generaciones.</b> Un año dura 112 turnos. Los adultos sanos y abastecidos pueden optar por criar un hijo cuando hay una cama libre y la población está por debajo del objetivo. Los menores pueden pedir comida, aprender oficios desde los seis años y empezar a trabajar a los 18. Los residentes pueden morir por inanición o vejez. El <a class="gold" href="#people/memorial">memorial</a> conserva sus registros.</p></div>
   <small>Las comidas perdidas y la recolección reflejan el último turno asentado. Los nacimientos y fallecimientos son acumulativos desde el turno ${fmt(life.since)}.</small>
  </details>
 </div>`
}
function lifeEvents(w){
 if(!w.life)return ''
 const items=[]
 for(const p of roster.values()){
  if(p.born&&p.born===w.tick)items.push(`<a href="${turnLink(p.id,w.tick)}">${tag('birth')} ${esc(p.name)} ↗</a>`)
  if(p.died===w.tick)items.push(`<a href="${turnLink(p.id,w.tick)}">${tag('Death')} ${esc(p.name)} · ${esc(causeEs[p.cause]||p.cause)} ↗</a>`)
 }
 return `<div class="changes">${[['Año',w.life.year],['Vivos',livingAt(w.tick)],['Comidas perdidas',w.life.missed],['Raciones recolectadas',w.life.gathered],['Nacimientos totales',w.life.births],['Fallecimientos totales',w.life.deaths]].map(([k,n])=>`<div><span>${k}</span>${fmt(n)}</div>`).join('')}</div>${items.length?`<div class="recordLinks">${items.join('')}</div>`:''}`
}
function metrics(w){
 return [['people','Población',state.people.length],['food','Comida',w.food],['wood','Madera',w.wood],['stone','Piedra',w.stone],['treasury','Tesoro',w.treasury]].map(([k,name,v])=>{
 const diff=k==='people'?(w.tick&&w.life?v-livingAt(w.tick-1):null):v-state.history.at(-2)?.[k]
 return `<div title="${k==='people'?'Residentes':'Almacenes públicos · cambio respecto al turno anterior'}"><span class="statIcon ${k}">${icon(k,22)}</span><div><small>${name}</small><strong>${fmt(v)}</strong>${diff?`<small class="delta ${diff<0?'down':''}">${signed(diff)}</small>`:''}</div></div>`
 }).join('')
}
function liveRows(){
 return state.feed.map(a=>{
  const p=person(a.pid)
  return `<a class="feedRow" href="${turnLink(p.id,a.tick)}">${avatar(p,38)}<div><div class="row"><b>${esc(p.name)}</b>${tag(a.decision.action)}<time>${time(a.ended)}</time></div><p>${esc(a.decision.reason)}</p></div></a>`
 }).join('')||`<p class="pad">${state.people.length?'Esperando las primeras decisiones…':emptyWorld}</p>`
}
function projects(w){
 return block('build','Proyectos del pueblo',`<div class="projects">${Object.entries(w.projects).map(([name,v])=>`<div title="${esc(v.benefit)}"><div class="row"><b>${label(name)}</b><small>Nv. ${v.level}</small><span>${v.progress} / ${v.goal}</span></div>${bar(v.progress,v.goal)}<small>${esc(v.benefit)}</small></div>`).join('')}</div>`)
}
function votes(w){
 const total=Object.values(w.votes).reduce((a,b)=>a+b,0)
 return block('vote','Política alimentaria',`<div class="votes pad"><p>En vigor <b class="gold">${label(w.policy)}</b></p>${Object.entries(w.votes).map(([name,n])=>`<div class="row"><span>${label(name)}</span>${bar(n,total)}<b>${n}</b></div>`).join('')}<small>${total} votos · Se cuentan de noche</small></div>`)
}
function drawPeople(){
 let html=''
 for(const [name,[x,y,gx,gy,ic]] of Object.entries(places)){
  if(mapTarget()==="Orbit"&&!["Commons","Market","Harbor"].includes(name))continue
  const group=population(mapTarget()).filter(p=>p.place===name)
  html+=`<a class="pin" href="#people/${name}/${encodeURIComponent(mapTarget())}" style="left:${x}%;top:${y}%" title="Ver residentes en ${label(name)}">${icon(ic,15)}${label(name)}<span>${group.length}</span></a>`
  const cols=Math.min(13,Math.ceil(Math.sqrt(group.length*1.65)))
  group.forEach((p,i)=>{
   const r=Math.floor(i/cols), n=Math.min(cols,group.length-r*cols)
   const px=gx+(i%cols-(n-1)/2)*Math.min(2.85,22/cols)+Math.sin(p.id*47)*.64
   const py=gy+r*Math.min(4.15,12/Math.ceil(group.length/cols))+Math.sin(p.id*92)*1.15
   html+=`<a class="sprite" title="${esc(p.name)} · ${esc(roleEs[p.role]||p.role)}${p.condition?' · '+esc(conditionEs[p.condition]||p.condition):''}" href="#resident/${p.id}" style="left:${px}%;top:${py}%;animation-delay:-${p.id*.23}s"><img alt="${esc(p.name)}" src="${sprite(p)}"></a>`
  })
 }
 $('#markers').innerHTML=html
}
function eraName(w){
 return w.civ?state.development.eras[w.civ.era]:'Agraria'
}
function eraStrip(w){
 if(!w.civ)return ''
 const c=w.civ, info=state.development
 return `<a class="eraStrip card" href="#progress"><b>${icon('rise',20)}Era ${eraName(w)}</b><span>${esc(info.pressure[0])}</span><span class="more">Tecnología · ${Object.keys(c.known).length}/18 ${icon('arrow',16)}</span></a>`
}
async function invention(key,token){
 const item=state.development.catalog[key]
 const history=await fetchData('invention',{key})
 if(token!==epoch)return
 const [research,prototype]=state.world.civ.research[key]||[0,0]
 main.innerHTML=`<div class="trace">
 <a class="crumb" href="#progress">${icon('back',16)} Tecnología y crecimiento</a>
 <section class="card pad"><h1>${label(item.name)}</h1><p>${item.benefit}</p>
 <div class="changes"><div>Investigación · ${research} / ${item.theory}</div><div>Prototipo · ${prototype} / ${item.trials}</div><div>${state.development.prices[item.era]} por acción de prototipo</div></div>
 </section>${block('people','Contribuciones e intentos',history.rows.map(r=>`<a class="logRow" href="${turnLink(r.pid,r.tick)}">${avatar(person(r.pid))}<div><div class="row"><b>${esc(person(r.pid).name)}</b>${tag(r.action)}<small>Turno ${r.tick} · Acción ${r.rank}</small></div><p>${esc(r.effect)}</p></div>${icon('next',16)}</a>`).join('')||'<p class="pad">Aún no hay intentos.</p>',`<small>${history.rows.length} registros</small>`)}
 </div>`
}

function science(){
 const w=state.world, c=w.civ, info=state.development
 if(!c){main.innerHTML='<p class="pad">Los primeros talleres aún no han abierto.</p>';return}
 function tech(key,item){
  const [study,trial]=c.research[key]||[0,0], found=c.known[key]
  const ready=study>=item.theory
  return `<div class="card tech ${found?'found':''}"><div class="row"><a class="more" href="#invention/${key}"><b>${label(item.name)}</b>${icon("arrow",15)}</a>${found?tag('adopted'):item.era>c.era?tag('locked'):ready?tag('prototype'):tag('research')}</div>
    <p>${item.benefit}</p><div class="row"><small>Investigación</small><small>${study} / ${item.theory}</small></div>${bar(study,item.theory)}
    <div class="row"><small>Prototipo</small><small>${trial} / ${item.trials}</small></div>${bar(trial,item.trials)}
    ${found?`<a class="more" href="${turnLink(found.pid,found.tick)}">${esc(person(found.pid).name)} · Turno ${found.tick} ↗</a>`:`<small>Cada prueba necesita ${info.prices[item.era]}</small>`}</div>`
 }
 const pipeline=info.eras.map((era,i)=>{
  const items=Object.entries(info.catalog).filter(([,v])=>v.era===i)
  const unlock=c.milestones.find(m=>m.era===i)
  const ready=items.filter(([k])=>c.known[k]).length
  return `<section class="era ${i>c.era?'future':''}" id="era${i}"><div class="title"><h2>${i+1} · ${era}</h2>
  ${i===c.era?tag('current'):unlock?`<a class="gold" href="#log/turn/${unlock.tick}">Alcanzado en el turno ${unlock.tick} ↗</a>`:''}
  <small>${i===6?'Misiones orbitales':`${ready} adoptadas · ${i===5?'Las 3':'2'} necesarias para ${info.eras[i+1]}`}</small></div>
  ${i<6?`<div class="techGrid">${items.map(([k,v])=>tech(k,v)).join('')}</div>`:`<section class="card pad"><h2>Satélites meteorológicos · ${c.flights} en órbita</h2>
  <p>Cada nave espacial necesita 16 secciones. Cada sección requiere 2 de metal, 2 de piezas y 3 de electricidad. El lanzamiento usa 8 de electricidad adicional. Las tormentas aumentan el riesgo de lanzamiento. Los satélites ayudan a proteger las fuentes de comida durante el clima severo.</p>
  <p>Ensamblaje · ${c.pads} / 16</p>${bar(c.pads,16)}
  ${c.last_flight?`<a class="more" href="${turnLink(c.last_flight.pid,c.last_flight.tick)}">Último vuelo · ${c.last_flight.success?'Alcanzó la órbita':'Lanzamiento fallido'} ↗</a>`:''}</section>`}
  </section>`
 })
 main.innerHTML=`<div class="title"><h1>Tecnología y crecimiento</h1><small>Día ${w.day} · Turno ${w.tick} asentado</small></div>
 <div class="eras">${info.eras.map((e,i)=>`<button class="${i===c.era?'active':i<c.era?'done':''}" data-cmd="stage" data-id="${i}">${e}</button>`).join('')}</div>
 <section class="card pad pressure"><div class="row"><h2>${icon('rise')}Era ${eraName(w)}</h2><small>Desde el turno ${c.since}</small></div>
 ${info.pressure.map(s=>`<p>${esc(s)}</p>`).join('')}
 <div class="changes">${[['Suelo',c.soil+'%'],['Contaminación',c.pollution+'%'],['Comidas perdidas',w.life?.missed??c.missed],['Madera',w.wood],['Piedra',w.stone],['Metal',c.metal],['Electricidad',c.power],['Déficit',c.shortage],['Piezas',c.parts]].map(([k,v])=>`<div><span>${k}</span>${v}</div>`).join('')}</div></section>
 <p class="guide">Los residentes eligen qué estudiar. Un descubrimiento surte efecto solo después de construir su prototipo. Los proyectos anteriores siguen disponibles, incluso después de comenzar una nueva era. Selecciona una tecnología para ver la lista completa de contribuyentes, incluidos los intentos fallidos.</p>
 ${pipeline.join('')}`
}


function dashboard(){
 const w=state.world
 if(!$('#map')){
  zoom=1
  main.innerHTML=`<div class="worldTop"><div id="date"></div><div id="progress"></div></div>
    <div id="mapNav"></div><div id="census"></div><div id="townJobs"></div><div id="giftNotice" aria-live="polite"></div><div class="dashboard"><div class="land">
     <div id="map"><div id="viewport"><div id="scene"><canvas aria-label="Mapa del asentamiento"></canvas><div id="markers"></div></div></div>
      <div class="tools left">${btn('out','minus','Alejar') }${btn('in','zoom','Acercar')}</div>
      <div class="tools right">${btn('layers','layers','Mostrar u ocultar etiquetas y residentes') }${btn('expand','expand','Ampliar mapa')}</div>
     </div>
     <section class="card metrics"></section></div>
     <section class="card feed"><div class="heading"><h2>${icon('pulse',21)}Decisiones en vivo</h2><a class="more" href="#log">Ver registro ${icon('arrow',16)}</a></div><a class="preview" href="#live"><b>Ver inferencia →</b><div id="preview">Esperando al modelo…</div></a><div id="feed"></div></section>
    </div><div id="eraStrip"></div><div class="dashboard lower"></div>`
  adjustZoom(0)
 }
 updateGiftNotice()
 const clockIcon=['Evening','Night'].includes(w.phase)?'moon':'sun'
 $('#date').innerHTML=`<h1>Día ${fmt(w.day)}</h1><span class="season">${icon('leaf')}${esc(seasonEs[w.season]||w.season)}</span><span>${icon(clockIcon)}${esc(phaseEs[w.phase]||w.phase)}</span><span>${icon(w.weather==='Clear'?'sun':'cloud')}${esc(weatherEs[w.weather]||w.weather)}</span>`
 const total=turnTotal()
 $('#progress').innerHTML=total?`<b>Turno ${fmt(w.tick+1)}</b>${bar(state.progress,total)}<span>${fmt(state.progress)}/${fmt(total)} decididos</span>`:`<a class="gold" href="#people/memorial">${emptyWorld}</a>`
 if(!total)$('#preview').textContent='No hay llamadas al modelo pendientes'
 if($('#map').dataset.tick!==String(w.tick)){
  $('#mapNav').innerHTML=mapNav(w)
  const rulesOpen=$('.lifeGuide')?.open
  $('#census').innerHTML=census(w)
  $('#townJobs').innerHTML=jobReport(w,mapTarget(),$('.jobBreakdown')?.open)
  if(rulesOpen&&$('.lifeGuide'))$('.lifeGuide').open=true
  if(mapTarget()==='region'&&w.lands)drawRegion(w)
  else{drawVillage($('canvas'),w,mapTarget());drawPeople()}
  $('.metrics').innerHTML=metrics(w)
  $('#eraStrip').innerHTML=eraStrip(w)
  $('.lower').innerHTML=projects(w)+votes(w)
  $('#map').dataset.tick=w.tick
 }
 showStream()
 const feed=$('#feed')
 if(!feed.matches(':hover')&&!feed.contains(document.activeElement)&&feed.scrollTop<2||!feed.children.length)feed.innerHTML=liveRows()
}
function adjustZoom(n){
 zoom=Math.max(1,Math.min(3,zoom+n))
 const view=$('#viewport'), ratio=zoom/(parseFloat($('#scene').style.width||'100')/100)
 $('#scene').style.width=zoom*100+'%'
 view.scrollLeft=(view.scrollLeft+view.clientWidth/2)*ratio-view.clientWidth/2
 view.scrollTop=(view.scrollTop+view.clientHeight/2)*ratio-view.clientHeight/2
 $('[data-cmd="out"]').disabled=zoom<=1
 $('[data-cmd="in"]').disabled=zoom>=3
}
function expand(){
 const full=$('#map').classList.toggle('full')
 const b=$('[data-cmd="expand"]')
 b.innerHTML=icon(full?'close':'expand')
 b.title=full?'Cerrar mapa':'Ampliar mapa'
 b.setAttribute('aria-label',b.title)
}
function filterOptions(list,value,names={}){return list.map(x=>`<option value="${esc(x)}" ${x===value?'selected':''}>${esc(names[x]||x)}</option>`).join('')}
function placeOptions(keys,current){return keys.map(k=>`<option value="${esc(k)}" ${current===k?'selected':''}>${label(k)}</option>`).join('')}
function directory(){
 const [,scope,region]=route()
 const memorial=scope==='memorial'
 const source=memorial?state.deceased:state.people
 const life=state.world.life
 if(!$('#residents')){
  main.innerHTML=`<div class="title"><h1>${memorial?'Memorial':'Residentes'} <small id="count" aria-live="polite"></small></h1><div class="rosterTabs"></div></div>
   <div class="filters"><label>${icon('search')}<input type="search" placeholder="Buscar por nombre o ID" aria-label="Buscar por nombre o ID"></label>
   <select aria-label="Ubicación" id="location"><option value="">Todas las ubicaciones</option>${placeOptions(Object.keys(places),scope)}</select>
   <select aria-label="Pueblo" id="town"></select><select aria-label="Rol" id="role"></select>
   ${!memorial&&life?`<select aria-label="Salud" id="condition"><option value="">Todas las condiciones</option>
   <option value="missed" ${scope==='hunger'?'selected':''}>Comida perdida</option>${filterOptions(['Healthy','Hungry','Malnourished','Ill','Critical'],scope==='critical'?'Critical':null,conditionEs)}</select>`:''}
   ${life?`<select aria-label="Generación" id="generation"><option value="">Todas las generaciones</option><option value="founders">Fundadores</option><option value="descendants" ${scope==='descendants'?'selected':''}>Nacidos aquí</option></select>`:''}
   </div><div id="residents"></div>`
  $('.filters').oninput=directory
 }
 const town=$('#town'),place=$('#location'),role=$('#role')
 const health=$('#condition')?.value,generation=$('#generation')?.value
 if(town.dataset.tick!==String(state.world.tick)){
  $('.rosterTabs').innerHTML=life||state.deceased.length?`<a href="#people" ${memorial?'':'aria-current="page"'}>Vivos · ${fmt(state.people.length)}</a><a href="#people/memorial" ${memorial?'aria-current="page"':''}>Memorial · ${fmt(state.deceased.length)}</a>`:''
  const towns=Object.keys(state.world.lands||{}).filter(k=>state.world.lands[k].founded!=null)
  town.innerHTML='<option value="">Todos los pueblos</option>'+placeOptions(towns,town.dataset.tick?town.value:decodeURIComponent(region||''))
  place.innerHTML='<option value="">Todas las ubicaciones</option>'+placeOptions(Object.keys(places),place.value)
  role.innerHTML='<option value="">Todos los roles</option>'+filterOptions([...new Set(source.map(p=>p.role))].sort(),role.value,roleEs)
  town.dataset.tick=state.world.tick
 }
 const q=$('input').value.trim().toLowerCase()
 const people=source.filter(p=>(!town.value||(p.town||'Alderfall')===town.value)&&(!place.value||p.place===place.value)&&(!role.value||p.role===role.value)
   &&(!health||(health==='missed'?p.hunger>0:p.condition===health))
   &&(!generation||(generation==='founders'?!p.born:!!p.born))
   &&(String(p.id)===q.replace(/^#/,'')||[p.name,...p.former_names||[]].some(n=>n.toLowerCase().includes(q))))
   .sort((a,b)=>(memorial?b.died-a.died:0)||byName(a,b))
 $('#count').textContent=people.length===source.length?fmt(source.length):fmt(people.length)+' de '+fmt(source.length)
 const empty=source.length?'Ningún residente coincide con estos filtros.':memorial?'No se ha registrado ningún fallecimiento.':emptyWorld
 $('#residents').innerHTML=people.map(p=>`<a class="card resident ${memorial?'memorial':''}" href="#resident/${p.id}">${avatar(p,56)}<div><b>${esc(p.name)}</b><p>${esc(roleEs[p.role]||p.role)} · Edad ${p.age}${p.generation?' · Gen '+p.generation:''}</p><small>${icon('pin',13)} ${label(p.place)} · ${label(p.town||'Alderfall')}</small>
 ${memorial?`<p>Falleció en el turno ${fmt(p.died)} · ${esc(causeEs[p.cause]||p.cause)}</p>`:p.condition?`<div class="row">${conditionTag(p)}<small>Salud ${p.health}${p.hunger?' · Perdió '+p.hunger:''}</small></div>`:''}
 </div>${icon('next')}</a>`).join('')||`<p>${empty}</p>`
}

function pagination(more,before){
 return `<div class="paging">${pageBefore?'<button data-cmd="latest">Volver a lo más reciente</button>':''}${more?`<button data-cmd="older" data-id="${before}">Entradas anteriores ${icon('arrow',16)}</button>`:''}</div>`
}
function displayValue(k,v){
 if(v==null)return '—'
 if(k==='role')return roleEs[v]||v
 if(k==='condition')return conditionEs[v]||v
 if(k==='place')return placeEs[v]||v
 if(k==='town')return publicName(v)
 return v
}
function deltas(a,b){
 if(!a)return ''
 const fieldEs={name:'Nombre',age:'Edad',role:'Rol',condition:'Condición',health:'Salud',nutrition:'Nutrición',hunger:'Comidas perdidas seguidas',energy:'Energía',food:'Comida',coins:'Monedas',town:'Pueblo',place:'Lugar',belief:'Creencia',motivation:'Motivación'}
 const changes=['name','age','role','condition','health','nutrition','hunger','energy','food','coins','town','place','belief','motivation'].map(k=>[fieldEs[k]||k,displayValue(k,a[k]??'—'),displayValue(k,b[k]??'—')])
 if(b.children?.length!==a.children?.length&&b.children?.length){
  const names=p=>p.children?.map(id=>person(id).name).join(', ')||'Ninguno'
  changes.push(['Hijos',names(a),names(b)])
 }
 if(a.tool||b.tool){
  const kit=p=>p.tool?(toolEs[p.tool.name]||p.tool.name)+' ('+p.tool.durability+')':'ninguna'
  changes.push(['Herramienta',kit(a),kit(b)])
 }
 if(a.expertise&&b.expertise) ['Bienestar','Industria','Conocimiento'].forEach((s,i)=>changes.push(['Habilidad de '+s,a.expertise[i],b.expertise[i]]))
 for(const id of new Set([...Object.keys(a.relationships||{}),...Object.keys(b.relationships||{})])){
  changes.push(['Vínculo con '+person(id).name,a.relationships?.[id]||0,b.relationships?.[id]||0])
 }
 return `<div class="changes">${changes.filter(([,f,t])=>f!==t).map(([k,f,t])=>`<div><span>${esc(k)}</span> ${esc(f)} <em>→</em> ${esc(t)}</div>`).join('')||'Sin cambios en el estado personal'}</div>`
}
function pastRow(r,i,rows){
 const earlier=rows[i+1]?.person
 return `<a class="past" href="${turnLink(r.pid,r.tick)}"><div class="row"><small>${r.tick?'Turno '+fmt(r.tick)+' · Día '+fmt(Math.ceil(r.tick/4)):'Fundación'}</small>${tag(r.action)}${r.person.died===r.tick?tag('Death'):''}${icon('next',16)}</div>
  ${r.decision?`<p>“${esc(r.decision.reason)}”</p>`:''}<p class="result">${esc(r.effect)}</p>
  ${r.person.died===r.tick?`<p class="down">Registro final · ${esc(causeEs[r.person.cause]||r.person.cause)}</p>`:''}
  ${deltas(earlier,r.person)}</a>`
}
function healthProfile(p){
 if(!p.condition)return ''
 const meter=(name,value)=>`<div class="vital${value<=25?' low':''}"><div class="row"><span>${name}</span><b>${fmt(value)} / 100</b></div>${bar(value,100)}</div>`
 return `<div class="healthProfile"><div class="row">${conditionTag(p)} <small>Generación ${fmt(p.generation)} · #${fmt(p.id)}</small></div>
  ${p.died!=null?`<p class="epitaph">${esc(causeEs[p.cause]||p.cause)} · <a class="gold" href="${turnLink(p.id,p.died)}">Falleció en el turno ${fmt(p.died)} ↗</a></p>`:''}
  ${meter('Salud',p.health)}${meter('Nutrición',p.nutrition)}
  <small>Comidas perdidas consecutivas · ${fmt(p.hunger)}</small>
  ${p.last_meal?`<small>Última comida · ${p.last_meal==='pantry'?'Despensa pública':'Reservas personales'}</small>`:''}
  ${p.vocation?`<small>Aprendiendo un oficio · ${esc(p.vocation)}</small>`:''}
  <h3>Familia</h3>
  <a class="gold" href="${turnLink(p.id,p.born||0)}">${p.born?'Nacido en el turno '+fmt(p.born):'Fundador · Turno 0'} ↗</a>
  ${p.parent!=null?`<p>Progenitor · ${link(p.parent)}</p>`:''}
  <p>Hijos · ${p.children?.length?p.children.map(link).join(', '):'Ninguno'}</p></div>`
}
function profile(p){
 const ties=Object.entries(p.relationships||{}).sort((a,b)=>b[1]-a[1])
 return `<div class="card bio pad ${p.died!=null?'memorial':''}">${avatar(p,80)}<h1>${esc(p.name)}</h1><p>${esc(p.trait)} ${esc((roleEs[p.role]||p.role).toLowerCase())} · Edad ${p.age}</p><small>${icon('pin',15)} ${label(p.place)} · ${label(p.town||'Alderfall')}</small>
  <a class="more" href="${registryLink('person:'+p.id)}">${p.former_names?.length?'Antes: '+esc(p.former_names.join(', ')):'Historial de nombres'} ↗</a>
  ${healthProfile(p)}
  ${p.town?`<h3>Equipo</h3><p>${p.tool?label(p.tool.name)+' · +'+p.tool.bonus+' · '+p.tool.durability+' usos restantes':'Sin herramientas'}</p><a class="more" href="${townLink(p.town)}">Mapa del pueblo ↗</a>`:''}
  <div class="personal">${[['Energía',p.energy],['Comida',p.food],['Monedas',p.coins]].map(([name,v])=>`<div><small>${name}</small><strong>${v}</strong></div>`).join('')}</div>
  ${p.expertise?`<h3>Competencias</h3><div class="changes">${p.expertise.map((n,i)=>`<div><span>${['Bienestar','Industria','Conocimiento'][i]}</span>${n}</div>`).join('')}</div>`:''}
  <h3>Creencia</h3><p>${esc(p.belief)}</p><h3>Motivación</h3><p>${esc(p.motivation)}</p>
  <h3>Relaciones · ${ties.length}</h3><div class="ties">${ties.map(([id,v])=>`<div class="row">${avatar(person(id),24)}${link(id)}<b class="${v<0?'down':''}">${signed(v)}</b></div>`).join('')}</div>
  <a class="more" href="#log/person/${p.id}">Todas las llamadas al modelo ${icon('arrow',16)}</a></div>`
}
async function resident(id,token){
 const data=await fetchData('person',{pid:id,before:pageBefore})
 if(token!==epoch)return
 const p=person(id)
 document.title=p.name+' · '+home()
 main.innerHTML=`<a class="crumb" href="${p.died!=null?'#people/memorial':'#people'}">${icon('back',16)} ${p.died!=null?'Memorial':'Todos los residentes'}</a><div class="split"><aside>${profile(p)}</aside><div><div id="intent"></div><pre id="personalLive" hidden></pre>${block('book','Historial personal',data.rows.map(pastRow).join(''),`<small>${fmt((p.died??state.world.tick)-(p.born||0)+1)} registros</small>`)}${pagination(data.more,data.rows.at(-1)?.tick)}</div></div>`
 intent(p)
}
function intent(p){
 if(!$('#intent'))return
 const key=[p.id,p.status,state.world.tick].join()
 if($('#intent').dataset.key===key)return
 $('#intent').dataset.key=key
 $('#intent').innerHTML=p.died==null&&p.status?`<a class="intent card" href="${turnLink(p.id,state.world.tick+1)}">${icon('pulse')} Turno ${fmt(state.world.tick+1)} · ${p.intent?'Eligió '+esc((actions[p.intent]||p.intent).toLowerCase())+' · Esperando resultados':p.status==='running'?'Decidiendo':'Reintento pendiente'}${icon('next',16)}</a>`:''
}
function logOptions(pid){
 return `<option value="">Todos los residentes</option>${allResidents().map(p=>`<option value="${p.id}" ${+pid===p.id?'selected':''}>${esc(p.name)} · #${p.id}${p.died!=null?' · Fallecido':''}</option>`).join('')}`
}
function logFilters(){
 const [,filter,val]=route()
 return `<div class="title"><h1>Registro de decisiones</h1><span class="muted">${esc(state?.model||'qwen3.5:latest')} · Inferencia local (Ollama)</span></div>
 <div class="filters"><select id="who" aria-label="Residente" data-tick="${state.world.tick}">${logOptions(filter==='person'?val:null)}</select>
 <select id="status" aria-label="Estado"><option value="">Todos los estados</option>${filterOptions(['running','accepted','failed','interrupted'],filter==='produce'?'accepted':null,statusEs)}</select>
 <select id="action" aria-label="Acción asentada"><option value="">Todas las acciones</option>${Object.keys(actions).filter(a=>!['arrival','birth'].includes(a)).map(a=>`<option value="${a}" ${filter==='produce'&&a==='tend'?'selected':''}>${actions[a]} (asentada)</option>`).join('')}</select>
 <input type="number" id="tick" min="1" placeholder="N.º de turno" aria-label="Número de turno" value="${['turn','produce'].includes(filter)&&Number.isInteger(+val)?+val:''}">
 <button data-cmd="reset">Restablecer</button></div><div id="log"></div>`
}
async function logPage(token){
 if(!$('#log')){
  main.innerHTML=logFilters()
  $('.filters').oninput=()=>{pageBefore=undefined;render()}
 }
 const who=$('#who')
 if(who.dataset.tick!==String(state.world.tick)&&who!==document.activeElement){
  who.innerHTML=logOptions(who.value)
  who.dataset.tick=state.world.tick
 }
 const data=await fetchData('log',{pid:$('#who').value,status:$('#status').value,action:$('#action').value,tick:$('#tick').value,before:pageBefore})
 if(token!==epoch)return
 $('#log').innerHTML=`<section class="card">${data.rows.map(a=>{
 const p=person(a.pid)
 return `<a href="${turnLink(a.pid,a.tick)}" class="logRow">${avatar(p)}<div><div class="row"><b>${esc(a.name||p.name)}</b><small>Turno ${fmt(a.tick)}</small>${a.decision?tag(a.decision.action):tag(a.status)}<time>${time(a.started)} · #${a.id}</time></div><p>${esc(a.decision?.reason||a.error||'Esperando respuesta del modelo…')}</p>${a.decision?`<p class="result">${esc(a.effect||'Decisión aceptada · Esperando asentamiento')}</p>`:''}</div>${icon('next',15)}</a>`
 }).join('')||'<p class="pad">Ninguna llamada coincide con estos filtros.</p>'}</section>${pagination(data.more,data.rows.at(-1)?.id)}`
}
const giftIcon='<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" aria-hidden="true"><path d="M3 8h18v4H3zM5 12v9h14v-9M12 8v13M12 8c-6 0-8-5-4-5 3 0 4 5 4 5s1-5 4-5c4 0 2 5-4 5Z"/></svg>'
const giftResource=r=>resourceEs[r.resource]?esc(resourceEs[r.resource]):esc(r.resource)
const giftName=r=>r.pid==null?'Almacenes públicos':esc(person(r.pid)?.name||('Residente #'+r.pid))
const recentGifts=()=>Array.isArray(state.gifts)?state.gifts:[]
function updateGiftNotice(){
 const box=$('#giftNotice'), rows=recentGifts()
 const gift=rows.find(r=>r.source==='gods'&&r.tick===state.world.tick)||rows.find(r=>r.status==='pending')||rows.find(r=>r.tick===state.world.tick)
 const key=gift?JSON.stringify(gift)+giftName(gift):''
 if(box.dataset.key===key)return
 box.dataset.key=key
 if(!gift){box.replaceChildren();return}
 const pending=gift.status==='pending'
 box.innerHTML=`<a href="#chronicle/gifts" class="giftNotice card">${giftIcon}
 <b>${gift.source==='gods'?'Regalo de los dioses':pending?'Regalo pendiente':gift.status==='unapplied'?'Regalo no entregado':'Regalo registrado · Turno '+fmt(gift.tick)}</b>
 <span>${giftName(gift)} · ${fmt(pending||gift.status==='unapplied'?gift.amount:gift.applied)} ${giftResource(gift)} ${pending?'solicitado':gift.status==='unapplied'?'no aplicado':'recibido'}</span>
 <span class="more">Ver regalos ${icon('arrow',16)}</span></a>`
}
function giftReceipt(r){
 const who=r.pid==null?null:person(r.pid)
 const waiting=r.status==='pending'
 const unapplied=r.status==='unapplied'
 const partial=!waiting&&!unapplied&&r.applied<r.amount
 const name=who?`<a class="gold" href="#resident/${who.id}">${giftName(r)}</a>`:giftName(r)
 const tick=r.tick==null?'':`Turno ${fmt(r.tick)}`
 const url=who?turnLink(who.id,r.tick):'#log/turn/'+r.tick
 const resource=giftResource(r)
 return `<article class="giftRow"${r.detail?' title="'+esc(r.detail)+'"':''}>
 <div class="giftWho">${who?avatar(who,36):`<span class="statIcon">${icon('home',19)}</span>`}
 <div><b>${name}</b>${r.source==='gods'?'<small class="gold">Regalo de los dioses</small>':''}<small>Regalo n.º ${fmt(r.id)}${r.pid==null?'':' · ID '+fmt(r.pid)}</small></div></div>
 <div><b>${fmt(r.amount)} ${resource}</b><small>${r.requested_tick!=null?'Solicitado en el turno '+fmt(r.requested_tick):''}</small></div>
 <div>${unapplied?'<small>El destinatario falleció antes de la entrega</small>':waiting?'<span class="tag trade">Pendiente</span>':`<b class="giftGain">+${fmt(r.applied)} ${resource}</b><small>${fmt(r.before)} → ${fmt(r.after)}${partial?' · '+fmt(r.amount-r.applied)+' por encima de la capacidad':''}</small>`}</div>
 <div>${waiting?'<small>Tras el asentamiento</small>':`${unapplied?'<span class="tag failed">No entregado</span>':`<span class="tag ${partial?'trade':'settled'}">${partial?(r.applied?'Parcial':'En capacidad máxima'):'Entregado'}</span>`}
 <a href="${url}">${tick} ↗</a>`}</div></article>`
}
function giftPanel(rows,all=false){
 if(!rows?.length)return ''
 return `<section class="card gifts"><div class="heading"><h2>${giftIcon}Regalos</h2>
 ${all?'':`<a class="more" href="#chronicle/gifts">Todos los comprobantes ${icon('arrow',16)}</a>`}</div>
 <div class="giftNote">Los regalos llegan después de que los residentes actúan, comen y se asienta el turno. Los residentes ven los saldos actualizados en su siguiente turno.${all&&state.world.life?.aid?`<p>${esc(state.world.life.aid)}</p>`:''}</div>
 ${rows.map(giftReceipt).join('')}</section>`
}
async function giftHistory(token){
 const key=JSON.stringify(recentGifts())
 const data=await fetchData('gifts',{before:pageBefore})
 if(token!==epoch)return
 const rows=data.rows||[]
 main.innerHTML=`<div class="chronicle" id="giftHistory"><a class="crumb" href="#chronicle">${icon('back',16)} Crónica</a>
 ${giftPanel(rows,true)||'<p>No hay regalos registrados.</p>'}${pagination(data.more,rows.at(-1)?.id)}</div>`
 $('#giftHistory').dataset.key=key
}
function updateGiftPreview(){
 const box=$('#giftPreview')
 if(!box)return
 const rows=recentGifts().slice(0,3)
 const key=JSON.stringify(rows)+rows.map(giftName).join()
 if(box.dataset.key!==key&&!box.contains(document.activeElement)){
  box.dataset.key=key
  box.innerHTML=giftPanel(rows)
 }
}
async function chronicle(token){
 if(route()[1]==='gifts')return giftHistory(token)
 const data=await fetchData('chronicle',{before:pageBefore})
 if(token!==epoch)return
 const stockEs={food:'Comida',wood:'Madera',stone:'Piedra',treasury:'Tesoro'}
 main.innerHTML=`<div class="title"><h1>Crónica</h1><small>Cuatro turnos por día · Siete días por estación</small></div><div class="chronicle">${pageBefore?'':'<div id="giftPreview"></div>'}${data.rows.map(({world:w,events,created},i)=>{
  const prev=data.rows[i+1]?.world
  return `<section class="card pad"><div class="row"><h2>${w.tick?'Turno '+fmt(w.tick):'Fundación'}</h2><small>${stamp(created)}</small>${w.tick?`<a class="more" href="#log/turn/${w.tick}">Decisiones ${icon('arrow',16)}</a>`:''}</div><p class="gold">Mundo tras el asentamiento · ${when(w)} · Era ${eraName(w)}</p>
   ${lifeEvents(w)}${jobReport(w)}${events.map(e=>`<p>${esc(e)}</p>`).join('')}
   <div class="changes">${['food','wood','stone','treasury'].map(k=>`<div><span>${stockEs[k]}</span> ${fmt(w[k])} ${prev?'('+signed(w[k]-prev[k])+')':''}</div>`).join('')}</div>
   ${raw('Estado del mundo',w)}</section>`
 }).join('')}</div>${pagination(data.more,data.rows.at(-1)?.world.tick)}`
 updateGiftPreview()
}
function attemptDetails(a){
 const body=a.request.body, response=a.response
 return `<section class="card pad"><div class="row"><h2>Llamada al modelo n.º ${a.id}</h2>${tag(a.status)}</div>
 <p class="muted">${stamp(a.started)} · ${a.ended?((a.ended-a.started)).toFixed(2)+' s':'En curso'} ${response?.usage?` · ${response.usage.prompt_tokens} de entrada / ${response.usage.completion_tokens} tokens de salida`:''}</p>
 <p>${esc(body.model)} · ${esc(a.request.runtime||'ollama')}</p>${a.error?`<p class="down">${esc(a.error)}</p>`:''}
 <h3>Memorias recuperadas</h3>${a.request.memories.map(m=>`<p><a class="gold" href="${turnLink(a.pid,m.tick)}">Turno ${m.tick} ↗</a> · ${esc(m.memory)}</p>`).join('')}
 <h3>Acciones disponibles</h3><div class="options">${Object.entries(a.request.options).map(([k,v])=>`<p class="${a.decision?.action===k?'gold':''}"><b>${esc(actions[k]||k)}</b> · ${esc(v)}</p>`).join('')}</div>
 ${raw('Prompt del sistema',(a.request.messages||body.messages)[0].content)}${raw('Prompt del residente',(a.request.messages||body.messages)[1].content)}${raw('Solicitud completa y ajustes de muestreo',body)}${raw('Respuesta del modelo',response?.chunks?{...response,chunks:undefined}:response)}
 ${response?.chunks?raw('Fragmentos en streaming · milisegundos transcurridos y datos sin procesar',response.chunks):''}
 </section>`
}
function produceChoice(decision,ledger,w){
 if(decision?.action!=='tend'||(decision.fallback===undefined&&ledger?.fallback===undefined))return ''
 const choice=ledger?.fallback??decision.fallback
 const target=ledger?.fallback_target
 const reason=ledger?.blocked
 const status=!ledger?'Esperando asentamiento':reason?'Rechazada · '+(blockedReason[reason]||reason):'Plaza cubierta'
 const use=ledger&&choice?(ledger.fallback_used?'Usada en el mismo orden':reason?'No usada':'No necesaria'):''
 return `<div class="produceChoice">
  <div><small>Solicitud de producción</small><b class="${reason?'down':''}">${esc(status)}</b></div>
  <div><small>Alternativa voluntaria</small><span>${choice?tag(choice):'Ninguna elegida'}
   ${target!=null?' · '+label(target,w):''}${use?`<b class="${ledger.fallback_used?'used':''}">${use}</b>`:''}</span></div>
 </div>`
}
function lotteries(a,total){
 const draw=(name,rank,seed)=>`<div><span>${name}</span><strong>${fmt(rank)} de ${fmt(total)}</strong><small>Semilla ${esc(seed)}</small></div>`
 return `<div class="lotteries">${draw('Sorteo de acciones',a.rank,a.seed)}${draw('Sorteo de comidas',a.meal_rank,a.meal_seed)}</div>
 <p class="muted">El primer sorteo ordena las acciones. Después de que todos actúan, un sorteo independiente fija el orden de las comidas.</p>`
}
function impact(a,tick){
 if(!a)return ''
 const total=a.total??livingAt(tick-1), separate=a.meal_rank!=null
 return `${separate?lotteries(a,total):''}
 <h3>Efectos directos${separate?'':' · Acción '+fmt(a.rank)+' de '+fmt(total)}</h3>
 <p class="muted">Cambios en el momento de la resolución, antes de las comidas y del anochecer.${separate?'':' El sorteo del turno usó la semilla '+esc(a.seed)+'.'}</p>
 <div class="impact">${Object.entries(a.changes).map(([name,[from,to]])=>`<div><b>${esc(name)}</b><span>${esc(from)}</span>${icon('arrow',16)}<span>${esc(to)}</span></div>`).join('')||'<p>Sin cambios directos en el estado.</p>'}</div>`
}

async function turnPage(id,t,token){
 const {before,after,attempts,start,end,ledger,recalled=[],gifts}=await fetchData('turn',{pid:id,tick:t})
 if(token!==epoch)return
 const p=person(id),d=attempts.find(a=>a.decision)?.decision
 const birth=after?.action==='birth'
 const final=after?.person.died===t
 const newborns=after?.person.children?.filter(child=>person(child).born===t)||[]
 document.title=p.name+' · Turno '+t+' · '+home()
 main.innerHTML=`<div class="trace"><a class="crumb" href="#resident/${id}">${icon('back',16)} Historial de ${esc(p.name)}</a>
 <div class="row traceHead">${avatar(p,58)}<div><h1>${esc(before?.person.name||after?.person.name||p.name)} · ${t?'Turno '+fmt(t):'Fundación'}</h1><small>${when((birth?end:start||end).world)}</small></div></div>
 <pre id="personalLive" hidden></pre><div class="card pad">${d?`<div class="row"><h2>Decisión</h2>${tag(d.action)}</div><p class="gold">${esc(attempts.find(a=>a.decision).request.options[d.action])}</p><p>“${esc(d.reason)}”</p>${d.speech?`<p><b>${['rename','propose'].includes(d.action)?'Nombre elegido':'Discurso propuesto'}</b> · ${esc(d.speech)}</p>`:''}`:''}
 ${produceChoice(d,ledger,start?.world)}
 ${birth?`<h2>Nacimiento</h2><p>Primer registro de ${link(id)}${after.person.parent!=null?` · Progenitor ${link(after.person.parent)} · <a class="gold" href="${turnLink(after.person.parent,t)}">Decisión del progenitor ↗</a>`:''}</p><p>Un nacimiento no tiene llamada al modelo.</p>`:`<h3>${t?'Resultado':'Llegada'}</h3>`}<p class="result">${esc(after?.effect||'Pendiente. El mundo avanza cuando todos los residentes han elegido una acción.')}</p>
 ${after?`
 ${final?`<p class="epitaph">${tag('Death')} Turno final · Edad ${after.person.age} · ${esc(causeEs[after.person.cause]||after.person.cause)} · <a class="gold" href="#people/memorial">Memorial ↗</a></p>`:''}
 ${newborns.map(child=>`<p>${tag('birth')} ${link(child)} · <a class="gold" href="${turnLink(child,t)}">Registro de nacimiento ↗</a></p>`).join('')}
 ${impact(ledger,t)}
 ${ledger?.naming?`<a class="more" href="${registryLink(ledger.naming.key)}">Historial de nombres ↗</a>${raw('Decisión de nombre',ledger.naming)}`:''}
 ${before?`<h3>Cambios netos del turno completo</h3>${deltas(before.person,after.person)}`:after.person.condition?`<div class="changes"><div>${esc(conditionEs[after.person.condition]||after.person.condition)}</div><div>Salud ${after.person.health}</div><div>Nutrición ${after.person.nutrition}</div><div>Generación ${after.person.generation}</div></div>`:''}
 ${after.links?.length?'<h3>Interacciones</h3>':''}${(after.links||[]).map(l=>{
  const other=l.actor===id?l.target:l.actor
  return `<p>${esc(l.detail)} <a class="gold" href="${turnLink(other,t)}">Ver turno de ${esc(person(other).name)} ↗</a></p>`}).join('')}
 <h3>Memoria almacenada</h3><p>${esc(after.memory)}</p>
 ${recalled.length?`<h3>Recordada en los próximos 48 turnos</h3><div class="row">${recalled.map(n=>`<a class="gold" href="${turnLink(id,n)}">Turno ${fmt(n)} ↗</a>`).join('')}</div>`:''}`:''}
 ${ledger?.meal_rank!=null?raw('Libro de asentamiento',ledger):''}
 ${before?raw('Estado personal antes',before.person):''}${after?raw('Estado personal después',after.person):''}</div>
 ${giftPanel(gifts)}
 ${attempts.map(attemptDetails).join('')}
 <section class="card pad"><h2>Consecuencias compartidas</h2><p class="muted">Los residentes ven el mismo mundo inicial. El sorteo de acciones resuelve las pretensiones en conflicto antes de las comidas y las reglas nocturnas. Las promesas en el discurso no transfieren bienes. Observa la acción elegida y su resultado.</p>
 ${end?lifeEvents(end.world)+jobReport(end.world):''}
 ${end?end.events.map(e=>`<p>${esc(e)}</p>`).join(''):''}
 ${start?raw('Mundo antes',start.world):''}${end?raw('Mundo después',end.world):''}
 ${t?`<a class="more" href="#log/turn/${t}">Todas las llamadas del turno ${t} ${icon('arrow',15)}</a>`:''}</section>
 <div class="paging">${t>(p.born||0)?`<a href="${turnLink(id,t-1)}">← Turno anterior</a>`:''}${t<(p.died??state.world.tick)?`<a href="${turnLink(id,t+1)}">Turno siguiente →</a>`:''}</div></div>`
}
async function render(){
 if(!state)return
 const token=++epoch, [view,id,t]=route()
 try{
  if(view==='people')directory()
  else if(view==='live')livePage()
  else if(view==='lands')landsPage()
  else if(view==='names')await registry(token)
  else if(view==='progress')science()
  else if(view==='invention')await invention(id,token)
  else if(view==='resident'&&roster.has(+id))await resident(+id,token)
  else if(view==='log')await logPage(token)
  else if(view==='chronicle')await chronicle(token)
  else if(view==='turn'&&roster.has(+id))await turnPage(+id,+t,token)
  else dashboard()
  showStream()
 }catch(e){
  if(token===epoch)main.innerHTML='<p class="pad">Este registro no está disponible. <a class="gold" href="#world">Volver al mundo</a></p>'
  console.error(e)
 }
}
function go(){
 pageBefore=undefined
 main.innerHTML=''
 window.scrollTo(0,0)
 document.title=home()+' · '+(tabs[route()[0]]?.[1]||'Observador')
 navigation()
 render()
}
let streamData, pulseFlag=false, fetching=false
function activeText(s){
 return s.text||'Leyendo estado y memorias…'
}
function runningPerson(id){
 return streamData?.slots.find(s=>s.pid===+id)
}
function showStream(){
 const d=streamData
 if(!d||!state||!state.people.length||d.tick<state.world.tick+1)return
 const total=d.total??turnTotal()
 const [view,id,t]=route()
 if(view==='live'){
  if(!$('#slots'))return
  const settled=['Settled','Resuelto'].includes(state.health?.note)
  $('#working').textContent=d.slots.length===0&&settled?'Turno asentado · Preparando las siguientes llamadas':d.slots.length+' generando · '+d.ready+' decididos · '+Math.max(0,total-d.slots.length-d.ready)+' esperando · '+fmt(total)+' en total'
  $('#turnCount').textContent='Turno '+fmt(d.tick)
  $('#slotBar i').style.width=pc(d.ready,total)+'%'
  for(const slot of document.querySelectorAll('.slot')){
    slot.hidden=+slot.dataset.slot>=(d.parallel||16)
    const s=d.slots.find(s=>s.slot===+slot.dataset.slot)
    if(!s){
      if(slot.dataset.id){
        slot.textContent='Esperando'
        slot.classList.add('idle')
        delete slot.dataset.id
      }
      continue
    }
    if(+slot.dataset.id!==s.id||slot.dataset.name!==person(s.pid).name){
      slot.dataset.id=s.id
      slot.dataset.name=person(s.pid).name
      slot.classList.remove('idle')
      const p=person(s.pid)
      slot.innerHTML=`<div class="row">${avatar(p,32)}${link(s.pid)}<a class="more" href="${turnLink(s.pid,d.tick)}">#${s.id} ${icon('next',14)}</a></div><a href="${turnLink(s.pid,d.tick)}" class="chunk"></a>`
    }
    const box=slot.querySelector('.chunk')
    if(box.textContent!==activeText(s)){
      box.textContent=activeText(s)
      box.scrollTop=box.scrollHeight
    }
  }
 }else if(view==='world'){
  const box=$('#preview')
  if(!box)return
  const s=d.slots.find(s=>s.text)||d.slots[0]
  if(!s){box.textContent=d.ready===total?'Asentando todas las decisiones…':'Preparando las siguientes llamadas al modelo…';return}
  const text=s.text.match(/"reason"\s*:\s*"([^"]*)/)?.[1]
  box.textContent=person(s.pid).name+' · '+(text||activeText(s))
 }else if(view==='resident'||(view==='turn'&&+t===d.tick)){
  const box=$('#personalLive')
  if(!box)return
  const s=runningPerson(id)
  box.hidden=!s
  if(s)box.textContent=activeText(s)
 }
}
function livePage(){
 if(!$('#slots')){
  main.innerHTML=`<div class="title"><h1>Inferencia en vivo</h1><span class="muted">${esc(state?.model||'qwen3.5:latest')} · Inferencia local (Ollama)</span></div>
  <div class="card watch"><div class="row"><b class="gold" id="turnCount"></b><span id="working">Conectando con el flujo en vivo…</span></div><div id="slotBar">${bar(0,turnTotal())}</div></div>
  <div id="slots">${Array.from({length:16},(_,i)=>`<div data-slot="${i}" class="card slot idle">Esperando</div>`).join('')}</div>
  <div class="title"><h2>${icon('book')}Último asentamiento</h2><a href="#chronicle" class="more">Crónica ${icon('arrow',16)}</a></div><div id="settlement"></div><div class="title"><h2>${icon('pulse')}Últimas decisiones</h2><a class="more" href="#log">Registro completo ${icon('arrow',16)}</a></div><section class="card" id="recent"></section>`
 }
 $('#slots').hidden=!state.people.length
 if(!state.people.length){
  $('#working').textContent=emptyWorld
  $('#turnCount').textContent='Turno '+fmt(state.world.tick)
  $('#slotBar i').style.width='0%'
 }
 $('#settlement').innerHTML=eraStrip(state.world)+`<div class="card pad"><b class="gold">Turno ${fmt(state.world.tick)}</b> · ${when(state.world)}
 ${lifeEvents(state.world)}${jobReport(state.world,null,$('.jobBreakdown')?.open)}${state.events.map(e=>`<p>${esc(e)}</p>`).join('')}<a class="more" href="#log/turn/${state.world.tick}">Inspeccionar resultados ${icon('arrow',16)}</a></div>`
 if(!$('#recent').matches(':hover')||!$('#recent').children.length)$('#recent').innerHTML=liveRows()
 showStream()
}
function connectStream(){
 const connection=new EventSource('/api/live')
 connection.onmessage=e=>{
  const next=JSON.parse(e.data), prev=streamData
  streamData=next
  showStream()
  if(!prev||next.tick!==prev.tick||next.total!==prev.total||next.ready!==prev.ready||next.slots.map(s=>s.id).join()!=prev.slots.map(s=>s.id).join()){
   pulseFlag=true
  }
 }
 connection.onerror=()=>{if($('#working')&&state?.people.length)$('#working').textContent='Reconectando con la inferencia…'}
 setInterval(()=>{if(pulseFlag&&!fetching){pulseFlag=false;poll()}},450)
}


let timer
async function poll(){
 if(fetching)return
 fetching=true
 clearTimeout(timer)
 try{
  const last=state
  state=await fetchData('world')
  state.deceased??=[]
  roster.clear()
  for(const p of [...state.people,...state.deceased])roster.set(p.id,p)
  headingName()
  const note=state.health?.note||''
  const paused=note.startsWith('Paused')||note.startsWith('Pausado')
  const retrying=note.startsWith('Retrying')||note.startsWith('Reintentando')
  const healthy=state.health&&state.now-state.health.updated<30&&!paused&&!retrying
  $('#live').textContent=!state.people.length?'Finalizado':healthy?'En vivo':retrying?'Reintentando':'Pausado'
  $('#live').className=state.people.length&&healthy?'live':''
  if(!healthy&&$('#working'))$('#working').textContent=state.health?.note||'Esperando al simulador'
  if(!last)go()
  else{
   const [view,id,t]=route()
   const advanced=state.world.tick!==last.world.tick
   if(view==='world')dashboard()
   else if(view==='live')livePage()
   else if(view==='resident') {
    if(advanced&&!pageBefore)await render()
    else if(roster.has(+id))intent(person(+id))
   }else if(view==='turn'&&+t>last.world.tick&&(advanced||person(+id)?.status!==last.people.find(p=>p.id===+id)?.status)){
    const open=[...document.querySelectorAll('details[open]')].map(d=>d.querySelector('summary').textContent)
    await render()
    document.querySelectorAll('details').forEach(d=>d.open=open.includes(d.querySelector('summary').textContent))
   }else if(view==='log'&&!pageBefore&&scrollY<100&&!$('#log')?.matches(':hover')&&!$('#log')?.contains(document.activeElement))await render()
   else if(view==='chronicle'&&!pageBefore){
    const idle=scrollY===0&&!$('details[open]')&&!main.contains(document.activeElement)
    if(id==='gifts'){
     const history=$('#giftHistory')
     if(idle&&history&&history.dataset.key!==JSON.stringify(recentGifts()))await render()
    }else if(advanced&&idle)await render()
    else updateGiftPreview()
   }
   else if(advanced&&(view==='lands'||(view==='names'&&!pageBefore&&document.activeElement?.id!=='subject')||view==='invention'||view==='progress'||view==='people'))await render()
  }
 }catch(e){$('#live').textContent='Sin conexión';$('#live').className='';console.error(e)}
 fetching=false
 timer=setTimeout(poll,3000)
}
window.addEventListener('hashchange',go)
window.addEventListener('keydown',e=>{if(e.key==='Escape'&&$('#map.full'))expand()})
main.addEventListener('click',e=>{
 const button=e.target.closest('[data-cmd]')
 if(!button)return
 const cmd=button.dataset.cmd
 if(cmd==='stage')$('#era'+button.dataset.id).scrollIntoView({block:'start'})
 if(cmd==='expand')expand()
 if(cmd==='layers')$('#markers').hidden=!$('#markers').hidden
 if(cmd==='in'||cmd==='out')adjustZoom(cmd==='in'?.5:-.5)
 if(cmd==='reset'){if(location.hash==='#log')go();else location.hash='log'}
 if(cmd==='older'||cmd==='latest'){
  pageBefore=button.dataset.id
  window.scrollTo(0,0)
  render()
 }
})
navigation()
connectStream()
poll()
