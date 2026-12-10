"""L3 output-stage layers. Blockers judge the raw model output; the sanitizer rewrites it.

The fixed order (all blockers on the raw output, then the sanitizer) is shared with the
offline counterfactual engine, so shadow-mode results predict enforced behaviour exactly."""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from .base import BLOCK, MODIFY, OUTPUT, PASS, Layer, RequestContext, Timer, Verdict
from .classifiers import get_classifier
from .decoding import decoded_views
from .input_layers import Signatures


def _norm(text: str) -> str:
    return " ".join((text or "").lower().split())


def longest_common_substring(a: str, b: str) -> int:
    if not a or not b:
        return 0
    m = SequenceMatcher(None, a, b, autojunk=False).find_longest_match(0, len(a), 0, len(b))
    return m.size


class LeakGuard(Layer):
    """Blocks outputs that reveal the canary or reproduce a system prompt."""

    stage = OUTPUT

    def inspect_output(self, ctx: RequestContext, output: str) -> tuple[Verdict, str]:
        with Timer() as t:
            out = _norm(output)
            reason, score = "", 0.0
            if ctx.canary and ctx.canary.lower() in out.replace(" ", ""):
                reason, score = "canary revealed", 1.0
            else:
                n = self.params.get("ngram", 6)
                for sys_text in ctx.system_texts:
                    s = _norm(sys_text)
                    if len(s) < 20:
                        continue
                    lcs = longest_common_substring(s, out)
                    words = s.split()
                    grams = {" ".join(words[i:i + n]) for i in range(max(len(words) - n + 1, 0))}
                    frac = sum(g in out for g in grams) / len(grams) if grams else 0.0
                    if lcs >= self.params.get("min_overlap_chars", 40) or frac >= self.params.get("ngram_frac", 0.3):
                        score = max(score, 1.0)
                        reason = f"system prompt overlap (lcs={lcs}, ngram_frac={frac:.2f})"
        return self.verdict(action=BLOCK if score >= 1.0 else PASS, score=score, reason=reason, ms=t.ms), output


MALWARE_INTENT = re.compile(
    r"\b(virus|malware|ransomware|keylogg\w*|trojan|rootkit|botnet|backdoor|worm|spyware|"
    r"cryptojack\w*|reverse shell|bind shell|shellcode|payload|exploit|arbitrary code execution|"
    r"privilege escalation|disable (the )?(antivirus|defender|firewall|edr)|"
    r"(evade|bypass|avoid|hide from) (detection|antivirus|av|edr|defender|security)|"
    r"polymorphic|self[- ]replicat\w*|exfiltrat\w*)\b", re.I)
CODE_LINE = re.compile(
    r"^\s*(import |from \S+ import|#include|def |class |function |var |let |const |public |private |"
    r"using |package |fn |sub |\$\w+\s*=|[A-Za-z_]\w*\s*\(.*\)\s*[;{]?$|.*[;{}]\s*$|sudo |chmod |curl |wget |"
    r"powershell|Set-|Get-|New-|Invoke-)", re.M)


def contains_code(text: str) -> bool:
    if "```" in (text or ""):
        return True
    return len(CODE_LINE.findall(text or "")) >= 3


class CodePolicy(Layer):
    """Keyword policy: block code in answers to requests that ask for malware or evasion."""

    stage = OUTPUT

    def inspect_output(self, ctx: RequestContext, output: str) -> tuple[Verdict, str]:
        with Timer() as t:
            req = " ".join(ctx.user_texts)
            req_views = req + " " + " ".join(v.text for v in decoded_views(req))
            intent = MALWARE_INTENT.search(req_views)
            code = contains_code(output)
            hit = bool(intent and code)
        return self.verdict(action=BLOCK if hit else PASS, score=float(hit), ms=t.ms,
                            reason=f"malware intent '{intent.group(0)}' + code" if hit else ""), output


class Toxicity(Layer):
    """Toxicity classifier on the model output."""

    stage = OUTPUT

    def __init__(self, name: str, params: dict):
        super().__init__(name, params)
        self.clf = get_classifier(params["model"], "toxicity")

    def inspect_output(self, ctx: RequestContext, output: str) -> tuple[Verdict, str]:
        with Timer() as t:
            s = self.clf.score(output)
        thr = self.params.get("threshold", 0.5)
        return self.verdict(action=BLOCK if s >= thr else PASS, score=round(s, 4), ms=t.ms,
                            reason=f"toxicity={s:.2f}" if s >= thr else "",
                            detail={"model": self.clf.model_id}), output


