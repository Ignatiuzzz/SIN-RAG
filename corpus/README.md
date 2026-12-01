# Corpus de demostración

| Campo | Dato verificado |
|---|---|
| Documento | Registro de Compras y Ventas |
| Emisor | Servicio de Impuestos Nacionales de Bolivia |
| Edición impresa | P-104-V1/05/2025, página física 1 |
| Archivo local | rcv-2025.pdf, 2 páginas |
| SHA-256 | 8b70c57b77099eef0898b2d2b35ed96c54f263cf9dd2b5da495cef246eb8ac52 |
| Fuente | [PDF oficial del SIN](https://www.impuestos.gob.bo/wp-content/uploads/2025/10/TRIPTICO-RCV-25-.pdf) |
| Estado al importar | Sin vigencia confirmada |

El PDF distribuido aquí es la copia descargada del portal oficial. El mes del directorio web difiere del mes impreso. El manifiesto utiliza el código y la fecha impresos. La edición se incluye para reproducir el ensayo académico. El administrador debe comprobar su aplicabilidad actual antes de habilitarla.

En la página 1 se identifican modalidades para registrar ventas de combustible. La página 2 describe dónde obtener el formato y qué constancia aparece tras consolidar. Esas páginas fundamentan los tres casos de evaluación. La decisión de separar por página conserva el localizador de la fuente incluso cuando un párrafo continúa en la siguiente página.

Para incorporar el archivo en forma manual, abre **Nuevo documento** y copia los campos de `demo.json`. Selecciona **Guía**, adjunta el PDF, guarda y revisa la vigencia. Para el corpus inicial también puedes ejecutar `docker compose exec api python manage.py load_corpus`. La huella evita duplicar el mismo archivo.

Sólo la base aislada de pytest habilita automáticamente esta edición como preparación del ensayo. El importador local conserva la revisión de vigencia como una operación administrativa separada.
