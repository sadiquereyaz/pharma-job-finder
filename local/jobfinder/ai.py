"""Free AI helpers: Gemini (free key from Google AI Studio) first, then Ollama on this laptop.

Two uses:
  extract_jobs(): read a careers page's text and list the jobs on it (when no other method worked)
  fit_check():    score how well a job fits her profile, with a one-line reason
Both are optional. Without a Gemini key and without Ollama, they simply return nothing.
"""
import json
import re
import time
import urllib.error
import urllib.request

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
OLLAMA = "http://127.0.0.1:11434"
# Per-run state: when a provider keeps failing we stop asking it for the rest of the run.
_state = {"models": None, "model_i": 0, "g_fail": 0, "g_off": False, "o_fail": 0, "o_off": False, "o_ok": None}
_last_gemini_call = 0.0
_log = print


def set_logger(fn):
    global _log
    _log = fn


def reset():
    _state.update({"models": None, "model_i": 0, "g_fail": 0, "g_off": False, "o_fail": 0, "o_off": False, "o_ok": None})


def _post(url, body, headers=None, timeout=60):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _gemini_models(key, wanted):
    """Models to try in order: the one in settings, else the newest 'flash' then 'flash-lite' the key can use."""
    if _state["models"] is not None:
        return _state["models"]
    if wanted and wanted != "auto":
        models = [wanted]
    else:
        models = []
        try:
            req = urllib.request.Request(f"{GEMINI_BASE}/models?pageSize=200", headers={"x-goog-api-key": key})
            with urllib.request.urlopen(req, timeout=20) as r:
                found = json.loads(r.read()).get("models", [])
            names = [m["name"].split("/", 1)[1] for m in found if "generateContent" in m.get("supportedGenerationMethods", [])]

            def version(n):
                m = re.search(r"(\d+(?:\.\d+)?)", n)
                return float(m.group(1)) if m else 0.0
            ok = [n for n in names if "flash" in n and not re.search(r"image|tts|live|audio|preview|exp", n)]
            models = sorted([n for n in ok if "lite" not in n], key=version, reverse=True)[:1] + \
                     sorted([n for n in ok if "lite" in n], key=version, reverse=True)[:1]
        except Exception:
            pass
        models = models or ["gemini-2.5-flash", "gemini-2.5-flash-lite"]
    _state["models"] = models
    return models


def _gemini(prompt, ai):
    global _last_gemini_call
    key = (ai.get("gemini_api_key") or "").strip()
    if not key or _state["g_off"]:
        return None
    models = _gemini_models(key, ai.get("gemini_model"))
    model = models[_state["model_i"]]
    wait = 5 - (time.time() - _last_gemini_call)  # stay under free-tier per-minute limits
    if wait > 0:
        time.sleep(wait)
    _last_gemini_call = time.time()
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"}}
    try:
        data = _post(f"{GEMINI_BASE}/models/{model}:generateContent", body, {"x-goog-api-key": key}, timeout=30)
        _state["g_fail"] = 0
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception:
        code = "timeout"
    if code in (400, 401, 403):
        _state["g_off"] = True
        _log(f"  AI: Gemini key not accepted (error {code}); check it in Settings. Using Ollama instead.")
        return None
    if code == 429:
        _state["g_off"] = True
        _log("  AI: Gemini free limit reached for today. Using Ollama instead.")
        return None
    _state["g_fail"] += 1  # busy (503) or slow: give it one more try, then move on
    if _state["g_fail"] >= 2:
        _state["g_fail"] = 0
        if _state["model_i"] + 1 < len(models):
            _state["model_i"] += 1
            _log(f"  AI: {model} is busy ({code}); switching to {models[_state['model_i']]}.")
        else:
            _state["g_off"] = True
            _log(f"  AI: Gemini is busy right now ({code}); using Ollama for the rest of this search.")
    return None


