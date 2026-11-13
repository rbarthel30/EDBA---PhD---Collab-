# =============================================================
# Script: 25_fetch_fda_dashboard_inspections.py
# Author: Armando Cuello (drafted with Claude)
# Purpose: Download the three "Entire Dataset" exports from the FDA Data
#          Dashboard Inspections page (Inspections, Citations, Published 483s).
#          These are the same files the page's Download Dataset links produce;
#          the page's public (anonymous) data engine generates them on request.
# Source:  https://datadashboard.fda.gov/oii/cd/inspections.htm
# Outputs: data/raw/fda_dashboard/{inspections,citations,published_483s}_<date>.xlsx
# Notes:   The engine connection needs websocket-client and requests. Exports
#          are generated per session, so each file is fetched with the session
#          cookie that created it. Object ids come from the page's own export
#          links and may change if FDA rebuilds the page.
# =============================================================
import datetime as dt
import json
import os
import sys

import requests
import websocket

APP = "31eda7a2-4357-4166-a69b-7b933cd98012"
OBJECTS = {"inspections": "tRZwyuy", "citations": "mzUY", "published_483s": "VLHJe"}
BASE = "https://datadashboard.fda.gov"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "raw", "fda_dashboard")
os.makedirs(OUT, exist_ok=True)
stamp = dt.date.today().isoformat()

http = requests.Session()
http.headers["User-Agent"] = "Mozilla/5.0"
http.get(f"{BASE}/oii/cd/inspections.htm", timeout=30)
http.get(f"{BASE}/hdr/resources/assets/mapconf.json", timeout=30)
cookie = "; ".join(f"{k}={v}" for k, v in http.cookies.items())

ws = websocket.create_connection(
    f"wss://datadashboard.fda.gov/hdr/app/{APP}", cookie=cookie,
    origin=BASE, header=["User-Agent: Mozilla/5.0"], timeout=600)
ws.recv()  # authentication notice
_id = 0


def call(handle, method, params):
    global _id
    _id += 1
    ws.send(json.dumps({"jsonrpc": "2.0", "id": _id, "handle": handle,
                        "method": method, "params": params}))
    while True:
        msg = json.loads(ws.recv())
        if msg.get("id") == _id:
            if "error" in msg:
                raise RuntimeError(f"{method}: {msg['error']}")
            return msg["result"]


doc = call(-1, "OpenDoc", [APP])["qReturn"]["qHandle"]
wanted = sys.argv[1:] or list(OBJECTS)
for name in wanted:
    oid = OBJECTS[name]
    path = os.path.join(OUT, f"{name}_{stamp}.xlsx")
    obj = call(doc, "GetObject", [oid])["qReturn"]["qHandle"]
    size = call(obj, "GetLayout", [])["qLayout"]["qHyperCube"]["qSize"]
    print(name, "rows", size["qcy"], "cols", size["qcx"], flush=True)
    res = call(obj, "ExportData", {"qFileType": "OOXML", "qPath": "/qHyperCubeDef",
                                   "qExportState": "A"})
    url = res.get("qUrl")
    url = url if url.startswith("http") else BASE + "/hdr" + url
    with http.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    print("saved", path, os.path.getsize(path), flush=True)
ws.close()
