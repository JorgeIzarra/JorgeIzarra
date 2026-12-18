"""Regenera las secciones automáticas del README (nivel, stats y bitácora) con los repos públicos."""
import json
import os
import re
import urllib.request
from pathlib import Path

USER = "JorgeIzarra"
HIDDEN = {"JorgeIzarra"}  # repos públicos que no se muestran en stats ni bitácora
ROOT = Path(__file__).resolve().parent.parent
# Textos por idioma. "descriptions" traduce la descripción de GitHub; si falta un repo, se usa la original.
LANGS = {
    "README.md": {
        "months": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
        "date": "{m} {d}, {y}",
        "project": "project",
        "no_desc": "No description yet.",
        "last": "Last save point",
        "level": "{n} public quests &nbsp;·&nbsp; Adventurer since {y}",
        "descriptions": {
            "cotizador-decoratti": "Smart quote builder for DECORATTI (blinds, curtains, awnings): AI interprets the request, code does the math, the owner approves. Final project for Special Topics II (UTP).",
            "party-de-agentes": "A party of local AI agents (Ollama) takes on coding quests served over MCP and proves the result with real tests.",
            "dds-sujeto-obligado": "Simplified due diligence web system for non-financial regulated entities, under Panama's Law 23 of 2015. Node.js + TypeScript + Express + PostgreSQL, with quality metrics (SonarQube) and spec-driven development.",
            "gmail-notion-analyzer": "Smart analyzer that classifies Gmail messages and organizes them in Notion.",
        },
    },
    "README.es.md": {
        "months": "ene feb mar abr may jun jul ago sep oct nov dic".split(),
        "date": "{d} {m} {y}",
        "project": "proyecto",
        "no_desc": "Sin descripción todavía.",
        "last": "Última partida guardada",
        "level": "{n} misiones públicas &nbsp;·&nbsp; Aventurero desde {y}",
        "descriptions": {},
    },
}


def api(path):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "profile-readme-updater"},
    )
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def bar(value, top, size=10):
    filled = max(1, round(size * value / top)) if value else 0
    return "▰" * filled + "▱" * (size - filled)


def fecha(iso, t):
    y, m, d = iso[:10].split("-")
    return t["date"].format(d=int(d), m=t["months"][int(m) - 1], y=y)


def replace(text, tag, body):
    pattern = re.compile(rf"(<!-- {tag}:START -->).*?(<!-- {tag}:END -->)", re.S)
    if not pattern.search(text):
        raise SystemExit(f"Falta el marcador {tag} en el README")
    return pattern.sub(lambda m: f"{m.group(1)}\n{body}\n{m.group(2)}", text)


def render_stats(repos, languages, t):
    # Cuenta en cuántos proyectos aparece cada lenguaje con al menos el 10 % del código del repo.
    counts, recent = {}, {}
    for repo in repos:
        langs = languages[repo["name"]]
        total = sum(langs.values()) or 1
        for lang, size in langs.items():
            if size / total >= 0.10:
                counts[lang] = counts.get(lang, 0) + 1
                recent[lang] = max(recent.get(lang, ""), repo["pushed_at"])
    # En empate, gana el lenguaje usado más recientemente (lo que haces hoy pesa más que lo de hace años).
    top = sorted(counts, key=lambda lang: (counts[lang], recent[lang]), reverse=True)[:6]
    top = [(lang, counts[lang]) for lang in top]
    width = max(len(lang) for lang, _ in top)
    lines = [
        f"{lang.ljust(width)}  {bar(n, top[0][1])}  EXP · {n} {t['project']}{'s' if n != 1 else ''}"
        for lang, n in top
    ]
    return "```text\n" + "\n".join(lines) + "\n```"


def render_quests(repos, t, limit=5):
    recent = sorted(repos, key=lambda r: r["pushed_at"], reverse=True)[:limit]
    lines = []
    for i, r in enumerate(recent):
        icon = "💾" if i == 0 else "🗡️"
        desc = t["descriptions"].get(r["name"]) or r["description"] or t["no_desc"]
        lang = f" · `{r['language']}`" if r["language"] else ""
        lines.append(f"- {icon} **[{r['name']}]({r['html_url']})**: {desc}{lang} <sub>({fecha(r['pushed_at'], t)})</sub>")
    lines[0] += f"<br><sub>💾 {t['last']}</sub>"
    return "\n".join(lines)


def render_level(repos, since, t):
    n = len(repos)
    return f"**LV {n}** &nbsp;·&nbsp; " + t["level"].format(n=n, y=since[:4])


def self_check():
    assert bar(0, 5) == "▱" * 10
    assert bar(5, 5) == "▰" * 10
    assert bar(1, 50) == "▰" + "▱" * 9  # nunca queda vacía si hay experiencia
    assert fecha("2026-12-18T10:00:00Z", LANGS["README.es.md"]) == "18 dic 2026"
    assert fecha("2026-12-18T10:00:00Z", LANGS["README.md"]) == "Dec 18, 2026"
    assert replace("a<!-- X:START -->viejo<!-- X:END -->b", "X", "nuevo") == "a<!-- X:START -->\nnuevo\n<!-- X:END -->b"


def main():
    self_check()
    user = api(f"/users/{USER}")
    repos = [
        r for r in api(f"/users/{USER}/repos?per_page=100&type=owner")
        if not r["fork"] and not r["archived"] and r["name"] not in HIDDEN
    ]
    languages = {r["name"]: api(f"/repos/{USER}/{r['name']}/languages") for r in repos}

    for name, t in LANGS.items():
        text = (ROOT / name).read_text(encoding="utf-8")
        text = replace(text, "LEVEL", render_level(repos, user["created_at"], t))
        text = replace(text, "STATS", render_stats(repos, languages, t))
        text = replace(text, "QUESTS", render_quests(repos, t))
        (ROOT / name).write_text(text, encoding="utf-8", newline="\n")
    print(f"READMEs actualizados con {len(repos)} repos.")


if __name__ == "__main__":
    main()