def ollama_available(ai):
    if not ai.get("use_ollama") or _state["o_off"]:
        return False
    if _state["o_ok"] is not None:
        return _state["o_ok"]
    try:
        with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=3) as r:
            tags = [m["name"] for m in json.loads(r.read()).get("models", [])]
        want = ai.get("ollama_model", "")
        ok = any(t == want or t.startswith(want + ":") or (":" not in want and t.split(":")[0] == want) for t in tags)
    except Exception:
        ok = False
    _state["o_ok"] = ok
    return ok


def _ollama(prompt, ai):
    if not ollama_available(ai):
        return None
    try:
        data = _post(f"{OLLAMA}/api/generate", {
            "model": ai.get("ollama_model", "qwen3:4b"), "prompt": prompt, "stream": False,
            "format": "json", "think": False, "options": {"temperature": 0.1, "num_ctx": 8192},
        }, timeout=180)
        _state["o_fail"] = 0
        return data.get("response")
    except Exception as e:
        _state["o_fail"] += 1
        if _state["o_fail"] >= 2:
            _state["o_off"] = True
            _log(f"  AI: Ollama isn't responding ({str(e)[:60]}); skipping AI for the rest of this search.")
        return None


def ask_json(prompt, ai, local_only=False):
    """Gemini first, then Ollama (or Ollama only). Returns parsed JSON or None."""
    for fn in ((_ollama,) if local_only else (_gemini, _ollama)):
        text = fn(prompt, ai)
        if not text:
            continue
        text = re.sub(r"^```(?:json)?|```$", "", text.strip()).strip()
        try:
            return json.loads(text)
        except Exception:
            m = re.search(r"(\{.*\}|\[.*\])", text, re.S)
            if m:
                try:
                    return json.loads(m.group(1))
                except Exception:
                    pass
    return None


def gave_up(ai):
    """True once neither Gemini nor Ollama can be used any more in this run."""
    g = bool((ai.get("gemini_api_key") or "").strip()) and not _state["g_off"]
    return not g and not ollama_available(ai)


def available(ai):
    return not gave_up(ai)


def local_only(ai):
    """Fit scores, repairs and failure summaries use only the model on this computer, unless the
    person chose to let Gemini help (e.g. a Mac too old for Ollama)."""
    return ai.get("local_ai_only", True)


def thinker_available(ai):
    """Can the AI for fit scores / repairs / summaries be used right now?"""
    return ollama_available(ai) if local_only(ai) else available(ai)


def extract_jobs(page_text, links, page_url, ai):
    """Ask the AI to list job openings found on a careers page."""
    link_lines = "\n".join(f"- {t} -> {u}" for t, u in links[:150])
    prompt = (
        "Below is the visible text and the links of a company careers page.\n"
        "List every individual job opening on it. Ignore navigation, filters, blog posts and generic 'join us' text.\n"
        'Reply with JSON only: {"jobs": [{"title": "...", "location": "...", "url": "..."}]}. '
        "Use the matching link for url if there is one, else empty string. Use empty string for unknown location. "
        'If there are no job openings, reply {"jobs": []}.\n\n'
        f"PAGE: {page_url}\n\nTEXT:\n{page_text[:12000]}\n\nLINKS:\n{link_lines}"
    )
    data = ask_json(prompt, ai)
    jobs = (data or {}).get("jobs") if isinstance(data, dict) else data
    return [j for j in (jobs or []) if isinstance(j, dict) and j.get("title")]


def fit_check(job, ai):
    prompt = (
        "You help a job seeker early in their career find suitable jobs.\n"
        f"CANDIDATE: {ai.get('profile', '')}\n\n"
        f"JOB: {job.get('title')} at {job.get('company')} ({job.get('location')})\n"
        f"DESCRIPTION: {(job.get('description') or '')[:3000]}\n\n"
        "How well does this job fit the candidate (0-100)? Consider field, required experience and seniority.\n"
        'Reply with JSON only: {"fit": <number>, "reason": "<one short sentence>"}'
    )
    data = ask_json(prompt, ai, local_only=local_only(ai))  # by default the fit check stays on this laptop
    if isinstance(data, dict) and "fit" in data:
        try:
            return max(0, min(100, int(float(data["fit"])))), str(data.get("reason", ""))[:200]
        except Exception:
            return None
    return None
