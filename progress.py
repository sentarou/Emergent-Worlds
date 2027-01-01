"""Historical eras are gates. All research, prototypes and launches require resident actions."""
import random

import i18n

ERAS = ['Agraria','Clásica','Medieval','Industrial','Eléctrica','Información','Espacial']
TREE = [
 [('canals','Canales','Protege los cultivos contra la sequía y mejora el rendimiento de la fruta'),
  ('bronze','Herramientas de bronce','Reduce el coste de energía al extraer materiales'),
  ('script','Escritura','Comparte descubrimientos y acelera la investigación')],
 [('rotation','Rotación de cultivos','Protege el suelo y aumenta la producción de comida'),
  ('mill','Molinos de agua','Produce más madera por viaje'),
  ('schools','Universidades','Forma nuevos investigadores más rápido')],
 [('sanitation','Saneamiento','Limita las pérdidas por vivienda abarrotada'),
  ('steam','Máquinas de vapor','Duplica la producción de metal a cambio de humo'),
  ('press','Imprenta','Difunde el conocimiento y acelera los prototipos')],
 [('cold','Refrigeración','Reduce el deterioro nocturno de la comida con electricidad'),
  ('grid','Red eléctrica','Genera más electricidad por carga de madera'),
  ('rail','Ferrocarriles','Transporta más piedra desde la cantera')],
 [('clean','Energía limpia','Produce electricidad sin consumir madera ni emitir humo'),
  ('chips','Semiconductores','Duplica la producción de piezas de precisión'),
  ('computer','Computación','Acelera la investigación y prevé escaseces')],
 [('habitat','Soporte vital','Permite misiones largas más allá de la atmósfera'),
  ('rocket','Propulsión','Permite vehículos de lanzamiento orbital'),
  ('satellite','Navegación orbital','Permite satélites de guiado y meteorología')]
]
CATALOG = {key:dict(name=name, benefit=benefit, era=i, track=j,
                    theory=32+12*i, trials=8+3*i)
           for i,row in enumerate(TREE) for j,(key,name,benefit) in enumerate(row)}
ACTIONS = {'study','explore','apply','smelt','generate','fabricate','restore','assemble','launch'}
LABS = ['Orchards','Quarry','Commons']


def begin(w, people, events):
    w['civ'] = dict(era=0, since=w['tick'], known={}, research={}, flights=0, pads=0,
                    pollution=0, power=0, metal=0, parts=0, shortage=0, missed=0,
                    soil=100, crisis='', last_flight=None, milestones=[])
    for p in people:
        p['expertise'] = [0,0,0]
    events.append("Los residentes abrieron los primeros talleres para hacer frente a las cosechas fallidas y la escasez de recursos.")


def costs(stage):
    bill = {'wood':1,'stone':1}
    if stage>=3:
        bill['metal']=1
    if stage>=4:
        bill['power']=1
    if stage>=5:
        bill['parts']=1
    return bill


def recipes(w):
    c=w['civ']
    k=c['known']
    return {
        'smelt': (3, {'stone':2,'wood':1}, 'metal', 6 if 'steam' in k else 3, 4 if 'steam' in k else 2),
        'generate': (4, {} if 'clean' in k else {'wood':1}, 'power', 14 if 'grid' in k else 9,
                     0 if 'clean' in k else 2),
        'fabricate': (5, {'metal':1,'power':2}, 'parts', 4 if 'chips' in k else 2, 1),
        'assemble': (6, {'metal':2,'parts':2,'power':3}, 'pads', 1, 1)
    }


def price(bill):
    return ' + '.join(f'{v} {i18n.label(k)}' for k,v in bill.items()) or 'renovables'


def can(w, bill):
    return all((w if k in ('wood','stone') else w['civ'])[k]>=n for k,n in bill.items())


def pay(w,bill):
    for k,n in bill.items():
        (w if k in ('wood','stone') else w['civ'])[k]-=n


def available(c):
    return [key for key,item in CATALOG.items() if item['era']<=c['era'] and key not in c['known']]


def stage_needs(c):
    return 3 if c['era']==5 else 2


