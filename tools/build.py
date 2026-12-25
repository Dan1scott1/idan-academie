"""iDan Académie : construit les données des formations.

Usage : python3 tools/build.py            (depuis le dossier du projet)
Entrées : tools/formations.json (catalogue), sources/<id>.md (export Markdown du doc de la formation),
          tools/passwords.json (local, jamais publié) : {"<id>": "<mot de passe>"}.
Sorties : site/data/catalog.json et site/data/<id>.json.
Chaque formation : le plan (titres) et les pages d'introduction sont publics ;
le reste du contenu est chiffré (sel fixe par formation, stocké dans formations.json) en AES-GCM avec une clé dérivée du mot de passe (PBKDF2-SHA256).
"""
import re, json, os, base64, secrets
import markdown
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

ITER = 250000
MD = markdown.Markdown(extensions=["tables", "fenced_code", "sane_lists"])

def md(text):
    MD.reset()
    return MD.convert(text)

def clean(text):
    # consigne : pas de tirets longs
    text = text.replace(" — ", " · ").replace(" – ", " : ").replace("—", "·")
    return text

def reveal(inner):
    return f'<details class="reveal"><summary>Afficher le corrigé</summary><div>{inner}</div></details>'

def topic_html(title, body):
    body = body.strip("\n")
    if re.match(r"^Corrig", title):
        return reveal(md(body))
    m = re.search(r"^\*\*(Solutions?|Corrigé[^*]*)\*\*.*$", body, re.M)
    if m:
        before, after = body[:m.start()], body[m.start():]
        after = re.sub(r"^\*\*Solutions?\*\*\s*\n", "", after)
        return md(before) + reveal(md(after))
    return md(body)

def strip_num(t):
    return re.sub(r"^\d+(\.\d+)*\.?\s+", "", t).strip()

def topic_kind(t):
    if re.search(r"Corrig", t): return "answer"
    if re.search(r"À vous de jouer|Exercice|quiz|Partie [A-F]|Bilan", t, re.I): return "check"
    return "learn"

def parse(path, cid):
    lines = clean(open(path, encoding="utf-8").read()).split("\n")
    units, cur, top = [], None, None
    for ln in lines[1:]:
        if ln.startswith("## "):
            cur = {"h": ln[3:].strip(), "lead": [], "topics": []}; units.append(cur); top = None
        elif ln.startswith("### ") and cur:
            top = {"h": ln[4:].strip(), "body": []}; cur["topics"].append(top)
        elif cur is None:
            continue
        elif top: top["body"].append(ln)
        else: cur["lead"].append(ln)
    out, free, locked = [], {}, {}
    seen_module = False
    for ui, u in enumerate(units):
        h = u["h"]
        m = re.match(r"^(Module|Jour) (\d+) : (.*)$", h)
        t = re.match(r"^Test niveau (\d+) : (.*)$", h)
        if m:
            kind, label, num, title = "module", f"{m.group(1)} {m.group(2)}", m.group(2), m.group(3); seen_module = True
        elif t:
            kind, label, num, title = "test", f"Test {t.group(1)}", None, t.group(2)
        elif h.startswith("Examen final"):
            kind, label, num, title = "exam", "Examen final", None, re.sub(r"^Examen final\s*:\s*", "", h)
        elif not seen_module:
            kind, label, num, title = "intro", "Démarrer", None, h
        else:
            kind, label, num, title = "resource", "Ressource", None, h
        lead = "\n".join(u["lead"]).strip()
        objective = ""
        om = re.search(r"\*\*Objectif[^*]*\*\*\s*:\s*(.+)", lead)
        if om:
            objective = om.group(1).strip(); objective = objective[0].upper() + objective[1:]
        rest = re.sub(r"^\*\*Objectif[^\n]*\n?", "", lead, flags=re.M).strip()
        tl = [strip_num(x["h"]) for x in u["topics"]]
        intro = ""
        if objective:
            intro += f'<div class="obj"><b>Objectif</b><p>{md(objective)[3:-4]}</p></div>'
        if rest: intro += md(rest)
        intro += "<h3>Au programme</h3><ol class='plan'>" + "".join(f"<li>{md(x)[3:-4]}</li>" for x in tl) + "</ol>"
        topics = [{"t": "Introduction", "k": "intro", "n": f"{num}.0" if num else "", "html": intro}]
        for ti, tp in enumerate(u["topics"]):
            tt = strip_num(tp["h"])
            topics.append({"t": tt, "k": topic_kind(tt), "n": f"{num}.{ti+1}" if num else "",
                           "html": topic_html(tt, "\n".join(tp["body"]))})
        pub = []
        for ti, tp in enumerate(topics):
            tid = f"{cid}-{ui+1}-{ti}"
            is_free = kind == "intro" or tp["k"] == "intro"
            (free if is_free else locked)[tid] = tp["html"]
            pub.append({"id": tid, "t": tp["t"], "k": tp["k"], "n": tp["n"], "f": is_free})
        out.append({"kind": kind, "label": label, "num": num, "title": title, "objective": objective, "topics": pub})
    return out, free, locked

def encrypt(obj, password, salt):
    # le sel est fixe par formation (tools/formations.json) : même mot de passe = même clé,
    # donc une mise à jour du contenu ne redemande pas le mot de passe aux élèves.
    iv = secrets.token_bytes(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(password.encode())
    ct = AESGCM(key).encrypt(iv, json.dumps(obj, ensure_ascii=False).encode(), None)
    b = lambda x: base64.b64encode(x).decode()
    return {"salt": b(salt), "iv": b(iv), "iter": ITER, "ct": b(ct)}

def main():
    cat = json.load(open("tools/formations.json", encoding="utf-8"))
    pw = json.load(open("tools/passwords.json", encoding="utf-8"))
    os.makedirs("site/data", exist_ok=True)
    catalog = []
    for f in cat:
        if "salt" not in f:
            f["salt"] = base64.b64encode(secrets.token_bytes(16)).decode()
        units, free, locked = parse(f["src"], f["id"])
        data = {k: f[k] for k in ("id", "short", "sub", "cat", "level")}
        data.update(units=units, free=free, enc=encrypt(locked, pw[f["id"]], base64.b64decode(f["salt"])))
        json.dump(data, open(f"site/data/{f['id']}.json", "w", encoding="utf-8"), ensure_ascii=False)
        pages = sum(len(u["topics"]) for u in units)
        catalog.append({k: f[k] for k in ("id", "short", "sub", "cat", "level")} | {"fiche": f.get("fiche", {})} | ({"masque": True} if f.get("masque") else {}) | {
            "modules": sum(u["kind"] == "module" for u in units),
            "unitLabel": next(u["label"].split()[0] for u in units if u["kind"] == "module"),
            "evals": sum(u["kind"] in ("test", "exam") for u in units), "pages": pages,
            "units": [{"l": u["label"], "n": u["num"], "t": u["title"], "c": len(u["topics"])} for u in units]})
        print(f["id"], len(units), "unités", pages, "pages", len(free), "gratuites")
    json.dump(catalog, open("site/data/catalog.json", "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(cat, open("tools/formations.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

main()
