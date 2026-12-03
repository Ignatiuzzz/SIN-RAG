import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from rest_framework.test import APIClient

from tributario import gateway, rag
from tributario.models import Audit


@pytest.mark.django_db
def test_admin_password_from_windows_pipe(monkeypatch):
    account = "prueba@example.org"
    password = "Local-demo-prueba-239"
    monkeypatch.setattr("tributario.management.commands.create_admin.getpass", lambda _: password + "\r")
    call_command("create_admin", account)
    assert get_user_model().objects.get(username=account).check_password(password)
    password = "Segunda-prueba-481"
    call_command("create_admin", account, restablecer=True)
    assert get_user_model().objects.get(username=account).check_password(password)


@pytest.mark.django_db
def test_admin_session_and_csrf():
    api = APIClient(enforce_csrf_checks=True)
    user = get_user_model().objects.create_user(
        "admin@example.test", password="test-only-password", is_staff=True
    )
    assert not user.password.startswith("test-only")
    assert api.get("/api/documents/").status_code == 403
    form = {"email": user.username, "password": "test-only-password"}
    assert api.post("/api/login/", form).status_code == 403
    csrf = api.get("/api/session/").json()["csrf"]
    assert (
        api.post("/api/login/", {**form, "password": "incorrecta"}, HTTP_X_CSRFTOKEN=csrf).status_code
        == 403
    )
    session = api.post("/api/login/", form, HTTP_X_CSRFTOKEN=csrf)
    assert session.status_code == 200 and api.get("/api/documents/").status_code == 200
    assert api.post("/api/logout/", HTTP_X_CSRFTOKEN=session.json()["csrf"]).status_code == 200
    assert api.get("/api/supervision/").status_code == 403
    assert Audit.objects.count() == 2


@pytest.mark.django_db
def test_context_scope_and_privacy(monkeypatch):
    api = APIClient()

    def query(question):
        return api.post("/api/query/", {"question": question}, format="json")

    assert query("¿Cuándo debo presentarlo?").json()["mode"] == "aclaracion"
    assert query("¿Cómo pago el RTS?").json()["mode"] == "fuera_de_alcance"
    assert query("¿Qué es el IVA?").json()["mode"] == "sin_evidencia"
    assert query(" ").status_code == 400
    question, decision = rag.interpret(
        "¿Cuándo debo presentarlo?", [{"question": "¿Qué es el RCV?", "mode": "extractivo"}]
    )
    assert decision is None and "RCV" in question
    clarified, _ = rag.interpret(
        "Formulario 400", [{"question": "¿Cuándo vence?", "mode": "aclaracion"}]
    )
    assert "Cuándo" in clarified and "400" in clarified
    assert "sessionid" not in api.cookies and Audit.objects.count() == 0
    monkeypatch.setenv("STT_ENABLED", "0")
    assert api.post("/api/transcribe/").status_code == 503


def test_generated_reference_validation(monkeypatch):
    ref = {"text": "Pasaje de control utilizado en la prueba.", "id": "prueba"}
    step = {"fuente": 1, "cita": ref["text"], "explicacion": "Consulta el pasaje de control."}
    assert rag.valid_steps([step], [ref])["sources"] == [ref]
    for change in [
        {"fuente": 2},
        {"explicacion": "Mira el artículo 410."},
        {"cita": "Referencia ajena a los pasajes."},
        {"explicacion": "Debe realizarlo en 85 días."},
    ]:
        assert rag.valid_steps([{**step, **change}], [ref]) is None
    monkeypatch.delenv("LITELLM_MASTER_KEY", raising=False)
    with pytest.raises(gateway.ProviderUnavailable):
        gateway.request("chat/completions")


def test_verified_excerpt_survives_unsupported_example():
    quote = "Escribe el año con cuatro dígitos, por ejemplo 2014."
    ref = {"id": "a", "text": quote + " FOLIO: reservado."}
    step = {"fuente": 1, "explicacion": "Escribe el año como 2024.", "cita": quote}
    answer = rag.valid_steps([step], [ref], use_literal_on_mismatch=True)
    assert answer["mode"] == "extractivo"
    assert answer["answer"] == quote + " [1]"
    assert answer["sources"][0]["text"] == quote
    assert rag.valid_steps([{**step, "cita": "Un pasaje que no existe."}], [ref], use_literal_on_mismatch=True) is None


def test_duplicate_form_copies_leave_room_for_other_instructions():
    ref = {"version_id": 1, "article": "", "text": "Texto de cabecera"}
    other = {**ref, "text": "Instrucción del período"}
    assert rag.distinct_passages([ref, {**ref, "page": 4}, other]) == [ref, other]
