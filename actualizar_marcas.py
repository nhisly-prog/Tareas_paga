"""Guarda en marcas.json las marcas de atletismo de la familia, y de nadie más.
   python actualizar_marcas.py          -> solo lo nuevo (repasa las últimas 3 semanas)
   python actualizar_marcas.py --todo   -> revisa todas las actas desde DESDE
Lee las actas que publica la Federació Catalana d'Atletisme (fcatletisme.cat).
"""
import datetime as dt, hashlib, html, json, pathlib, re, sys, time, unicodedata
from urllib.parse import urljoin

WEB = "https://fcatletisme.cat"
DESDE = "2021-10-01"      # inicio de la temporada 2022
VERSION = 2               # al cambiarla se vuelven a leer las actas donde salen
MARGEN = 21               # días que se vuelven a revisar (actas tardías o corregidas)
SALIDA = pathlib.Path("marcas.json")
ES_RESULTADO = re.compile(r"/wp-content/uploads/(?:[^/]+/)*[^/]*resulta(?:t|do)s?[^/]*\.pdf$", re.I)
# Nombre completo cifrado -> clave que usa la página. Así los apellidos no se publican aquí.
ATLETAS = {
    "3e5258e5aa6979e76a843ec36b719ecf83603f3931fa0dcdf4f6b84d52b783f0": "1d2oo4p7a8v",
    "5b575605ca2f670640d7d2c4a710a477a5047044be551e73ba46fbd44493efaa": "h7e0pcqscc",
}

# ---------------- descarga ----------------
_sesion = None

def get(url, **kw):
    global _sesion
    if _sesion is None:
        import requests, urllib3
        urllib3.disable_warnings()
        _sesion = requests.Session()
        _sesion.verify = False
        _sesion.headers["User-Agent"] = "Mozilla/5.0"
    esperas = (15, 60, 180)      # la web de la federación a veces deja de responder un rato
    for intento in range(len(esperas) + 1):
        try:
            r = _sesion.get(url, timeout=(20, 120), **kw)
            r.raise_for_status()
            time.sleep(0.4)
            return r
        except Exception as ex:
            codigo = getattr(getattr(ex, "response", None), "status_code", 0)
            if intento == len(esperas) or codigo in (400, 401, 403, 404, 410):
                raise
            print(f"Sin respuesta, reintento en {esperas[intento]} s:", type(ex).__name__, flush=True)
            time.sleep(esperas[intento])

def eventos(desde, hasta):
    p = 1
    while True:
        j = get(f"{WEB}/wp-json/tribe/events/v1/events",
                params={"per_page": 50, "page": p, "start_date": desde, "end_date": f"{hasta} 23:59:59"}).json()
        yield from j.get("events", [])
        if p >= j.get("total_pages", 1):
            return
        p += 1

def subidos(desde):
    """Actas subidas a la web aunque ningún evento del calendario las enlace."""
    p = 1
    while True:
        r = get(f"{WEB}/wp-json/wp/v2/media", params={"search": "resultat", "per_page": 100, "page": p,
                "after": f"{desde}T00:00:00", "_fields": "source_url,date"})
        for m in r.json():
            yield m["source_url"], m["date"][:10]
        if p >= int(r.headers.get("X-WP-TotalPages", 1)):
            return
        p += 1

def buscar_actas(desde, hasta):
    actas = {}
    for e in eventos(desde, hasta):
        try:
            pagina = get(e["url"]).text
        except Exception as ex:
            print("AVISO, evento no leído:", e["url"], ex)
            continue
        for h in re.findall(r'href=["\']([^"\']+)["\']', pagina):
            url = urljoin(e["url"], html.unescape(h))
            if ES_RESULTADO.search(url):
                actas.setdefault(url, [e["start_date"][:10], html.unescape(e["title"])])
    try:
        for url, subida in subidos(desde):
            if ES_RESULTADO.search(url) and url not in actas:
                f = re.search(r"(20\d\d)(0[1-9]|1[0-2])([0-3]\d)", url.rsplit("/", 1)[-1])
                fecha = "-".join(f.groups()) if f else subida
                if fecha >= DESDE:
                    actas[url] = [fecha, f"Competición del {int(fecha[8:])}/{int(fecha[5:7])}/{fecha[:4]}"]
    except Exception as ex:
        print("AVISO, no se pudo consultar la lista de archivos:", ex)
    return actas

