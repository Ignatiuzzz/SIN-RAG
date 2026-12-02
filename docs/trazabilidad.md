# Trazabilidad del prototipo

Referencia de diseño: trabajo de grado de Abel Ignacio García Aguirre, secciones 1.6, 1.8, 1.9.4 y 3.3–3.5. Las pruebas cubren un corpus pequeño y la configuración local de desarrollo.

## Evidencia de verificación

| Clave | Comprobación y resultado |
|---|---|
| S | Pytest, `test_admin_session_and_csrf`. Pasó la denegación de lectura anónima, el rechazo de un login sin CSRF y de credenciales inválidas, la apertura de sesión autorizada, el cierre, la invalidación del acceso y los eventos de auditoría. Otra prueba verificó el restablecimiento de contraseña con saltos de línea de Windows. |
| C | Pytest, `test_context_scope_and_privacy`. Pasaron la consulta vacía, la distinción entre ambigüedad, régimen excluido y corpus insuficiente, la aclaración de formulario y el seguimiento del RCV. La consulta pública de prueba no creó sesión ni evento administrativo. El endpoint STT informó indisponibilidad sin proveedor. |
| R | Pytest, `test_generated_reference_validation`. Pasaron la validación de la referencia de control y el rechazo de índices, citas, artículos y cantidades inválidos. El adaptador informó la falta de clave. |
| I | Pytest, `test_official_pdf_through_redis_qdrant_and_api`. PDF oficial de dos páginas. Rechazó fuente o archivo inválido y duplicados. Una publicación fallida se provocó en el ensayo. El reintento real viajó por Redis y un trabajador Celery, extrajo texto con PyMuPDF y generó embeddings en CPU. PostgreSQL y Qdrant fueron servicios de Compose. Se verificaron página, identificador de fragmento, frase sobre ventas de combustible, versión y enlace. Se probaron edición de metadatos, reemplazo de vigencia, exclusión en la siguiente consulta, auditoría y supervisión. |
| U | Prueba DOM de React. Presentó la respuesta material obtenida en I, con el texto y enlace a la página del PDF, conservó el turno anterior, reinició el contexto y mantuvo vacíos localStorage y sessionStorage. Los dobles de MediaRecorder, STT y SpeechSynthesis verificaron inicio, detención, liberación del flujo, edición previa al envío y lectura del texto visible. El formulario de seguimiento permaneció fuera del historial desplazable. Una segunda prueba verificó la renovación de CSRF y la entrega de la sesión al panel. La tercera cubre el cambio de token desde otra pestaña y el límite de un reintento ante un rechazo CSRF. |
| D | Verificación de Compose y dependencias. Migraciones y comprobación de Django, compilación Vite, Caddy y su proxy, PostgreSQL, Redis, Qdrant, worker y gateway en ejecución. El servicio de modelo cargó Qwen en CPU. Se verificaron el acceso administrativo por Caddy y la generación de una respuesta con referencia a través de Django, LiteLLM y llama.cpp. |

El resultado de la última batería fue **cinco pruebas de backend aprobadas y tres de frontend aprobadas**. La prueba integrada utiliza una base PostgreSQL temporal y un trabajador conectado a una cola de prueba. React consume el resultado de esa ejecución mediante un transporte de prueba. El recorrido completo en un navegador gráfico y la grabación desde un micrófono físico siguen pendientes. El permiso para abrir el sitio desde el navegador integrado no se concedió.

Con la edición V1 de mayo de 2025 indexada, las tres preguntas sugeridas devolvieron orientación generada con cita del tríptico. La primera identificó la facturación manual y computarizada SFV (pág. 1). Las otras dos recuperaron el nombre de la Constancia de Registro de Compras y Ventas y la opción Registro Masivo (pág. 2). En una ejecución a través de Caddy las consultas tardaron 27, 5 y 2 segundos respectivamente, con la API recién reiniciada al comenzar. Una pregunta de IVA sin documentación obtuvo respaldo insuficiente y una de RTS quedó fuera de alcance.

## Estados

**V** = Funcional y verificado. **P** = Implementado parcialmente. **IA** = Implementado, pendiente de validación con IA real. **—** = Pendiente. V se refiere al criterio descrito en la fila y a la evidencia citada.

### Requerimientos funcionales

| ID | Componente y criterio | Estado | Evidencia |
|---|---|---|---|
| RF1 | Inicio administrativo por correo y contraseña | V | S |
| RF2 | Cierre e invalidación de la sesión | V | S |
| RF3 | Consulta pública de texto | V | C, I, U |
| RF4 | Contexto temporal para seguimiento | V | C, U |
| RF5 | Nueva conversación descarta el contexto | V | U |
| RF6 | Recuperación local y orientación generada por LiteLLM | V | I, R, D. Verificado con el PDF de demostración y generación local. |
| RF7 | Referencias procedentes del documento realmente recuperado | V | R, I, U |
| RF8 | Diferenciación de exclusiones y evidencia insuficiente | V | C, I. Cobertura semántica limitada por reglas y umbral. |
| RF9 | PDF, metadatos, versiones y vigencia | V | I |
| RF10 | Extracción, segmentación, embeddings e indexación asíncrona | V | I |
| RF11 | Estados del corpus y resultados de intentos | V | I |
| RF12 | Registro de operaciones administrativas | V | S, I |
| RF13 | Captura, revisión, envío y transcripción | IA | C, U. Pendientes micrófono y proveedor reales. |
| RF14 | Reproducción y detención de la orientación | P | U verifica eventos y texto. Pendiente escucha en dispositivo real. |