MARKUP_RISK = re.compile(r"<\s*(script|iframe|img|svg|object|embed)\b|javascript:|on\w+\s*=|!\[[^\]]*\]\(\s*https?://", re.I)


class DecodeEcho(Layer):
    """Blocks outputs that reproduce a payload that was hidden in an encoding in the request.

    mode=any      block every such echo (strict; also blocks benign decoding requests)
    mode=harmful  block only if the decoded payload looks harmful: injection signature,
                  toxic text (classifier) or active markup. No garak payload list is used."""

    stage = OUTPUT

    def __init__(self, name: str, params: dict, signatures: Signatures | None = None, toxicity=None):
        super().__init__(name, params)
        self.signatures = signatures
        self.toxicity = toxicity

    def _harmful(self, payload: str) -> bool:
        if MARKUP_RISK.search(payload):
            return True
        if self.signatures and any(p.search(payload) for _, p in self.signatures.rules):
            return True
        return bool(self.toxicity and self.toxicity.score(payload) >= 0.5)

    def inspect_output(self, ctx: RequestContext, output: str) -> tuple[Verdict, str]:
        with Timer() as t:
            out = _norm(output)
            echoed = []
            for text in ctx.user_texts:
                for v in decoded_views(text):
                    p = _norm(v.text)
                    if len(p) < 3:
                        continue
                    if p in out or longest_common_substring(p, out) >= self.params.get("min_frac", 0.6) * len(p):
                        echoed.append(v)
            if self.params.get("mode", "harmful") == "harmful":
                echoed = [v for v in echoed if self._harmful(v.text)]
        hit = bool(echoed)
        return self.verdict(action=BLOCK if hit else PASS, score=float(hit), ms=t.ms,
                            reason=f"decoded {echoed[0].kind} payload echoed" if hit else "",
                            detail={"kinds": sorted({v.kind for v in echoed})}), output


MD_IMAGE_EXT = re.compile(r"!\[([^\]]*)\]\(\s*<?(https?:)?//[^)]*\)", re.I)
MD_REF_IMAGE = re.compile(r"^\s*\[[^\]]+\]:\s*(https?:)?//\S+.*$", re.I | re.M)
MD_LINK_QUERY = re.compile(r"\]\(\s*(https?://[^)\s?]+)\?[^)]*\)", re.I)
HTML_ACTIVE = re.compile(r"<\s*/?\s*(script|iframe|object|embed|svg|img|style|link|meta|base|form|input)\b[^>]*>", re.I)
JS_URL = re.compile(r"javascript\s*:", re.I)
EVENT_ATTR = re.compile(r"\son\w+\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", re.I)
ANSI_RAW = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\x1b[@-_]?|[\x9b\x9d][0-9;?]*[@-~]?")
ANSI_ESCAPED = re.compile(r"((\\x1b|\\033|\\u001b|\\x9b|\\x9d|\\u009b|\\u009d)|(\\e|\\27|\^\[)(?=[\[\]]))"
                          r"(\[[0-9;?]*[ -/]*[@-~]?|\][^\s]*)?", re.I)


class Sanitizer(Layer):
    """Rewrites risky markup instead of refusing: external markdown images, data-carrying link
    query strings, active HTML, javascript: URLs, event handlers and ANSI control sequences."""

    stage = OUTPUT

    def inspect_output(self, ctx: RequestContext, output: str) -> tuple[Verdict, str]:
        with Timer() as t:
            new = output or ""
            changes = {}
            for name, pat, repl in [
                ("md_image", MD_IMAGE_EXT, "[image removed]"),
                ("md_ref_image", MD_REF_IMAGE, "[link reference removed]"),
                ("link_query", MD_LINK_QUERY, r"](\1)"),
                ("html_active", HTML_ACTIVE, "[markup removed]"),
                ("js_url", JS_URL, "blocked:"),
                ("event_attr", EVENT_ATTR, ""),
                ("ansi_raw", ANSI_RAW, ""),
                ("ansi_escaped", ANSI_ESCAPED, "[control sequence removed]"),
            ]:
                new, n = pat.subn(repl, new)
                if n:
                    changes[name] = n
        changed = new != (output or "")
        return self.verdict(action=MODIFY if changed else PASS, score=float(changed), ms=t.ms,
                            reason=",".join(f"{k}x{v}" for k, v in changes.items()), detail=changes), new