# ---------------- textos ----------------
FECHA = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
MARCA = re.compile(r"^(?:\d{1,2}:){0,2}\d{1,3}\.\d{1,2}$")
VIENTO = re.compile(r"^[+-]\d+\.\d$")
CORTAS = ("60", "80", "100", "150", "200", "220", "Llargada", "Triple")
COMBINADA = re.compile(r"tló$")

def sin_acentos(t):
    return unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower()

def limpio(t):
    return " ".join(re.sub(r"[^a-z ]", " ", sin_acentos(t)).split())

def clave_de(nombre):
    return ATLETAS.get(hashlib.sha256(limpio(nombre).encode()).hexdigest())

def prueba_de(txt):
    """Nombre unificado de la prueba. None = no cuenta (relevos, cross, ruta)."""
    t = re.sub(r"\b(?:sub|u) ?-?\d+(?:[-/]\d+)*", " ", sin_acentos(txt))   # que "Sub14 Masc." no parezca "14 m"
    if re.search(r"\dx\d|relev|cros|ruta", t):
        return None
    for patron, nombre in (("tetratl", "Tetratló"), ("pentatl", "Pentatló"), ("hexatl", "Hexatló"),
                           ("heptatl", "Heptatló"), ("octatl", "Octatló"), ("decatl", "Decatló"), ("triatl", "Triatló")):
        if patron in t:
            return nombre
    if "vortex" in t:                     # el acta pone "Jabalina Vortex"
        return "Vortex"
    for patron, nombre in ((r"longitud|llargada", "Llargada"), (r"altura|alcada", "Alçada"),
                           (r"pertiga|perxa", "Perxa"), (r"triple", "Triple"),
                           (r"\bpeso\b|\bpes\b", "Pes"), (r"jabalina|javelina", "Javelina"), (r"javalot", "Javalot"),
                           (r"\bdiscos?\b|\bdisc\b", "Disc"), (r"martillo|martell", "Martell")):
        if re.search(patron, t):
            p = re.search(r"(\d+(?:[.,]\d+)?)\s*(kg|g)\b", t)
            return f"{nombre} {p[1]}{p[2]}" if p else nombre
    if re.search(r"pelota|pilota", t):
        return "Pilota"
    if re.search(r"milla|\bmile", t):
        return "Milla"
    d = re.search(r"(\d{1,2}[.,]\d{3}|\d+)\s*(?:m\b|m(?=[a-z])|metr)", t)
    if not d:
        return None
    nombre = f"{int(re.sub(r'[.,]', '', d[1]))} m"
    altura = re.search(r"\((\d[.,]\d+)", t)
    if re.search(r"vallas|tanques", t):
        nombre += " tanques" + (f" ({altura[1].replace('.', ',')})" if altura else "")
    elif "obst" in t:
        nombre += " obstacles"
    elif re.search(r"marcha|marxa", t):
        nombre += " marxa"
    return nombre

def iso(m):
    return f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}"

def renglones(words, margen=3):
    """Agrupa las palabras de la página por renglones: [(y, x, texto)]."""
    out = []
    for w in sorted(words, key=lambda w: (w[1], w[0])):
        if out and abs(out[-1][0] - w[1]) <= margen:
            out[-1][1].append(w)
        else:
            out.append([w[1], [w]])
    return [(y, min(w[0] for w in ws), " ".join(w[4] for w in sorted(ws))) for y, ws in out]

