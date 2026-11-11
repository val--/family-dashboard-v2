"""Short "previously on" recaps for the screensaver's new episodes.

When a new episode of a started show hasn't been watched yet, the screensaver reminds where the story was
left: no API gives such a recap (Plex and TMDb only have each episode's teaser), so Gemini writes one from
Plex's own summaries of the last episodes watched, and nothing else. Like the trivia, the code then checks
it: every number and proper name must come from those summaries. Written once per episode, in the
background, kept in data/recaps.json; until then (or if it fails) the screensaver shows Plex's summary.
"""
import json
import os
import threading
import time

import trivia  # the Gemini call, the models and the code check are shared

DATA_DIR = os.environ.get("DATA_DIR", "/app/data")
STATE_FILE = os.path.join(DATA_DIR, "recaps.json")
MAX_CHARS = 250  # it must fit under the episode on the screensaver
VERSION = 4  # recaps written with an older prompt are written again
RETRY_AFTER = 6 * 3600
MAX_ATTEMPTS = 3

_lock = threading.Lock()
_running = set()

PROMPT = """Tu écris le petit rappel « précédemment dans {show} » affiché sur l'écran de veille d'une famille qui va reprendre la série, peut-être après des mois sans l'avoir regardée : elle ne se souvient plus ni des personnages ni de l'intrigue.

Présentation de la série :
{show_summary}

Personnages (nom complet du personnage, entre parenthèses l'acteur) :
{characters}

Résumés officiels des épisodes qu'elle a vus dans la saison en cours, dans l'ordre (le dernier est celui où elle s'est arrêtée) :
{episodes}

Écris en français, en deux phrases et {max_chars} caractères au maximum :
1. qui sont les personnages principaux, chacun désigné par son rôle (par exemple « la sœur de l'héroïne », « le chef du clan rival », « le nouveau shérif »), et quel est l'enjeu de l'histoire ; pour situer quelqu'un, sers-toi de son nom complet (même nom de famille = même famille), sans lui inventer un rôle qui n'est pas dans les textes ;
2. où en était l'histoire à la fin du dernier épisode vu, au passé composé.
Règles :
- n'utilise que les informations de la présentation et de ces résumés : n'invente rien, ne suppose rien sur la suite ;
- pas de titre, pas de guillemets, pas de « Dans l'épisode précédent » (c'est déjà affiché au-dessus).
Réponds uniquement par le rappel."""


def _load():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(state):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = f"{STATE_FILE}.{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATE_FILE)


def _clean(text):
    text = " ".join(text.split()).strip(" \"'«»“”")
    for prefix in ("Dans l'épisode précédent :", "Dans l'épisode précédent,", "Précédemment :", "Précédemment,"):
        if text.lower().startswith(prefix.lower()):
            text = text[len(prefix):].strip()
    return text[:1].upper() + text[1:]


def write_recap(show, episodes, show_summary="", characters=()):
    """One recap from the show's own presentation and `episodes` ([{season, episode, title, summary}],
    oldest first). Raises ValueError when Gemini's answer is empty, too long, or names something the
    presentation and the summaries don't."""
    lines = "\n".join(f"- S{e['season']}E{e['episode']} « {e.get('title') or ''} » : {e['summary']}" for e in episodes)
    cast = "\n".join(f"- {name} ({actor})" for name, actor in characters) or "(inconnus)"
    prompt = PROMPT.format(show=show, show_summary=show_summary or "(aucune)", characters=cast, episodes=lines, max_chars=MAX_CHARS)
    text = _clean(trivia._gemini(prompt, trivia.WRITE_MODEL))
    if not text:
        raise ValueError("empty answer")
    if len(text) > MAX_CHARS + 30:
        raise ValueError(f"too long ({len(text)} characters)")
    source = f"{show}\n{show_summary}\n{cast}\n{lines}"
    if not trivia.details_in_source(text, source):
        raise ValueError("a name or a number is not in the summaries")
    return text


def _generate(key, show, episodes, show_summary, characters):
    try:
        entry = {"text": write_recap(show, episodes, show_summary, characters), "at": int(time.time()), "version": VERSION}
    except Exception as e:  # Gemini down or slow, or an answer that failed the check: Plex's summary meanwhile
        entry = {"failedAt": int(time.time()), "error": str(e)[:200]}
        if trivia.quota_error(e):  # out of credits or quota: soon again, and it doesn't count as an attempt
            entry["retryAt"] = int(time.time()) + trivia.RETRY_AFTER_QUOTA
    with _lock:
        state = _load()
        counts = "text" not in entry and "retryAt" not in entry
        attempts = state.get(key, {}).get("attempts", 0) + (1 if counts else 0)
        state[key] = {**entry, "attempts": attempts}
        _save(state)
        _running.discard(key)


def recap_for(key, show, episodes, show_summary="", characters=()):
    """The recap of the episode `key` (the last one watched) if it is ready, else None. When missing, it is
    written in the background, so the screensaver never waits for Gemini."""
    episodes = [e for e in episodes if e.get("summary")]
    if not episodes:
        return None
    with _lock:
        entry = _load().get(key, {})
        if entry.get("text") and entry.get("version") == VERSION:
            return entry["text"]
        if entry.get("text"):
            entry = {}  # an older prompt's recap: written again
        if not trivia.GEMINI_API_KEY or key in _running:
            return None
        if "retryAt" in entry:  # a credits or quota failure: its own, shorter wait
            if time.time() < entry["retryAt"]:
                return None
        elif entry.get("attempts", 0) >= MAX_ATTEMPTS or time.time() - entry.get("failedAt", 0) < RETRY_AFTER:
            return None
        _running.add(key)
    threading.Thread(target=_generate, args=(key, show, episodes, show_summary, list(characters)), daemon=True, name="recap").start()
    return None
