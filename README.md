# Habital · hábitos diarios

Proyecto de aprendizaje de Python, Flask y SQL. Permite ver qué falta hoy, registrar un hábito una vez por día y consultar la semana y el calendario personal. Esta versión está pensada para revisar **localmente en Windows**, con datos de ejemplo opcionales.

## Probar la copia preparada

Desde la raíz del repositorio, en PowerShell, sin activar scripts ni editar `.env`

```powershell
.\.venv\Scripts\python.exe -m scripts.demo
```

Abre http://127.0.0.1:5010 o la dirección que imprima la terminal si el puerto estaba ocupado. Elige **Explorar demo como Luna** para ver seis hábitos ficticios, o crea una cuenta vacía con datos sintéticos. En Ajustes puedes cambiar de tema y cerrar sesión. Termina con **Ctrl+C** en la misma ventana y espera que reaparezca el prompt. No cierres la ventana a la fuerza.

- La primera demo inicializa su propia base y siembra varias semanas relativas al día de creación. Reiniciar conserva ediciones y fechas. Las sesiones expiran al detener el proceso.
- Para volver a ver datos de ejemplo recién generados usa `.\.venv\Scripts\python.exe -m scripts.demo --fresh`. Abre otra base para esa ejecución. La próxima demo sin opciones vuelve a la original.
- El modo de desarrollo no ofrece acceso de demo. Prepáralo con `.\.venv\Scripts\python.exe -m scripts.demo --init-dev` y luego ejecuta `.\.venv\Scripts\python.exe app.py`. La preparación es explícita. Flask no migra al importar ni al servir.
- Ejecuta solo una modalidad a la vez, incluidas las pruebas. Si queda un PID tras un cierre inesperado, comprueba primero la instancia con ayuda técnica. No borres el PID ni detengas servicios de Windows.

## Preparar otra copia

Verificado con Python 3.12.16, PostgreSQL 18.0 para Windows en `C:\Program Files\PostgreSQL\18\bin` y PowerShell. La instalación de Python debe incluir venv. La revisión visual opcional usa Edge instalado. No hace falta un servidor PostgreSQL en ejecución. Si tus binarios están en otra ruta, revisa la constante BIN en scripts/local.py. No copies .venv ni .local entre equipos.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m scripts.demo
```

El primer comando presupone un lanzador py con 3.12 registrado. También puedes sustituir `py -3.12` por el ejecutable de Python 3.12. Para usar solo la aplicación basta `requirements.txt`. El acceso a PyPI solo se necesita para instalar paquetes. No se utiliza dotenv ni el CLI de Flask. Los puntos de entrada descartan las variables PG*, DATABASE_*, FLASK_* y SECRET_KEY del proceso y fijan FLASK_SKIP_DOTENV. No uses `flask run` para este entorno.

## Cómo está organizada

| Archivo | Responsabilidad |
|---|---|
| scripts/local.py | Genera el clúster con initdb, contraseña aleatoria y puerto libre de loopback. Comprueba PID, directorio, rol, identidad del servidor y marca de cada base. Cierra la instancia propia con pg_ctl. |
| scripts/demo.py | Prepara la demo o inicializa desarrollo y sirve HTTP local. |
| habital/factory.py y auth.py | Factoría, CSRF con Flask-WTF, cuenta, sesión Flask-Login, tema y mensajes. |
| habital/habits.py y db.py | Rutas, validación de pertenencia y consultas con psycopg2. Tres consultas por resumen en una instantánea de lectura. |
| habital/metrics.py | Fechas, rachas y oportunidades semanales con zoneinfo y tzdata. |
| Database/schema.sql y habital/migrate.py | Esquema v1 y conversión transaccional con diagnóstico. |
| templates y static | HTML con Jinja, CSS, SVG propios y mejora progresiva de formularios con JavaScript. |

## Reglas para comprobar

- Día civil de America/Santiago. El servidor determina hoy. Un formulario de ayer se rechaza. No se puede modificar otra fecha desde el calendario.
- Una fila por hábito y día. Si hoy falta, cuenta la serie que llega hasta ayer. Si también faltó ayer, la racha actual es cero. La mejor es la secuencia más larga registrada. Los contadores heredados no aportan días.
- Hoy divide completados activos por hábitos activos. Sin activos se ve un guion. La semana empieza el lunes y cada círculo cuenta oportunidades de ese día. Antes de la creación o en el futuro no hay oportunidad. Si faltan datos históricos se muestra solo el recuento conocido.
- La pausa incluye el día de archivo y excluye el de restauración. Una marca previa al archivo se conserva y cuenta en la semana. Una fecha archivada sin marca interrumpe la secuencia. Archivar y restaurar el mismo día no crea un día extra. Eliminar requiere confirmación y borra el historial de ese hábito.
- En altas se recortan extremos de nombre, usuario y correo. La unicidad distingue mayúsculas y acentos. Cada propietario reserva el nombre del hábito incluso al archivarlo. La búsqueda ignora mayúsculas. El acceso exige el usuario exacto, para conservar identidades anteriores, y la contraseña se compara sin recortes. Las cuentas nuevas requieren de 8 a 128 caracteres, al menos 8 al quitar espacios externos.

## Verificación

Detén la demo antes de probar. Usa una carpeta de capturas propia fuera del repositorio. El segundo comando sobrescribe capturas del mismo nombre. Agrega `--video` para codificar un MP4 silencioso del recorrido ficticio con imageio-ffmpeg.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.review "$env:TEMP\Habital-revision"
.\.venv\Scripts\python.exe -m ruff check --isolated --select E4,E7,E9,F,I,B app.py habital scripts tests
```

La suite crea bases sintéticas independientes en el clúster exclusivo. Las bases de ensayo y las demos nuevas ocupan espacio hasta retirar el entorno local. No hay limpieza automática. La carpeta ignorada `.local/habital-v1` contiene los datos, el marcador privado y el registro de PostgreSQL. No la compartas. No uses datos ni contraseñas reales.

## Alcance

Servidor de desarrollo HTTP en loopback, clave de sesión aleatoria por proceso y rol propietario local. Para una cuenta pequeña se carga el historial completo de esa cuenta en memoria. No hay sincronización en vivo entre pestañas, recuperación de cuenta ni edición retrospectiva. Recarga tras un cambio de día o de pestaña. Los estilos usan navegadores modernos con soporte para light-dark(). El tema guardado se aplica al iniciar sesión.

Lee [el recorrido para aprender](docs/APRENDER_HABITAL.md) y [el plan de migración futura](docs/MIGRACION.md) antes de considerar un despliegue.