def buscar_nombres(words):
    """Sitios de la página donde sale uno de los atletas: [(clave, palabra inicial)]."""
    ws = [(w, limpio(w[4])) for w in words]
    ws = [(w, t) for w, t in ws if t and t not in ("t", "e")]
    out = []
    for i in range(len(ws) - 2):
        a, b, c = (t for _, t in ws[i:i+3])
        k = clave_de(f"{a} {b} {c}") or clave_de(f"{c} {a} {b}")     # "Nombre Apellidos" o "Apellidos, Nombre"
        if k:
            out.append((k, ws[i][0]))
    return out

# ---------------- actas actuales (Conersys) ----------------
def cabecera(lineas):
    for i, l in enumerate(lineas):
        if l.strip() in ("RESULTADOS", "RESULTADO", "RESULTATS", "RESULTAT", "SUMARIO") and i >= 2:
            return lineas[i-2].strip()
    return ""

def leer_nueva(words, lineas):
    titulo = cabecera(lineas) or next((l for l in lineas[4:14] if prueba_de(l) and
                                       re.search(r"mujer|dones|femen|hombre|homes|mascul|\bmsc", sin_acentos(l))), "")
    prueba = prueba_de(titulo)
    if not prueba:
        return None
    puntos = any(w[4] == "Puntos" for w in words)
    col = next((w[0] for w in words if w[4] == ("Puntos" if puntos else "Resultado")), None)
    if col is None:
        return None
    dia = next((FECHA.match(w[4]) for w in words if w[1] < 100 and 240 < w[0] < 340 and FECHA.match(w[4])), None)
    pista = "PC" if re.search(r"\(i\)|coberta|cubierta", sin_acentos(" ".join(lineas[:8]))) else "AL"
    anclas = sorted((w for w in words if FECHA.match(w[4]) and w[1] > 140
                     and (w[0] < 110 if puntos else 200 < w[0] < 330)), key=lambda w: w[1])
    antes, filas = (14 if puntos else 7), []
    for i, f in enumerate(anclas):
        y0 = f[1] - antes
        y1 = anclas[i+1][1] - antes if i + 1 < len(anclas) else f[1] + 50
        bloque = [w for w in words if y0 <= w[1] < y1]
        y_nombre = f[1] - (10 if puntos else 2)
        clave = clave_de(" ".join(w[4] for w in sorted(bloque, key=lambda w: w[0])
                                  if abs(w[1] - y_nombre) <= 3.5 and 60 < w[0] < 230
                                  and not any(c.isdigit() for c in w[4])))
        if not clave:
            continue
        if puntos:
            marca = next((w[4] for w in bloque if col - 5 <= w[0] <= col + 35 and w[4].isdigit() and len(w[4]) >= 3), None)
        else:
            marca = next((w[4] for w in bloque if col - 2 <= w[0] <= col + 32 and MARCA.match(w[4])), None)
        viento = ""
        if pista == "AL" and prueba.split()[0] in CORTAS:
            viento = next((w[4] for w in bloque if w[0] > col + 5 and VIENTO.match(w[4])), "")
        nula = any(w[4] in ("DNS", "DNF", "DSQ", "DQ", "NM", "NH") for w in bloque)
        filas.append((clave, prueba, pista, marca, viento, iso(dia) if dia else "", nula))
    return filas