def pressure(w):
    c=w['civ']
    reasons=[]
    if c['missed'] or w['food']<100:
        reasons.append("El hambre amenaza a los trabajadores")
    if c['soil']<70:
        reasons.append("El suelo agotado está reduciendo las cosechas")
    if c['crisis']:
        reasons.append(c['crisis'])
    if c['pollution']>=35:
        reasons.append("La contaminación agota la energía y daña las pesquerías")
    if c['shortage']:
        reasons.append("La escasez de electricidad reduce la recuperación")
    for key in available(c):
        item=CATALOG[key]
        bill=costs(item['era'])
        if c['research'].get(key,[0])[0]>=item['theory'] and not can(w,bill):
            missing=[k for k,n in bill.items() if not can(w,{k:n})]
            reasons.append(f"Para crear el prototipo de {item['name']}, repón {' y '.join(i18n.label(k) for k in missing)}")
            break
    if 'computer' in c['known'] and c['era']>=4 and c['power'] < [0,0,0,0,5,9,14][c['era']]*3:
        reasons.append("Previsión: quedan menos de tres turnos de electricidad en reserva")
    if min(w['wood'],w['stone'])<12:
        reasons.append("Pocos materiales de construcción frenan los prototipos")
    if c['era']==6:
        reasons.append("Amplía la flota meteorológica para mejorar las previsiones de tormenta" if c['flights']
                       else "Lanzar un satélite meteorológico podría proteger cosechas y pesquerías")
    if not reasons:
        reasons.append(["La sequía amenaza las cosechas. Busca comida más fiable" if 'canals' not in c['known']
                        else "Los canales protegen los cultivos. Fabricar herramientas y llevar registros sigue siendo escaso",
                        "La fertilidad del suelo es frágil. Mejores herramientas o educación ayudarían",
                        "El hacinamiento cuesta energía. Las nuevas industrias necesitan mano de obra fiable",
                        "La industria produce humo. Planifica el aumento de la demanda",
                        "La red necesita energía más limpia y componentes de precisión",
                        "Las tormentas alteran el suministro de comida. Los pronósticos orbitales podrían proteger las cosechas",
                        "Lanza satélites meteorológicos"][c['era']])
    return reasons


def context(w,p):
    c=w['civ']
    return (f" Era {ERAS[c['era']].lower()}. Último turno: {c['missed']} comidas perdidas, "
            f"déficit de {c['shortage']} de electricidad. "
            f"{c['crisis']} Suelo {c['soil']}/100, contaminación {c['pollution']}/100, metal {c['metal']}, "
            f"electricidad {c['power']}, piezas {c['parts']}. Habilidades de bienestar/industria/conocimiento: {p['expertise']}.")


def options(w,p):
    if p['energy']<12:
        return {}
    c=w['civ']
    stage=c['era']
    rng=random.Random(w['tick']*149+p['id'])
    choices={}
    pending=available(c)
    rng.shuffle(pending)
    pending.sort(key=lambda x: CATALOG[x]['era']!=stage and rng_value(w,p,x)>1)
    theory, trials=[],[]
    for key in pending:
        item=CATALOG[key]
        points,work=c['research'].get(key,[0,0])
        if points<item['theory']:
            theory.append((f"Investigar {item['name']} {points}/{item['theory']}: {item['benefit']}",key))
        elif can(w,costs(item['era'])):
            trials.append((f"Construir prototipo de {item['name']} {work}/{item['trials']} por "
                           f"{price(costs(item['era']))}: {item['benefit']}",key))
    for name,entry in zip(('study','explore'),theory):
        choices[name]=entry
    if trials:
        choices['apply']=trials[0]
    for action,(era,bill,output,gain,smoke) in recipes(w).items():
        cap=16 if output=='pads' else 500
        if stage>=era and can(w,bill) and c[output]<cap:
            extra = f", +{smoke} contaminación" if smoke else ""
            choices[action]=(f"Usar {price(bill)} para obtener {gain} {i18n.label(output)}{extra}",None)
    if c['soil']<90 or c['pollution']>=5:
        choices['restore']=("Recuperar suelo +8, reducir la contaminación en 8",None)
    if stage==6 and c['pads']>=16 and c['power']>=8:
        choices['launch']=("Lanzar satélite meteorológico usando la nave completada + 8 de electricidad",None)
    return choices


def rng_value(w,p,key):
    return (w['tick']+p['id']+list(CATALOG).index(key))%6


