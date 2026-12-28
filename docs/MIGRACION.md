# Compatibilidad y futura migración

Esta guía es un plan. Solo se ensayaron datos sintéticos en el entorno local. Los scripts locales rechazan destinos externos y no son un mecanismo de despliegue.

## Dos orígenes y una versión activa

`Database/schema.sql` define la versión 1. `habital/migrate.py` usa una transacción, un bloqueo de migración y la tabla migration_version. Una segunda ejecución devuelve el diagnóstico registrado y conserva cambios posteriores. Las tablas de origen quedan intactas. Las escrituras de la nueva aplicación solo usan las nuevas.

| Origen | Destino y criterio |
|---|---|
| users | members conserva id, usuario, correo, hash y fecha. Tema inicial del sistema. Los nombres duplicados exactos o incompletos detienen el ensayo con rollback. |
| habits de la web | routines conserva id, dueño, nombre, descripción y fecha. El entero streak se guarda en legacy_streak como contador sin verificar. |
| habits de consola | Se habilitan solo metas de una vez por día con frecuencia daily. Otras frecuencias, metas ambiguas, nombres repetidos por dueño, fechas futuras o propietarios ausentes quedan para revisión en las tablas originales. |
| logs | Una marca por fecha civil válida con filas afirmativas concordantes. Se conserva el día y se deja recorded_at nulo. Se informa cada duplicado sobrante. Un grupo con filas negativas o nulas queda fuera, incluso si también hay un sí. Se excluyen fechas nulas, anteriores al hábito o posteriores al corte, y hábitos sin conversión. |
| notes y metadatos antiguos | Permanecen en sus tablas originales con relaciones intactas. No hay pantalla de notas. |
| pausas | pauses registra inicio y reanudación. Una pausa abierta indica archivo. No se infieren pausas pasadas. |

El diagnóstico usa identificadores y motivos en migration_version.diagnostic. Las pruebas de `tests/test_migration.py` crean ambos esquemas y verifican incidencias, una segunda ejecución y recuperación ante identidades ambiguas. Los elementos pendientes necesitan una decisión explícita antes de una migración real. No se debe cambiar la versión para forzar una repetición sobre tablas ya convertidas.

Las fechas sin zona se interpretan como Santiago durante el ensayo. Valida esa suposición y la zona de escritura del entorno anterior antes de trasladar datos. Desde known_from se conocen las oportunidades diarias. Antes del corte, una marca válida cuenta y una ausencia es desconocida. Los huecos no aportan días consecutivos. Los textos que no sean hashes compatibles no deben convertirse automáticamente en contraseñas.

Se retiraron main.py, init_db.py, reset_db.py y los datos de prueba antiguos. El código anterior sigue en el commit base 7487ce91d20e37450c771810295545fde3b30abc. Una futura consola debería reutilizar las reglas vigentes. No ejecutes los archivos anteriores. La consola incluía credenciales literales. Considera su rotación si aún sirven y revisa la exposición del historial antes de publicar.

## Antes de conectar Render y Neon en otra etapa

1. Verifica con autorización la rama conectada, las reglas de autodespliegue y los comandos de Render. Un commit local no publica nada. Un futuro push a una rama enlazada podría iniciar un despliegue. La versión local no proporciona un objeto WSGI de producción ni depende de Gunicorn.
2. Inventaría versiones, codificación, zona, restricciones, secuencias, conteos por dueño, hashes compatibles, cuentas ambiguas y volumen. Revisa SQL heredado y dependencias de otras tablas. Comprueba qué conexión de Neon permite operaciones de administración y migraciones.
3. Planifica una ventana sin escrituras. Guarda un respaldo consistente con pg_dump en formato personalizado, cifrado y con acceso restringido. Conserva también roles, permisos y la versión anterior de la aplicación. Verifica el respaldo restaurándolo en una base aislada y comprobando conteos y relaciones. Define quién puede decidir volver atrás.
4. Diseña por separado un adaptador autorizado con TLS verificado, roles mínimos, límites de conexiones y gestión de secretos para DATABASE_URL y SECRET_KEY estable. Configura PORT, servidor WSGI compatible, HTTPS, cookies Secure, HttpOnly y SameSite, protección CSRF, límites de intentos y registros sin datos sensibles. Desactiva todo acceso de demo y depuración. No reutilices el propietario local ni relajes sus comprobaciones.
5. Ensaya sobre la restauración con fecha de corte acordada. Compara identificadores, hashes sin mostrarlos, fechas, claves foráneas, secuencias y recuentos. Revisa cada descarte y comprueba el acceso con cuentas sintéticas. Si aparecen conflictos inesperados, suspende el cambio y conserva el origen. Prueba dos ejecuciones y la reversión.
6. Solo con aprobación posterior prepara el corte final, repite el respaldo, migra una copia y valida antes de permitir escrituras. Conserva el origen congelado. Si falla antes de reabrir, vuelve al servicio y origen anteriores validados. Después de aceptar escrituras, detén el tráfico y reconcilia los cambios nuevos antes de revertir. No sobrescribas la única copia disponible.