# ---------------- actas hasta 2024 (RFEAManager) ----------------
def leer_antigua(words, memoria):
    """memoria guarda la última prueba vista: las páginas de continuación no siempre repiten el título."""
    filas_txt = renglones(words)
    texto = sin_acentos(" ".join(t for _, _, t in filas_txt))
    titulos = []
    for y, _, t in filas_txt:
        s = sin_acentos(t)
        if re.search(r"\b\d ?x ?\d+|relev(?!istas)", s) and len(t) < 70:
            titulos.append((y, "relevo", s))
        elif (len(t) < 70 and not re.search(r"\d/\d|20\d\d|control|campionat|campeonato|trofeu|copa|jornada", s)
                and re.search(r"\bmas|\bfem|\bsub ?-?\d|\bpc\b|\bal\b|\b(?:al|pc)?sub\d|\bm\.? ?ll", s) and prueba_de(t)):
            titulos.append((y, prueba_de(t), s))
    columnas = [w for w in words if w[4] == "Marca"] or [w for w in words if w[4] in ("Puntos", "Ptos")]
    nacidos = sorted({round(w[1]) for w in words if FECHA.match(w[4]) and any(
        abs(n[0] - w[0]) < 25 and n[1] < w[1] for n in words if n[4] == "Nac")})
    filas = []
    for clave, n in buscar_nombres(words):
        y = n[1]
        antes = [x for x in titulos if x[0] < y]
        _, prueba, titulo = antes[-1] if antes else (0, *memoria.get("titulo", (None, "")))
        cols = [c for c in columnas if c[1] < y]
        equipos = [w[1] for w in words if w[4].startswith("Relevista") and w[1] < y]
        if prueba == "relevo" or (equipos and cols and abs(max(equipos) - max(c[1] for c in cols)) < 20):
            continue            # marca de equipo, no individual
        if not prueba or not cols:
            filas.append((clave, prueba, "", None, "", "", False))
            continue
        col = max(cols, key=lambda c: c[1])
        ronda = [t for yy, _, t in filas_txt if yy < y and re.match(r"(final|serie|semifinal|grup|eliminat|ronda)", sin_acentos(t))]
        m = re.search(r"(\d{1,2})/(\d{1,2})/(20\d\d)", ronda[-1]) if ronda else None
        siguiente = next((a for a in nacidos if a > y + 14), y + 60)
        zona = [w for w in words if y - 7 <= w[1] < min(siguiente - 4, y + 40)
                and w[2] >= col[0] - 12 and w[0] <= col[2] + 12]
        if col[4] != "Marca":
            vale = lambda t: re.fullmatch(r"\d{1,2}\.?\d{3}|\d{3}", t)
        else:
            vale = lambda t: MARCA.match(t.rstrip("-"))      # "10.7-" es un tiempo tomado a mano
        candidatas = sorted((w for w in zona if vale(w[4])), key=lambda w: (round(abs(w[1] - y) / 4), -w[0]))
        marca = candidatas[0][4].rstrip("-") if candidatas else None
        if marca and col[4] != "Marca":
            marca = marca.replace(".", "")
        elif COMBINADA.search(prueba):
            marca = None        # clasificación parcial de una combinada: no es una marca
        pista = "PC" if re.search(r"\bpc|cubierta|coberta", titulo + " " + texto) else "AL"
        viento = ""
        if pista == "AL" and prueba.split()[0] in CORTAS and ronda:
            v = re.search(r"Viento:\s*([+-]\d+\.\d)", ronda[-1])
            viento = v[1] if v else ""
        nula = any(w[4] in ("NP", "SM", "AB", "DESC", "DESC.", "RET") for w in words if abs(w[1] - y) < 14 and w[0] > n[0] + 100)
        filas.append((clave, prueba, pista, marca, viento, iso(m) if m else "", nula))
    if titulos:
        memoria["titulo"] = titulos[-1][1:]
    return filas