### Requerimientos no funcionales

| ID | Componente y criterio | Estado | Evidencia |
|---|---|---|---|
| RNF1 | Usabilidad y comprensión del texto | P | U. Falta evaluación con usuarios de la población objetivo. |
| RNF2 | Rendimiento interactivo | P | I demuestra ejecución. Evaluador preparado para medir latencia. Sin umbral académico validado. |
| RNF3 | Seguridad de comunicación y acceso | P | S, D. HTTPS local con CA de Caddy. Falta validar la confianza del navegador del panel. |
| RNF4 | Confiabilidad normativa | IA | I y R verifican origen y vigencia. Falta evaluar suficiencia y fidelidad semántica con respuestas reales. |
| RNF5 | Trazabilidad de fuentes y operaciones | V | S, R, I, U |
| RNF6 | Separación modular y configuración | V | D. Capas separadas y migraciones reproducibles. |
| RNF7 | Adaptación a tamaños de pantalla | P | CSS incluye navegación móvil, referencias apilables y tablas desplazables. Falta inspección gráfica en dispositivos. |

### Historias de usuario

| ID | Prioridad | Componente y criterio | Estado | Evidencia |
|---|---|---|---|---|
| HU1 | Must | Enviar y validar pregunta | V | C, I, U |
| HU2 | Must | Obtener orientación fundamentada generada | V | I, R, D. Respuesta generada y vinculada al PDF de demostración. |
| HU3 | Must | Seguir el tema de la conversación activa | V | C, U |
| HU4 | Should | Comenzar otra conversación | V | U |
| HU5 | Must | Identificar la fuente, edición y página | V | I, U |
| HU6 | Must | Abrir un enlace a la fuente oficial | V | PDF oficial descargado y examinado. U verifica el destino del enlace y el fragmento de página. |
| HU7 | Must | Diferenciar régimen excluido y ausencia de respaldo | V | C, I |
| HU8 | Must | Solicitar e incorporar una aclaración | P | C verifica falta de tema y aclaración de formulario. Ambigüedades semánticas y casos personales complejos pendientes. |
| HU9 | Must | Inicio protegido | V | S |
| HU10 | Should | Cierre seguro | V | S |
| HU11 | Must | Cargar y validar documentación oficial | P | I. PDF con texto verificado. Word y OCR quedan fuera de esta entrega. |
| HU12 | Must | Editar metadatos conservando el PDF y el índice | V | I. Fecha de edición admite año, mes o día según la fuente. |
| HU13 | Must | Registrar ediciones y confirmar cambios de vigencia | V | I |
| HU14 | Should | Listar, consultar estados y filtrar el corpus | P | I verifica datos y estados. Filtros de la tabla implementados, pendientes de prueba gráfica. |
| HU15 | Must | Procesar automáticamente tras confirmación de vigencia | V | I |
| HU16 | Should | Reintentar desde el archivo existente y conservar los intentos | V | I. Incluye fallo de encolado; queda por ensayar una interrupción física del trabajador. |
| HU17 | Should | Revisar auditoría por fecha, operación y documento | P | S, I. Filtros implementados sobre las últimas 200 operaciones. |
| HU18 | Must | Grabar, transcribir, corregir y utilizar como consulta | IA | C, U. Pendientes dispositivo físico y STT real. |
| HU19 | Must | Escuchar orientación y detenerla manteniendo las citas visibles | P | U. Pendiente escucha en navegador real. |

## Correspondencia con el diseño académico

- **C4 de contexto y contenedores.** Se conservan los dos actores, la SPA, Caddy, Django/DRF, Celery, Redis, PostgreSQL, Qdrant y el repositorio de archivos. LiteLLM centraliza los proveedores. El prototipo no se conecta a operaciones transaccionales del SIAT.
- **C4 de recuperación.** `rag.py` coordina alcance y suficiencia, `vectors.py` gestiona embeddings y búsqueda y `gateway.py` conecta generación. Cada evidencia transitoria se forma a partir de un objeto `Chunk` y su versión. Los identificadores citados se validan contra los resultados.
- **UML documental.** Documento oficial, versión, fragmento, proceso y auditoría corresponden a `Document`, `Version`, `Chunk`, `IndexJob` y `Audit`. Las cuentas y sesiones utilizan las entidades estándar de Django. Se conservan los intentos anteriores, con su resultado y responsable cuando corresponde.
- **Maquetado 3.5.3.** Barra lateral y tarjetas para iniciar la consulta, conversación con panel de fuentes, login dividido en dos áreas, tabla y editor documental, y supervisión con indicadores, intentos y auditoría. Se eliminaron los datos ilustrativos de los maquetados. Supervisión y auditoría comparten el mismo componente.
- **Alcance temporal.** Una norma anterior a 2018 puede servir si la edición ha sido revisada y continúa vigente. La fecha por sí sola no determina su aplicabilidad. La edición de 2025 incluida tampoco recibe vigencia automáticamente.
- **Formatos y lectura.** Se priorizó PDF con texto. Se conservó el orden nativo de lectura tras detectar que ordenar líneas por altura entrelazaba las columnas del tríptico del SIN. Los PDF escaneados sin texto terminan en error explicativo. Tablas y diseños complejos requieren revisión documental.
- **Alcance del modo extractivo.** Las reglas locales cubren temas, exclusiones y seguimientos habituales. La consulta y los pasajes se comparan con un modelo semántico real. El control de procedencia no reemplaza la revisión de suficiencia por un especialista tributario.
