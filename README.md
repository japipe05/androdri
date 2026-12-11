
## Despliegue con Docker Desktop

Desde la raíz del repositorio, ejecuta en PowerShell:

```powershell
.\deploy.ps1 -Validar
.\deploy.ps1
```

Usa `backend/.env` y `frontend/.env`. Configura `POSTGRES_PASSWORD` y un `JWT_SECRET` de al menos 32 caracteres en el backend. `POSTGRES_DB` y `POSTGRES_USER` tienen el valor predeterminado `androdri`. Configura `FRONTEND_URL` con la URL pública del sitio si los enlaces de recuperación se usarán fuera del equipo local.

Al ejecutar `deploy.ps1`, comienza la limpieza de los recursos de `androdri` y de la instalación anterior `androdri-db`. Esto elimina los datos guardados en sus volúmenes de PostgreSQL. Usa `-Validar` para revisar la configuración o `-Publicar` para subir también las imágenes del backend y frontend a Docker Hub después de que arranquen.

Docker Desktop muestra el proyecto `androdri` con los contenedores `postgres`, `backend` y `frontend`. PostgreSQL usa la red privada de Compose. El sitio queda en [localhost:3002](http://localhost:3002) y la API en [localhost:8003](http://localhost:8003).

Para detener el proyecto conservando la base de datos, ejecuta:

```powershell
docker compose --env-file backend/.env --env-file frontend/.env stop
```

## Portal de soporte y pagos

El proyecto incluye un portal en Next.js (`/login`, `/registro`, `/recuperar` y `/portal`) y una API FastAPI bajo `/api/v1`. PostgreSQL persiste usuarios, restablecimientos, tickets y pagos. Al iniciar, FastAPI crea las tablas que falten. Para cambios futuros de esquema, agrega una herramienta de migraciones antes de actualizar columnas de producción.

El navegador llama a `/api/v1` en el mismo dominio del frontend. Next.js reenvía las solicitudes a `API_INTERNAL_URL` (en Compose, `http://backend:8000`), evitando bloqueos CSP y problemas de contenido mixto. En otros despliegues, configura `API_INTERNAL_URL` como argumento de build del frontend con una URL alcanzable desde el servidor Next.js y vuelve a construir la imagen.

El primer administrador es opcional y se crea al iniciar cuando `BOOTSTRAP_ADMIN_EMAIL` y `BOOTSTRAP_ADMIN_PASSWORD` están definidos. El administrador puede crear cuentas de soporte mediante `POST /api/v1/users` con `role: "soporte"`. El registro público solo crea usuarios con rol `usuario`.

Los usuarios ven y gestionan únicamente sus propios tickets mientras soporte no los haya tomado. Soporte puede tomar tickets; al asignarse quedan bloqueados para edición y borrado, y solo el agente asignado puede cambiar su estado. Los estados disponibles son `pendiente`, `realizando` y `finalizado`.

Los pagos se registran administrativamente (`POST /api/v1/payments`) y se marcan como pagados desde el portal o con `PATCH /api/v1/payments/{id}/status`. El portal muestra el historial, indicadores y totales mensuales; el registro no procesa tarjetas ni sustituye una pasarela de pago. Usuarios consultan sus propios pagos.

La recuperación de contraseña envía un enlace si SMTP/SES está configurado. En desarrollo sin SMTP, la API devuelve un token de prueba para completar el flujo desde la pantalla.