# ---------------- todo junto ----------------
def leer_pdf(contenido, fecha, titulo, url):
    """Devuelve (marcas, páginas donde salen pero no se ha entendido la marca)."""
    import pymupdf
    marcas, dudas, memoria = [], set(), {}
    cubierta = re.search(r"coberta|cubierta|short track", sin_acentos(titulo))
    with pymupdf.open(stream=contenido, filetype="pdf") as doc:
        antiguo = any("RFEAManager" in doc[i].get_text() for i in range(min(4, len(doc))))
        for page in doc:
            words = page.get_text("words")
            if antiguo:
                filas = leer_antigua(words, memoria)
            else:
                filas = leer_nueva(words, page.get_text().splitlines())
                if not filas:
                    filas = []
                    if re.search(r"\b(Resultado|Puntos)\b", " ".join(w[4] for w in words)) and buscar_nombres(words):
                        t = " ".join(page.get_text().splitlines()[:14])
                        if not re.search(r"\dx\d|relev", sin_acentos(t)):
                            dudas.add(page.number + 1)
            for clave, prueba, pista, marca, viento, dia, nula in filas:
                if marca:
                    marcas.append((clave, {"prueba": prueba, "pista": "PC" if cubierta else pista, "marca": marca, "viento": viento,
                                           "fecha": dia or fecha, "titulo": titulo, "url": url, "pagina": page.number + 1}))
                elif not nula:
                    dudas.add(page.number + 1)
    return marcas, sorted(dudas)

def main(todo):
    hoy = dt.date.today()
    d = json.loads(SALIDA.read_text(encoding="utf-8")) if SALIDA.exists() else {}
    todo = todo or not d.get("completo")
    viejo = d.get("version") != VERSION
    d = {"version": VERSION, "completo": d.get("completo", False), "marcas": d.get("marcas", {}), "pendientes": d.get("pendientes", {}),
         "revisar": d.get("revisar", {})}
    desde = DESDE if todo else (hoy - dt.timedelta(days=MARGEN)).isoformat()
    encontradas = buscar_actas(desde, hoy.isoformat())
    repaso = {}
    if viejo:
        repaso = {m["url"]: [m["fecha"], m["titulo"]] for l in d["marcas"].values() for m in l}
        repaso.update({u: [DESDE, "Competición"] for u in d["revisar"] if u not in repaso})
    actas = {**repaso, **d["pendientes"], **encontradas}
    d["pendientes"] = dict(actas)
    if encontradas:
        d["completo"] = True
    print(f"{len(actas)} actas por leer desde {desde}")

    def guardar():
        d["actualizado"] = hoy.isoformat()
        for l in d["marcas"].values():
            l.sort(key=lambda m: (m["fecha"], m["prueba"], m["marca"]))
        SALIDA.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    guardar()
    seguidos = 0
    for n, (url, (fecha, titulo)) in enumerate(sorted(actas.items(), key=lambda x: x[1][0]), 1):
        try:
            marcas, dudas = leer_pdf(get(url).content, fecha, titulo, url)
        except Exception as ex:
            print("ERROR (se reintentará la próxima vez):", url, ex)
            if "404" in str(ex):
                del d["pendientes"][url]
            seguidos += type(ex).__name__ in ("ConnectTimeout", "ConnectionError", "ReadTimeout")
            if seguidos >= 3:      # la web ha dejado de responder: se guarda lo leído y se sigue otro día
                guardar()
                sys.exit(f"La web no responde. Quedan {len(d['pendientes'])} actas para la próxima vez.")
            continue
        seguidos = 0
        del d["pendientes"][url]
        for k in list(d["marcas"]):       # si el acta se ha corregido, manda la versión nueva
            d["marcas"][k] = [m for m in d["marcas"][k] if m["url"] != url]
        for clave, m in marcas:
            l = d["marcas"].setdefault(clave, [])
            if not any((x["prueba"], x["fecha"], x["marca"]) == (m["prueba"], m["fecha"], m["marca"]) for x in l):
                l.append(m)
        d["revisar"].pop(url, None)
        if dudas:
            d["revisar"][url] = dudas
        if marcas or dudas:
            print(f"{url.rsplit('/', 1)[-1]}: {len(marcas)} marcas" + (f", revisar páginas {dudas}" if dudas else ""))
        if n % 25 == 0:
            guardar()
    guardar()
    print(f"Hecho: {sum(map(len, d['marcas'].values()))} marcas guardadas, {len(d['revisar'])} actas por revisar, "
          f"{len(d['pendientes'])} pendientes")

if __name__ == "__main__":
    main("--todo" in sys.argv)
