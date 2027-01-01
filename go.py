"""One-button launcher. The three services stay on this computer."""
import argparse
import json
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
from contextlib import ExitStack
from html import escape

import archive
import bootstrap
import observer
import simulate
import keeper

VC_RUNTIME='https://aka.ms/vs/17/release/vc_redist.x64.exe'


def check_windows_runtime():
    if os.name=='nt':
        import ctypes
        if getattr(sys,'frozen',False):
            ctypes.windll.kernel32.SetDllDirectoryW(None)
        for library in ('msvcp140.dll','vcruntime140.dll','vcruntime140_1.dll'):
            try:
                ctypes.WinDLL(str(Path(os.environ['SystemRoot'])/'System32'/library))
            except OSError as exc:
                raise RuntimeError(f'Windows necesita {library}. Instala el Microsoft Visual C++ '
                                   f'x64 Redistributable desde {VC_RUNTIME} y vuelve a abrir Go.') from exc


def check_ollama(base_url, model):
    url = base_url.rstrip('/') + '/api/tags'
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            data = json.load(response)
    except Exception as exc:
        raise RuntimeError(f'No se pudo conectar con Ollama en {base_url}. '
                           f'Asegúrate de que Ollama esté en ejecución. Detalle: {exc}') from exc
    names = [entry.get('name') for entry in data.get('models', []) if isinstance(entry, dict)]
    candidates = {model, model + ':latest'}
    if not candidates & set(names):
        raise RuntimeError(f'El modelo {model} no está disponible en Ollama. '
                           f'Instálalo con: ollama pull {model}')


class Browser(observer.Handler):
    status = "Preparando la simulación…"
    ready = False
    failed = False

    def do_GET(self):
        if self.ready or self.path.split('?')[0] != '/':
            return super().do_GET()
        refresh = '' if self.failed else '<meta http-equiv="refresh" content="2">'
        body = f"""<!doctype html><html lang="es"><meta charset="utf-8">{refresh}
        <meta name="viewport" content="width=device-width,initial-scale=1">
        <title>Iniciando Emergent Worlds</title>
        <style>body{{margin:12vh auto;padding:24px;max-width:580px;background:#0e1219;color:#c2ccdc;
        font:16px/1.65 system-ui}}h1{{font:40px Georgia;color:#efca88}}strong{{color:#eee}}
        progress{{width:100%;accent-color:#79daac}}</style>
        <img src="/mark.svg" width="52" alt=""><h1>Emergent Worlds</h1>
        <strong>{escape(self.status).replace(VC_RUNTIME, f'<a style="color:#efca88" href="{VC_RUNTIME}">Microsoft</a>')}</strong>
        {'' if self.failed else '<p><progress></progress></p>'}
        <p>En el primer inicio, Go descarga el modelo y el motor de inferencia.
        Mantén la ventana de Go abierta mientras observas. Tu mundo se guarda en esta computadora.</p>
        <p><a style="color:inherit" href="https://github.com/WebWalker3D/Emergent-Worlds">Emergent Worlds de Blaine Bouvier</a></p></html>""".encode()
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def status(text):
    Browser.status = str(text)
    print(text, flush=True)


def self_test():
    with tempfile.TemporaryDirectory() as temp:
        archive.DB = Path(temp).resolve()/'test.sqlite3'
        db = archive.connect()
        archive.initialize(db, simulate.society.genesis)
        assert len(observer.overview(db)['people']) == 100
        db.close()
        for name in observer.FILES:
            assert (observer.WEB / name).is_file(), name
        assert keeper.PAGE.is_file() and keeper.PAGE.name not in observer.FILES
        with observer.ThreadingHTTPServer(('127.0.0.1',0), observer.Handler) as http:
            threading.Thread(target=http.serve_forever,daemon=True).start()
            url = 'http://127.0.0.1:%s/' % http.server_port
            with urllib.request.urlopen(url+'api/world',timeout=8) as r:
                assert len(json.load(r)['people']) == 100
            with urllib.request.urlopen(url,timeout=8) as r:
                assert b'app.js' in r.read()
            with urllib.request.urlopen(url+'app.js',timeout=8) as r:
                assert r.headers.get_content_type()=='text/javascript'
            http.shutdown()
    print('Observador, simulación, archivo de guardado y recursos integrados: correcto.')


def stop(proc):
    if proc is not None and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(6)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def child_process(*args, **kwargs):
    if os.name == 'nt':
        kwargs['creationflags'] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs['start_new_session'] = True
    return subprocess.Popen(*args, **kwargs)


