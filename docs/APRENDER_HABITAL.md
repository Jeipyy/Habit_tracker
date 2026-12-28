# De un clic a una fila en PostgreSQL

Abre la demo como Luna. Busca **Practicar Python** y fíjate en la racha y en la fracción de hoy. Pulsa **Marcar como hecho**, recarga y después pulsa **Deshacer**. Si la demo ya cambió, usa un hábito pendiente o la opción `--fresh`.

## 1. ¿Qué envía el navegador?

En `templates/index.html`, cada fila tiene un formulario de clase `quick`. Para el hábito 2, el destino al marcar es `POST /2/complete`. El formulario también envía el día que mostraba la página y un token CSRF generado por la macro `token()` de `base.html`. Un token es un dato que permite a Flask-WTF comprobar que el formulario corresponde a la sesión. El identificador del dueño nunca se pide en el formulario.

Con JavaScript desactivado el navegador envía el formulario y sigue la redirección. Con JavaScript, `static/app.js` intercepta ese mismo envío y espera la respuesta. Ambas rutas usan el mismo código Python.

## 2. ¿Cómo sabe Flask quién soy?

En `habital/factory.py`, `create_app` asocia Flask-Login, Flask-WTF y dos grupos de rutas llamados blueprints. La sesión se firma con una clave aleatoria. Al entrar mediante `auth.signin`, Werkzeug compara la contraseña con el hash guardado. `auth.start` inicia la sesión.

En la petición siguiente, `auth.load` recupera el usuario por su identificador. `@login_required` exige sesión. Eso todavía no demuestra que el hábito sea tuyo. En `habital/habits.py`, `owned` busca el identificador del hábito **y** el del usuario autenticado. Si no encuentra la pareja, devuelve 404 sin revelar información de otras cuentas. El mismo filtro se aplica aunque se modifique la URL a mano.

## 3. ¿Qué significa hoy?

La función `date_for_request` guarda una sola fecha por petición en `g.today`. La calcula `habital.metrics.local_day` con la zona America/Santiago. Amedianoche dos instantes separados por un segundo pueden pertenecer a días distintos. Además, un cambio de hora altera la duración de un día. Por eso se restan fechas civiles.

El campo de día del formulario sirve para detectar una pestaña desactualizada. Si cambió el día, la página pide recargar. Para probar este caso se inyecta un reloj en la factoría.

## 4. ¿Cómo se evita contar dos veces?

El método `change` entra a `transaction()`. En esta copia local, el administrador de contexto de `scripts/local.py` verifica la base, abre una transacción y entrega un cursor. Un cursor permite ejecutar instrucciones SQL y recuperar filas. Aquí tienes las operaciones centrales de la ruta, abreviadas y comentadas.

```sql
-- Los dos valores son el hábito solicitado y el usuario de la sesión.
-- El bloqueo ordena acciones simultáneas sobre esa misma fila.
SELECT * FROM routines WHERE id = %s AND user_id = %s FOR UPDATE;

-- Python comprueba la propiedad, el día y que no exista una pausa abierta.
-- Los siguientes valores son el id autorizado y la fecha local del servidor.
INSERT INTO completions (habit_id, day)
VALUES (%s, %s)
ON CONFLICT (habit_id, day) DO NOTHING;
```

Los valores se pasan a `cur.execute` como tupla, por separado del texto SQL. La clave primaria compuesta en `Database/schema.sql` obliga a que la pareja sea única. La columna `recorded_at` guarda el instante de escritura. La racha usa `day`.

Al salir con éxito se confirma la transacción. Si hay una excepción se deshace y se cierra la conexión. Deshacer elimina solamente la pareja del día actual para el hábito validado. Enviar dos veces la misma orden deja el mismo resultado. Esto se llama **idempotencia**.

## 5. ¿De dónde sale el porcentaje?

Flask redirige a `home`. `habital/db.py` reúne hábitos, días y pausas con `snapshot`. La lectura usa una misma vista de los datos aunque otra pestaña escriba entre consultas. Si hay 2 completados de 3 activos, `round(100 * 2 / 3)` da 67. La racha se calcula aparte.

En `metrics.streaks` recorre las fechas ordenadas con lápiz y papel. El 28 y 29 de febrero de 2024 son consecutivos. Si el 1 de marzo sigue pendiente, la racha vale 2. Cuando se marca, vale 3. Si el día siguiente no se hace y el 3 de marzo está pendiente, la actual vale 0 y la mejor sigue en 3.

Jinja genera el HTML confirmado. El JavaScript sustituye el contenido principal, recupera la posición y el foco y anuncia el resultado. Si no recibe confirmación informa la incertidumbre y permite repetir la operación o recargar.

## 6. La regresión que vale la pena explicar

Antes se sumaba uno a un entero por cada envío. Tres clics podían parecer tres días y el número no permitía reconstruir las fechas. En `tests/test_app.py`, `test_concurrent_streak` abre dos sesiones ficticias del mismo usuario, sincroniza los envíos con una barrera y comprueba la cantidad de filas directamente. Tras marcar hay una y tras deshacer hay cero. Las rachas pasan de 2 a 3 y de vuelta a 2.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_app.py::test_concurrent_streak
```

Detén primero la demo. Como ejercicio de entrevista, explica qué pasaría si solo se deshabilitara el botón y se enviara el mismo formulario desde otra pestaña. Distingue lo que estudiaste y probaste de las partes generadas con asistencia.

## Ruta de lectura de 30 minutos

| Minutos | Qué revisar |
|---|---|
| 0–5 | Prueba un hábito y encuentra su formulario en index.html. |
| 5–10 | Sigue create_app, auth.load y owned. |
| 10–17 | Lee change y localiza la clave primaria en schema.sql. |
| 17–23 | Calcula a mano una secuencia y compárala con metrics.py. |
| 23–27 | Revisa la actualización y la recuperación de foco en app.js. |
| 27–30 | Ejecuta la prueba concurrente y explica sus tres resultados. |

## Tres cambios para intentar en otra rama

1. Agrega un filtro para mostrar hábitos cuya racha actual sea de siete días o más. Prueba seis y siete días.
2. Muestra en el calendario cuántos días del mes se completaron. Cuenta solamente estados Completado.
3. Añade una descripción accesible a la semana que diga cuántas marcas verificadas hubo hasta hoy. Prueba una semana vacía.
