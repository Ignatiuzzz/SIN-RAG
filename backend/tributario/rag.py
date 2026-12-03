import os
import re
import unicodedata
from collections import Counter
from uuid import UUID
from django.db.models import OuterRef, Subquery

from . import gateway, vectors
from .models import Chunk, IndexJob


def fold(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


TOPICS = {
    "RCV": r"\brcv\b|compras y ventas",
    "NIT": r"\bnit\b|identificacion tributaria|registro nacional de contribuyentes",
    "IVA": r"\biva\b|valor agregado|\b200\b",
    "IT": r"\bit\b|\b400\b|impuesto a las transacciones",
    "IUE": r"\biue\b|\b(?:500|605)\b|utilidades de las empresas",
    "facturación": r"factur|dosificacion",
    "bancarización": r"bancariz|documentos? de pago",
}
SPECIAL = r"\b(rts|sti|rau)\b|simplificad|agropecuario unificado|tributario integrado"
OUTSIDE = r"aduana|receta|futbol|clima|impuesto municipal|\b(?:peru|argentina|chile|mexico|espana)\b|\b(?:paga|presenta|envia) (?:mi|por mi)"
GENERAL = r"impuest|tributari|contribuyente|\b(siat|prico[s]?|graco[s]?|regimen general)\b|ley (?:n\S* )?(?:843|2492)"
FOLLOW = r"\b(cuando|plazo|vencimiento|requisito|como|donde|cual|presentarlo|eso|ese|esa|debo|periodo)\b"


def topics(text):
    return {key for key, pattern in TOPICS.items() if re.search(pattern, fold(text))}


def result(mode, text, sources=None):
    return {"mode": mode, "answer": text, "sources": sources or []}


def interpret(question, history):
    normalized = fold(question)
    if re.search(SPECIAL + "|" + OUTSIDE, normalized):
        return None, result(
            "fuera_de_alcance",
            "La plataforma orienta sobre obligaciones del Régimen General del SIN de Bolivia. Puedes consultar otro tema de ese régimen.",
        )
    current = topics(question)
    previous = history[-1] if history else None
    if previous and previous["mode"] == "aclaracion" and (current or re.search(GENERAL, normalized)):
        return f"{previous['question']} Tema aclarado: {question}", None
    if current or re.search(GENERAL, normalized):
        if not current and re.fullmatch(
            r"[¿?¡!. ]*(?:mis? impuestos?|ayuda tributaria|impuestos?)[¿?¡!. ]*", normalized
        ):
            return None, result("aclaracion", "¿Qué impuesto, formulario o trámite deseas consultar?")
        return question, None
    if re.search(FOLLOW, normalized) or len(normalized.split()) < 4:
        for turn in reversed(history):
            if turn["mode"] in ("fuera_de_alcance", "aclaracion"):
                break
            subject = turn.get("subject") or turn["question"]
            if topics(subject) or re.search(GENERAL, fold(subject)):
                return f"{subject}. Seguimiento: {question}", None
        if previous and previous["mode"] == "aclaracion":
            return None, result(
                "aclaracion",
                "Indica el nombre del trámite o el número del formulario. Por ejemplo, RCV, NIT o Formulario 200.",
            )
        return None, result(
            "aclaracion",
            "¿A qué impuesto, formulario o trámite del Régimen General se refiere tu pregunta?",
        )
    return None, result(
        "fuera_de_alcance",
        "La consulta no se reconoce como un tema del Régimen General. Si se trata de un trámite del SIN, indica su nombre.",
    )


def eligible():
    ready = IndexJob.objects.filter(
        version__current=True, status="completado", collection=vectors.collection()
    )
    latest = ready.filter(version_id=OuterRef("version_id")).order_by("-pk").values("pk")[:1]
    return ready.filter(pk=Subquery(latest))


def terms(text):
    ignored = {"para", "como", "cuando", "donde", "cual", "quiero", "puedo", "debo", "despues", "sobre"}
    return {
        word[:7] for word in re.findall(r"[a-z0-9]+", fold(text)) if len(word) >= 4 and word not in ignored
    }


def retrieve(question):
    jobs = list(eligible().values_list("pk", flat=True))
    if not jobs:
        return []
    overview = re.search(
        r"antes de (?:llenar|completar|presentar)|aspectos generales|instrucciones generales", fold(question)
    )
    search_text = question
    if overview:
        search_text += (
            " Instrucciones generales de llenado, identificación, datos de cabecera y presentación."
        )
    hits = vectors.search(vectors.collection(), search_text, jobs)
    # Relational recheck after search also rejects stale, failed or partially written batches.
    chunks = (
        Chunk.objects.select_related("job__version__document")
        .filter(job__in=eligible(), pk__in=[p.id for p in hits])
        .in_bulk()
    )
    candidates = [(hit.score, chunks[UUID(str(hit.id))]) for hit in hits if UUID(str(hit.id)) in chunks]
    # For a named form found by vector search, also consult its indexed instructions.
    # The form's header and its general instructions can score below accounting rows.
    form = re.search(r"\bformulario\s+(\d+)\b", fold(question))
    period = bool(re.search(r"\b(?:periodo|mes|ano)\b", fold(question)))
    if form and candidates and (overview or period):
        form_jobs = {
            c.job_id
            for _, c in candidates
            if re.search(
                rf"\b{form[1]}\b", c.job.version.document.title + " " + c.job.version.document.identifier
            )
        }
        pattern = (
            r"^(ASPECTOS GENERALES|INSTRUCCIONES GENERALES|DATOS DE CABECERA)\y"
            if overview
            else r"PER[IÍ]ODO (MES|AÑO)\s*\("
        )
        sections = (
            Chunk.objects.select_related("job__version__document")
            .filter(job_id__in=form_jobs, job__in=eligible(), text__iregex=pattern)
            .order_by("page", "ordinal")
        )
        candidates = [(candidates[0][0], c) for c in sections[:12]] + candidates
    refs = []
    for score, chunk in candidates:
        version = chunk.job.version
        document = version.document
        if topics(question) and not topics(question).intersection(topics(chunk.text + " " + document.title)):
            continue
        # A deadline question needs actual temporal evidence in the passage.
        if re.search(r"cuando|plazo|vence|vencimiento", fold(question)) and not re.search(
            r"\b(?:dias?|mes|meses|hasta|fecha|plazo|anual|mensual|vencimiento)\b", fold(chunk.text)
        ):
            continue
        # A heading alone cannot support an instruction. Look for the actual body.
        if (
            re.fullmatch(r"instructivo de llenado del formulario.{0,90}", fold(chunk.text))
            and len(chunk.text.split()) <= 14
        ):
            continue
        refs.append(
            (
                score,
                {
                    "id": str(chunk.pk),
                    "title": document.title,
                    "norm": document.identifier,
                    "version": version.label,
                    "version_id": version.pk,
                    "page": chunk.page,
                    "article": chunk.article,
                    "url": version.official_url,
                    "text": chunk.text,
                },
            )
        )
    # Give uncommon query terms in the shortlisted passages a modest boost.
    # This distinguishes a specific procedure from a semantically similar generic section.
    query_terms = terms(question)
    frequency = Counter(term for _, ref in refs for term in terms(ref["text"]) & query_terms)
    weights = {term: 1 / count for term, count in frequency.items()}
    denominator = sum(weights.values()) or 1
    # In "qué constancia se obtiene", the named object is a stronger cue than
    # a shared word in the surrounding procedure. Only boost terms in a candidate.
    requested = re.search(r"\bqu[eé]\s+([a-záéíóúñ]{4,})\b", question.lower())
    focus = terms(requested.group(1)) if requested else set()

    def relevance(candidate):
        cosine, ref = candidate
        overlap = query_terms & terms(ref["text"])
        intro = overview and re.match(
            r"aspectos generales|datos de cabecera|instrucciones generales", fold(ref["text"])
        )
        return (
            cosine
            + 0.45 * sum(weights[t] for t in overlap) / denominator
            + 0.2 * bool(focus & overlap)
            + 0.5 * bool(intro)
        )

    limit = max(1, min(10, int(os.getenv("RAG_TOP_K", "4"))))
    ranked = [ref for _, ref in sorted(refs, key=relevance, reverse=True)]
    return distinct_passages(ranked)[:limit]


def distinct_passages(refs):
    # Select before applying TOP_K so another instruction can fill each vacated slot.
    distinct = []
    for ref in refs:
        text = "".join(ref["text"].split())
        for i, previous in enumerate(distinct):
            if (ref["version_id"], ref["article"]) != (previous["version_id"], previous["article"]):
                continue
            old = "".join(previous["text"].split())
            if old == text or (len(text) >= 100 and text in old):
                break
            if len(old) >= 100 and old in text:
                distinct[i] = ref
                break
        else:
            distinct.append(ref)
    return distinct


def valid_steps(steps, refs, *, use_literal_on_mismatch=False):
    if not isinstance(steps, list) or not 1 <= len(steps) <= 8:
        return None
    lines, used, excerpts = [], [], []
    literal_count = 0
    for step in steps:
        if not isinstance(step, dict):
            return None
        index, line, quote = (step.get(k) for k in ("fuente", "explicacion", "cita"))
        if (
            type(index) is not int
            or not 1 <= index <= len(refs)
            or not isinstance(line, str)
            or not isinstance(quote, str)
        ):
            return None
        source = refs[index - 1]
        if not line.strip() or len(line) > 1200 or len(quote.strip()) < 12 or quote not in source["text"]:
            return None
        stray_ref = re.search(r"https?[:/]|www\.|art[ií]culo|\bart\.|\bley\s+\d|\brnd\s+\d|\[\d", line, re.I)
        new_numbers = set(re.findall(r"\d+(?:[.,]\d+)?", line)) - set(re.findall(r"\d+(?:[.,]\d+)?", quote))
        if not use_literal_on_mismatch and (stray_ref or new_numbers):
            return None
        if use_literal_on_mismatch:
            # Prefer the actual selected instruction over a paraphrase introducing
            # unsupported terminology (e.g. a new document requirement) or amounts.
            vocabulary = {word[:5] for word in re.findall(r"[a-z]{6,}", fold(quote))}
            additions = {word[:5] for word in re.findall(r"[a-z]{6,}", fold(line))} - vocabulary
            if stray_ref or new_numbers or additions:
                line = quote
            if line == quote:
                literal_count += 1
        if source not in used:
            used.append(source)
            excerpts.append([])
        position = used.index(source)
        if quote not in excerpts[position]:
            excerpts[position].append(quote)
        lines.append(f"{line.strip()} [{position + 1}]")
    cited = [{**source, "text": " […] ".join(quotes)} for source, quotes in zip(used, excerpts)]
    mode = "extractivo" if literal_count == len(lines) else "generado"
    return result(mode, "\n\n".join(lines), cited)


def orient(question, history):
    query, decision = interpret(question, history)
    if decision:
        return decision
    response = grounded_answer(query)
    form = re.search(r"\bformulario\s+\d+\b", query, re.I)
    response["subject"] = form.group() if form else (", ".join(sorted(topics(query))) or query[:220])
    return response


def grounded_answer(query):
    refs = retrieve(query)
    if not refs:
        if not eligible().exists():
            return result(
                "sin_evidencia",
                "Todavía no hay fuentes vigentes con indexación completada. "
                "Administración puede revisar el estado del corpus en el panel. "
                "Cuando haya una fuente disponible podrás repetir tu pregunta.",
            )
        return result(
            "sin_evidencia",
            "El corpus vigente no aporta evidencia suficiente para responder esta consulta.",
        )
    message = "Estos son los pasajes recuperados de las fuentes vigentes."
    if gateway.enabled("CHAT"):
        try:
            steps = gateway.generate(query, refs)
            if steps == []:
                return result(
                    "sin_evidencia", "Los pasajes encontrados no permiten fundamentar una orientación."
                )
            checked = valid_steps(steps, refs, use_literal_on_mismatch=os.getenv("AI_PROVIDER") == "groq")
            if checked and Chunk.objects.filter(
                id__in=[r["id"] for r in checked["sources"]], job__in=eligible()
            ).count() == len(checked["sources"]):
                return checked
            message = "La orientación generada no superó la comprobación de referencias. Puedes revisar los pasajes recuperados."
        except gateway.ProviderUnavailable as exc:
            message = (
                str(exc) or "El proveedor de generación no está disponible."
            ) + " Puedes revisar los pasajes recuperados."
    valid = {
        str(x)
        for x in Chunk.objects.filter(job__in=eligible(), id__in=[r["id"] for r in refs]).values_list(
            "id", flat=True
        )
    }
    refs = [r for r in refs if r["id"] in valid]
    return (
        result("extractivo", message, refs)
        if refs
        else result("sin_evidencia", "La vigencia de las fuentes cambió. Vuelve a consultar.")
    )
