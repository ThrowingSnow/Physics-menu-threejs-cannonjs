#!/usr/bin/env python3
"""
serve.py - startet den lokalen 3D-Viewer, egal aus welchem Ordner.

    python3 arch-model/serve.py          (aus dem Repo-Ordner)
    python3 serve.py                     (aus arch-model)
    python3 serve.py 8080                (anderer Port)

Oeffnet http://localhost:<port>/viewer/ im Browser. Beenden mit Ctrl+C.
"""
import functools, http.server, os, socketserver, sys, threading, webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8000

if not os.path.exists(os.path.join(HERE, "house.glb")):
    sys.exit("house.glb fehlt in %s - zuerst 'python3 build_house.py' ausfuehren." % HERE)

Handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=HERE)
Handler.extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                          ".glb": "model/gltf-binary", ".js": "text/javascript"}


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


try:
    httpd = Server(("127.0.0.1", PORT), Handler)
except OSError:
    sys.exit("Port %d ist schon belegt (laeuft der Server schon?). Anderen Port: python3 serve.py 8080" % PORT)

url = "http://localhost:%d/viewer/" % PORT
print("Viewer laeuft:  %s\nOrdner:         %s\nBeenden:        Ctrl+C" % (url, HERE))
threading.Timer(0.6, lambda: webbrowser.open(url)).start()
try:
    httpd.serve_forever()
except KeyboardInterrupt:
    print("\nbeendet.")