def native_env(folder):
    env = os.environ.copy()
    if sys.platform.startswith('linux'):
        env['LD_LIBRARY_PATH'] = os.pathsep.join(filter(None,[
            str(folder),env.get('LD_LIBRARY_PATH_ORIG',env.get('LD_LIBRARY_PATH') if not
                            getattr(sys,'frozen',False) else None)]))
    return env


def start_engine(bundle, slots, port, key, logfile):
    server, model, backend = bundle
    threads = max(1,min(8,(os.cpu_count() or 4)//2))
    cmd = [str(server),'-m',str(model),'-a',archive.MODEL,'--host','127.0.0.1',
           '--port',str(port),'--api-key',key,'-np',str(slots),'-c',str(2048*slots),
           '-t',str(threads),'-ngl','0' if backend=='cpu' else '99',
           '-fa','auto','--cache-ram','0','--no-webui']
    status(f'Cargando el modelo en {backend.upper()} · Solicitudes paralelas: {slots}')
    proc = child_process(cmd, cwd=server.parent, env=native_env(server.parent),
                            stdout=logfile, stderr=subprocess.STDOUT)
    try:
        for _ in range(300):
            if proc.poll() is not None:
                break
            try:
                request=urllib.request.Request(f'http://127.0.0.1:{port}/health',
                                               headers={'Authorization':'Bearer '+key})
                with urllib.request.urlopen(request,timeout=1) as res:
                    if json.load(res).get('status')=='ok' and proc.poll() is None:
                        return proc
            except (OSError,ValueError):
                pass
            time.sleep(.5)
        raise RuntimeError('El motor de inferencia no pudo iniciarse. Revisa engine.log en la carpeta de datos.')
    except BaseException:
        stop(proc)
        raise


def run(args, directory, http, savedir):
    archive.DB=savedir/'alder.sqlite3'
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        port=s.getsockname()[1]
    key=secrets.token_hex(24)
    worker=engine=None
    services=ExitStack()
    frozen=getattr(sys,'frozen',False)
    command=[sys.executable]+([] if frozen else [str(Path(__file__).resolve())])+['--worker']
    try:
        if args.llama:
            for cpu in ([True] if args.cpu else [False, True]):
                try:
                    bundle=bootstrap.prepare(directory,status,cpu=cpu)
                    backend=bundle[2]
                    slots=args.parallel or {'cpu':2,'cuda':8,'metal':4}[backend]
                    logpath=directory/'engine.log'
                    with logpath.open('wb') as log:
                        engine=start_engine(bundle,slots,port,key,log)
                    break
                except (OSError,RuntimeError,ValueError) as e:
                    if cpu or ('backend' in locals() and backend=='cpu'):
                        raise
                    status(f'Aceleración no disponible ({e}). Probando modo CPU.')
            env=dict(os.environ,EW_DB=str(archive.DB),EW_PARALLEL=str(slots),
                     EW_MODEL_PORT=str(port),EW_MODEL_KEY=key)
        else:
            check_ollama(args.ollama_url,args.model)
            archive.MODEL=args.model
            slots=args.parallel or 4
            env=dict(os.environ,EW_DB=str(archive.DB),EW_BACKEND='ollama',
                     EW_MODEL=args.model,EW_PARALLEL=str(slots),
                     EW_OLLAMA_URL=args.ollama_url.rstrip('/')+'/api/chat')
        status('Abriendo el mundo guardado…')
        worker=child_process(command,env=env)
        started=time.monotonic()
        failures=[]
        while True:
            if worker.poll() is not None:
                raise RuntimeError('La simulación se detuvo. Revisa la consola de Go para más detalles.')
            if not Browser.ready and archive.DB.exists():
                try:
                    db=archive.connect(True)
                    try:
                        Browser.ready=bool(db.execute('SELECT 1 FROM worlds LIMIT 1').fetchone())
                    finally:
                        db.close()
                except archive.sqlite3.Error:
                    pass
                if Browser.ready:
                    status(f'Observando en http://127.0.0.1:{http.server_port}/ · Pulsa Ctrl+C para detener.')
                    if not args.test_model:
                        private = services.enter_context(keeper.desktop(directory))
                        status(f'Controles privados de regalos: abre {private} · No compartas este archivo.')
                        if args.gifts and not args.no_browser:
                            webbrowser.open(private.as_uri())
            if not Browser.ready and time.monotonic()-started>90:
                raise RuntimeError('No se pudo abrir la base de datos.')
            if args.test_model and Browser.ready:
                db=archive.connect(True)
                try:
                    world=observer.overview(db)
                    if len(world['people'])==100 and world['feed']:
                        first=world['feed'][0]
                        row=db.execute('SELECT response FROM attempts WHERE id=?',(first['id'],)).fetchone()
                        reply=archive.unpack(row[0])
                        if reply['usage']['completion_tokens'] > 0 and reply['chunks']:
                            status('Verificados 100 residentes y una decisión en vivo registrada.')
                            return
                finally:
                    db.close()
                if time.monotonic()-started>300:
                    raise RuntimeError('Tiempo de espera agotado esperando una decisión del modelo.')
            if engine is not None and engine.poll() is not None:
                failures=[ts for ts in failures if time.monotonic()-ts<90]
                if len(failures)>=3:
                    raise RuntimeError('Fallos repetidos del motor. Reinicia con --cpu --parallel 1.')
                failures.append(time.monotonic())
                status('Reiniciando la inferencia. Las decisiones completadas están guardadas.')
                with logpath.open('wb') as log:
                    engine=start_engine(bundle,slots,port,key,log)
            time.sleep(.5)
    finally:
        stop(worker)
        stop(engine)
        services.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cpu',action='store_true',help='usar solo la CPU')
    parser.add_argument('--parallel',type=int,choices=range(1,17),metavar='1..16')
    parser.add_argument('--no-browser',action='store_true')
    parser.add_argument('--gifts', action='store_true', help='abrir el panel privado de regalos')
    parser.add_argument('--data',type=Path,default=Path.home()/'.emergent-worlds')
    parser.add_argument('--port',type=int,default=17881)
    parser.add_argument('--self-test',action='store_true')
    parser.add_argument('--test-model',action='store_true',
                        help='descargar y ejecutar el modelo para una decisión en un mundo temporal')
    parser.add_argument('--model',default=os.environ.get('EW_MODEL', 'qwen3.5:latest'),
                        help='modelo de Ollama o llama.cpp')
    parser.add_argument('--ollama-url',default=os.environ.get('EW_OLLAMA_URL', 'http://127.0.0.1:11434'),
                        help='URL base de Ollama local')
    parser.add_argument('--llama',action='store_true',
                        help='usar el motor heredado llama.cpp en lugar de Ollama local')
    args=parser.parse_args()
    if args.self_test:
        return self_test()
    if args.test_model:
        args.no_browser=True
        args.port=0
        args.parallel=1
    directory=args.data.expanduser().resolve()
    directory.mkdir(mode=0o700,parents=True,exist_ok=True)
    status(f'Emergent Worlds de Blaine Bouvier · Carpeta de datos: {directory}')
    try:
        lock=simulate.lock_file(directory/'go.lock')
    except OSError:
        url=(directory/'observer.url.txt').read_text()
        if not url.startswith('http://127.0.0.1:'):
            raise RuntimeError('Esta carpeta de datos ya está en uso.')
        status('Ya está en ejecución en '+url)
        if not args.no_browser:
            shortcut = directory/'Gifts.html'
            if args.gifts and not shortcut.is_file():
                status('Abre Regalos de nuevo cuando termine de iniciarse la simulación.')
            else:
                webbrowser.open(shortcut.as_uri() if args.gifts else url)
        return
    with lock:
        try:
            http=observer.ThreadingHTTPServer(('127.0.0.1',args.port),Browser)
        except OSError:
            http=observer.ThreadingHTTPServer(('127.0.0.1',0),Browser)
        with http:
            url=f'http://127.0.0.1:{http.server_port}/'
            (directory/'observer.url.txt').write_text(url)
            threading.Thread(target=http.serve_forever,daemon=True).start()
            status('Observador: '+url)
            if not args.no_browser:
                webbrowser.open(url)
            try:
                check_windows_runtime()
                if args.test_model:
                    with tempfile.TemporaryDirectory(dir=directory) as temp:
                        run(args,directory,http,Path(temp))
                else:
                    run(args,directory,http,directory)
            except Exception as exc:
                Browser.ready=False
                Browser.failed=True
                status(f'Error de inicio: {exc}')
                if not args.no_browser and sys.stdin.isatty():
                    input('Pulsa Enter para cerrar.')
                elif not args.no_browser:
                    time.sleep(8)
                raise
            finally:
                http.shutdown()


if __name__=='__main__':
    if sys.argv[1:]==['--worker']:
        simulate.main()
        sys.exit()
    closing_now=False
    def shutdown(*_):
        global closing_now
        if closing_now:
            return
        closing_now=True
        raise KeyboardInterrupt
    signal.signal(signal.SIGINT,shutdown)
    signal.signal(signal.SIGTERM,shutdown)
    if hasattr(signal,'SIGHUP'):
        signal.signal(signal.SIGHUP,shutdown)
    try:
        main()
    except KeyboardInterrupt:
        print('Detenido. Vuelve a lanzar Go para continuar.')