def act(w,p,action,target,events):
    c=w['civ']
    known=c['known']
    tick=w['tick']+1
    xp=p['expertise']
    field=1
    if action in ('study','explore','apply'):
        item=CATALOG[target]
        name=item['name']
        field=item['track']
        if target in known:
            return f"{name} ya fue adoptado por un equipo anterior. Conservó suministros y energía."
        record=c['research'].setdefault(target,[0,0])
        if action=='apply':
            bill=costs(item['era'])
            if not can(w,bill):
                return f"No se pudo crear el prototipo de {name}. Otros equipos agotaron {price(bill)}."
            pay(w,bill)
            gain=min(item['trials']-record[1],1+int('press' in known)+int(xp[field]>=18))
            record[1]+=gain
            result=f"Añadió {gain} de trabajo de prototipo a {name} usando {price(bill)}."
            if record[1]==item['trials']:
                known[target]=dict(tick=tick,pid=p['id'])
                result+=f" Adoptó {name}. {item['benefit']}."
                events.append(f"{p['name']} completó {name}. {item['benefit']}.")
        else:
            gain=min(item['theory']-record[0],2+int('script' in known)+int('computer' in known)
                     + int(xp[field]>=8)+int(p['role']=='Teacher'))
            if not gain:
                return f"La investigación sobre {name} ya estaba completa. Lista para el prototipo."
            record[0]+=gain
            result=f"Aportó {gain} de investigación a {name}."
            if record[0]==item['theory']:
                events.append(f"{p['name']} demostró {name}. Los prototipos ahora requieren {price(costs(item['era']))}.")
                result+=" Teoría completa. Hace falta un prototipo."
        p['place']=LABS[field]
    elif action=='restore':
        field=0
        soil,smoke=min(8,100-c['soil']),min(8,c['pollution'])
        if not (soil or smoke):
            return "La restauración ya estaba completa. Conservó energía."
        c['soil']+=soil
        c['pollution']-=smoke
        p['place']='Orchards'
        result=f"Recuperó {soil} de fertilidad del suelo y eliminó {smoke} de contaminación."
    elif action=='launch':
        if not can(w,{'pads':16,'power':8}):
            return "Lanzamiento aplazado. Otro equipo usó la nave o la electricidad."
        pay(w,{'pads':16,'power':8})
        field=2
        p['place']='Harbor'
        success=random.Random(4127*tick+p['id']).random() >= (.35 if w['weather']=='Storm' else .08)
        c['last_flight']=dict(pid=p['id'],tick=tick,success=success)
        if success:
            c['flights']+=1
            result=f"Colocó el satélite meteorológico {c['flights']} en órbita. Los pronósticos de tormenta protegen las cosechas."
        else:
            c['pads']=6
            result="El lanzamiento falló. Se recuperaron seis secciones para la próxima nave."
        events.append(f"{p['name']} dirigió el lanzamiento. {result}")
    else:
        era,bill,out,gain,smoke=recipes(w)[action]
        if not can(w,bill) or c[out]>=(16 if out=='pads' else 500):
            halted = {'smelt':'La fundición','generate':'La generación','fabricate':'La fabricación','assemble':'El ensamblaje'}[action]
            return f"{halted} se detuvo. Almacenes llenos o suministros reclamados por otro trabajador."
        pay(w,bill)
        gain=min(gain,(16 if out=='pads' else 500)-c[out])
        c[out]+=gain
        c['pollution']=min(100,c['pollution']+smoke)
        p['place']={'smelt':'Quarry','generate':'Woodlands','fabricate':'Market','assemble':'Harbor'}[action]
        result=f"Convirtió {price(bill)} en {gain} {i18n.label(out)}."
        if smoke:
            result+=f" Emitió {smoke} de contaminación."
    xp[field]+=2 if 'schools' in known else 1
    p['energy']-=12
    return result+" Gastó 12 de energía."


def ledger(w,p):
    c=w['civ']
    out={k:c[k] for k in ('metal','parts','power','pollution','soil','pads','flights')}
    for i,title in enumerate(('Welfare','Industry','Knowledge')):
        out[f"{p['name']} · {title} skill"]=p['expertise'][i]
    for key,item in CATALOG.items():
        label=item['name']
        a,b=c['research'].get(key,[0,0])
        out[label+" research"]=a
        out[label+" prototype"]=b
        out[label+" adopted"]=key in c['known']
    return out


def after_shift(w, order, counts, hungry, messages, events):
    c=w['civ']
    stage=c['era']
    known=c['known']
    c['missed']=hungry
    damage=counts.get('harvest',0)//(8 if 'rotation' in known else 4)
    c['soil']=max(0,min(100,c['soil']+1-damage))
    c['pollution']=max(0,c['pollution']-1)
    demand=[0,0,0,0,5,9,14][stage]
    c['shortage']=max(0,demand-c['power'])
    c['power']=max(0,c['power']-demand)
    if c['shortage']:
        events.append(f"Apagón. Faltan {c['shortage']} de {demand} de electricidad necesarios en este turno.")
    crowding=w['phase']=='Night' and stage>=2 and 'sanitation' not in known
    loss=2*int(crowding)+2*int(c['pollution']>=35)+3*int(c['shortage']>0)
    if loss:
        labels=', '.join(label for label,flag in [('el hacinamiento',crowding),('la contaminación',c['pollution']>=35),
                                                  ('los apagones',c['shortage'])] if flag)
        events.append(f"Los residentes perdieron hasta {loss} de energía por {labels}.")
        for p in order:
            actual=min(loss,p['energy'])
            p['energy']-=actual
            messages[p['id']].append(f"Perdió {actual} de energía por {labels}.")
    if stage<6 and sum(CATALOG[k]['era']==stage for k in known)>=stage_needs(c):
        c['era']+=1
        c['since']=w['tick']+1
        c['milestones'].append(dict(era=c['era'],tick=c['since']))
        events.append(f"Alderfall entró en la era {ERAS[c['era']].lower()}.")
    if w['phase']=='Night':
        c['crisis']='La sequía frena el crecimiento de la fruta' if (w['day']%9 in (5,6) and 'canals' not in known) else ''
        if c['crisis']:
            events.append(c['crisis']+'. Los canales protegerían los huertos.')


def yields(w,rate):
    c=w['civ']
    k=c['known']
    rate['Orchards']=int(rate['Orchards']*(.5+c['soil']/200))
    if c['crisis']:
        rate['Orchards']//=2
    if 'canals' in k:
        rate['Orchards']+=12
    if 'rotation' in k:
        rate['Orchards']+=14
    if c['pollution']>=35:
        rate['Harbor']//=2
    if c['flights'] and w['weather'] in ('Storm','Snow'):
        for site in ('Orchards','Harbor'):
            rate[site]+=min(40,20+2*c['flights'])
