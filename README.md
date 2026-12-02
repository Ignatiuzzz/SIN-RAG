# Plataforma Web de Orientación Tributaria

Prototipo académico para consultar documentación oficial del Régimen General del SIN de Bolivia. El modo inicial usa un modelo multilingüe en CPU para buscar pasajes en Qdrant. Cada resultado identifica la edición del documento, la página física del PDF y su enlace oficial. Los servicios de generación y transcripción se habilitan por separado.

## Inicio local

En el equipo que ya tiene el corpus y la cuenta administrativa, abre Docker Desktop y ejecuta `docker compose up -d --build --wait` desde esta carpeta. Abre la [consulta pública](http://localhost:8743) o el [panel administrativo](http://localhost:8743/#/acceso). Puedes comprobar los servicios con `docker compose ps`. Los volúmenes conservan los datos al detener y volver a iniciar el proyecto.

### Primera instalación

Necesitas Docker Desktop con contenedores Linux y Docker Compose. El inicializador se ejecuta con Python 3. La primera construcción descarga imágenes y paquetes. La primera indexación descarga los pesos del modelo público al volumen `modelos`.

```powershell
python init_env.py
# En una copia nueva, configura NVIDIA_NIM_API_KEY en .env antes de continuar.
docker compose up -d --build --wait
docker compose ps
docker compose exec api python manage.py load_corpus
docker compose exec api python manage.py create_admin mi.correo@ejemplo.com
```

El inicializador conserva el archivo `.env` si ya existe. El comando de cuenta pide la contraseña dos veces y Django la guarda como hash. Abre la [consulta pública](http://localhost:8743) o el [acceso administrativo](http://localhost:8743/#/acceso). En la instalación preparada durante el desarrollo ya hay una cuenta local. Sus datos están en `.local/acceso-administrativo.txt`, excluido de Git. En una copia nueva, usa `create_admin`.

Caddy escucha únicamente en la interfaz de bucle local del equipo anfitrión. El puerto HTTP se puede modificar con `WEB_PORT` y el de HTTPS con `TLS_PORT`. Para detener el entorno conservando los datos, usa `docker compose stop`.

Para elegir otra contraseña de la cuenta local, ejecuta `docker compose exec api python manage.py create_admin --restablecer admin@proyecto.local`. Actualiza la copia privada si cambias la contraseña. El volumen de PostgreSQL conserva el hash entre reinicios.

### Demostración con un PDF oficial

1. Entra en **Documentación**. El comando de carga inicial incorpora el tríptico del RCV con su URL y la edición que figura en el PDF. Puedes usar **Nuevo documento** para cargar otro PDF con texto, de hasta 24 MiB. La fuente debe pertenecer al SIN o a la Gaceta Oficial.
2. Abre **Ver** en la edición que has revisado. **Confirmar vigencia** requiere una confirmación expresa. La operación retira la vigencia de otra edición del mismo documento y solicita la indexación. Una carga por sí sola conserva la versión vigente anterior.
3. En **Supervisión del corpus**, espera el estado **completado**. Allí se muestran el resultado y los errores por intento. **Reintentar** vuelve a procesar el archivo ya guardado. El control **Procesar versión** permite indexar tras un cambio de modelo o recuperar una solicitud interrumpida.
4. Abre la consulta pública. Prueba *¿Qué modalidades de facturación se usan para las ventas de combustible en el RCV?* Revisa el pasaje y abre la referencia de la página 1. Prueba un seguimiento y después **Nueva conversación**.
5. Retira la vigencia de esa versión y repite la pregunta. Con el corpus inicial de un único PDF, el resultado pasa a **Respaldo insuficiente**. Las citas que ya se mostraron pertenecen al turno en que se consultaron.

El corpus de demostración comprende una sola publicación. Poder preguntar por el IVA, IT, IUE, NIT o bancarización requiere que administración incorpore fuentes suficientes sobre cada tema. El dataset inicial sólo evalúa preguntas sobre la edición incluida. [Ficha del corpus](corpus/README.md)

### Servicios y persistencia

| Componente | Implementación y responsabilidad |
|---|---|
| Navegador | React 19, Vite y Tailwind CSS 4. Consulta pública, conversación con referencias, acceso administrativo, documentación y supervisión. Citas y controles de voz permanecen accesibles durante cada turno. |
| Entrada | Caddy sirve los archivos compilados y enruta `/api/` a Django en el mismo origen. |
| API | Python 3.12, Django 5.2 LTS y DRF. Autenticación por correo, sesiones y CSRF, validación documental, vigencia, auditoría y coordinación del RAG. |
| Datos | PostgreSQL 17 conserva las cuentas, sesiones administrativas, documentos, versiones, fragmentos, intentos y eventos. El volumen `documentos` conserva los PDF. |
| Ingesta | Redis entrega el identificador del intento a Celery. PyMuPDF extrae texto por página. Los segmentos conservan página, posición y encabezado de artículo cuando se reconoce. FastEmbed genera los vectores y el trabajador los escribe en Qdrant. |
| Consulta | Django identifica el tema, incorpora el contexto mínimo y busca por similitud coseno. Sólo admite intentos completados de versiones administrativamente vigentes y comprueba de nuevo los identificadores en PostgreSQL. |
| Gateway | LiteLLM expone los alias de generación, embeddings y transcripción dentro de la red de Compose. El navegador sólo llama a Django. |

Las conversaciones viven en el estado de React. Se envían hasta cuatro turnos previos con pregunta, estado y tema resumido. El backend los usa para interpretar el seguimiento. Las fuentes de cada respuesta se recuperan de nuevo. Recargar, cerrar o iniciar otra conversación descarta el contexto. Los modelos relacionales y el registro de auditoría excluyen preguntas, respuestas y audio de los contribuyentes.

### Organización

```text
backend/config/          Django, rutas REST y aplicación Celery
backend/tributario/      Modelos, migraciones, sesiones, corpus, procesamiento, búsqueda y gateway
backend/tests/           Pruebas funcionales y de integración
backend/evaluation/      Casos anotados y evaluación opcional
frontend/src/            Consulta, fuentes, voz, acceso, corpus y supervisión
frontend/tests/          Prueba de interacción y presentación de la evidencia real
frontend/Caddyfile       Servidor de archivos, TLS local y proxy
corpus/                  PDF original, manifiesto y procedencia
gateway/config.yaml      Alias y modelos del gateway
docker-compose.yml       Servicios y volúmenes
docs/trazabilidad.md     Requisitos, historias y evidencia de verificación
```

Para desarrollar React con Vite, mantén Caddy y la API en marcha y ejecuta desde `frontend/`:

```powershell
npm.cmd ci
npm.cmd run dev
```

Vite reenvía `/api` al Caddy local del puerto 8743. Si cambias el puerto, establece `API_PROXY` en el entorno de Vite. En Linux usa `npm`. Las imágenes de frontend usan Node 22 y el archivo de bloqueo fija las versiones de los paquetes.

### HTTPS local

Caddy también sirve `https://localhost:8744` con una autoridad certificadora local persistida en el volumen `certificados`. La confianza del navegador se configura en el equipo que vaya a utilizar esa URL. Para obtener el certificado público:

```powershell
docker compose cp web:/data/caddy/pki/authorities/local/root.crt ./caddy-local-root.crt
```

Para una sesión que utilice exclusivamente HTTPS, establece `SECURE_COOKIES=1` en `.env` y recrea el servicio `api`. El proxy informa a Django del protocolo original. El perfil de demostración HTTP mantiene las cookies seguras por protocolo deshabilitadas para permitir el uso en localhost.

## IA y recuperación

**Desarrollo sin claves.** FastEmbed ejecuta `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` en CPU. La prueba obtuvo vectores de 384 dimensiones. El trabajador escribe los pasajes por lotes, con solapamiento y localizadores estables dentro del intento. El sistema filtra por colección, vigencia, intento y similitud. Los controles de tema y de evidencia temporal son heurísticos. El umbral inicial `MIN_SCORE=0.42` requiere calibración con un corpus más amplio. [Modelo multilingüe](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2)

**Proveedor de generación.** En `.env` establece `COMPOSE_PROFILES=ia`, `CHAT_ENABLED=1`, `AI_PROVIDER` y `AI_MODEL` (el identificador del servicio, sin prefijo de LiteLLM). Django usa siempre el alias `tributario-chat`. El gateway requiere únicamente la credencial del proveedor seleccionado.

| AI_PROVIDER | AI_MODEL | Credencial o dirección |
|---|---|---|
| `nvidia_nim` | `mistralai/mistral-large-4-1t-a52b` | `NVIDIA_NIM_API_KEY` |
| `openai` | Un modelo de chat habilitado en la cuenta | `OPENAI_API_KEY` |
| `xai` | Un modelo Grok de chat habilitado en la cuenta | `XAI_API_KEY` |
| `ollama` | La etiqueta del modelo instalado en Ollama | `OLLAMA_API_BASE=http://host.docker.internal:11434` |

`AI_API_BASE` permite sustituir la URL del servicio. Déjala vacía para usar su dirección predeterminada. Aplica los cambios con `docker compose up -d --wait gateway api worker`. Los embeddings actuales usan FastEmbed local. Cambiar el proveedor generativo conserva el índice. `RAG_TOP_K=4` controla el máximo de fragmentos recuperados (1–10).

**Perfil local anterior.** Con `AI_PROVIDER=`, `COMPOSE_PROFILES=ia,modelo-local`, `REMOTE_CHAT_MODEL=openai/qwen-local` y `CHAT_API_BASE=http://modelo:8080/v1` se puede seguir usando Qwen en CPU y su `CHAT_API_KEY` local. La configuración de embeddings y voz sigue siendo independiente.

| Capacidad | Activación y alias |
|---|---|
| Orientación generada | `CHAT_ENABLED=1`, `REMOTE_CHAT_MODEL`, alias `tributario-chat`. El modelo local recibe la pregunta y el pasaje mejor clasificado. Django adjunta el texto oficial, la edición y la página. Los proveedores remotos pueden fundamentar varios pasos en distintos pasajes. Si falla el proveedor o la validación, la interfaz muestra los pasajes recuperados. |
| Embeddings remotos | `EMBEDDING_MODE=gateway`, `REMOTE_EMBEDDING_MODEL`, alias `tributario-embeddings`. Se activa independientemente del chat. |
| Transcripción | `STT_ENABLED=1`, `REMOTE_STT_MODEL`, alias `tributario-transcription`. MediaRecorder captura hasta un minuto. El usuario revisa y corrige el texto antes de enviarlo. Sin motor, el botón informa la limitación. |
| Lectura | SpeechSynthesis en el navegador, con controles de inicio y detención. La disponibilidad de voces en español depende del dispositivo. |

```powershell
docker compose --profile ia up -d --force-recreate gateway api worker
```

La tabla académica cita `gpt-6.1-sol`, `text-embedding-3-small` y `gpt-transcribe`. La plantilla usa NVIDIA para las respuestas y FastEmbed para la búsqueda. La transcripción externa permanece desactivada.

**Cambio de embeddings.** La colección se deriva del modo, el identificador de modelo, la versión de segmentación y `EMBEDDING_REVISION` (por defecto, 1). Si el proveedor cambia los pesos detrás de un mismo nombre, incrementa esa revisión. Reinicia API y trabajador con la misma configuración. En documentación, selecciona **Procesar versión** en cada versión vigente marcada para reindexar. El índice anterior se conserva separado. La recuperación exige un intento completo de la colección actual.

## Pruebas y evaluación

Desde la raíz ejecuta la prueba de backend antes que la de React. Pytest crea su base de datos PostgreSQL, usa una cola Redis y una colección Qdrant exclusivas del ensayo. El resultado de la consulta de prueba se guarda en el caché ignorado de pytest para que React presente sus citas reales.

```powershell
docker compose run --rm --no-deps api pytest -q
cd frontend
npm.cmd ci
npm.cmd test
npm.cmd run build
```

La prueba DOM verifica el envío, el seguimiento, el reinicio, el enlace oficial y la presentación de los pasajes recuperados. Usa dobles de los dispositivos de voz y del transporte entre React y el resultado de prueba. En pytest se simula una caída de publicación en el intermediario para activar el reintento. La posterior entrega por Redis, el trabajador Celery, el PDF, el modelo local, PostgreSQL y Qdrant son reales. [Matriz y límites de las pruebas](docs/trazabilidad.md)

**Evaluación académica posterior.** Con la edición del manifiesto habilitada e indexada, ejecuta el evaluador en un contenedor efímero. Compara páginas únicas por URL y edición, con Precision@k y Recall@k, latencia por consulta e intervalo de Wilson para la proporción de preguntas con al menos un acierto. El denominador de Precision@k es k, incluso si el sistema devuelve menos páginas.

```powershell
docker compose run --rm --no-deps api sh -c "pip install scikit-learn statsmodels && python -m evaluation.run --k 2"
```

Para una evaluación **expresamente autorizada con un LLM**, configura el gateway y el chat. Instala los requisitos opcionales y activa el juez Ragas. Sólo califica respuestas generadas. Usar el mismo despliegue como generador y juez limita la independencia de la evaluación.

```powershell
docker compose run --rm --no-deps api sh -c "pip install -r evaluation/requirements.txt && python -m evaluation.run --k 2 --con-ia"
```

Los tres casos anotados sirven para ensayar el método. La precisión normativa, la fidelidad semántica, la usabilidad con contribuyentes y el rendimiento a escala requieren evaluación independiente. El validador comprueba procedencia, citas literales y algunas referencias dentro del texto. No demuestra que todas las paráfrasis de un modelo sean correctas.

## Propuesta para Git

**Commit sugerido**  
`feat: implementar prototipo tributario con corpus versionado y recuperación RAG local`

**Descripción breve del PR**  
Incorpora la consulta pública y la administración documental del Régimen General con React y Django. Integra procesamiento asíncrono de PDF, embeddings locales, búsqueda en Qdrant, citas verificables y adaptadores LiteLLM. Incluye Compose, un documento oficial de demostración, pruebas de los flujos esenciales y trazabilidad académica.
